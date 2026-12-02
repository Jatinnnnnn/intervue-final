"""List provider model IDs. This is not a text-generation request."""
import httpx,sys
from app.config import provider_config
provider,key,_=provider_config()
try:
    if provider=='openrouter':
        r=httpx.get('https://openrouter.ai/api/v1/models',timeout=30)
        r.raise_for_status()
        data=[m for m in r.json().get('data',[]) if 'text' in m.get('architecture',{}).get('output_modalities',['text'])]
        free=[m for m in data if m['id'].endswith(':free')]
        print('FREE MODELS (all share one account limit: 20 requests/min, 50/day; 1000/day after buying 10+ credits)')
        for m in sorted(free,key=lambda m:m['id']):
            sp=m.get('supported_parameters') or []
            print(f"  {m['id']}   json-mode: {'yes' if 'response_format' in sp else 'no'}   context: {m.get('context_length')}")
        print('\nALL MODELS')
        ids=[m['id'] for m in data]
    elif provider=='gemini':
        if not key:print('Fill GEMINI_API_KEY in .env first.');sys.exit(1)
        ids=[];token=None
        while True:
            params={'pageSize':100}
            if token:params['pageToken']=token
            r=httpx.get('https://generativelanguage.googleapis.com/v1beta/models',headers={'x-goog-api-key':key},params=params,timeout=30)
            r.raise_for_status();data=r.json()
            ids.extend(m['name'].removeprefix('models/') for m in data.get('models',[]) if 'generateContent' in m.get('supportedGenerationMethods',[]))
            token=data.get('nextPageToken')
            if not token:break
    else:print('AI_PROVIDER must be openrouter or gemini.');sys.exit(1)
    print('\n'.join(sorted(ids)))
    print('\nChoose a text/chat model suitable for JSON output; copy its exact ID into .env.')
    print('Listing does not guarantee access, sufficient credit or model quality. Check provider pricing.')
except (httpx.HTTPError,ValueError,KeyError):
    print('Could not fetch models. Check internet, key permissions and provider status.');sys.exit(1)
