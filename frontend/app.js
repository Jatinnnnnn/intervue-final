/* Vanilla JavaScript: UI rendering and same-origin API calls. No provider keys here. */
const $ = s => document.querySelector(s);
const content = $('#content');
let user = null, sessions = [], current = null, resumeText = '', resumeName = '', resumeId = '', page = 'home';
let config = { configured: false, provider: 'openrouter', model: '' };
let evaluating = false;
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const post = data => ({method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)});
const date = value => new Date(value).toLocaleString();
const providerName = () => config.provider === 'gemini' ? 'Google Gemini' : 'OpenRouter';
function toast(message) {
  $('#toast').textContent = message; $('#toast').style.display = 'block';
  clearTimeout(window.toastTimer); window.toastTimer = setTimeout(() => $('#toast').style.display='none', 6500);
}
async function api(path, options={}) {
  let response;
  try { response = await fetch('/api'+path, {...options, credentials:'same-origin'}); }
  catch { throw Error('Cannot reach the server. Check that FastAPI is running.'); }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    let message = typeof data.detail === 'string' ? data.detail : 'Please check your input and try again.';
    if (Array.isArray(data.detail)) message = data.detail.map(x => `${x.loc.at(-1)}: ${x.msg}`).join(' · ');
    if (response.status === 401 && user) { clearLocal(); showLogin(); }
    throw Error(message);
  }
  return data;
}
function clearLocal() { user=null; sessions=[]; current=null; resumeText=''; resumeName=''; resumeId=''; }
async function refreshHistory() { sessions = await api('/interviews'); }
function heading(kicker, title, subtitle='') {
  return `<div class="page-heading"><div><span class="eyebrow">${esc(kicker)}</span><h1>${esc(title)}</h1>${subtitle?`<p class="muted small">${esc(subtitle)}</p>`:''}</div></div>`;
}
function updateProfile() {
  $('#avatar').textContent = user.name.slice(0,1).toUpperCase();
  $('#profile-name').innerHTML = `${esc(user.name)}<small>Account & settings ↗</small>`;
}
function navigate(next) {
  if (!user) return showLogin();
  page=next; document.body.classList.remove('auth-mode');
  document.body.classList.toggle('dashboard-top', next==='home'); updateProfile();
  document.querySelectorAll('[data-page]').forEach(b => b.classList.toggle('active', b.dataset.page===next));
  $('#page-label').textContent = ({home:'Dashboard',prepare:'Interview studio',history:'Reports',interview:'Practice session',report:'Interview report',settings:'Account & settings'})[next];
  ({home,prepare,history,interview,report,settings}[next] || home)(); window.scrollTo(0,0);
}
$('#brand').onclick = e => { e.preventDefault(); user?navigate('home'):showLogin(); };
$('#create-account').onclick = () => showLogin(true);
$('#profile').onclick = () => navigate('settings');
$('#logout').onclick = logout;
document.querySelectorAll('[data-page]').forEach(b => b.onclick=()=>navigate(b.dataset.page));
async function logout() {
  try { await api('/auth/logout', post({})); clearLocal(); showLogin(); toast('You have been signed out.'); }
  catch(e) { toast(e.message); }
}
function showLogin(register=false) {
  page='login'; document.body.classList.add('auth-mode'); document.body.classList.remove('dashboard-top');
  content.innerHTML = `<div class="login-layout"><section class="login-story"><span class="eyebrow">● &nbsp; BUILT FOR YOUR NEXT CHAPTER</span><h1>Practice smarter.<span>Interview stronger.</span></h1><p>Bring your experience into focus. Turn thoughtful practice into a more confident next interview.</p><div class="benefit"><span class="benefit-icon">▤</span><div><strong>Your experience, in focus</strong><small>Resume-informed questions for your target role</small></div></div><div class="benefit"><span class="benefit-icon">◈</span><div><strong>Actionable AI feedback</strong><small>Answer-specific suggestions and transparent scoring</small></div></div><div class="benefit"><span class="benefit-icon">◷</span><div><strong>Your private practice journal</strong><small>Save answers, revisit reports and keep improving</small></div></div><div class="login-quote">“Confidence comes from preparation. Make every practice answer count.”<small>YOUR PERSONAL INTERVIEW STUDIO</small></div></section><section class="login-form-side"><div class="login-form-wrap"><span class="login-badge">YOUR NEXT OPPORTUNITY STARTS HERE</span><h2>${register?'Create your account':'Welcome back'}</h2><p class="muted">${register?'Make a little room for progress.':'Sign in to continue your interview preparation.'}</p><form id="entry-form">${register?'<label>Full name<input id="entry-name" autocomplete="name" placeholder="Your name" minlength="2" maxlength="60" required></label>':''}<label>Email address<input id="entry-email" type="email" autocomplete="email" placeholder="you@example.com" maxlength="254" required></label><label>Password<div class="password-box"><input id="entry-password" type="password" autocomplete="${register?'new-password':'current-password'}" minlength="${register?8:1}" maxlength="128" placeholder="${register?'At least 8 characters':'Enter your password'}" required><button class="password-toggle" type="button" id="toggle-password">Show</button></div></label><div id="auth-error" class="error-message" role="alert"></div><button class="primary full" id="auth-submit" type="submit">${register?'Create account':'Sign in to dashboard'} &nbsp; ❯</button></form><div class="login-switch">${register?'Already have an account?':'New to Intervue?'} <button id="switch-auth">${register?'Sign in':'Create an account'}</button></div><div class="login-divider">For educational interview practice. AI feedback may be inaccurate.<br>Use a unique password. Email verification and password recovery are not included.</div></div></section></div>`;
  $('#switch-auth').onclick=()=>showLogin(!register);
  $('#toggle-password').onclick=()=> { const p=$('#entry-password'); p.type=p.type==='password'?'text':'password'; $('#toggle-password').textContent=p.type==='password'?'Show':'Hide'; };
  $('#entry-form').onsubmit=async e=> {
    e.preventDefault(); const button=$('#auth-submit'), error=$('#auth-error'); button.disabled=true; button.textContent='Please wait…'; error.textContent='';
    const data={email:$('#entry-email').value.trim(),password:$('#entry-password').value};
    if(register) data.name=$('#entry-name').value.trim();
    try { user=await api('/auth/'+(register?'register':'login'),post(data)); await refreshHistory(); config=await api('/config'); navigate('home'); }
    catch(err) { error.textContent=err.message; button.disabled=false; button.textContent=register?'Create account':'Sign in to dashboard'; }
  };
  window.scrollTo(0,0);
}
function home() {
  const completed=sessions.filter(s=>s.completed), rated=sessions.filter(s=>s.score!==null);
  const average=rated.length?(rated.reduce((a,s)=>a+s.score,0)/rated.length).toFixed(1):'—';
  const best=rated.length?Math.max(...rated.map(s=>s.score)).toFixed(1):'—';
  const active=sessions.filter(s=>!s.completed).slice(0,3);
  content.innerHTML=`<section class="hero"><div class="hero-copy"><span class="eyebrow">● &nbsp; INTERVIEW PREPARATION WORKSPACE</span><h2>Good to see you, ${esc(user.name.split(' ')[0])}.</h2><p>A little preparation. A clearer story. A more confident next interview.</p></div><div class="hero-action"><button class="primary" onclick="navigate('prepare')">Start new interview &nbsp; ❯</button></div></section><div class="stats"><div class="stat"><span class="stat-icon">▤</span><div><div class="stat-head">Completed interviews</div><strong>${completed.length}</strong><small>All completed practice sessions</small></div></div><div class="stat"><span class="stat-icon">▥</span><div><div class="stat-head">Average score</div><strong>${average}<span class="score-unit">/10</span></strong><small>Across ${rated.length} evaluated sessions</small></div></div><div class="stat"><span class="stat-icon">↗</span><div><div class="stat-head">Personal best</div><strong>${best}<span class="score-unit">/10</span></strong><small>Your highest practice score</small></div></div></div>${!config.configured?'<div class="notice">AI setup is incomplete. Add your provider key and model to <code>.env</code>, then restart FastAPI. <button class="text-btn" onclick="navigate(\'settings\')">View setup status →</button></div>':''}<div class="section-kicker">CONTINUE WHERE YOU LEFT OFF</div><div class="section-title"><h2>In-progress interviews</h2><button class="text-btn" onclick="navigate('history')">View all sessions ↗</button></div>${active.length?active.map(s=>`<div class="dashboard-session"><span class="stat-icon">◷</span><div class="session-info"><h3>${esc(s.role)}</h3><span class="muted">${esc(s.interview_type)} · ${esc(s.difficulty)} · ${date(s.created)}</span></div><span class="small muted">${s.answered_count}/5 answered</span><div class="session-track"><span style="width:${s.answered_count*20}%"></span></div><button class="text-btn" onclick="openSession('${s.id}')">Continue ❯</button></div>`).join(''):'<div class="dashboard-session"><span class="stat-icon">＋</span><div class="session-info"><h3>A fresh start, whenever you’re ready.</h3><span class="empty-session">Your unfinished interviews will appear here.</span></div><button class="text-btn" onclick="navigate(\'prepare\')">Start practicing ❯</button></div>'}<div class="section-kicker">CHOOSE YOUR FOCUS</div><div class="section-title"><div><h2>Select an interview category</h2><p class="small muted">Five AI-generated questions, shaped around your experience.</p></div><span class="tag">◷ &nbsp; Practice at your pace</span></div><div class="steps">${[['⌘','Python Backend Developer','APIs, data storage and backend problem-solving.'],['▧','Frontend Developer','Accessible interfaces, JavaScript and user experiences.'],['◇','Software Engineer','System thinking, debugging and project decisions.']].map(([icon,role,desc])=>`<div class="step"><span class="step-num">${icon}</span><h3>${role}</h3><p>${desc}</p><button class="category-btn" onclick="chooseRole('${role}')">Practice this track &nbsp; →</button></div>`).join('')}</div>`;
}
function chooseRole(role) { navigate('prepare'); $('#role').value=role; }
function prepare() {
  content.innerHTML=heading('INTERVIEW STUDIO','Start with your story.','Bring your experience. We’ll take it one question at a time.')+`<div class="grid"><section class="panel"><h2>01. Your experience</h2><p class="muted">Choose a readable PDF or use the fictional sample to explore.</p><label class="upload"><span class="upload-icon">↥</span><strong>Your next opportunity starts here</strong><span class="muted small">PDF · Up to 5 MB · Maximum 20 pages</span><input type="file" id="pdf" accept=".pdf,application/pdf"></label><div class="actions"><span id="file-status" class="small muted">${esc(resumeName||'No resume selected')}</span><button class="text-btn" id="sample">Use sample resume ↗</button></div><label>Review and edit extracted text<textarea id="resume-text" rows="9" maxlength="20000" placeholder="Remove contact details or anything you do not want to share with the AI provider.">${esc(resumeText)}</textarea></label><p class="small muted">The PDF file itself is not stored. Its extracted text is saved in the database with your account, so you can reopen this interview later. Up to 20,000 characters are used. Scanned PDFs need OCR and are not supported.</p></section><section><div class="panel"><h2>02. Set the scene</h2><label>Target role<select id="role"><option>Python Backend Developer</option><option>Frontend Developer</option><option>Software Engineer</option></select></label><div class="two-col"><label>Difficulty<select id="difficulty"><option>Beginner</option><option>Intermediate</option><option>Advanced</option></select></label><label>Interview type<select id="interview-type"><option>Mixed</option><option>Technical</option><option>HR</option></select></label></div><div class="detail-row"><span>Format</span><strong>5 questions · Text</strong></div><div class="detail-row"><span>AI provider</span><span class="tag">${esc(providerName())}</span></div><label class="consent"><input type="checkbox" id="consent">I agree to send my reviewed resume text and interview answers to ${esc(providerName())}${config.provider==='openrouter'?' and its selected model provider':''} for question generation and feedback. Their data policies apply. Questions, answers and reports are saved to my account.</label><div id="start-error" class="error-message" role="alert"></div><button class="primary full" id="start" ${config.configured?'':'disabled'}>${config.configured?'Generate my interview →':'Configure AI first'}</button><p class="small muted">Generation may take up to a few minutes. Stay on this screen while it runs.</p></div><div class="note">AI feedback is practice guidance, not a hiring decision. Avoid sensitive personal details in your resume and answers.</div></section></div>`;
  $('#resume-text').oninput=e=>{resumeText=e.target.value;resumeId='';};
  $('#sample').onclick=()=>{resumeText='Fictional Candidate\nTarget: Python Backend Developer\nSkills: Python, FastAPI, SQL, Git\nProject: Built a task management REST API using FastAPI and SQLite. Implemented CRUD endpoints, input validation, authentication and error handling.\nEducation: Undergraduate computer science student.';resumeName='Fictional sample resume';resumeId='';$('#resume-text').value=resumeText;$('#file-status').textContent=resumeName;};
  $('#pdf').onchange=async e=> {
    const file=e.target.files[0]; if(!file)return;
    const input=e.target, start=$('#start'), status=$('#file-status'); input.disabled=true; start.disabled=true; status.textContent='Extracting PDF text…';
    try { const form=new FormData();form.append('file',file);const data=await api('/resume',{method:'POST',body:form});resumeText=data.text;resumeName=data.filename;resumeId=data.resume_id;if(page==='prepare'){$('#resume-text').value=resumeText;status.textContent=resumeName+' · '+data.characters+' characters';toast(data.truncated?'Text extracted; limited to the first 20,000 characters.':'Text extracted. Review it before starting.');} }
    catch(err){ status.textContent='Upload failed. Previous text is unchanged.';toast(err.message); }
    finally {input.disabled=false;start.disabled=!config.configured;}
  };
  $('#start').onclick=async e=> {
    const error=$('#start-error');error.textContent='';
    if(resumeText.trim().length<30)return error.textContent='Enter at least 30 characters of resume text, or use the sample.';
    if(!$('#consent').checked)return error.textContent='Please review and accept the data-sharing notice.';
    const button=e.target;button.disabled=true;button.textContent='Generating your five questions…';
    try {const session=await api('/interviews',post({role:$('#role').value,difficulty:$('#difficulty').value,interview_type:$('#interview-type').value,resume_text:resumeText,resume_id:resumeId?Number(resumeId):null,consent:true}));await refreshHistory();if(page==='prepare'){current=session;navigate('interview');}else toast('Interview created. Open it from your session history.');}
    catch(err){error.textContent=err.message;}
    finally{button.disabled=false;button.textContent='Generate my interview →';}
  };
}
async function openSession(id) {
  try {current=await api('/interviews/'+id);navigate(current.completed?'report':'interview');}
  catch(e){toast(e.message);}
}
function interview() {
  if(!current)return navigate('history'); if(current.completed)return navigate('report');
  const index=current.answers.length;
  content.innerHTML=heading('PRACTICE, NOT PERFECTION.','Let’s hear your story.')+`<div class="grid"><div class="panel"><div class="actions" style="margin-top:0"><span class="tag">QUESTION ${index+1} OF 5</span><span class="small muted">${esc(current.difficulty)} · ${esc(current.interview_type)}</span></div><div class="progress"><span style="width:${index*20}%"></span></div><div class="question">${esc(current.questions[index])}</div><label style="margin-top:30px">Your answer<textarea id="answer" rows="10" maxlength="6000" placeholder="Set the context. Explain your own approach. Share the result or what you learned."></textarea></label><div id="answer-error" class="error-message" role="alert"></div><div class="actions"><span class="small muted" id="words">0 / 6000 characters</span><button class="primary" id="submit">${index===4?'Finish & get feedback':'Save & next question'} →</button></div></div><div><div class="panel"><span class="eyebrow">YOUR SESSION</span><h2 style="margin-top:17px">${esc(current.role)}</h2><div class="detail-row"><span>Answers saved</span><strong>${index} / 5</strong></div><div class="detail-row"><span>Time limit</span><strong>Take your time</strong></div><p class="muted">For experience-based questions, try situation, task, action, result. For technical questions, explain your reasoning and trade-offs.</p><button class="secondary full" onclick="navigate('history')">Leave & return later</button><p class="small muted">Submitted answers are saved. Unsubmitted text is not saved. Once submitted, an answer cannot be changed.</p></div><div class="note">Answers will be sent to the configured AI provider for evaluation. Do not include passwords, API keys or confidential information.</div></div></div>`;
  $('#answer').oninput=e=>$('#words').textContent=e.target.value.length+' / 6000 characters';
  $('#submit').onclick=async e=> {
    const answer=$('#answer').value.trim(),error=$('#answer-error'),button=e.target;error.textContent='';
    if(!answer)return error.textContent='Please write an answer before continuing.';
    button.disabled=true;button.textContent='Saving…';const sid=current.id;
    try {const session=await api('/interviews/'+sid+'/answers',post({index,answer}));await refreshHistory();if(page!=='interview'||current?.id!==sid)return;current=session;navigate(current.completed?'report':'interview');if(current.completed)await evaluateCurrent();}
    catch(err){error.textContent=err.message;button.disabled=false;button.textContent='Save answer →';}
  };
}
function history() {
  content.innerHTML=heading('EVERY ATTEMPT IS A STEP FORWARD.','Your practice journal.','Your interviews and reports are visible only to your signed-in account.')+`<section class="panel">${sessions.length?sessions.map(s=>`<div class="session-row"><div><h3>${esc(s.role)}</h3><span class="small muted">${date(s.created)} · ${esc(s.difficulty)} · ${esc(s.interview_type)}</span></div><div class="history-actions"><span class="tag ${s.has_report?'':'orange'}">${s.has_report?s.score.toFixed(1)+'/10':s.completed?'Feedback pending':s.answered_count+'/5 answered'}</span><button class="text-btn" onclick="openSession('${s.id}')">${s.completed?'View report':'Continue'} ↗</button><button class="text-btn danger" onclick="removeSession('${s.id}')">Delete</button></div></div>`).join(''):'<div class="empty"><span class="eyebrow">A FRESH PAGE</span><h2>Your first session belongs here.</h2><p class="muted">Practice today. Look back on your progress tomorrow.</p><button class="primary" onclick="navigate(\'prepare\')">Start a session →</button></div>'}</section>`;
}
async function removeSession(id) {
  if(!confirm('Permanently delete this interview, its answers and report?'))return;
  try{await api('/interviews/'+id,{method:'DELETE'});await refreshHistory();if(current?.id===id)current=null;navigate('history');toast('Interview deleted.');}catch(e){toast(e.message);}
}
function answersHTML(evaluations=[]) {
  return current.questions.map((q,i)=> {
    const evaluation=evaluations.find(e=>e.question_index===i);
    return `<details ${i===0?'open':''}><summary><span class="muted">0${i+1} &nbsp;</span>${esc(q)}${evaluation?`<span class="answer-score">${evaluation.score.toFixed(1)} / 10</span>`:''}</summary><div class="answer-block"><h3>Your answer</h3><p>${esc(current.answers[i]||'Not answered')}</p>${evaluation?`<h3>AI feedback</h3><p>${esc(evaluation.feedback)}</p><div class="criterion-chips">${Object.entries(evaluation.rubric).map(([key,n])=>`<span class="tag">${esc(key)}: ${n}/10</span>`).join('')}</div><h3>What worked</h3><ul>${evaluation.strengths.map(s=>`<li>${esc(s)}</li>`).join('')}</ul><h3>What to improve</h3><ul>${evaluation.improvements.map(s=>`<li>${esc(s)}</li>`).join('')}</ul><h3>Suggested answer / approach</h3><p>${esc(evaluation.suggested_answer)}</p>`:''}</div></details>`;
  }).join('');
}
function report() {
  if(!current)return navigate('history');
  const r=current.report;
  if(!r){content.innerHTML=heading('ONE SESSION CLOSER.','Your answers are saved.','Generate your AI feedback when you’re ready.')+`<div class="panel"><h2>${evaluating?'Reviewing your answers…':'Ready for a little reflection?'}</h2><p class="muted">The AI reviews all five answers against relevance, correctness, completeness and clarity. If generation fails, your answers stay saved and you can retry.</p><div id="evaluation-error" class="error-message" role="alert"></div><button class="primary" id="evaluate" ${evaluating?'disabled':''}>${evaluating?'Generating feedback…':'Generate feedback & score →'}</button><p class="small muted">This request sends your questions and answers to ${esc(providerName())}. It can take a few minutes.</p></div><section class="panel"><h2>Your answers</h2>${answersHTML()}</section>`;$('#evaluate').onclick=evaluateCurrent;return;}
  content.innerHTML=heading('REFLECT. REFINE. REPEAT.','One session closer.',current.role+' · '+current.difficulty+' · '+current.interview_type)+`<div class="notice">${esc(r.disclaimer)}</div><div class="grid"><div><section class="panel"><span class="eyebrow">YOUR FEEDBACK</span><h2 style="margin-top:17px">The bigger picture</h2><p class="report-copy">${esc(r.summary)}</p><h3>Your next steps</h3><ol class="report-list">${r.next_steps.map(s=>`<li>${esc(s)}</li>`).join('')}</ol></section><section class="panel"><h2>Answer-by-answer review</h2>${answersHTML(r.evaluations)}</section></div><div><section class="panel"><span class="eyebrow">PRACTICE SCORE</span><div class="score">${r.overall_score.toFixed(1)}<small> / 10</small></div><p class="muted">Equal-weighted mean of 20 rubric values across five answers.</p>${Object.entries(r.rubric).map(([key,n])=>`<div class="rubric"><div><span style="text-transform:capitalize">${esc(key)}</span><span>${n.toFixed(1)} / 10</span></div><div class="progress"><span style="width:${n*10}%"></span></div></div>`).join('')}<div class="note">Evaluated by ${esc(r.provider)}<br><span class="model-name">${esc(r.model)}</span><br>${date(r.generated_at)}</div></section><div class="report-buttons"><button class="primary full" onclick="navigate('prepare')">Practice again ↗</button><button class="secondary full" onclick="downloadReport()">Download report (.txt)</button><button class="secondary full" onclick="window.print()">Print / save as PDF</button><button class="text-btn full" onclick="navigate('history')">Back to history</button></div></div></div>`;
}
async function evaluateCurrent() {
  if(evaluating||!current)return; const sid=current.id;evaluating=true;report();
  try{const session=await api('/interviews/'+sid+'/evaluate',post({}));await refreshHistory();if(current?.id===sid){current=session;if(page==='report'){evaluating=false;report();}}toast('Your feedback is ready.');}
  catch(e){if(page==='report'&&current?.id===sid){$('#evaluation-error').textContent=e.message;}else toast(e.message);}
  finally{evaluating=false;const button=$('#evaluate');if(button){button.disabled=false;button.textContent='Retry feedback generation →';}}
}
function downloadReport() {
  if(!current?.report)return;const r=current.report;
  const text=['INTERVUE — INTERVIEW PRACTICE REPORT',current.role+' | '+current.difficulty+' | '+current.interview_type,'Created: '+date(current.created),'Practice score: '+r.overall_score+'/10',r.disclaimer,'',r.summary,'','NEXT STEPS',...r.next_steps.map(s=>'• '+s),'',...r.evaluations.flatMap((e,i)=>['QUESTION '+(i+1)+': '+current.questions[i],'YOUR ANSWER: '+current.answers[i],'SCORE: '+e.score+'/10','RUBRIC: '+JSON.stringify(e.rubric),'FEEDBACK: '+e.feedback,'STRENGTHS: '+e.strengths.join('; '),'IMPROVEMENTS: '+e.improvements.join('; '),'SUGGESTED APPROACH: '+e.suggested_answer,'']),'Provider: '+r.provider+' / '+r.model].join('\n');
  const url=URL.createObjectURL(new Blob([text],{type:'text/plain;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download='intervue-report-'+String(current.id).slice(0,8)+'.txt';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function settings() {
  content.innerHTML=heading('YOUR WORKSPACE. YOUR DATA.','Account & settings.')+`<div class="grid"><section class="panel"><h2>Your account</h2><div class="detail-row"><span>Name</span><strong>${esc(user.name)}</strong></div><div class="detail-row"><span>Email</span><strong>${esc(user.email)}</strong></div><p class="muted">Interview history is scoped to your account. The database stores your generated questions, submitted answers, AI feedback, scores and the resume text each interview used. Uploaded PDF files themselves are not stored.</p><button class="secondary" onclick="logout()">Sign out</button><h3 style="margin-top:30px">Delete your account</h3><p class="muted">Permanently remove your account and all its sessions, answers and reports from this application. This does not delete any data retained by external AI providers under their policies.</p><button class="secondary danger" id="delete-account">Delete account & all interviews</button></section><section class="panel"><h2>AI connection</h2><div class="detail-row"><span>Configuration</span><span class="tag ${config.configured?'':'orange'}">${config.configured?'Fields filled':'Setup required'}</span></div><div class="detail-row"><span>Provider</span><strong>${esc(providerName())}</strong></div><div class="detail-row"><span>Model</span><strong class="model-name">${esc(config.model||'Not set')}</strong></div><p class="muted">“Fields filled” only checks configuration presence, not key validity or account credit. Start an interview to verify the live connection.</p><h3>Data storage</h3><div class="detail-row"><span>Database</span><span class="tag">${esc((config.kind||'unknown').toUpperCase())}</span></div><div class="detail-row"><span>Location</span><strong class="model-name">${esc(config.summary||'Not reported')}</strong></div><p class="muted">Nine normalised tables (users, resumes, interviews, questions, answers, evaluations, rubric criteria, reports, sessions). Delete an interview and its questions, answers and scores are removed with it by database cascades.</p><h3>Configure on your laptop</h3><ol class="report-list"><li>Copy <code>.env.example</code> to <code>.env</code> in the project folder.</li><li>Set <code>AI_PROVIDER</code> to <code>openrouter</code> or <code>gemini</code>.</li><li>Fill that provider’s API key and exact model ID.</li><li>Restart FastAPI and reload this page.</li></ol><p class="small muted">Keys stay on the backend. Never put them in frontend JavaScript or upload your .env to GitHub. AI provider charges and quotas apply.</p><button class="text-btn" id="refresh-config">Refresh configuration status ↻</button></section></div>`;
  $('#refresh-config').onclick=async()=>{try{config=await api('/config');settings();toast('Configuration status refreshed.');}catch(e){toast(e.message);}};
  $('#delete-account').onclick=async()=>{if(prompt('Type DELETE to permanently remove your account and all interviews:')!=='DELETE')return;try{await api('/auth/account',{method:'DELETE'});clearLocal();showLogin();toast('Account and saved interviews deleted.');}catch(e){toast(e.message);}};
}
window.addEventListener('beforeunload',e=>{if((page==='interview'&&$('#answer')?.value.trim())||evaluating){e.preventDefault();e.returnValue='';}});
(async()=>{try{config=await api('/config');user=await api('/auth/me');await refreshHistory();navigate('home');}catch(e){showLogin();if(!e.message.includes('sign in'))toast(e.message);}})();
let printOpenState=[];
window.addEventListener('beforeprint',()=>{printOpenState=[...document.querySelectorAll('details')].map(d=>[d,d.open]);printOpenState.forEach(([d])=>d.open=true);});
window.addEventListener('afterprint',()=>printOpenState.forEach(([d,open])=>d.open=open));
