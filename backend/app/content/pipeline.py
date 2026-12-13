"""Private draft ingestion. Does not grant rights, publish, or verify factual accuracy."""
from pathlib import Path
from datetime import date
from hashlib import sha256
from uuid import uuid5, NAMESPACE_URL
from urllib.parse import urlsplit
import csv, json, re, subprocess, shutil, zipfile, stat
from html.parser import HTMLParser
from sqlalchemy import select, insert
from backend.app.models.schema import TABLES as T

GRADES={'E12','E34','E56','M','H'}
HOSTS={'www.schoolsafe24.or.kr','www.safetv.go.kr','www.mois.go.kr','www.kdca.go.kr','www.safekorea.go.kr','www.law.go.kr','www.moel.go.kr'}
MAX_BYTES=64*1024*1024
ROOT=Path(__file__).resolve().parents[3]

def digest(x): return sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).digest()
def uid(*parts): return uuid5(NAMESPACE_URL,'skylibrary/task09/'+json.dumps(parts,ensure_ascii=False,separators=(',',':')))
def official_url(url):
    if not isinstance(url,str) or not 9<=len(url)<=2048 or any(ord(c)<33 or ord(c)==127 or c=="\\" for c in url): raise ValueError("unsafe source URL")
    p=urlsplit(url)
    if p.scheme!='https' or p.hostname not in HOSTS or p.username or p.password or p.port not in (None,443) or p.fragment: raise ValueError('unapproved source URL')
    return url

def load_catalog(base=ROOT/'data/candidates'):
    src=json.loads((base/'sources.json').read_text(encoding='utf8')); items=json.loads((base/'contents.json').read_text(encoding='utf8')); emergencies=json.loads((base/'emergency_candidates.json').read_text(encoding='utf8'))
    validate(src,items,emergencies)
    validate_coverage(base,src,items)
    return src,items,emergencies

def validate(src,items,emergencies):
    ids={s['id'] for s in src}
    if len(ids)!=len(src): raise ValueError('duplicate source ID')
    for s in src:
        official_url(s['url'])
        if not s['agency'] or s['rights'] not in ('UNKNOWN','KOGL4') or set(s['grades'])-GRADES: raise ValueError('invalid source')
        for field in ('posted','modified','checked_on'):
            if s[field]: date.fromisoformat(s[field])
    seen=set(ids)
    for x in src+items+emergencies:
        if x['review']!='PENDING_REVIEW' or x['publication']!='UNPUBLISHED': raise ValueError('draft only')
    for x in items+emergencies:
        if x['id'] in seen or not x['source_ids'] or not set(x['source_ids'])<=ids: raise ValueError('duplicate or missing source')
        seen.add(x['id'])
    for x in items:
        if not x['grades'] or set(x['grades'])-GRADES or not 0<=x['area']<=6 or not x['locator']: raise ValueError('invalid mapping')
        if x['kind']=='video':
            official_url(x['playback_url'])
            if x['playback_type']!='external' or x['tracking_supported'] or x['playback_url'] not in {s['url'] for s in src if s['id'] in x['source_ids']}: raise ValueError('unverified video must be external link only')
        elif x['kind']=='quiz':
            if not x['questions']: raise ValueError('empty quiz')
            for q in x['questions']:
                if q['type'] not in ('single','ox','scenario') or not 2<=len(q['choices'])<=10 or len(set(q['choices']))!=len(q['choices']) or not 0<=q['correct']<len(q['choices']) or q['points']<=0 or not q['prompt'] or not q['explanation'] or (q['type']=='ox' and len(q['choices'])!=2): raise ValueError('invalid quiz')
        elif x['kind']=='simulation':
            steps={s['id']:s for s in x['steps']}; entries=[s['id'] for s in steps.values() if s['entry']]
            if len(entries)!=1 or len(steps)!=len(x['steps']): raise ValueError('invalid graph')
            visited=set(); active=set()
            def visit(k):
                if k in active or k not in steps: raise ValueError('cycle or invalid branch')
                if k in visited: return
                active.add(k); s=steps[k]; choices=s['choices']
                if bool(choices)==s['terminal'] or not s['prompt']: raise ValueError('terminal mismatch')
                if len({c['label'] for c in choices})!=len(choices): raise ValueError('duplicate choice')
                for c in choices:
                    if not c['label'] or not c['feedback'] or c['points']<0: raise ValueError('invalid choice')
                    visit(c['next'])
                active.remove(k); visited.add(k)
            visit(entries[0])
            if visited!=set(steps): raise ValueError('unreachable step')
        else: raise ValueError('unsupported kind')
    for x in emergencies:
        if x['runtime_eligible'] or any(x[k] for k in ('immediate_actions','prohibitions','branches')): raise ValueError('no executable emergency candidate')

def validate_coverage(base,src,items):
    with (base/'taxonomy_candidates.csv').open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
    source_ids={a['id'] for a in src}; roots={}
    for r in rows:
        g=r['grade']; a=int(r['area'])
        if g not in GRADES or not 0<=a<=6 or r['source'] not in source_ids or r['status']!='PENDING_REVIEW' or not r['root'] or (r['leaf'] and not r['middle']): raise ValueError('invalid taxonomy candidate')
        if not r['middle']:
            if (g,a) in roots: raise ValueError('duplicate root')
            roots[g,a]=r['root']
    if set(roots)!={(g,a) for g in GRADES for a in range(7)}: raise ValueError('missing major domain coverage')
    for r in rows:
        if roots[r['grade'],int(r['area'])]!=r['root']: raise ValueError('inconsistent root')
    with (base/'coverage.csv').open(encoding='utf-8-sig',newline='') as f: coverage=list(csv.DictReader(f))
    if len(coverage)!=35 or len({(r['grade'],r['area']) for r in coverage})!=35: raise ValueError('bad coverage matrix')
    for r in coverage:
        a=next((a for (g,a),v in roots.items() if g==r['grade'] and v==r['area']),None)
        if a is None or r['official_full_taxonomy']!='NOT_VERIFIED' or r['published']!='0': raise ValueError('invalid coverage status')
        for kind in ('video','quiz','simulation'):
            if int(r[kind+'_candidates'])!=sum(i['kind']==kind and i['area']==a and r['grade'] in i['grades'] for i in items): raise ValueError('coverage count mismatch')

class VisibleHTML(HTMLParser):
    def __init__(self): super().__init__(convert_charrefs=True); self.skip=0; self.parts=[]
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style','noscript','template','iframe'): self.skip+=1
        elif not self.skip and tag in ('p','div','br','li','h1','h2','h3','tr','section'): self.parts.append('\n')
    def handle_endtag(self,tag):
        if tag in ('script','style','noscript','template','iframe') and self.skip: self.skip-=1
        elif not self.skip and tag in ('p','div','li','tr','section'): self.parts.append('\n')
    def handle_data(self,data):
        if not self.skip: self.parts.append(data)

def cleaned(s): return '\n'.join(line.strip() for line in s.replace('\x00','').splitlines() if line.strip())
def extract(path,source,permission):
    """Operator-supplied local original only. Permission tied to exact bytes; no implicit KOGL permission."""
    path=Path(path)
    if not path.is_file() or path.stat().st_size>MAX_BYTES: raise ValueError('invalid file/size')
    raw=path.read_bytes(); h=sha256(raw).hexdigest()
    official_url(source['url'])
    if (permission.get('source_id')!=source['id'] or permission.get('source_url')!=source['url'] or permission.get('sha256')!=h or permission.get('allow_private_extraction') is not True or not str(permission.get('evidence','')).strip() or not str(permission.get('reviewed_by','')).strip()): raise ValueError('exact-file permission evidence required')
    ext=path.suffix.lower(); sections=[]
    if ext=='.pdf':
        from pypdf import PdfReader
        from io import BytesIO
        reader=PdfReader(BytesIO(raw))
        if reader.is_encrypted or len(reader.pages)>2000: raise ValueError('encrypted or oversized PDF')
        for i,page in enumerate(reader.pages,1):
            text=cleaned(page.extract_text() or '')
            if not text: raise ValueError(f'page {i} has no text; visual/OCR review required')
            sections.append({'locator':f'page:{i}','text':text})
    elif ext in ('.html','.htm'):
        parser=VisibleHTML(); parser.feed(raw.decode('utf-8-sig')); sections=[{'locator':'html:visible-text','text':cleaned(''.join(parser.parts))}]
    elif ext=='.hwpx':
        from defusedxml.ElementTree import fromstring
        with zipfile.ZipFile(path) as z:
            infos=z.infolist()
            if len(infos)>2000 or sum(i.file_size for i in infos)>MAX_BYTES or len({i.filename for i in infos})!=len(infos): raise ValueError('unsafe HWPX archive')
            for info in infos:
                name=info.filename
                if name.startswith(('/', '\\')) or '\\' in name or '..' in name.split('/') or info.flag_bits&1 or stat.S_ISLNK(info.external_attr>>16) or (info.file_size>1024*1024 and info.file_size>max(1,info.compress_size)*200): raise ValueError('unsafe HWPX entry')
            for n in sorted((i.filename for i in infos if re.fullmatch(r'Contents/section\d+\.xml',i.filename)),key=lambda x:int(re.search(r'\d+',x)[0])):
                tree=fromstring(z.read(n)); lines=[''.join(t.text or '' for t in el.iter() if t.tag.rsplit('}',1)[-1]=='t') for el in tree.iter() if el.tag.rsplit('}',1)[-1]=='p']; sections.append({'locator':n,'text':cleaned('\n'.join(lines))})
    elif ext=='.hwp':
        exe=shutil.which('hwp5txt')
        if not exe: raise RuntimeError('hwp5txt unavailable; obtain authorized PDF/HWPX or install converter')
        r=subprocess.run([exe,str(path.resolve())],capture_output=True,timeout=60,check=True); sections=[{'locator':'hwp:document (page mapping pending)','text':cleaned(r.stdout.decode('utf-8'))}]
    else: raise ValueError('unsupported input; manually extract authorized ZIP in isolated environment')
    if not sections or any(not x['text'] for x in sections): raise ValueError('empty extraction')
    if sum(len(x['text'].encode('utf8')) for x in sections)>MAX_BYTES: raise ValueError('oversized extraction')
    return {'source_id':source['id'],'source_url':source['url'],'file_sha256':h,'media_type':{'.pdf':'application/pdf','.html':'text/html','.htm':'text/html','.hwp':'application/x-hwp','.hwpx':'application/hwp+zip'}[ext],'extractor_version':'task09-v1','sections':sections,'review':'PENDING_REVIEW','publication':'UNPUBLISHED','rights_evidence':permission['evidence'],'reviewed_by':permission['reviewed_by']}

def _ensure(s,table,key,values):
    t=T[table]; old=s.execute(select(t).filter_by(**key)).mappings().one_or_none()
    if old is None: s.execute(insert(t).values(**values)); return True
    # Do not mutate or silently replace pre-existing draft or approved records.
    for k,v in values.items():
        if old[k]!=v: raise ValueError(f'existing {table} differs; version/review required')
    return False

def register_drafts(s,src,items,emergencies):
    validate(src,items,emergencies)
    source_ids={}; grouped={}
    for a in src: grouped.setdefault((a['agency'],a['url']),[]).append(a)
    for (agency,url),group in grouped.items():
        sid=uid('source',agency,url); first=group[0]
        values=dict(id=sid,agency=agency,canonical_url=url,title=first['title'] if len(group)==1 else '학교안전교육 7대 표준안 학년별 교육자료집',published_on=date.fromisoformat(first['posted']) if first['posted'] else None,license_note='; '.join(sorted({a['rights']+': '+a['rights_note'] for a in group})),source_status='candidate')
        _ensure(s,'content_sources',{'id':sid},values)
        for a in group: source_ids[a['id']]=sid
    new=0
    for x in items:
        cid=uid('content',x['id']); vid=uid('version',x['id'],1); kind=x['kind']
        _ensure(s,'contents',{'id':cid},dict(id=cid,kind=kind))
        body=digest({'item':x,'sources':[a for a in src if a['id'] in x['source_ids']]})
        new+=_ensure(s,'content_versions',{'id':vid},dict(id=vid,content_id=cid,kind=kind,version_no=1,title=x['title'],body_hash=body,sealed_at=None))
        for sid in {source_ids[i] for i in x['source_ids']}:
            mid=uid('source-map',str(vid),str(sid),x['locator']); _ensure(s,'content_version_sources',{'id':mid},dict(id=mid,version_id=vid,source_id=sid,locator=x['locator']))
        for g in x['grades']:
            _ensure(s,'content_grade_mappings',{'version_id':vid,'grade_code':g},dict(version_id=vid,grade_code=g))
        if kind=='video': _ensure(s,'education_videos',{'id':vid},dict(id=vid,kind=kind,playback_type='external',playback_url=x['playback_url'],tracking_supported=False))
        elif kind=='quiz':
            _ensure(s,'quizzes',{'id':vid},dict(id=vid,kind=kind))
            for i,q in enumerate(x['questions'],1):
                qid=uid(str(vid),'question',i); _ensure(s,'quiz_questions',{'id':qid},dict(id=qid,quiz_version_id=vid,ordinal=i,question_type=q['type'],prompt=q['prompt'],explanation=q['explanation'],points=q['points']))
                for j,label in enumerate(q['choices']):
                    k=uid(str(qid),'choice',j); _ensure(s,'quiz_choices',{'id':k},dict(id=k,question_id=qid,ordinal=j+1,label=label,is_correct=j==q['correct']))
        elif kind=='simulation':
            _ensure(s,'simulation_scenarios',{'id':vid},dict(id=vid,kind=kind,mode='choice',difficulty='draft'))
            for i,st in enumerate(x['steps'],1):
                k=uid(str(vid),'step',st['id']); _ensure(s,'simulation_steps',{'id':k},dict(id=k,scenario_version_id=vid,ordinal=i,prompt=st['prompt'],is_entry=st['entry'],is_terminal=st['terminal']))
            for st in x['steps']:
                for j,c in enumerate(st['choices']):
                    k=uid(str(vid),st['id'],'choice',j); _ensure(s,'simulation_choices',{'id':k},dict(id=k,scenario_version_id=vid,step_id=uid(str(vid),'step',st['id']),label=c['label'],feedback=c['feedback'],points=c['points'],next_step_id=uid(str(vid),'step',c['next'])))
    return {'source_records':len(grouped),'new_draft_versions':new,'draft_items':len(items),'emergency_queue_only':len(emergencies),'published':0}

# RAG import intentionally distinct from chunking/indexing. No source approval or public index writes.
def register_document(s,source,prepared,raw_path):
    if prepared['source_id']!=source['id'] or prepared['source_url']!=source['url'] or prepared['review']!='PENDING_REVIEW' or prepared['publication']!='UNPUBLISHED' or not prepared['sections']: raise ValueError('invalid private extraction')
    path=Path(raw_path).resolve(); root=(ROOT/'data/raw').resolve()
    if not path.is_relative_to(root) or path.stat().st_size>MAX_BYTES or sha256(path.read_bytes()).hexdigest()!=prepared['file_sha256']: raise ValueError('raw original missing or changed')
    sid=uid('source',source['agency'],source['url']); row=s.execute(select(T['content_sources']).where(T['content_sources'].c.id==sid)).mappings().one_or_none()
    if not row or row['source_status']!='candidate': raise ValueError('register candidate source first')
    cid=uid('rag',source['id'],prepared['file_sha256']); vid=uid(str(cid),'version',1)
    _ensure(s,'contents',{'id':cid},dict(id=cid,kind='rag_document'))
    _ensure(s,'content_versions',{'id':vid},dict(id=vid,content_id=cid,kind='rag_document',version_no=1,title=source['title'],body_hash=digest(prepared),sealed_at=None))
    _ensure(s,'rag_documents',{'id':vid},dict(id=vid,kind='rag_document',object_uri=str(path.relative_to(ROOT)),file_sha256=bytes.fromhex(prepared['file_sha256']),media_type=prepared['media_type'],extractor_version=prepared['extractor_version'],extraction_status='pending'))
    loc='private extraction; source sections pending review'; mid=uid(str(vid),str(sid),loc)
    _ensure(s,'content_version_sources',{'id':mid},dict(id=mid,version_id=vid,source_id=sid,locator=loc))
    for grade in source['grades']: _ensure(s,'content_grade_mappings',{'version_id':vid,'grade_code':grade},dict(version_id=vid,grade_code=grade))
    return str(vid)

REVIEW_FIELDS=('source_identity','freshness','usage_permission','grade_fit','taxonomy_fit','factual_accuracy','safety','accessibility')
def review_packet(item,record):
    """Private pre-review, NOT expert approval; checks bound to current exact candidate hash."""
    if record.get('candidate_id')!=item['id'] or record.get('candidate_sha256')!=digest(item).hex(): raise ValueError('candidate version mismatch')
    if not str(record.get('reviewer','')).strip() or not str(record.get('evidence','')).strip(): raise ValueError('reviewer and evidence required')
    date.fromisoformat(record['reviewed_on'])
    checks=record.get('checks',{})
    if item.get('kind')=='video': fields=(*REVIEW_FIELDS,'full_playback','media_permission')
    elif 'runtime_eligible' in item: fields=(*REVIEW_FIELDS,'expert_protocol','branches','prohibitions')
    else: fields=REVIEW_FIELDS
    if set(checks)!=set(fields) or any(v not in ('PASS','FAIL','UNKNOWN') for v in checks.values()): raise ValueError('incomplete review checks')
    decision='REJECT_CANDIDATE' if 'FAIL' in checks.values() else 'HOLD' if 'UNKNOWN' in checks.values() or 'runtime_eligible' in item else 'READY_FOR_INDEPENDENT_REVIEW'
    return {**record,'decision':decision,'publication':'UNPUBLISHED','authoritative_approval':False}
