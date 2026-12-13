"""Static validation and representative DTO tests; no API/DB integration tests."""
import sys,json,csv,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from pydantic import ValidationError
from jsonschema import Draft202012Validator, RefResolver, FormatChecker
from backend.contracts import models as m
from backend.contracts.routes import ROUTES
from ai.contracts.tools import TOOLS
D=ROOT/'docs/api';spec=json.loads((D/'openapi.json').read_text());schemas=spec['components']['schemas'];checks=[]
def check(name,condition):
    if not condition:raise AssertionError(name)
    checks.append(name)
check('OpenAPI version 3.1',spec['openapi']=='3.1.0')
check('unique route method/path',len({(r.method,r.path) for r in ROUTES})==len(ROUTES))
check('unique operation IDs',len({r.operation_id for r in ROUTES})==len(ROUTES))
check('all registry operations present',sum(len(x) for x in spec['paths'].values())==len(ROUTES))
refs=[]
def walk(x):
    if isinstance(x,dict):
        if '$ref' in x:refs.append(x['$ref'])
        for v in x.values():walk(v)
    if isinstance(x,list):
        for v in x:walk(v)
walk(spec);check('all OpenAPI schema references resolve',all(x.startswith('#/components/schemas/') and x.split('/')[-1] in schemas for x in refs))
for schema in schemas.values():Draft202012Validator.check_schema(schema)
check('all component schemas pass JSON Schema 2020-12 meta-schema',True)
for name,inp,out,_,_,_ in TOOLS:
    Draft202012Validator.check_schema(inp.model_json_schema());Draft202012Validator.check_schema(out.model_json_schema())
check('12 distinct tool schemas',len(TOOLS)==len({t[0] for t in TOOLS})==12)
cat=json.loads((ROOT/'database/design/schema_catalog.json').read_text());sql=(ROOT/'database/design/schema_draft.sql').read_text();views=set(re.findall(r'CREATE VIEW (\w+)',sql))
check('all route DB references exist',all(t in cat or t in views for r in ROUTES for t in r.tables.split(',') if t))
for r in ROUTES:
    op=spec['paths'][r.path][r.method.lower()];assert op['operationId']==r.operation_id
    assert {p['name'] for p in op['parameters'] if p['in']=='path'}==set(re.findall(r'\{([^}]+)\}',r.path))
    assert (r.status==204)==(not bool(r.response))
    if r.status==204:assert 'content' not in op['responses']['204']
    if r.access not in ('G','I'):assert op['security']==[{'BearerAuth':[]}]
    if r.path.startswith('/emergency/'):assert r.access=='G' and r.status==200
check('path parameters, role declarations, bodyless 204, emergency guest synchronous',True)
check('GET precise coordinate prohibition',all('latitude' not in str(spec['paths'][r.path][r.method.lower()].get('parameters')) for r in ROUTES if r.method=='GET'))
check('public quiz choice lacks answer flag and question lacks explanation',not {'is_correct','explanation'}&set(m.Choice.model_fields) and 'explanation' not in m.Question.model_fields)
check('user response excludes password hash', 'password_hash' not in m.User.model_fields)
check('tool args exclude raw coordinates', 'coordinates' not in m.ToolLocationSearch.model_fields)
examples=json.loads((D/'EXAMPLES.json').read_text())['examples'];resolver=RefResolver.from_schema(spec)
for e in examples:
    r=next(r for r in ROUTES if r.operation_id==e['operation_id']);op=spec['paths'][r.path][r.method.lower()]
    if e['request_model']:
        getattr(m,e['request_model']).model_validate_json(json.dumps(e['request']));Draft202012Validator(op['requestBody']['content']['application/json']['schema'],resolver=resolver,format_checker=FormatChecker()).validate(e['request'])
    rs=op['responses'][str(e['status'])]['content']['application/json']['schema'];assert rs['$ref'].split('/')[-1]==e['response_model'];Draft202012Validator(rs,resolver=resolver,format_checker=FormatChecker()).validate(e['response'])
check(f'{len(examples)} synthetic JSON request/response examples validate',True)
uid='00000000-0000-4000-8000-000000000001'
invalid=[(m.LocationSearch,{'coordinates':{'latitude':0,'longitude':0},'region_code':'X'}),(m.LocationSearch,{'coordinates':{'latitude':91,'longitude':0}}),(m.ProgressIn,{'video_version_id':uid,'position_seconds':0,'watched_delta_seconds':121,'revision':0,'event_type':'heartbeat'}),(m.QuizSubmitIn,{'result_id':uid,'revision':0,'answers':[{'question_id':uid,'choice_id':uid}]*2}),(m.EmergencyAnalyzeIn,{}),(m.EmergencyRespondIn,{'session_token':'x','revision':0,'question_id':uid}),(m.EmergencyResult,{'mode':'fallback','approved_text':'not allowed','actions':[],'terminal':True}),(m.ChatResult,{'mode':'emergency_redirect','answer':'not allowed','revision':0}),(m.ChatResult,{'mode':'education','answer':'no evidence','revision':0}),(m.RegisterIn,{'username':'sample','display_name':'test','email':'t@example.invalid','password':'weakpass','password_confirmation':'weakpass','verification_grant':'x','consents':[{'policy_version_id':uid,'decision':'accepted'}]}),(m.Empty,{'unexpected':True}),(m.ToolLocationSearch,{'coordinates':{'latitude':0,'longitude':0}}),(m.LiveAED,{'items':[],'status':{'freshness':'unavailable','fetched_at':None,'expires_at':None,'observed_at':None,'source':None}})]
for cls,obj in invalid:
    try:cls.model_validate_json(json.dumps(obj))
    except ValidationError:continue
    raise AssertionError('invalid accepted: '+cls.__name__)
check(f'{len(invalid)} negative Pydantic cases rejected',True)
import yaml
check('OpenAPI YAML/JSON parity',yaml.safe_load((D/'openapi.yaml').read_text())==spec)
base=list(csv.DictReader((ROOT/'docs/REQUIREMENTS_MATRIX.csv').open(encoding='utf-8-sig')));trace=list(csv.DictReader((D/'REQUIREMENTS_TRACE_TASK04.csv').open(encoding='utf-8-sig')))
check('119 requirements traced exactly once',len(base)==len(trace)==119 and {x['ID'] for x in base}=={x['ID'] for x in trace})
ops={r.operation_id for r in ROUTES}
check('trace operation IDs resolve',all(x in ops for row in trace for x in row['API operation IDs'].split(';') if x))
report={'scope':'static schema/registry/DTO validation only; no OpenAPI full-spec conformance validator or live HTTP tests','operations':len(ROUTES),'paths':len(spec['paths']),'schemas':len(schemas),'tools':len(TOOLS),'checks_passed':len(checks),'checks':checks,'examples':len(examples),'negative_cases':len(invalid),'runtime':'NOT_TESTED','db':'NOT_TESTED','content_approval':'NONE'}
(D/'VALIDATION_REPORT.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False,indent=2))
