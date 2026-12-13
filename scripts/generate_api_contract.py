"""Generate OpenAPI 3.1 and machine-readable tools from Pydantic contracts.
Run at repo root: python scripts/generate_api_contract.py
No application startup, networking, credentials or DB needed.
"""
import sys,json,csv,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from typing import Literal
from pydantic import create_model
from pydantic.json_schema import models_json_schema
from backend.contracts import models as m
from backend.contracts.routes import ROUTES
from ai.contracts.tools import TOOLS
D=ROOT/'docs/api';D.mkdir(exist_ok=True)
ACCESS={'G':'Guest: anonymous, optional validated bearer when explicitly supported','U':'Authenticated subject; active account, policy and object ownership','E':'CONTENT_EDITOR','R':'CONTENT_REVIEWER','A':'ADMIN or SUPER_ADMIN','S':'SUPER_ADMIN','ER':'CONTENT_EDITOR or CONTENT_REVIEWER or ADMIN or SUPER_ADMIN','RA':'CONTENT_REVIEWER or ADMIN or SUPER_ADMIN','I':'Private infrastructure network only; not public ingress'}
errors={400:['BAD_REQUEST','INVALID_TRANSITION'],401:['AUTH_REQUIRED','INVALID_CREDENTIALS','INVALID_TOKEN','TOKEN_EXPIRED','MFA_REQUIRED'],403:['FORBIDDEN','POLICY_BLOCKED','MFA_REQUIRED'],404:['NOT_FOUND','NOT_PUBLISHED'],409:['REVISION_CONFLICT','IDEMPOTENCY_CONFLICT','DUPLICATE_ACCOUNT','CONTENT_REVOKED','SESSION_EXPIRED','INVALID_STATE'],413:['PAYLOAD_TOO_LARGE'],422:['VALIDATION_ERROR'],429:['RATE_LIMITED','QUEUE_FULL'],500:['INTERNAL_ERROR'],503:['UPSTREAM_UNAVAILABLE','MODEL_UNAVAILABLE','SERVICE_UNAVAILABLE']}
base_models={n:v for n,v in vars(m).items() if isinstance(v,type) and issubclass(v,m.DTO) and v is not m.DTO}
response_models={}
for r in ROUTES:
 if not r.response:continue
 if r.response in response_models:continue
 spec=r.response;typ=None
 if ':' in spec:
  kind,name=spec.split(':'); item=base_models[name]
  if kind=='list':typ=list[item]
  elif kind=='page':typ=create_model(name+'Page',__base__=m.DTO,items=(list[item],...),next_cursor=(str|None,...));base_models[typ.__name__]=typ
 else:typ=base_models[spec]
 name='Success'+spec.replace(':','_')
 response_models[spec]=create_model(name,__base__=m.DTO,success=(Literal[True],...),data=(typ,...),meta=(m.Meta,...))
response_models['ChatResult']=create_model('SuccessChatResult',__base__=m.DTO,success=(Literal[True],...),data=(m.ChatResult,...),meta=(m.Meta,...))
all_models=sorted(set(base_models.values())|set(response_models.values()),key=lambda c:c.__name__)
refs,schemas=models_json_schema([(c,'validation') for c in all_models],ref_template='#/components/schemas/{model}')
components=schemas['$defs']
def ref(model):return refs[(model,'validation')]
paths={}
for r in ROUTES:
 params=[]
 for n in re.findall(r'\{([^}]+)\}',r.path):params.append({'name':n,'in':'path','required':True,'schema':{'type':'string','format':'uuid'},'description':'Logical content ID for content detail; other resource IDs as described in operation.'})
 if r.query:
  q=components[ref(base_models[r.query])['$ref'].split('/')[-1]]
  for n,s in q['properties'].items():
   params.append({'name':n,'in':'query','required':n in q.get('required',[]),'schema':s})
 if r.idem:params.append({'name':'Idempotency-Key','in':'header','required':True,'schema':{'type':'string','minLength':16,'maxLength':128}})
 if r.operation_id in ('mfa_setup','admin_roles','admin_invite'):
  params.append({'name':'X-Reauth-Token','in':'header','required':True,'schema':{'type':'string','minLength':1,'maxLength':4096}})
 sec=[] if r.access in ('G','I') else [{'BearerAuth':[]}]
 if r.operation_id in ('email_send','email_verify','report'):sec=[{}, {'BearerAuth':[]}]
 op={'operationId':r.operation_id,'tags':[r.path.split('/')[1]],'summary':r.operation_id.replace('_',' '),'description':r.rules+'\nAccess: '+ACCESS[r.access],'security':sec,'x-access':r.access,'x-db-tables':r.tables.split(',') if r.tables else [],'parameters':params,'responses':{str(r.status):{'description':'Success' if r.status!=204 else 'No Content'}}}
 if r.response:op['responses'][str(r.status)]['content']={'application/json':{'schema':ref(response_models[r.response])}}
 if r.operation_id=='ai_chat':op['responses']['200']={'description':'Immediate emergency redirect; no queue or generated emergency text','content':{'application/json':{'schema':ref(response_models['ChatResult'])}}}
 if r.request:op['requestBody']={'required':True,'content':{'application/json':{'schema':ref(base_models[r.request])}}}
 for status,codes in errors.items():
  if status==401 and r.access in ('G','I') and not r.path.startswith('/auth/'):continue
  er={'description':', '.join(codes),'content':{'application/json':{'schema':ref(m.ErrorResponse)}}}
  if status==429:er['headers']={'Retry-After':{'schema':{'type':'integer','minimum':1},'description':'seconds'}}
  op['responses'][str(status)]=er
 # Request ID on all responses; private/sensitive body caching disabled by runtime.
 for v in op['responses'].values():v.setdefault('headers',{})['X-Request-ID']={'schema':{'type':'string','format':'uuid'}}
 paths.setdefault(r.path,{})[r.method.lower()]=op
spec={'openapi':'3.1.0','info':{'title':'SkyLibrary API — TASK-04 design','version':'0.4.0','description':'Design-only; no deployed endpoint. Relative server URL. /ready internal only; public ingress must deny admin/ready/docs except approved access.'},'servers':[{'url':'/api/v1'}],'paths':paths,'components':{'securitySchemes':{'BearerAuth':{'type':'http','scheme':'bearer','bearerFormat':'JWT'}},'schemas':components}}
(D/'openapi.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
try:
 import yaml
 (D/'openapi.yaml').write_text(yaml.safe_dump(spec,allow_unicode=True,sort_keys=False),encoding='utf-8')
except ImportError:pass
with (D/'ENDPOINTS.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['method','path','operation_id','access','success_status','request','response','query','tables/views','rules','idempotency']);w.writerows([[r.method,'/api/v1'+r.path,r.operation_id,r.access,r.status,r.request,r.response,r.query,r.tables,r.rules,r.idem] for r in ROUTES])
with (D/'ENDPOINTS.md').open('w',encoding='utf-8') as f:
 f.write('# REST API 전체 명세 (설계)\n\n공통 prefix `/api/v1`. 상세 JSON schema는 openapi.json/yaml, Pydantic DTO는 backend/contracts/models.py.\n\n| Method | Path | 접근 | 성공 | Request / Query | Response data | DB | 규칙 |\n|---|---|---|---:|---|---|---|---|\n')
 for r in ROUTES:f.write(f'| {r.method} | `{r.path}` | {r.access} | {r.status} | {r.request or r.query or "—"} | {r.response or "—"} | {r.tables or "—"} | {r.rules} |\n')
(D/'ERROR_CODES.json').write_text(json.dumps({str(k):v for k,v in errors.items()},indent=2),encoding='utf-8')
# Self-contained JSON schemas for model tool parameters and result validation.
output=[]
for name,inp,out,modes,timeout,policy in TOOLS:
 output.append({'name':name,'input_schema':inp.model_json_schema(),'output_schema':out.model_json_schema(),'allowed_modes':modes,'timeout_seconds':timeout,'policy':policy,'execution':'deterministic_dispatch_only' if name in ['search_emergency_guidelines','request_emergency_call_screen'] else 'allowlisted_dispatch'})
(D/'FUNCTION_CALLING.json').write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(f'{len(ROUTES)} operations / {len(paths)} paths / {len(components)} schemas / {len(TOOLS)} tools')
