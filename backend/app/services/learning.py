"""TASK-08 learning operations: transactions, exact version and owner checks.
Only isolated development; no content is seeded or published here.
"""
import base64, hashlib, hmac, json, math, re, unicodedata, os
from datetime import datetime, timedelta
from uuid import UUID, uuid4
from decimal import Decimal
from sqlalchemy import select, insert, update, delete, and_, or_, tuple_
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from backend.app.core import auth_crypto as crypto
from backend.app.core.db import transaction
from backend.app.core.errors import ServiceError
from backend.app.models.schema import TABLES as T
from backend.app.models.learning_runtime import receipts, segments
from backend.app.repositories.learning import LearningRepository, V, CAT, missing, unpublished, invalid
from backend.app.services.auth import AuthService, gate
from backend.contracts import models as d

LP=T['learning_progress']; LH=T['learning_history']; QR=T['quiz_results']; QQ=T['quiz_questions']; QC=T['quiz_choices']; QA=T['quiz_answers']; SS=T['simulation_sessions']; ST=T['simulation_steps']; SC=T['simulation_choices']; SA=T['simulation_answers']; SR=T['simulation_results']; I=T['idempotency_keys']; EV=T['education_videos']; SIM=T['simulation_scenarios']

def bad(): return ServiceError(422,'VALIDATION_ERROR','요청 형식을 확인하세요.')
def conflict(): return ServiceError(409,'REVISION_CONFLICT','최신 기록을 다시 조회하세요.')
def idem_conflict(): return ServiceError(409,'IDEMPOTENCY_CONFLICT','동일 키의 요청 내용 또는 상태가 다릅니다.')
def check_rev(row,rev):
    if row['revision']!=rev or rev>=2147483647: raise conflict()
def canonical(v): return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,default=str)
def b64(v): return base64.urlsafe_b64encode(v).decode().rstrip('=')
def unb64(v): return base64.b64decode(v+'='*((-len(v))%4),altchars=b'-_',validate=True)
def page(repo,q,cols,query,scope,convert,descending=False,omit_unpublished=False):
    context=hashlib.sha256(canonical(scope).encode()).hexdigest()
    key=crypto.key('learning-cursor')
    if query.cursor:
        try:
            a,b=query.cursor.split('.'); raw=unb64(a); sig=unb64(b)
            if not hmac.compare_digest(hmac.digest(key,raw,'sha256'),sig): raise ValueError()
            data=json.loads(raw)
            if data['scope']!=context or data['expires']<crypto.now().timestamp() or len(data['last'])!=len(cols): raise ValueError()
            values=[]
            for col,value in zip(cols,data['last']):
                typ=col.type.python_type
                values.append(UUID(value) if typ is UUID else datetime.fromisoformat(value) if typ is datetime else typ(value))
            clause=tuple_(*cols)<tuple_(*values) if descending else tuple_(*cols)>tuple_(*values)
            if len(cols)==1: clause=cols[0]<values[0] if descending else cols[0]>values[0]
            q=q.where(clause)
        except (ValueError,TypeError,KeyError,OverflowError,AttributeError): raise bad() from None
    rows=repo.rows(q.order_by(*(col.desc() if descending else col.asc() for col in cols)).limit(query.limit+1))
    next_cursor=None
    if len(rows)>query.limit:
        last=rows[query.limit-1]; raw=canonical({'scope':context,'expires':int(crypto.now().timestamp())+900,'last':[(last["version_id"] if col is V.c.id else last[col]) for col in cols]}).encode()
        next_cursor=b64(raw)+'.'+b64(hmac.digest(key,raw,'sha256'))
    items=[]
    for r in rows[:query.limit]:
        try:items.append(convert(r))
        except ServiceError as e:
            if not omit_unpublished or e.code!='NOT_PUBLISHED':raise
    # The cursor is based on scanned candidates, not returned items. A page
    # may be empty with a continuation when rights have expired or been withdrawn.
    return {'items':items,'next_cursor':next_cursor}

def merge_ranges(ranges,extra=None):
    out=[]
    for a,b in sorted([*ranges,*([extra] if extra else [])]):
        if b<=a: continue
        if out and a<=out[-1][1]: out[-1]=(out[-1][0],max(b,out[-1][1]))
        else: out.append((a,b))
    return out

def credit_interval(old_pos,pos,delta,elapsed,event):
    if event not in ('heartbeat','pause','end') or pos<=old_pos or elapsed<=0: return None
    credit=min(pos-old_pos,math.floor(delta),math.floor(elapsed),120)
    # A discontinuous jump is not a playback interval; client claims aren't proof.
    if credit<=0 or pos-old_pos>credit+2: return None
    return pos-credit,pos

def receipt_cipher(key_id,version,raw=None,cipher=None):
    aes=AESGCM(crypto.key('learning-receipts')); aad=(str(key_id)+':'+str(version)).encode()
    if raw is not None:
        nonce=os.urandom(12); return nonce+aes.encrypt(nonce,raw,aad)
    return aes.decrypt(cipher[:12],cipher[12:],aad)

class LearningService:
    def __init__(self,s): self.s=s; self.r=LearningRepository(s)
    def actor(self,p):
        gate()
        if not p.active or not p.roles: raise ServiceError(403,'FORBIDDEN','접근 권한이 없습니다.')
        AuthService().locked_actor(self.s,p)
    def content(self,r):
        self.r.require_current_rights(r['version_id'])
        return dict(content_id=r['content_id'],version_id=r['version_id'],version_no=r['version_no'],title=r['title'],sources=[d.Source(**x) for x in self.r.sources(r['version_id'])])
    def version_row(self,table,vid):
        r=self.r.one(select(table).where(table.c.id==vid))
        if not r: raise invalid()
        return r
    def video(self,r):
        v=self.version_row(EV,r['version_id']); duration=v['duration_seconds']
        if v['playback_type']=='embed':
            from backend.app.content.video_embed import validate_url,validate_rights
            from backend.app.services.admin_content import review_evidence
            pub=T['content_publications'];rv=T['content_reviews'];ver=T['content_versions'];vs=T['content_version_sources']
            review=self.r.one(select(rv.c.review_note,ver.c.body_hash).select_from(pub.join(rv,rv.c.id==pub.c.review_id).join(ver,ver.c.id==pub.c.version_id)).where(pub.c.version_id==r['version_id'],pub.c.revoked_at.is_(None)))
            try:
                ids={str(x) for x in self.s.execute(select(vs.c.source_id).where(vs.c.version_id==r['version_id'])).scalars()}
                if not review:raise unpublished()
                validate_url(v['playback_url']);review_evidence(review['review_note'],bytes(review['body_hash']).hex(),ids);validate_rights(review['review_note'],ids)
            except ServiceError:raise unpublished() from None
        return d.Video(**self.content(r),playback_type=v['playback_type'],playback_url=v['playback_url'],duration_seconds=duration,tracking_supported=bool(v['tracking_supported'] and v['playback_type'] in ('mp4','hls') and duration and duration<=86400))
    def quiz_questions(self,vid):
        self.version_row(T['quizzes'],vid)
        qs=self.r.rows(select(QQ).where(QQ.c.quiz_version_id==vid).order_by(QQ.c.ordinal).limit(101))
        if not 1<=len(qs)<=100 or sum(x['points'] for x in qs)>2147483647: raise invalid()
        out={}
        for q in qs:
            choices=self.r.rows(select(QC).where(QC.c.question_id==q['id']).order_by(QC.c.ordinal).limit(11))
            if not 2<=len(choices)<=10 or sum(x['is_correct'] for x in choices)!=1 or (q['question_type']=='ox' and len(choices)!=2): raise invalid()
            # Validate exact public projection and feedback limits before any attempt.
            d.Question(id=q['id'],question_type=q['question_type'],prompt=q['prompt'],points=q['points'],choices=[d.Choice(id=x['id'],label=x['label']) for x in choices])
            if not 1<=len(q['explanation'])<=8000: raise invalid()
            out[q['id']]=(q,choices)
        return out
    def quiz(self,r):
        return d.Quiz(**self.content(r),questions=[d.Question(id=q['id'],question_type=q['question_type'],prompt=q['prompt'],points=q['points'],choices=[d.Choice(id=x['id'],label=x['label']) for x in cs]) for q,cs in self.quiz_questions(r['version_id']).values()])
    def sim_summary(self,r):
        v=self.version_row(SIM,r['version_id']); return d.SimulationSummary(**self.content(r),mode=v['mode'],difficulty=v['difficulty'])
    def catalog(self,kind,query):
        convert={'video':self.video,'quiz':lambda r:d.QuizSummary(**self.content(r)),'simulation':self.sim_summary}[kind]
        q=self.r.catalog(kind,query.grade_code,query.category_id,query.q)
        # Select column names without alias mismatch for keyset.
        return page(self.r,q,[V.c.id],query,['catalog',kind,query.grade_code,query.category_id,query.q,query.limit],convert,omit_unpublished=True)
    def detail(self,kind,logical):
        r=self.r.resolve(kind,content_id=logical)
        return {'video':self.video,'quiz':self.quiz,'simulation':self.sim_summary}[kind](r)
    def categories(self,query):
        if query.parent_id:
            parent=self.r.one(select(CAT).where(CAT.c.id==query.parent_id,CAT.c.grade_code==query.grade_code))
            if not parent: raise missing()
            depth=parent['depth']+1
        else: depth=1
        q=select(CAT).where(CAT.c.grade_code==query.grade_code,CAT.c.parent_id==query.parent_id,CAT.c.depth==depth)
        return page(self.r,q,[CAT.c.sort_order,CAT.c.id],query,['categories',query.grade_code,query.parent_id,query.limit],lambda x:d.Category(**{k:x[k] for k in d.Category.model_fields}))
    def write(self,p,operation,key,body,kind,cls,action):
        self.actor(p) # locks user; concurrent writes/refresh/withdrawal serialize in PostgreSQL
        if not isinstance(key,str) or not re.fullmatch(r'[A-Za-z0-9_.~-]{16,128}',key): raise bad()
        kd=crypto.digest('learning-idem',key); rd=crypto.digest('learning-body',canonical(body.model_dump(mode='json')))
        cond=[I.c.user_id==p.user_id,I.c.operation==operation,I.c.key_digest==kd]
        old=self.r.one(select(I).where(*cond).with_for_update()); now=crypto.now()
        if old and old['expires_at']<=now:
            self.s.execute(delete(I).where(I.c.id==old['id'])); old=None
        if old:
            if old['request_digest']!=rd or old['status']!='completed': raise idem_conflict()
            rr=self.r.one(select(receipts).where(receipts.c.key_id==old['id']))
            if not rr: raise idem_conflict()
            self.r.resolve(kind,version_id=rr['version_id'],lock=True)
            return cls.model_validate_json(receipt_cipher(old['id'],rr['version_id'],cipher=rr['ciphertext']))
        result,vid,rid=action()
        self.r.resolve(kind,version_id=vid,lock=True) # recheck before commit/replay
        iid=uuid4(); self.s.execute(insert(I).values(id=iid,user_id=p.user_id,operation=operation,key_digest=kd,request_digest=rd,resource_id=rid,status='completed',expires_at=now+timedelta(hours=24),created_at=now))
        self.s.execute(insert(receipts).values(key_id=iid,version_id=vid,ciphertext=receipt_cipher(iid,vid,raw=result.model_dump_json().encode())))
        return result
    def progress_dto(self,r):
        return d.Progress(video_version_id=r['video_version_id'],position_seconds=float(r['position_seconds']),verified_watch_seconds=float(r['verified_watch_seconds']),progress_percent=float(r['progress_percent']) if r['progress_percent'] is not None else None,status=r['status'],revision=r['revision'],completed_at=r['completed_at'],updated_at=r['updated_at'])
    def progress(self,p,b,key):
        def action():
            v=self.r.resolve('video',version_id=b.video_version_id,lock=True); video=self.video(v); vid=b.video_version_id; now=crypto.now(); uid=p.user_id
            cond=[LP.c.user_id==uid,LP.c.video_version_id==vid]; old=self.r.one(select(LP).where(*cond).with_for_update())
            if old: check_rev(old,b.revision)
            elif b.revision!=0: raise conflict()
            pos=math.floor(b.position_seconds); duration=video.duration_seconds
            if duration and pos>duration: raise bad()
            track=video.tracking_supported; event='start' if not old else None
            if old and old['status']=='completed' and track:
                status='completed'; complete=old['completed_at']
            else: status='in_progress' if track else 'untrackable'; complete=None
            # Existing completed state persists. Untrackable content cannot accrue credit.
            if not old:
                self.s.execute(insert(LP).values(user_id=uid,video_version_id=vid,position_seconds=0,verified_watch_seconds=0,status='not_started',revision=0,updated_at=now))
            segcond=[segments.c.user_id==uid,segments.c.video_version_id==vid]
            ranges=[(x['start_second'],x['end_second']) for x in self.r.rows(select(segments).where(*segcond).order_by(segments.c.start_second))]
            last= self.r.one(select(LH).where(LH.c.user_id==uid,LH.c.video_version_id==vid).order_by(LH.c.created_at.desc(),LH.c.id.desc()).limit(1))
            interval=credit_interval(old['position_seconds'],pos,b.watched_delta_seconds,(now-old['updated_at']).total_seconds(),b.event_type) if old and track and not (last and last['event_type']=='pause' and last['created_at']>=old['updated_at']) else None
            merged=merge_ranges(ranges,interval) if track else []
            if merged!=ranges:
                self.s.execute(delete(segments).where(*segcond))
                if merged: self.s.execute(insert(segments),[dict(user_id=uid,video_version_id=vid,start_second=a,end_second=z) for a,z in merged])
            watch=sum(z-a for a,z in merged); percent=min(100,round(watch*100/duration,2)) if track else None
            if track and status!='completed' and b.event_type=='end' and pos>=duration-2 and watch*10>=duration*9:
                status='completed'; complete=now; event='complete'
            elif b.event_type=='pause': event='pause'
            elif last and last['event_type']=='pause' and b.event_type=='heartbeat': event='resume'
            fields=dict(position_seconds=pos,verified_watch_seconds=watch,progress_percent=Decimal(str(percent)) if percent is not None else None,status=status,completed_at=complete,revision=b.revision+1,updated_at=now)
            self.s.execute(update(LP).where(*cond).values(**fields))
            if event: self.s.execute(insert(LH).values(id=uuid4(),user_id=uid,video_version_id=vid,event_type=event,position_seconds=pos,created_at=now))
            return self.progress_dto(dict(video_version_id=vid,**fields)),vid,vid
        return self.write(p,'progress_write',key,b,'video',d.Progress,action)
    def progress_list(self,p,q,history=False):
        self.actor(p); t=LH if history else LP
        cols=[t.c.created_at,t.c.id] if history else [t.c.updated_at,t.c.video_version_id]
        return page(self.r,select(t).where(t.c.user_id==p.user_id),cols,q,['history' if history else 'progress',p.user_id,q.limit],lambda r:d.History(**{k:(float(r[k]) if k=='position_seconds' and r[k] is not None else r[k]) for k in d.History.model_fields}) if history else self.progress_dto(r),True)
    def attempt(self,r): return d.QuizAttempt(result_id=r['id'],quiz_version_id=r['quiz_version_id'],revision=r['revision'],status=r['status'])
    def quiz_start(self,p,b,key):
        def action():
            vid=b.quiz_version_id; self.r.resolve('quiz',version_id=vid,lock=True); self.quiz_questions(vid); rid=uuid4()
            fields=dict(id=rid,user_id=p.user_id,quiz_version_id=vid,status='started',revision=0,created_at=crypto.now())
            self.s.execute(insert(QR).values(**fields)); return self.attempt(fields),vid,rid
        return self.write(p,'quiz_start',key,b,'quiz',d.QuizAttempt,action)
    def graded(self,r):
        # All text and answer keys from an active version only.
        if r['status']!='submitted' or not self.r.is_approved('quiz',r['quiz_version_id']): return []
        q=self.quiz_questions(r['quiz_version_id']); rows=self.r.rows(select(QA).where(QA.c.result_id==r['id']).order_by(QA.c.question_id))
        return [d.GradedAnswer(question_id=a['question_id'],selected_choice_id=a['choice_id'],correct_choice_id=next(c['id'] for c in q[a['question_id']][1] if c['is_correct']),awarded_points=a['awarded_points'],explanation=q[a['question_id']][0]['explanation']) for a in rows]
    def quiz_result(self,r): return d.QuizResult(**self.attempt(r).model_dump(),score=r['score'],max_score=r['max_score'],submitted_at=r['submitted_at'],feedback=self.graded(r))
    def quiz_submit(self,p,b,key):
        def action():
            r=self.r.owned(QR,QR.c.id,p.user_id,b.result_id,True); vid=r['quiz_version_id']; self.r.resolve('quiz',version_id=vid,lock=True); check_rev(r,b.revision)
            if r['status']!='started': raise invalid()
            qs=self.quiz_questions(vid)
            if set(qs)!={a.question_id for a in b.answers}: raise bad()
            score=0; now=crypto.now(); values=[]
            for a in b.answers:
                q,cs=qs[a.question_id]; selected=next((x for x in cs if x['id']==a.choice_id),None)
                if selected is None: raise bad()
                pts=q['points'] if selected['is_correct'] else 0; score+=pts
                values.append(dict(result_id=b.result_id,quiz_version_id=vid,question_id=a.question_id,choice_id=a.choice_id,awarded_points=pts,answered_at=now))
            self.s.execute(insert(QA),values)
            fields=dict(status='submitted',score=score,max_score=sum(q['points'] for q,_ in qs.values()),submitted_at=now,revision=r['revision']+1)
            self.s.execute(update(QR).where(QR.c.id==r['id'],QR.c.user_id==p.user_id).values(**fields)); return self.quiz_result(dict(r,**fields)),vid,r['id']
        return self.write(p,'quiz_submit',key,b,'quiz',d.QuizResult,action)
    def quiz_history(self,p,q):
        self.actor(p)
        return page(self.r,select(QR).where(QR.c.user_id==p.user_id),[QR.c.created_at,QR.c.id],q,['quiz_history',p.user_id,q.limit],self.quiz_result,True)
    def wrong_answers(self,p,q):
        self.actor(p)
        approved=self.r.approved('quiz').subquery(); stmt=select(QA).select_from(QA.join(QR,QA.c.result_id==QR.c.id).join(QQ,QA.c.question_id==QQ.c.id).join(approved,approved.c.version_id==QA.c.quiz_version_id)).where(QR.c.user_id==p.user_id,QR.c.status=='submitted',QA.c.awarded_points<QQ.c.points)
        def convert(a):
            self.r.require_current_rights(a['quiz_version_id'])
            q,cs=self.quiz_questions(a['quiz_version_id'])[a['question_id']]
            return d.GradedAnswer(question_id=q['id'],selected_choice_id=a['choice_id'],correct_choice_id=next(c['id'] for c in cs if c['is_correct']),awarded_points=a['awarded_points'],explanation=q['explanation'])
        return page(self.r,stmt,[QA.c.answered_at,QA.c.result_id,QA.c.question_id],q,['wrong_answers',p.user_id,q.limit],convert,True,omit_unpublished=True)
    def graph(self,vid):
        self.version_row(SIM,vid); steps=self.r.rows(select(ST).where(ST.c.scenario_version_id==vid).limit(101)); choices=self.r.rows(select(SC).where(SC.c.scenario_version_id==vid).limit(1001))
        return validate_graph(steps,choices)
    def session_dto(self,r,graph,feedback=None):
        step=None
        if r['status']=='started':
            nodes,edges,_,_=graph; st=nodes[r['current_step_id']]
            step=d.SimulationStep(id=st['id'],prompt=st['prompt'],is_terminal=st['is_terminal'],choices=[d.Choice(id=x['id'],label=x['label']) for x in edges[st['id']]])
        return d.SimulationSession(id=r['id'],scenario_version_id=r['scenario_version_id'],revision=r['revision'],status=r['status'],step=step,feedback=feedback)
    def simulation_start(self,p,b,key):
        def action():
            vid=b.scenario_version_id; self.r.resolve('simulation',version_id=vid,lock=True); graph=self.graph(vid); rid=uuid4(); now=crypto.now()
            fields=dict(id=rid,user_id=p.user_id,scenario_version_id=vid,current_step_id=graph[2],revision=0,status='started',created_at=now,updated_at=now)
            self.s.execute(insert(SS).values(**fields)); return self.session_dto(fields,graph),vid,rid
        return self.write(p,'simulation_start',key,b,'simulation',d.SimulationSession,action)
    def simulation_answer(self,p,b,key):
        def action():
            r=self.r.owned(SS,SS.c.id,p.user_id,b.session_id,True); vid=r['scenario_version_id']; self.r.resolve('simulation',version_id=vid,lock=True); graph=self.graph(vid); check_rev(r,b.revision)
            nodes,edges,_,_=graph
            if r['status']!='started' or r['current_step_id']!=b.step_id or nodes[b.step_id]['is_terminal']: raise invalid()
            options=edges[b.step_id]
            if b.choice_id is not None:
                selected=next((x for x in options if x['id']==b.choice_id),None)
                if not selected: raise bad()
            else:
                if self.version_row(SIM,vid)['mode']=='choice': raise bad()
                matches=[x for x in options if normalize_label(x['label'])==normalize_label(b.message)]
                if len(matches)!=1: return self.session_dto(r,graph,'표시된 선택지 중 하나를 선택해 주세요.'),vid,r['id']
                selected=matches[0]
            now=crypto.now(); self.s.execute(insert(SA).values(id=uuid4(),session_id=r['id'],scenario_version_id=vid,step_id=b.step_id,choice_id=selected['id'],revision=r['revision'],awarded_points=selected['points'],created_at=now))
            fields=dict(current_step_id=selected['next_step_id'],revision=r['revision']+1,updated_at=now)
            self.s.execute(update(SS).where(SS.c.id==r['id'],SS.c.user_id==p.user_id).values(**fields)); return self.session_dto(dict(r,**fields),graph,selected['feedback']),vid,r['id']
        return self.write(p,'simulation_answer',key,b,'simulation',d.SimulationSession,action)
    def simulation_session(self,p,rid):
        self.actor(p); r=self.r.owned(SS,SS.c.id,p.user_id,rid); vid=r['scenario_version_id']; self.r.resolve('simulation',version_id=vid); return self.session_dto(r,self.graph(vid))
    def simulation_complete(self,p,b,key):
        def action():
            r=self.r.owned(SS,SS.c.id,p.user_id,b.session_id,True); vid=r['scenario_version_id']; self.r.resolve('simulation',version_id=vid,lock=True); graph=self.graph(vid); check_rev(r,b.revision)
            if r['status']!='started' or not graph[0][r['current_step_id']]['is_terminal']: raise invalid()
            answers=self.r.rows(select(SA).where(SA.c.session_id==r['id']).order_by(SA.c.revision)); current=graph[2]; score=0
            for n,a in enumerate(answers):
                match=next((x for x in graph[1][current] if x['id']==a['choice_id']),None)
                if not match or a['revision']!=n or a['step_id']!=current or a['awarded_points']!=match['points']: raise invalid()
                current=match['next_step_id']; score+=match['points']
            if current!=r['current_step_id'] or len(answers)!=r['revision']: raise invalid()
            now=crypto.now(); fields=dict(session_id=r['id'],score=score,max_score=graph[3],completed_at=now)
            self.s.execute(insert(SR).values(**fields)); self.s.execute(update(SS).where(SS.c.id==r['id'],SS.c.user_id==p.user_id).values(status='completed',revision=r['revision']+1,updated_at=now))
            return d.SimulationResult(**fields),vid,r['id']
        return self.write(p,'simulation_complete',key,b,'simulation',d.SimulationResult,action)
    def simulation_history(self,p,q):
        self.actor(p); stmt=select(SR).select_from(SR.join(SS,SR.c.session_id==SS.c.id)).where(SS.c.user_id==p.user_id,SS.c.status=='completed')
        return page(self.r,stmt,[SR.c.completed_at,SR.c.session_id],q,['simulation_history',p.user_id,q.limit],lambda r:d.SimulationResult(**r),True)

def normalize_label(v): return ' '.join(unicodedata.normalize('NFKC',v).casefold().split())
def validate_graph(steps,choices):
    nodes={x['id']:x for x in steps}; edges={x:[] for x in nodes}; entries=[x['id'] for x in steps if x['is_entry']]
    if not 1<=len(nodes)<=100 or len(entries)!=1 or len(choices)>1000: raise invalid()
    for x in choices:
        if x['step_id'] not in nodes or x['next_step_id'] not in nodes or not 1<=len(x['feedback'])<=500 or x['points']<0: raise invalid()
        edges[x['step_id']].append(x)
    for k,st in nodes.items():
        edges[k].sort(key=lambda x:str(x['id']))
        if (st['is_terminal'] and edges[k]) or (not st['is_terminal'] and not 1<=len(edges[k])<=10): raise invalid()
        d.SimulationStep(id=k,prompt=st['prompt'],is_terminal=st['is_terminal'],choices=[d.Choice(id=x['id'],label=x['label']) for x in edges[k]])
    active=set(); memo={}
    def visit(k):
        if k in active: raise invalid()
        if k in memo: return memo[k]
        active.add(k); score=max((x['points']+visit(x['next_step_id']) for x in edges[k]),default=0); active.remove(k); memo[k]=score; return score
    maximum=visit(entries[0])
    if len(memo)!=len(nodes) or not 1<=maximum<=2147483647: raise invalid()
    return nodes,edges,entries[0],maximum
