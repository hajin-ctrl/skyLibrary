"""TASK-14 private content workflow. Existing tables; no production enablement."""
import base64, hashlib, hmac, json, os
from datetime import date, timedelta
from pathlib import Path
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo
from sqlalchemy import select, insert, update, text, func
from backend.app.core import auth_crypto as crypto
from backend.app.core.config import get_settings
from backend.app.core.errors import ServiceError
from backend.app.services.auth import AuthService, roles, gate
from backend.app.services.learning import page
from backend.app.repositories.learning import LearningRepository
from backend.app.models.schema import TABLES as T
from backend.app.content.pipeline import official_url, ROOT
from backend.contracts import models as d
from backend.app.agent.emergency import canonical, normalized, MAP
from backend.app.emergency.approval import validate_attestation, CHECKS

E={'CONTENT_EDITOR'}; R={'CONTENT_REVIEWER'}; A={'ADMIN','SUPER_ADMIN'}; READ=E|R|A
C,V,S,VS,G,M,P,RV=(T[x] for x in ('contents','content_versions','content_sources','content_version_sources','content_grade_mappings','content_category_mappings','content_publications','content_reviews'))
KINDS={'video':d.VideoDraft,'quiz':d.QuizDraft,'simulation':d.SimulationDraft,'emergency':d.EmergencyDraft,'rag_document':d.RagDraft,'card_news':d.CardDraft}
SUB={'video':'education_videos','quiz':'quizzes','simulation':'simulation_scenarios','emergency':'emergency_protocol_versions','rag_document':'rag_documents','card_news':'card_news'}

def fail(code='INVALID_STATE',status=409): return ServiceError(status,code,'콘텐츠 상태 또는 검수 증빙을 확인하세요.')
def admin_gate():
    cfg=get_settings();cfg.assert_development()
    if not cfg.enable_admin_test: raise fail('POLICY_BLOCKED',403)
    gate()
def kst_day(): return crypto.now().astimezone(ZoneInfo('Asia/Seoul')).date()
def lock(s):
    # Serialize content writes including publish/revoke/index changes. DB transaction scoped.
    if s.bind.dialect.name=='postgresql':s.execute(text('SELECT pg_advisory_xact_lock(140014)'))
def put(s,table,**values):s.execute(insert(T[table]).values(**values))
def audit(s,actor,action,target,request_id,target_type='content'):
    put(s,'audit_logs',id=uuid4(),actor_id=actor,action=action,target_type=target_type,target_id=target,outcome='success',request_id=request_id)
def graph_check(steps,edges,entry,terminals):
    if len(steps)!=len(set(steps)) or entry not in steps or not terminals:raise fail()
    visiting=set();done=set()
    def visit(i):
        if i in visiting or i not in steps:raise fail()
        if i in done:return
        visiting.add(i); nexts=edges.get(i,[])
        if bool(nexts)==(i in terminals):raise fail()
        for j in nexts:visit(j)
        visiting.remove(i);done.add(i)
    visit(entry)
    if done!=set(steps):raise fail()
def validate_graph(p):
    steps=[x.step_code for x in p.steps]; entries=[x.step_code for x in p.steps if x.is_entry]; terms={x.step_code for x in p.steps if x.is_terminal}; edges={}
    if len(entries)!=1:raise fail()
    for x in p.steps:
        if isinstance(p,d.SimulationDraft):
            if len({normalized(z.label) for z in x.choices})!=len(x.choices):raise fail()
            edges[x.step_code]=[z.next_step_code for z in x.choices]
        else:
            if p.schema_version!=1 or p.max_questions>2 or len(set(p.required_facts))!=len(p.required_facts) or len({q.fact_code for q in x.questions})!=len(x.questions):raise fail()
            if any(a not in MAP.values() for a in x.action_ids):raise fail()
            edges[x.step_code]=[]
            for q in x.questions:
                if len(q.options)<2 or sum(z.answer_code=='unknown' for z in q.options)!=1 or len({z.answer_code for z in q.options})!=len(q.options) or len({normalized(z.approved_label) for z in q.options})!=len(q.options):raise fail()
                edges[x.step_code].extend(z.next_step_code for z in q.options)
    graph_check(steps,edges,entries[0],terms)
    if isinstance(p,d.EmergencyDraft) and not any(x.prohibitions for x in p.steps):raise fail()

def raw_path(name):
    root=(ROOT/'data/raw').resolve();candidate=root/name
    if not candidate.is_relative_to(root) or '..' in candidate.parts or any(part.is_symlink() for part in (candidate,*candidate.parents) if part.is_relative_to(root)):raise fail()
    path=candidate.resolve()
    if not path.is_relative_to(root):raise fail()
    return path

def upload(p,actor):
    try:raw=base64.b64decode(p.payload_base64,validate=True)
    except ValueError:raise fail('VALIDATION_ERROR',422) from None
    if not raw or len(raw)>20_000_000 or hashlib.sha256(raw).hexdigest()!=p.sha256:raise fail('VALIDATION_ERROR',422)
    extensions={'application/pdf':('.pdf',b'%PDF-'),'application/x-hwp':('.hwp',bytes.fromhex('d0cf11e0a1b11ae1')),'application/vnd.hancom.hwp':('.hwp',bytes.fromhex('d0cf11e0a1b11ae1')),'application/vnd.hancom.hwpx':('.hwpx',b'PK\x03\x04'),'text/html':('.html',None)}
    ext,magic=extensions[p.media_type]
    if magic and not raw.startswith(magic):raise fail('VALIDATION_ERROR',422)
    if ext=='.html':
        try:raw.decode('utf8')
        except UnicodeError:raise fail('VALIDATION_ERROR',422) from None
    name='quarantine/'+str(uuid4())+ext;path=raw_path(name);path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'wb') as f:f.write(raw)
    claims={'name':name,'sha':p.sha256,'media':p.media_type,'owner':str(actor),'exp':int(crypto.now().timestamp())+900}
    body=base64.urlsafe_b64encode(json.dumps(claims,separators=(',',':')).encode()).decode();token=body+'.'+hmac.digest(crypto.key('admin-upload'),body.encode(),'sha256').hex()
    return d.UploadReceipt(upload_token=token,sha256=p.sha256,expires_in=900)

def upload_claim(token,actor):
    try:
        body,sig=token.split('.');expected=hmac.digest(crypto.key('admin-upload'),body.encode(),'sha256').hex()
        if not hmac.compare_digest(sig,expected):raise ValueError()
        x=json.loads(base64.urlsafe_b64decode(body));path=raw_path(x['name'])
        if x['owner']!=str(actor) or x['exp']<=crypto.now().timestamp() or path.stat().st_size>20_000_000 or hashlib.sha256(path.read_bytes()).hexdigest()!=x['sha']:raise ValueError()
        return x
    except (ValueError,KeyError,OSError,TypeError):raise fail('VALIDATION_ERROR',422) from None

class AdminContent:
    def __init__(self,s,actor,request_id):self.s=s;self.actor=actor;self.uid=actor.user_id;self.r=LearningRepository(s);self.rid=request_id
    def authorize(self,allowed,write=False):
        if write:lock(self.s)
        AuthService().locked_actor(self.s,self.actor)
        if not self.actor.mfa_verified or not roles(self.s,self.uid)&allowed:raise fail('FORBIDDEN',403)
    def row(self,t,*where):return self.r.one(select(t).where(*where))
    def version(self,vid):
        v=self.row(V,V.c.id==vid)
        if not v:raise fail('NOT_FOUND',404)
        return v
    def ref(self,v):return d.DraftRef(content_id=v['content_id'],version_id=v['id'],version_no=v['version_no'],kind=v['kind'],title=v['title'],body_hash=bytes(v['body_hash']).hex(),sealed_at=v['sealed_at'])
    def current(self,cid,kind):
        c=self.row(C,C.c.id==cid,C.c.kind==kind,C.c.archived_at.is_(None))
        if not c:raise fail('NOT_FOUND',404)
        v=self.r.one(select(V).where(V.c.content_id==cid).order_by(V.c.version_no.desc()).limit(1))
        if not v:raise fail()
        return v
    def idem(self,op,key,p,run):
        if not 16<=len(key)<=128:raise fail('VALIDATION_ERROR',422)
        t=T['idempotency_keys'];kd=crypto.digest('admin-idem',key);rd=canonical(p);old=self.row(t,t.c.user_id==self.uid,t.c.operation==op,t.c.key_digest==kd)
        if old:
            if old['request_digest']!=rd or old['status']!='completed' or old['expires_at']<=crypto.now():raise fail('IDEMPOTENCY_CONFLICT')
            return old['resource_id']
        result=run();put(self.s,'idempotency_keys',id=uuid4(),user_id=self.uid,operation=op,key_digest=kd,request_digest=rd,resource_id=result,status='completed',expires_at=crypto.now()+timedelta(days=1));return result
    def source(self,x):
        official_url(x.source_url)
        old=self.row(S,S.c.agency==x.agency,S.c.canonical_url==x.source_url)
        if old:
            if old['title']!=x.title or old['published_on']!=x.published_on or old['license_note']!=x.license_note or old['source_status']=='revoked':raise fail()
            return old['id']
        sid=uuid4();put(self.s,'content_sources',id=sid,agency=x.agency,title=x.title,canonical_url=x.source_url,published_on=x.published_on,license_note=x.license_note,source_status='candidate');return sid
    def create(self,kind,p,key,cid=None):
        self.authorize(E,True)
        def write():return self.write_draft(kind,p,cid)
        vid=self.idem('draft:'+kind+':'+str(cid),key,p.model_dump(mode='json'),write)
        return self.ref(self.version(vid))
    def write_draft(self,kind,p,cid=None):
        if isinstance(p,(d.SimulationDraft,d.EmergencyDraft)):validate_graph(p)
        if not p.grade_codes or len(set(p.grade_codes))!=len(p.grade_codes) or len(set(p.category_ids))!=len(p.category_ids):raise fail('VALIDATION_ERROR',422)
        if cid is None:
            if p.expected_version_id:raise fail()
            cid=uuid4();no=1;put(self.s,'contents',id=cid,kind=kind,created_by=self.uid)
        else:
            old=self.current(cid,kind)
            if old['id']!=p.expected_version_id:raise fail('REVISION_CONFLICT')
            no=old['version_no']+1
            if kind=='card_news':
                oldcard=self.row(T['card_news'],T['card_news'].c.id==old['id'])
                if (oldcard['publish_date'],oldcard['slot'])!=(p.publish_date,p.slot):raise fail()
        vid=uuid4();put(self.s,'content_versions',id=vid,content_id=cid,kind=kind,version_no=no,title=p.title,body_hash=canonical(p.model_dump(mode='json')),created_by=self.uid)
        seen=set()
        for src in p.sources:
            sid=self.source(src);pair=(sid,src.locator)
            if pair in seen:raise fail('VALIDATION_ERROR',422)
            seen.add(pair);put(self.s,'content_version_sources',id=uuid4(),version_id=vid,source_id=sid,locator=src.locator)
        for g in p.grade_codes:put(self.s,'content_grade_mappings',version_id=vid,grade_code=g)
        for i in p.category_ids:
            cat=self.row(T['education_categories'],T['education_categories'].c.id==i)
            if not cat or cat['grade_code'] not in p.grade_codes:raise fail('VALIDATION_ERROR',422)
            put(self.s,'content_category_mappings',version_id=vid,grade_code=cat['grade_code'],category_id=i)
        if kind=='video' and p.playback_type=='embed':
            from backend.app.content.video_embed import validate_url
            validate_url(p.playback_url)
        if kind=='video':put(self.s,'education_videos',id=vid,playback_type=p.playback_type,playback_url=p.playback_url,duration_seconds=p.duration_seconds,provider_video_id=p.provider_video_id,tracking_supported=p.playback_type in ('mp4','hls') and bool(p.duration_seconds))
        elif kind=='quiz':
            if p.video_version_id:self.r.resolve('video',version_id=p.video_version_id)
            put(self.s,'quizzes',id=vid,video_version_id=p.video_version_id,pass_percent=p.pass_percent)
            for i,q in enumerate(p.questions,1):
                qid=uuid4();put(self.s,'quiz_questions',id=qid,quiz_version_id=vid,ordinal=i,question_type=q.question_type,prompt=q.prompt,explanation=q.explanation,points=q.points)
                for j,x in enumerate(q.choices,1):put(self.s,'quiz_choices',id=uuid4(),question_id=qid,ordinal=j,label=x.label,is_correct=x.is_correct)
        elif kind=='simulation':
            put(self.s,'simulation_scenarios',id=vid,mode=p.mode,difficulty=p.difficulty);ids={x.step_code:uuid4() for x in p.steps}
            for i,x in enumerate(p.steps,1):put(self.s,'simulation_steps',id=ids[x.step_code],scenario_version_id=vid,ordinal=i,prompt=x.prompt,is_entry=x.is_entry,is_terminal=x.is_terminal)
            for x in p.steps:
                for z in x.choices:put(self.s,'simulation_choices',id=uuid4(),scenario_version_id=vid,step_id=ids[x.step_code],label=z.label,feedback=z.feedback,points=z.points,next_step_id=ids[z.next_step_code])
        elif kind=='emergency':
            # Keep list of required facts separately from approved exact aliases. No inferred aliases.
            put(self.s,'emergency_protocol_versions',id=vid,scenario_code=p.scenario_code,schema_version=p.schema_version,required_facts={'facts':p.required_facts,'scenario_aliases':[]},max_questions=p.max_questions);ids={x.step_code:uuid4() for x in p.steps};rev={v:k for k,v in MAP.items()}
            for x in p.steps:put(self.s,'emergency_steps',id=ids[x.step_code],protocol_id=vid,step_code=x.step_code,approved_text=x.approved_text,action_ids=[rev[a] for a in x.action_ids],is_entry=x.is_entry,is_terminal=x.is_terminal)
            for x in p.steps:
                sid=ids[x.step_code]
                for t in x.prohibitions:put(self.s,'emergency_prohibitions',id=uuid4(),protocol_id=vid,step_id=sid,approved_text=t)
                for q in x.questions:
                    qid=uuid4();put(self.s,'emergency_questions',id=qid,protocol_id=vid,step_id=sid,fact_code=q.fact_code,approved_text=q.approved_text,priority=q.priority)
                    for z in q.options:
                        oid=uuid4();put(self.s,'emergency_question_options',id=oid,question_id=qid,answer_code=z.answer_code,approved_label=z.approved_label);put(self.s,'emergency_branches',id=uuid4(),protocol_id=vid,from_step_id=sid,question_id=qid,option_id=oid,to_step_id=ids[z.next_step_code])
        elif kind=='rag_document':
            x=upload_claim(p.upload_token,self.uid);uri='data/raw/'+x['name']
            if self.row(T['rag_documents'],T['rag_documents'].c.object_uri==uri):raise fail()
            put(self.s,'rag_documents',id=vid,object_uri=uri,file_sha256=bytes.fromhex(x['sha']),media_type=x['media'],extractor_version='quarantine-v1',extraction_status='pending',document_date=p.document_date)
        elif kind=='card_news':
            slot=T['daily_card_slots'];old=self.row(slot,slot.c.publish_date==p.publish_date,slot.c.slot==p.slot)
            if old and old['content_id']!=cid:raise fail()
            if not old:put(self.s,'daily_card_slots',publish_date=p.publish_date,slot=p.slot,content_id=cid)
            put(self.s,'card_news',id=vid,publish_date=p.publish_date,slot=p.slot,body=p.body)
        audit(self.s,self.uid,'draft_write',vid,self.rid);return vid
    def list(self,q,kind=None):
        self.authorize(READ);stmt=select(V,V.c.id.label('version_id')).join(C,C.c.id==V.c.content_id).where(C.c.archived_at.is_(None))
        if kind:stmt=stmt.where(V.c.kind==kind)
        if getattr(q,'q',None):stmt=stmt.where(V.c.title.icontains(q.q,autoescape=True))
        return page(self.r,stmt,[V.c.id],q,['admin',str(self.uid),kind,getattr(q,'q',None)],self.ref)
    def detail(self,kind,cid):
        self.authorize(READ);v=self.current(cid,kind);return {'version':self.ref(v),'draft':self.draft(v)}
    def draft(self,v):
        vid=v['id'];kind=v['kind'];sub=self.row(T[SUB[kind]],T[SUB[kind]].c.id==vid)
        if not sub:raise fail()
        source=self.r.rows(select(S,VS.c.locator).join(VS,VS.c.source_id==S.c.id).where(VS.c.version_id==vid).order_by(S.c.id,VS.c.locator))
        base=dict(title=v['title'],sources=[dict(agency=x['agency'],title=x['title'],source_url=x['canonical_url'],published_on=x['published_on'],license_note=x['license_note'] or '미확인',locator=x['locator']) for x in source],grade_codes=sorted(self.s.execute(select(G.c.grade_code).where(G.c.version_id==vid)).scalars()),category_ids=sorted(self.s.execute(select(M.c.category_id).where(M.c.version_id==vid)).scalars(),key=str),expected_version_id=vid)
        def fields(row,*keys):return {k:row[k] for k in keys}
        def children(t,col,val,order='id'):return self.r.rows(select(T[t]).where(T[t].c[col]==val).order_by(T[t].c[order]))
        if kind=='video':base.update(fields(sub,'playback_type','playback_url','duration_seconds','provider_video_id'))
        elif kind=='quiz':base.update(video_version_id=sub['video_version_id'],pass_percent=float(sub['pass_percent']),questions=[{**fields(q,'question_type','prompt','explanation','points'),'choices':[fields(z,'label','is_correct') for z in children('quiz_choices','question_id',q['id'],'ordinal')]} for q in children('quiz_questions','quiz_version_id',vid,'ordinal')])
        elif kind=='simulation':base.update(mode=sub['mode'],difficulty=sub['difficulty'],steps=[{**fields(x,'prompt','is_entry','is_terminal'),'step_code':str(x['id']),'choices':[{**fields(z,'label','feedback','points'),'next_step_code':str(z['next_step_id']) if z['next_step_id'] else None} for z in children('simulation_choices','step_id',x['id'])]} for x in children('simulation_steps','scenario_version_id',vid,'ordinal')])
        elif kind=='emergency':
            steps=children('emergency_steps','protocol_id',vid,'step_code');codes={x['id']:x['step_code'] for x in steps};branches={x['option_id']:codes[x['to_step_id']] for x in children('emergency_branches','protocol_id',vid)};facts=sub['required_facts'];base.update(scenario_code=sub['scenario_code'],schema_version=sub['schema_version'],required_facts=facts.get('facts',[]) if isinstance(facts,dict) else facts,max_questions=sub['max_questions'],steps=[{**fields(x,'step_code','approved_text','is_entry','is_terminal'),'action_ids':[MAP[a] for a in x['action_ids'] if a in MAP],'prohibitions':[z['approved_text'] for z in children('emergency_prohibitions','step_id',x['id'])],'questions':[{**fields(q,'fact_code','approved_text','priority'),'options':[{**fields(z,'answer_code','approved_label'),'next_step_code':branches[z['id']]} for z in children('emergency_question_options','question_id',q['id'])]} for q in children('emergency_questions','step_id',x['id'])]} for x in steps])
        elif kind=='rag_document':base.update(document_date=sub['document_date'],file_sha256=bytes(sub['file_sha256']).hex(),extraction_status=sub['extraction_status'])
        elif kind=='card_news':base.update(fields(sub,'publish_date','slot','body'))
        return (d.RagDraftRead if kind=='rag_document' else KINDS[kind]).model_validate(base)
    def verified_sources(self,vid,required=None):
        return verify_version_sources(self.s,vid,required)
    def fingerprint(self,v):
        self.verified_sources(v['id'])
        if v['kind']=='emergency':
            from backend.app.agent.emergency import draft_protocol_digest
            return draft_protocol_digest(self.s,v['id'])
        if v['kind']=='rag_document':
            # Preserve TASK-10 prepared digest, not a hash of the API metadata.
            row=self.row(T['rag_documents'],T['rag_documents'].c.id==v['id'])
            if not row or row['extraction_status']!='passed' or not self.s.execute(select(T['rag_chunks'].c.id).where(T['rag_chunks'].c.document_version_id==v['id']).limit(1)).first():raise fail()
            path=(ROOT/row['object_uri']).resolve()
            if not path.is_relative_to((ROOT/'data/raw').resolve()) or not path.is_file() or path.stat().st_size>64*1024*1024 or hashlib.sha256(path.read_bytes()).digest()!=bytes(row['file_sha256']):raise fail()
            idx=T['rag_index_versions'];ch=T['rag_chunks'];mem=T['rag_index_members']
            candidate=self.r.rows(select(idx).where(idx.c.id.in_(select(mem.c.index_id).join(ch,ch.c.id==mem.c.chunk_id).where(ch.c.document_version_id==v['id'])),idx.c.status.in_(['staging','approved','active'])).order_by(idx.c.release_no.desc()).limit(10))
            if not candidate:raise fail()
            checked=self.check_index(candidate[0],require_published=False)
            if v['id'] not in checked:raise fail()
            return bytes(v['body_hash'])
        return canonical(self.draft(v).model_dump(mode='json'))
    def seal(self,vid):
        self.authorize(E,True);v=self.version(vid);
        if self.current(v['content_id'],v['kind'])['id']!=vid:raise fail('REVISION_CONFLICT')
        h=self.fingerprint(v)
        if v['sealed_at']:
            if h!=bytes(v['body_hash']):raise fail()
            return self.ref(v)
        # Imported drafts without author provenance cannot be approved directly.
        if v['created_by'] is None:raise fail()
        self.s.execute(update(V).where(V.c.id==vid).values(body_hash=h,sealed_at=crypto.now()));audit(self.s,self.uid,'content_seal',vid,self.rid);return self.ref(self.version(vid))
    def independent(self,v):
        c=self.row(C,C.c.id==v['content_id'])
        if not c or c['archived_at'] or not v['created_by'] or not c['created_by'] or self.uid in (v['created_by'],c['created_by']):raise fail('FORBIDDEN',403)
    def review(self,p):
        self.authorize(R,True);v=self.version(p.version_id);self.independent(v)
        if not v['sealed_at'] or p.reviewed_hash!=bytes(v['body_hash']).hex():raise fail()
        if p.decision=='approved':
            if self.fingerprint(v)!=bytes(v['body_hash']):raise fail()
            src=self.verified_sources(v['id']);ids={str(x['id']) for x in src}
            if v['kind']=='emergency':validate_attestation(p.review_note,p.reviewed_hash,ids)
            else:
                review_evidence(p.review_note,p.reviewed_hash,ids,public_rag=v['kind']=='rag_document')
                if v['kind']=='video' and self.row(T['education_videos'],T['education_videos'].c.id==v['id'])['playback_type']=='embed':
                    from backend.app.content.video_embed import validate_rights,validate_url
                    validate_url(self.row(T['education_videos'],T['education_videos'].c.id==v['id'])['playback_url']);validate_rights(p.review_note,ids)
        rid=uuid4();put(self.s,'content_reviews',id=rid,version_id=v['id'],reviewer_id=self.uid,decision=p.decision,reviewed_hash=bytes.fromhex(p.reviewed_hash),review_note=p.review_note)
        # Any superseding review invalidates old publication; no silent resurrection.
        self.revoke_versions([v['id']],'superseded_review');audit(self.s,self.uid,'content_review',v['id'],self.rid)
        row=self.row(RV,RV.c.id==rid);return d.Review(id=rid,version_id=v['id'],decision=p.decision,reviewed_hash=p.reviewed_hash,created_at=row['created_at'])
    def publish(self,p,key):
        self.authorize(A,True)
        def write():
            v=self.version(p.version_id);self.independent(v)
            if self.current(v['content_id'],v['kind'])['id']!=v['id'] or not v['sealed_at'] or self.fingerprint(v)!=bytes(v['body_hash']):raise fail()
            review=self.r.one(select(RV).where(RV.c.version_id==v['id']).order_by(RV.c.created_at.desc(),RV.c.id.desc()).limit(1))
            if not review or review['id']!=p.review_id or review['decision']!='approved' or bytes(review['reviewed_hash'])!=bytes(v['body_hash']) or not review['reviewer_id'] or review['reviewer_id']==self.uid:raise fail()
            c=self.row(C,C.c.id==v['content_id'])
            if review['reviewer_id'] in (v['created_by'],c['created_by']):raise fail()
            src=self.verified_sources(v['id']);ids={str(x['id']) for x in src}
            if v['kind']=='emergency':
                validate_attestation(review['review_note'],bytes(v['body_hash']).hex(),ids)
                if not p.expires_at:raise fail()
            else:review_evidence(review['review_note'],bytes(v['body_hash']).hex(),ids,public_rag=v['kind']=='rag_document')
            from backend.app.models.admin_runtime import source_evidence as se
            deadlines=list(self.s.execute(select(se.c.expires_at).where(se.c.source_id.in_([x['id'] for x in src]))).scalars())
            if not p.expires_at or not crypto.now()<p.expires_at<=min([crypto.now()+timedelta(days=90),*deadlines]):raise fail()
            if v['kind']=='video':
                video=self.row(T['education_videos'],T['education_videos'].c.id==v['id'])
                if video['playback_type']=='embed':
                    from backend.app.content.video_embed import validate_rights,validate_url
                    validate_url(video['playback_url']);validate_rights(review['review_note'],ids)
                t=T['video_validation_logs'];val=self.r.one(select(t).where(t.c.video_version_id==v['id']).order_by(t.c.created_at.desc(),t.c.id.desc()).limit(1))
                if not val or val['result']!='pass' or not all(val['checks'].get(x) is True for x in ('source_ok','playback_ok','mapping_ok','license_ok')):raise fail()
            if v['kind']=='quiz':
                q=self.row(T['quizzes'],T['quizzes'].c.id==v['id'])
                if q['video_version_id']:self.r.resolve('video',version_id=q['video_version_id'])
            current=self.row(P,P.c.content_id==v['content_id'],P.c.revoked_at.is_(None))
            if (current['id'] if current else None)!=p.expected_publication_id:raise fail('REVISION_CONFLICT')
            if current:self.revoke_versions([current['version_id']],'replacement')
            pid=uuid4();put(self.s,'content_publications',id=pid,content_id=v['content_id'],version_id=v['id'],review_id=p.review_id,published_by=self.uid,expires_at=p.expires_at)
            audit(self.s,self.uid,'content_publish',v['id'],self.rid);return pid
        pid=self.idem('publish',key,p.model_dump(mode='json'),write);row=self.row(P,P.c.id==pid)
        return d.Publication(**{k:row[k] for k in d.Publication.model_fields})
    def revoke_versions(self,ids,reason):
        if not ids:return
        at=crypto.now();self.s.execute(update(P).where(P.c.version_id.in_(ids),P.c.revoked_at.is_(None)).values(revoked_at=at,revoke_reason=reason))
        b=T['offline_bundles'];m=T['offline_bundle_members'];self.s.execute(update(b).where(b.c.id.in_(select(m.c.bundle_id).where(m.c.protocol_id.in_(ids))),b.c.revoked_at.is_(None)).values(revoked_at=at))
        idx=T['rag_index_versions'];members=T['rag_index_members'];ch=T['rag_chunks'];affected=select(members.c.index_id).join(ch,ch.c.id==members.c.chunk_id).where(ch.c.document_version_id.in_(ids))
        self.s.execute(update(idx).where(idx.c.id.in_(affected),idx.c.status.in_(['active','approved'])).values(status='retired',retired_at=at))
        # DB-gated reads are immediately invalidated; external cache events are durable.
        for vid in ids:self.event('content_invalidate',vid)
    def event(self,kind,target):
        jid=uuid4();put(self.s,'jobs',id=jid,user_id=self.uid,kind=kind,request_id=self.rid,resource_id=target,status='queued',deadline=crypto.now()+timedelta(days=1));put(self.s,'outbox_events',id=uuid4(),job_id=jid,event_type=kind,dedupe_key=str(jid));return jid
    def revoke(self,p):
        self.authorize(R|A,True);row=self.row(P,P.c.id==p.publication_id)
        if not row:raise fail('NOT_FOUND',404)
        if row['revoked_at']:return
        self.revoke_versions([row['version_id']],p.reason);audit(self.s,self.uid,'content_revoke',row['version_id'],self.rid)
    def archive(self,kind,cid):
        self.authorize(A,True);self.current(cid,kind);ids=list(self.s.execute(select(V.c.id).where(V.c.content_id==cid)).scalars());self.revoke_versions(ids,'archive');self.s.execute(update(C).where(C.c.id==cid).values(archived_at=crypto.now()));audit(self.s,self.uid,'content_archive',cid,self.rid)
    def video_validation(self,p):
        self.authorize(R,True);v=self.version(p.version_id);self.independent(v)
        if v['kind']!='video':raise fail()
        checks=p.model_dump(exclude={'version_id','result'});result=p.result
        if result=='pass' and (not all(checks[k] for k in ('source_ok','playback_ok','mapping_ok','license_ok')) or not v['sealed_at']):raise fail()
        put(self.s,'video_validation_logs',id=uuid4(),video_version_id=v['id'],validator_id=self.uid,result=result,checks=checks)
        if result!='pass':self.revoke_versions([v['id']],'video_validation_failed')
        audit(self.s,self.uid,'video_validation',v['id'],self.rid);return d.Ack()
    def job(self,jid):
        self.authorize(READ);t=T['jobs'];r=self.row(t,t.c.id==jid)
        if not r or r['kind'] not in ADMIN_JOBS or (r['user_id']!=self.uid and not self.actor.roles&A):raise fail('NOT_FOUND',404)
        return job_dto(r)
    def index_info(self,row):return d.IndexInfo(**{k:row[k] for k in d.IndexInfo.model_fields})
    def check_index(self,row,*,require_published=True):
        from backend.app.rag.store import POLICY,RANK_VERSION,MODEL
        from backend.app.content.pipeline import digest
        cfg=row['config'];m=cfg.get('manifest',{})
        model=self.row(T['embedding_models'],T['embedding_models'].c.id==row['model_id'])
        if not model or model['dimension']!=1024 or model['model_name']!=MODEL:raise fail()
        if cfg.get('policy')!=POLICY or cfg.get('rank')!=RANK_VERSION or not isinstance(m,dict) or not 1<=len(m)<=10000 or cfg.get('manifest_sha256')!=digest(m).hex():raise fail()
        members=T['rag_index_members'];chunks=T['rag_chunks'];emb=T['rag_embeddings'];docs=T['rag_documents'];rows=self.r.rows(select(members.c.chunk_id,members.c.embedding_id,chunks.c.document_version_id,chunks.c.body,chunks.c.locator,docs.c.file_sha256,docs.c.extraction_status,V.c.body_hash,emb.c.embedding.label('embedding')).select_from(members).join(chunks,chunks.c.id==members.c.chunk_id).join(docs,docs.c.id==chunks.c.document_version_id).join(V,V.c.id==docs.c.id).join(emb,emb.c.id==members.c.embedding_id).where(members.c.index_id==row['id']))
        if set(m)!=set(str(x['chunk_id']) for x in rows):raise fail()
        verified={}
        for x in rows:
            z=m[str(x['chunk_id'])]
            if z['document']!=str(x['document_version_id']) or z['embedding']!=str(x['embedding_id']) or z['hash']!=hashlib.sha256(x['body'].encode()).hexdigest() or z['locator']!=x['locator'] or z['file_sha256']!=bytes(x['file_sha256']).hex() or z['prepared_sha256']!=bytes(x['body_hash']).hex():raise fail()
            if x['extraction_status']!='passed':raise fail()
            vid=x['document_version_id']
            if vid not in verified:
                if require_published:self.r.resolve('rag_document',version_id=vid)
                verified[vid]=(self.verified_sources(vid),{(g,str(i)) for g,i in self.s.execute(select(M.c.grade_code,M.c.category_id).where(M.c.version_id==vid)).all()})
            sources,mappings=verified[vid]
            if {str(a['id']) for a in sources}!={z['source']} or any(a['canonical_url']!=z['source_url'] or a['agency']!=z['source_agency'] for a in sources):raise fail()
            from backend.app.models.admin_runtime import source_evidence as se
            source_proof=self.row(se,se.c.source_id==UUID(z['source']))
            if not source_proof or bytes(source_proof['original_sha256'])!=bytes(x['file_sha256']):raise fail()
            from backend.app.content.task22 import receipt_digest
            try:
                if z.get('rights_receipt_sha256')!=receipt_digest(stored_scope(source_proof)):raise ValueError()
            except (ValueError,KeyError,TypeError):raise fail() from None
            from backend.app.rag.embedding import vector_digest
            if vector_digest([float(a) for a in x['embedding']])!=z['vector_sha256']:raise fail()
            if mappings!={(g,i) for g,ids in z['mapping'].items() for i in ids}:raise fail()
        return {x['document_version_id'] for x in rows}
    def index_approve(self,i,p):
        self.authorize(R,True);t=T['rag_index_versions'];r=self.row(t,t.c.id==i);ev=self.row(T['rag_evaluation_runs'],T['rag_evaluation_runs'].c.id==p.evaluation_run_id)
        if not r or r['status']!=p.expected_status or r['status']!='staging' or not ev or ev['index_id']!=i or ev['result']!='pass' or ev['metrics'].get('dataset_kind')!='reviewed_candidate' or ev['metrics'].get('hit_at_5',0)<.9 or ev['case_count']<50:raise fail()
        for vid in self.check_index(r):self.independent(self.version(vid))
        self.s.execute(update(t).where(t.c.id==i).values(status='approved',approved_by=self.uid,approved_at=crypto.now()));audit(self.s,self.uid,'index_approve',i,self.rid,'rag_index');return self.index_info(self.row(t,t.c.id==i))
    def index_activate(self,i):
        self.authorize(A,True);t=T['rag_index_versions'];r=self.row(t,t.c.id==i)
        if not r or r['status']!='approved' or not r['approved_by'] or r['approved_by']==self.uid:raise fail()
        self.check_index(r);at=crypto.now();self.s.execute(update(t).where(t.c.status=='active').values(status='retired',retired_at=at));self.s.execute(update(t).where(t.c.id==i).values(status='active',activated_at=at));self.event('index_invalidate',i);audit(self.s,self.uid,'index_activate',i,self.rid,'rag_index');return self.index_info(self.row(t,t.c.id==i))
    def queue(self,kind,p,key):
        self.authorize(A if kind=='bundle_issue' else E,True)
        def write():
            target=None
            if kind=='bundle_issue':
                from backend.app.emergency.bundles import materialize,MIN_APP
                if not get_settings().enable_emergency_test or p.min_app_version!=MIN_APP:raise fail()
                _,deadline=materialize(self.s,p.protocol_version_ids)
                if not crypto.now()<p.expires_at<=min(deadline,crypto.now()+timedelta(hours=24)):raise fail()
            elif kind=='card_generate':
                if p.publish_date!=kst_day():raise fail()
            elif kind=='quiz_generate':self.r.resolve('video',version_id=p.video_version_id)
            elif kind=='rag_reindex':
                if not self.row(T['embedding_models'],T['embedding_models'].c.id==p.model_id):raise fail()
            jid=self.event(kind,target);store_job_request(self.s,jid,{'input':p.model_dump(mode='json'),'family':str(self.actor.family_id),'auth_version':self.actor.auth_version,'mfa':self.actor.mfa_verified});audit(self.s,self.uid,kind,jid,self.rid,'job');return jid
        jid=self.idem(kind,key,p.model_dump(mode='json'),write);return self.job(jid)
    def bundle_revoke(self,i):
        self.authorize(R|A,True);t=T['offline_bundles'];r=self.row(t,t.c.id==i)
        if not r:raise fail('NOT_FOUND',404)
        if not r['revoked_at']:self.s.execute(update(t).where(t.c.id==i).values(revoked_at=crypto.now()));self.event('bundle_invalidate',i)
        audit(self.s,self.uid,'bundle_revoke',i,self.rid,'bundle')

GENERAL_CHECKS=CHECKS-{'expert_protocol','branches','prohibitions'}
def review_evidence(note,body_hash,source_ids,*,public_rag=False):
    try:
        x=json.loads(note)
        if x['schema']!='content-review-v1' or x['content_sha256']!=body_hash or set(x['checks'])!=GENERAL_CHECKS or any(v!='PASS' for v in x['checks'].values()) or not x['review_evidence_ref'].strip() or set(x['source_rights'])!=set(source_ids):raise ValueError()
        for r in x['source_rights'].values():
            if r['online_display'] is not True or not r['evidence_ref'].strip() or (public_rag and r.get('public_rag') is not True):raise ValueError()
        return x
    except (ValueError,KeyError,TypeError,AttributeError):raise fail() from None

ADMIN_JOBS={'content_invalidate','index_invalidate','bundle_invalidate','bundle_issue','quiz_generate','card_generate','rag_reindex'}
def job_dto(r):return d.Job(**{k:r[k] for k in d.Job.model_fields})
def store_job_request(s,jid,payload):
    from backend.app.models.admin_runtime import requests
    s.execute(insert(requests).values(job_id=jid,payload=payload))

def verify_version_sources(s,vid,required=None):
    repo=LearningRepository(s)
    def row(table,*where):return repo.one(select(table).where(*where))
    from backend.app.content.task22 import verify_receipt
    v=row(V,V.c.id==vid)
    if not v:raise fail()
    if required is None:
        required={'online_display'}
        if v['kind'] in ('quiz','simulation','card_news'):required.add('adaptation')
        if v['kind']=='emergency':required.update(('adaptation','offline_distribution'))
        if v['kind']=='rag_document':required.update(('private_extraction','rag_use'))
        if v['kind']=='video':
            media=row(T['education_videos'],T['education_videos'].c.id==vid)
            if not media:raise fail()
            if media['playback_type']=='embed':required.add('video_embed')
    rows=repo.rows(select(S,VS.c.locator).join(VS,VS.c.source_id==S.c.id).where(VS.c.version_id==vid))
    if not rows or any(x['source_status']!='verified' or not x['fetched_at'] or not x['license_note'] or not x['locator'] for x in rows):raise fail()
    from backend.app.models.admin_runtime import source_evidence as se
    for x in rows:
        official_url(x['canonical_url']);ev=row(se,se.c.source_id==x['id'])
        if not ev or not ev['verified_by'] or ev['expires_at']<=crypto.now() or not ev['permission_ref'] or not ev['review_ref']:raise fail()
        path=raw_path(ev['original_path'])
        try:
            rec=stored_scope(ev)
            verify_receipt({'id':str(x['id']),'url':x['canonical_url']},path,rec,root=ROOT,required=required)
            if rec['sha256']!=bytes(ev['original_sha256']).hex() or rec['reviewed_by']!=str(ev['verified_by']):raise ValueError()
        except (ValueError,KeyError,TypeError,OSError):raise fail() from None
    return rows

def stored_scope(ev):
    try:
        rec=json.loads(ev['permission_ref'])
        if rec.pop('schema',None)!='task23-source-rights-v1':raise ValueError()
        rec['evidence_file']=str(raw_path(rec['evidence_file']))
        return rec
    except (ValueError,TypeError,KeyError,AttributeError):raise fail() from None

# Source approval is a human-attested operator action with exact original bytes, not automatic certification.
def verify_source(s,actor,rid,source_id,record):
    from backend.app.models.admin_runtime import source_evidence as se
    svc=AdminContent(s,actor,rid);svc.authorize(R,True);src=svc.row(S,S.c.id==source_id)
    if not src or src['source_status']!='candidate' or svc.row(se,se.c.source_id==source_id):raise fail()
    official_url(src['canonical_url'])
    if record.get('source_url')!=src['canonical_url'] or record.get('source_id')!=str(source_id) or record.get('source_identity')!='PASS' or record.get('freshness')!='PASS' or record.get('usage_permission')!='PASS':raise fail()
    path=raw_path(record['original_path']);at=crypto.now();expiry=__import__('datetime').datetime.fromisoformat(record['expires_at']);fetched=__import__('datetime').datetime.fromisoformat(record['fetched_at'])
    if not fetched.tzinfo or not at-timedelta(days=90)<=fetched<=at or not expiry.tzinfo or not at<expiry<=at+timedelta(days=90) or not path.is_file() or not 0<path.stat().st_size<=64*1024*1024:raise fail()
    actual=hashlib.sha256(path.read_bytes()).hexdigest()
    if actual!=record['original_sha256'] or not src['license_note'] or not record['permission_ref'].strip() or not record['review_ref'].strip():raise fail()
    # Existing free-text-only evidence is no longer sufficient. No schema change.
    from backend.app.content.task22 import verify_receipt
    from datetime import datetime, timezone
    try:
        scope=dict(record['scope_record'])
        if scope['reviewed_by']!=str(actor.user_id) or scope['evidence']!=record['permission_ref'] or scope['sha256']!=actual:raise ValueError()
        preparer=UUID(scope['prepared_by'])
        user=svc.row(T['users'],T['users'].c.id==preparer)
        if not user or user['status']!='active' or preparer==actor.user_id or not roles(s,preparer)&E:raise ValueError()
        _,ev=verify_receipt({'id':str(source_id),'url':src['canonical_url']},path,scope,root=ROOT)
        if not any(v=='ALLOWED' for v in scope['scope_permissions'].values()):raise ValueError()
        if expiry>datetime.combine(date.fromisoformat(scope['expires_on']),datetime.min.time(),tzinfo=timezone.utc):raise ValueError()
        scope['evidence_file']=str(ev.relative_to((ROOT/'data/raw').resolve()))
        # Store only allowlisted receipt fields, never arbitrary evidence file content.
        fields=('source_id','source_url','sha256','evidence','reviewed_by','prepared_by','evidence_file','evidence_sha256','reviewed_on','expires_on','scope_permissions')
        proof=json.dumps({'schema':'task23-source-rights-v1',**{k:scope[k] for k in fields}},ensure_ascii=False,sort_keys=True,separators=(',',':'))
    except (ValueError,KeyError,TypeError,OSError):raise fail() from None
    s.execute(insert(se).values(source_id=source_id,verified_by=actor.user_id,original_sha256=bytes.fromhex(actual),original_path=record['original_path'],permission_ref=proof,review_ref=record['review_ref'],expires_at=expiry))
    s.execute(update(S).where(S.c.id==source_id).values(source_status='verified',fetched_at=fetched));audit(s,actor.user_id,'source_verify',source_id,rid,'source')

def revoke_source(s,actor,rid,source_id):
    svc=AdminContent(s,actor,rid);svc.authorize(R|A,True)
    if not svc.row(S,S.c.id==source_id):raise fail('NOT_FOUND',404)
    ids=list(s.execute(select(VS.c.version_id).where(VS.c.source_id==source_id)).scalars());svc.revoke_versions(ids,'source_revoked');s.execute(update(S).where(S.c.id==source_id).values(source_status='revoked'));audit(s,actor.user_id,'source_revoke',source_id,rid,'source')
