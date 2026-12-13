"""Generic approved protocol state machine. No LLM, no free-text medical generation."""
from dataclasses import dataclass
from uuid import UUID
import json,secrets,hashlib
from sqlalchemy import select
from backend.app.models.schema import TABLES as T
from backend.app.repositories.learning import LearningRepository
from backend.app.content.pipeline import official_url
from backend.contracts import models as d
from backend.app.agent.graph import normalized

ACTIONS=['dial_119','dial_112','seek_adult']
MAP={'DIAL_119':'dial_119','DIAL_112':'dial_112','REQUEST_ADULT_HELP':'seek_adult','SHOW_AED':'open_aed_map','SHOW_SHELTER':'open_shelter_map'}
UNKNOWN={'모름','모르겠어요','모르겠어','잘 모르겠어요','잘 모르겠어','확실하지 않아요','unknown','잘 모르겠습니다'}
def fallback(): return d.EmergencyResult(mode='fallback',actions=ACTIONS,terminal=True)

def canonical(data): return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':'),ensure_ascii=False,default=str).encode()).digest()

@dataclass
class Protocol:
    scenario_id: UUID
    version_id: UUID
    entry: str
    max_questions: int
    steps: dict
    questions: dict
    options: dict
    branches: dict
    sources: list
    fingerprint: str
    aliases: tuple[str,...]=()
    prohibitions: dict|None=None
    def validate(self):
        if len(self.aliases)>30 or len(set(self.aliases))!=len(self.aliases) or any(not a or len(a)>200 for a in self.aliases) or not 0<=self.max_questions<=2 or self.entry not in self.steps or not self.sources or len(self.steps)>100 or len(self.questions)>200: raise ValueError('invalid protocol')
        for sid,st in self.steps.items():
            if not st['text'] or not 1<=len(st['text'])<=8000 or any(a not in set(MAP)|{'NEXT','STOP'} for a in st['actions']): raise ValueError('invalid step')
            qs=[q for q in self.questions.values() if q['step']==sid]
            if st['terminal'] and qs or not st['terminal'] and not qs: raise ValueError('invalid terminal')
        for qid,q in self.questions.items():
            if q['step'] not in self.steps or not q['fact'] or not q['text'] or not 1<=len(q['text'])<=500: raise ValueError('invalid question')
            opts=self.options.get(qid,{})
            if not 2<=len(opts)<=12 or sum(v['code']=='unknown' for v in opts.values())!=1 or len({v['code'] for v in opts.values()})!=len(opts) or len({normalized(v['label']) for v in opts.values()})!=len(opts): raise ValueError('invalid choices')
            for oid,o in opts.items():
                if not 1<=len(o['label'])<=500 or self.branches.get((qid,oid)) not in self.steps: raise ValueError('invalid branch')
        # Reject dangling transitions and cycles; approved graphs are finite.
        expected={(qid,oid) for qid,opts in self.options.items() for oid in opts}
        if set(self.options)!=set(self.questions) or set(self.branches)!=expected:raise ValueError('unexpected branch')
        visiting=set();done=set()
        def visit(sid):
            if sid in visiting:raise ValueError('protocol cycle')
            if sid in done:return
            visiting.add(sid)
            for qid,q in self.questions.items():
                if q['step']==sid:
                    for oid in self.options[qid]:visit(self.branches[(qid,oid)])
            visiting.remove(sid);done.add(sid)
        visit(self.entry)
        if done!=set(self.steps):raise ValueError('unreachable step')
        if self.prohibitions and any(k not in self.steps or any(not x or len(x)>1000 for x in v) or len(self.steps[k]['text'])+len('\n\n금지 행동\n')+len('\n'.join(v))>8000 for k,v in self.prohibitions.items()):raise ValueError('invalid prohibition')
        return self
    def new(self): return {'version':str(self.version_id),'fingerprint':self.fingerprint,'step':self.entry,'facts':{},'asked':[],'count':0,'revision':0,'terminal':False,'question':None}
    def render(self,state,token):
        if state['version']!=str(self.version_id) or state['fingerprint']!=self.fingerprint: return fallback()
        step=self.steps[state['step']]; state['question']=None
        q=None
        if not step['terminal']:
            # Skip confirmed facts only along explicit approved transitions, bound traversal.
            for _ in range(len(self.steps)+1):
                step=self.steps[state['step']]
                if step['terminal']: break
                candidates=sorted(((qid,x) for qid,x in self.questions.items() if x['step']==state['step']),key=lambda a:(-a[1]['priority'],a[0]))
                known=[(qid,x) for qid,x in candidates if x['fact'] in state['facts'] and state['facts'][x['fact']]!='unknown']
                if known:
                    qid,x=known[0]; matches=[oid for oid,o in self.options[qid].items() if o['code']==state['facts'][x['fact']]]
                    if len(matches)!=1: return fallback()
                    state['step']=self.branches[(qid,matches[0])]; continue
                pending=[(qid,x) for qid,x in candidates if qid not in state['asked'] and x['fact'] not in state['facts']]
                if not pending or state['count']>=self.max_questions: return fallback()
                qid,x=pending[0];state['question']=qid
                q=d.EmergencyQuestion(id=UUID(qid),approved_text=x['text'],choices=[d.EmergencyOption(id=UUID(oid),label=o['label']) for oid,o in self.options[qid].items()]);break
            else: return fallback()
        state['terminal']=step['terminal']
        actions=list(dict.fromkeys(ACTIONS+[MAP[a] for a in step['actions'] if a in MAP]))
        approved_text=step['text']
        if self.prohibitions and self.prohibitions.get(state['step']):
            approved_text+='\n\n금지 행동\n'+'\n'.join(self.prohibitions[state['step']])
        return d.EmergencyResult(mode='approved_protocol',session_token=None if step['terminal'] else token,scenario_id=self.scenario_id,protocol_version_id=self.version_id,step_id=UUID(state['step']),approved_text=approved_text,question=q,actions=actions,sources=self.sources,revision=state['revision'],terminal=step['terminal'])
    def respond(self,state,request,token):
        if state['terminal'] or state['revision']!=request.revision or state['question']!=str(request.question_id) or state['fingerprint']!=self.fingerprint: return fallback()
        qid=state['question']; q=self.questions[qid];opts=self.options[qid]
        if request.option_id is not None:
            oid=str(request.option_id)
            if oid not in opts: return fallback()
        else:
            msg=normalized(request.message)
            # Correction can invalidate earlier path; require fresh explicit scenario rather than guessing.
            if any(x in msg for x in ('정정','아까','잘못 말','사실은','아니었')):
                state.update(terminal=True,question=None,facts={},asked=[],revision=state['revision']+1);return fallback()
            matches=[oid for oid,o in opts.items() if normalized(o['label'])==msg or (msg in UNKNOWN and o['code']=='unknown')]
            if len(matches)!=1: matches=[oid for oid,o in opts.items() if o['code']=='unknown']
            oid=matches[0]
        state['facts'][q['fact']]=opts[oid]['code'];state['asked'].append(qid);state['count']+=1;state['revision']+=1;state['step']=self.branches[(qid,oid)]
        return self.render(state,token)

def _load_protocol(s,scenario_id=None,version_id=None,*,sealing=False):
    repo=LearningRepository(s)
    if sealing:
        cv=T['content_versions'];v=repo.one(select(cv.c.id.label('version_id'),cv.c.content_id,cv.c.title).where(cv.c.id==version_id,cv.c.kind=='emergency'))
        if not v:raise ValueError('missing draft')
    else:
        v=repo.resolve('emergency',content_id=scenario_id,version_id=version_id)
        from backend.app.emergency.approval import approval_expiry
        approval_expiry(s,v['version_id'])
    vid=v['version_id']
    raw=repo.one(select(T['emergency_protocol_versions']).where(T['emergency_protocol_versions'].c.id==vid))
    if not raw or raw['schema_version']!=1: raise ValueError('protocol unavailable')
    def rows(name,col):
        result=repo.rows(select(T[name]).where(T[name].c[col]==vid).limit(2401))
        if len(result)>2400:raise ValueError('protocol exceeds bound')
        return result
    steps=rows('emergency_steps','protocol_id');questions=rows('emergency_questions','protocol_id');branches=rows('emergency_branches','protocol_id');prohibitions=rows('emergency_prohibitions','protocol_id')
    if not prohibitions: raise ValueError('prohibitions required')
    options=repo.rows(select(T['emergency_question_options']).where(T['emergency_question_options'].c.question_id.in_([x['id'] for x in questions])).limit(2401))
    if len(options)>2400:raise ValueError('protocol exceeds bound')
    src=[d.Source(**dict(x)) for x in repo.sources(vid)]
    for x in src: official_url(x.source_url)
    if len(src)>20 or not src: raise ValueError('sources required')
    entries=[str(x['id']) for x in steps if x['is_entry']]
    if len(entries)!=1: raise ValueError('entry required')
    sm={str(x['id']):{'text':x['approved_text'],'actions':list(x['action_ids']),'terminal':x['is_terminal']} for x in steps}
    qm={str(x['id']):{'step':str(x['step_id']),'fact':x['fact_code'],'text':x['approved_text'],'priority':x['priority']} for x in questions}
    om={qid:{} for qid in qm}
    for x in options: om[str(x['question_id'])][str(x['id'])]={'code':x['answer_code'],'label':x['approved_label']}
    bm={(str(x['question_id']),str(x['option_id'])):str(x['to_step_id']) for x in branches}
    # TASK-14 publisher must seal this precise canonical payload before any detailed protocol can run.
    payload={'schema':1,'scenario_id':str(v['content_id']),'version_id':str(vid),'title':v['title'],'scenario_code':raw['scenario_code'],'entry':entries[0],'max_questions':raw['max_questions'],'required_facts':raw['required_facts'],'steps':sm,'questions':qm,'options':om,'branches':sorted((a,b,c) for (a,b),c in bm.items()),'prohibitions':sorted([dict(x) for x in prohibitions],key=lambda x:str(x['id'])),'sources':[x.model_dump(mode='json') for x in src]}
    digest=canonical(payload);cv=repo.one(select(T['content_versions']).where(T['content_versions'].c.id==vid))
    if not sealing and digest!=bytes(cv['body_hash']): raise ValueError('unsealed protocol payload')
    aliases=raw['required_facts'].get('scenario_aliases',[]) if isinstance(raw['required_facts'],dict) else []
    if not isinstance(aliases,list) or any(not isinstance(a,str) for a in aliases):raise ValueError('invalid aliases')
    forbidden={}
    for x in sorted(prohibitions,key=lambda x:str(x['id'])):forbidden.setdefault(str(x['step_id']),[]).append(x['approved_text'])
    return Protocol(v['content_id'],vid,entries[0],raw['max_questions'],sm,qm,om,bm,src,digest.hex(),tuple(normalized(a) for a in aliases),forbidden).validate()

def load_protocol(s,scenario_id=None,version_id=None):
    return _load_protocol(s,scenario_id,version_id)

def draft_protocol_digest(s,version_id):
    return bytes.fromhex(_load_protocol(s,version_id=version_id,sealing=True).fingerprint)

def select_by_description(s,message):
    # Exact, approved aliases only. Never let a probabilistic match exclude danger.
    repo=LearningRepository(s);proto=T['emergency_protocol_versions'];version=T['content_versions']
    candidates=repo.rows(repo.approved('emergency').join(proto,proto.c.id==version.c.id).where(proto.c.required_facts.contains({'scenario_aliases':[normalized(message)]})).limit(2))
    if len(candidates)!=1:return None
    matches=[]
    for row in candidates:
        try:p=load_protocol(s,version_id=row['version_id'])
        except Exception:continue
        if normalized(message) in p.aliases:matches.append(p)
    return matches[0] if len(matches)==1 else None
