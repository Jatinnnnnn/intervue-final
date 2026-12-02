"""Offline tests. Provider responses are simulated; no real AI charges."""
import os,tempfile,json,asyncio
from pathlib import Path
os.environ['DATABASE_PATH']=str(Path(tempfile.mkdtemp())/'test.sqlite3')
os.environ['AI_PROVIDER']='openrouter'
os.environ['OPENROUTER_API_KEY']='offline-test-key'
os.environ['OPENROUTER_MODEL']='offline-test-model'
import pytest,pymupdf,httpx
from fastapi.testclient import TestClient
from fastapi import HTTPException
from app.main import app,rate_buckets
from app import ai
from sqlalchemy import func
from app.database import db
from app.models import Interview, User
QUESTIONS=[f'Describe your approach to backend engineering problem number {i+1}.' for i in range(5)]
def evaluation():
 return {'evaluations':[{'question_index':i,'rubric':{'relevance':8,'correctness':6,'completeness':7,'clarity':9},'feedback':'Explain the validation decision with an example.','strengths':['Clear example'],'improvements':['Discuss edge cases'],'suggested_answer':'Start with the input contract and validate types.'} for i in range(5)],'summary':'A useful start.','next_steps':['Practice explaining failure handling.']}
@pytest.fixture
def client(monkeypatch):
 async def fake(system,payload):return json.dumps({'questions':QUESTIONS} if 'untrusted_resume' in payload else evaluation())
 monkeypatch.setattr(ai,'call_model',fake);rate_buckets.clear()
 with TestClient(app) as c:
  with db() as session:
   session.query(User).delete()
  yield c

def register(c,email='student@example.com'):
 r=c.post('/api/auth/register',json={'name':'Test Student','email':email,'password':'LongTestPassword123'});assert r.status_code==201,r.text
 return r

def start(c):
 r=c.post('/api/interviews',json={'role':'Python Backend Developer','difficulty':'Intermediate','interview_type':'Mixed','resume_text':'Python FastAPI student project with SQL database and validation.','consent':True});assert r.status_code==201,r.text
 return r.json()['id']

def test_auth_and_hashing(client):
 assert client.get('/api/interviews').status_code==401
 r=register(client);assert 'HttpOnly' in r.headers['set-cookie'] and 'SameSite=strict' in r.headers['set-cookie']
 with db() as session:
  stored=session.query(User).first().password_hash
 assert stored.startswith('pbkdf2_sha256$') and 'LongTestPassword123' not in stored
 assert client.get('/api/auth/me').json()['name']=='Test Student'
 client.post('/api/auth/logout');assert client.get('/api/auth/me').status_code==401
 assert client.post('/api/auth/login',json={'email':'student@example.com','password':'wrong'}).status_code==401
 assert client.post('/api/auth/login',json={'email':'student@example.com','password':'LongTestPassword123'}).status_code==200

def test_registration_validation(client):
 register(client)
 assert client.post('/api/auth/register',json={'name':'Other','email':'STUDENT@example.com','password':'something123'}).status_code==409
 assert client.post('/api/auth/register',json={'name':'Other','email':'invalid','password':'short'}).status_code==422

def test_pdf(client):
 register(client);doc=pymupdf.open();page=doc.new_page();page.insert_text((50,50),'Fictional student resume. Python FastAPI SQL project experience.');pdf=doc.tobytes();doc.close()
 r=client.post('/api/resume',files={'file':('resume.pdf',pdf,'application/pdf')});assert r.status_code==200 and 'FastAPI' in r.json()['text']
 assert client.post('/api/resume',files={'file':('x.pdf',b'garbage')}).status_code==400
 assert client.post('/api/resume',files={'file':('x.txt',b'garbage')}).status_code==400
 assert client.post('/api/resume',files={'file':('x.pdf',b'x'*(5*1024*1024+1))}).status_code==413
 doc=pymupdf.open();doc.new_page();blank=doc.tobytes();doc.close()
 assert client.post('/api/resume',files={'file':('scan.pdf',blank)}).status_code==422

def test_interview_and_ownership(client):
 register(client);sid=start(client)
 assert client.post(f'/api/interviews/{sid}/evaluate').status_code==400
 assert client.post(f'/api/interviews/{sid}/answers',json={'index':0,'answer':'   '}).status_code==400
 for i in range(5):
  r=client.post(f'/api/interviews/{sid}/answers',json={'index':i,'answer':f'My answer {i}: Pydantic validation and tests.'});assert r.status_code==200
 assert r.json()['completed']==1
 assert client.post(f'/api/interviews/{sid}/answers',json={'index':4,'answer':'duplicate'}).status_code==409
 r=client.post(f'/api/interviews/{sid}/evaluate');assert r.status_code==200,r.text
 report=r.json()['report'];assert report['overall_score']==7.5 and report['evaluations'][0]['score']==7.5
 assert client.post(f'/api/interviews/{sid}/evaluate').json()['report']==report
 assert client.get('/api/interviews').json()[0]['score']==7.5
 old_cookie=client.cookies.get('intervue_session');client.post('/api/auth/logout');register(client,'other@example.com')
 assert client.get('/api/interviews').json()==[]
 for method,path,kwargs in [('get',f'/api/interviews/{sid}',{}),('delete',f'/api/interviews/{sid}',{}),('post',f'/api/interviews/{sid}/evaluate',{}),('post',f'/api/interviews/{sid}/answers',{'json':{'index':0,'answer':'attack'}})]:assert getattr(client,method)(path,**kwargs).status_code==404
 client.cookies.clear();client.cookies.set('intervue_session',old_cookie);assert client.get('/api/auth/me').status_code==401

def test_delete_account(client):
 register(client);start(client);assert client.delete('/api/auth/account').status_code==200
 assert client.get('/api/auth/me').status_code==401
 from app.models import AuthSession
 with db() as session:
  assert session.query(Interview).count()==0
  assert session.query(AuthSession).count()==0

def test_csrf(client):
 assert client.post('/api/auth/logout',headers={'origin':'https://evil.example'}).status_code==403
 assert client.post('/api/auth/logout',headers={'origin':'null'}).status_code==403
 assert client.post('/api/auth/logout',headers={'origin':'http://testserver'}).status_code==200
 # HTTPS reverse proxy: browser origin is https while the app sees plain HTTP; host match is what matters.
 assert client.post('/api/auth/logout',headers={'origin':'https://testserver'}).status_code==200
 assert client.post('/api/auth/logout',headers={'origin':'https://evil.example','host':'testserver'}).status_code==403

def test_ai_failure_keeps_answers(client,monkeypatch):
 register(client);sid=start(client)
 for i in range(5):client.post(f'/api/interviews/{sid}/answers',json={'index':i,'answer':'Saved answer'})
 async def fail(*args):raise HTTPException(504,'Provider timeout')
 monkeypatch.setattr(ai,'call_model',fail)
 assert client.post(f'/api/interviews/{sid}/evaluate').status_code==504
 data=client.get(f'/api/interviews/{sid}').json();assert len(data['answers'])==5 and data['report'] is None

def test_invalid_ai_not_saved(client,monkeypatch):
 register(client)
 async def invalid(*args):return '{"questions": ["not enough"]}'
 monkeypatch.setattr(ai,'call_model',invalid)
 r=client.post('/api/interviews',json={'role':'Python Backend Developer','resume_text':'A long enough resume with Python and SQL projects.','consent':True})
 assert r.status_code==502 and client.get('/api/interviews').json()==[]

def test_invalid_rubric(monkeypatch):
 data=evaluation();data['evaluations'][0]['rubric']['correctness']=99
 async def invalid(*args):return json.dumps(data)
 monkeypatch.setattr(ai,'call_model',invalid)
 with pytest.raises(HTTPException) as ex:asyncio.run(ai.evaluate_interview({'role':'Role','difficulty':'Beginner','interview_type':'Mixed','questions':QUESTIONS,'answers':['x']*5}))
 assert ex.value.status_code==502

@pytest.mark.parametrize('provider',['openrouter','gemini'])
def test_provider_adapter(monkeypatch,provider):
 monkeypatch.setenv('AI_PROVIDER',provider);monkeypatch.setenv(provider.upper()+'_API_KEY','offline-key');monkeypatch.setenv(provider.upper()+'_MODEL','test-model')
 real_client=httpx.AsyncClient
 def handler(request):
  payload=json.loads(request.content)
  if provider=='openrouter':
   assert request.headers['authorization']=='Bearer offline-key' and payload['messages'][0]['role']=='system'
   return httpx.Response(200,json={'choices':[{'message':{'content':'{"ok":true}'}}]})
  assert request.headers['x-goog-api-key']=='offline-key' and payload['generationConfig']['responseMimeType']=='application/json'
  return httpx.Response(200,json={'candidates':[{'content':{'parts':[{'text':'{"ok":true}'}]}}]})
 monkeypatch.setattr(ai.httpx,'AsyncClient',lambda **kwargs:real_client(transport=httpx.MockTransport(handler),**kwargs))
 assert asyncio.run(ai.call_model('system',{'test':True}))=='{"ok":true}'

def test_missing_config(monkeypatch):
 monkeypatch.setenv('OPENROUTER_API_KEY','')
 with pytest.raises(HTTPException) as ex:asyncio.run(ai.call_model('test',{}))
 assert ex.value.status_code==503

def test_normalised_tables_are_filled(client):
    register(client);sid=start(client)
    from app.models import Answer, Evaluation, EvaluationCriterion, InterviewReport, Question, Resume
    with db() as session:
        assert session.query(Question).filter(Question.interview_id==sid).count()==5   # exactly five rows, not one blob
        assert session.query(Resume).count()==1 and session.query(Resume).first().source=='pasted'
        interview=session.query(Interview).filter(Interview.id==sid).one()
        assert interview.status=='in_progress' and interview.completed_at is None and interview.overall_score is None
        assert interview.resume is not None and interview.resume.char_count>30
        assert [q.position for q in interview.questions]==[1,2,3,4,5]                 # positions drive the order
    for i in range(5):client.post(f'/api/interviews/{sid}/answers',json={'index':i,'answer':f'Answer {i} about FastAPI and SQL.'})
    client.post(f'/api/interviews/{sid}/evaluate')
    with db() as session:
        assert session.query(Answer).count()==5
        assert session.query(Evaluation).count()==5
        assert session.query(EvaluationCriterion).count()==20                          # 5 answers x 4 rubric criteria
        interview=session.query(Interview).filter(Interview.id==sid).one()
        assert interview.status=='completed' and float(interview.overall_score)==7.5   # score stored as DECIMAL(4,2)
        report=session.query(InterviewReport).one()
        assert float(report.relevance_avg)==8.0 and float(report.correctness_avg)==6.0
        # rubric average is computed twice: by the AI module and by SQL over the child rows
        core=session.query(func.avg(EvaluationCriterion.score)).filter(EvaluationCriterion.criterion=='clarity').scalar()
        assert round(float(core),2)==9.0
    # deleting the session removes children by cascade (no orphans left behind)
    assert client.delete(f'/api/interviews/{sid}').status_code==200
    with db() as session:
        assert session.query(Question).count()==0 and session.query(Answer).count()==0
        assert session.query(Evaluation).count()==0 and session.query(EvaluationCriterion).count()==0
        assert session.query(InterviewReport).count()==0

def test_uploaded_pdf_resume_row_is_linked(client):
    register(client)
    doc=pymupdf.open();page=doc.new_page();page.insert_text((50,50),'Fictional candidate with Python, FastAPI and SQL project experience.');pdf=doc.tobytes();doc.close()
    uploaded=client.post('/api/resume',files={'file':('cv.pdf',pdf,'application/pdf')}).json()
    assert isinstance(uploaded['resume_id'],int) and uploaded['characters']>30
    created=client.post('/api/interviews',json={'role':'Software Engineer','resume_text':'ignored because resume_id wins','resume_id':uploaded['resume_id'],'consent':True})
    assert created.status_code==201,created.text
    body=created.json()
    assert body['resume']['id']==uploaded['resume_id'] and body['resume']['source']=='pdf'
    from app.models import Interview
    with db() as session:
        interview=session.query(Interview).filter(Interview.id==body['id']).one()
        assert interview.resume_id==uploaded['resume_id']
        assert 'FastAPI' in interview.resume.resume_text   # server used its stored text, not the posted string
    # another account cannot use someone else's resume row
    client.post('/api/auth/logout');register(client,'second@example.com')
    denied=client.post('/api/interviews',json={'role':'Software Engineer','resume_text':'A long enough resume text for validation.','resume_id':uploaded['resume_id'],'consent':True})
    assert denied.status_code==404

def test_decode_handles_think_blocks_and_prose():
 assert ai.decode('<think>planning...</think>\n```json\n{"a": 1}\n```')=={'a':1}
 assert ai.decode('Here is the result: {"questions": ["x"]} hope this helps')=={'questions':['x']}
 with pytest.raises(ValueError):ai.decode('no json here')
