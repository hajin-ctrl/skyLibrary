"""Private content intake checks. Metadata is not source text or approval.
Operator attestations are checked for completeness and integrity, not authenticity.
No network, publication, expert approval, or model execution in this module.
"""
from datetime import date, datetime, timezone
from hashlib import sha256
from pathlib import Path
from uuid import UUID
import csv, json, re
from . import pipeline as p

CATALOG = p.ROOT / 'data/candidates/task22'
AUDIT = p.ROOT / 'docs/content/task22'
SCOPES = ('private_extraction', 'online_display', 'offline_distribution', 'rag_use', 'adaptation', 'video_embed')


def csv_rows(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def new_catalog(base=CATALOG):
    src = json.loads((base/'sources.json').read_text(encoding='utf8'))
    items = json.loads((base/'contents.json').read_text(encoding='utf8'))
    p.validate(src, items, [])
    if any(x['kind'] != 'video' for x in items):
        raise ValueError('TASK22 additions are external video candidates only')
    return src, items, []


def validate_audit(base=AUDIT, catalog=CATALOG):
    old_src, old_items, old_em = p.load_catalog()
    src, items, _ = new_catalog(catalog)
    p.validate(old_src+src, old_items+items, old_em)
    rows=csv_rows(base/'SOURCE_AUDIT_TASK22.csv')
    ids={r['source_id'] for r in rows}
    if len(ids)!=len(rows) or not {x['id'] for x in old_src+src}<=ids:
        raise ValueError('source audit mismatch')
    if any(r['raw_sha256'] or r['expert_approval']!='NONE' or r['publication']!='UNPUBLISHED' or any(r[k]!='UNCONFIRMED' for k in SCOPES) for r in rows):
        raise ValueError('metadata package cannot claim evidence or approval')
    rights=csv_rows(base/'RIGHTS_REVIEW_TASK22.csv')
    byid={r['source_id']:r for r in rows}
    if len(rights)!=len(rows) or {r['source_id'] for r in rights}!=ids or any(any(v!=byid[r['source_id']][k] for k,v in r.items()) for r in rights):
        raise ValueError('rights audit mismatch')
    pairs={(g,a) for g in p.GRADES for a in range(7)}
    tax=csv_rows(base/'GRADE_TAXONOMY_TASK22.csv'); cov=csv_rows(base/'COVERAGE_TASK22.csv')
    for group in (tax,cov):
        if len(group)!=35 or {(r['grade'],int(r['area'])) for r in group}!=pairs: raise ValueError('incomplete grade matrix')
    if any(r['middle'] or r['leaf'] or r['original_sha256'] or r['original_locator'] or r['status']!='MIDDLE_LEAF_NOT_VERIFIED' or r['expert_review']!='NONE' or r['source_id'] not in ids for r in tax):
        raise ValueError('unverified taxonomy must not be promoted')
    for r in cov:
        if r['original_verified']!='0' or r['approved']!='0': raise ValueError('unverified coverage')
        for k in ('video','quiz','simulation'):
            if int(r[k])!=sum(x['kind']==k and x['area']==int(r['area']) and r['grade'] in x['grades'] for x in old_items+items): raise ValueError('coverage count mismatch')
    videos=csv_rows(base/'VIDEO_VERIFICATION_TASK22.csv')
    vm={x['id']:x for x in old_items+items if x['kind']=='video'}
    if len(videos)!=len(vm) or {v['candidate_id'] for v in videos}!=set(vm): raise ValueError('video audit mismatch')
    for r in videos:
        x=vm[r['candidate_id']]
        if r['source_id'] not in x['source_ids'] or r['official_page']!=x['playback_url'] or r['playback_verified']!='NO' or r['raw_sha256'] or r['expert_review']!='NONE' or r['publication']!='UNPUBLISHED': raise ValueError('video not verified')
        if r['direct_embed_reference'] and (not re.fullmatch(r'https://www\.youtube\.com/embed/[A-Za-z0-9_-]{11}\?autoplay=1&mute=1',r['direct_embed_reference']) or r['link_check']!='EMBED_LINK_OBSERVED_ACCESS_FAILED'):
            raise ValueError('embed reference not verified')
    q=json.loads((base/'CONTENT_REVIEW_QUEUE.json').read_text(encoding='utf8'))
    em=json.loads((base/'EMERGENCY_REVIEW_QUEUE.json').read_text(encoding='utf8'))
    if any(r['publication']!='UNPUBLISHED' or r['review']!='PENDING_REVIEW' or not set(r['source_ids'])<=ids for r in q+em): raise ValueError('review queue not private')
    if any(r['original_locator'] is not None or r['verified_answer_or_steps'] is not None for r in q): raise ValueError('no verified original')
    if {r['id'] for r in em}!={x['id'] for x in old_em} or any(r['runtime_eligible'] or r['immediate_actions'] or r['prohibitions'] or r['branches'] or r['required_reporting'] is not None or r['expert_evidence'] is not None for r in em): raise ValueError('no executable emergency candidates')
    status=json.loads((base/'EXPERT_EVALUATION_STATUS_TASK22.json').read_text(encoding='utf8'))
    if status['status']!='NOT_RUN' or status['education']['case_count']!=0 or status['education']['hit_at_5'] is not None or status['emergency']['case_count']!=0 or status['emergency']['dangerous_action_count'] is not None or status['emergency']['required_call_omission_count'] is not None or status['approved_publications']!=0 or status['release_decision']!='NO_GO': raise ValueError('unmeasured evaluation must be null')
    return {'source_audit_rows':len(rows),'new_video_candidates':len(items),'video_candidates':len(videos),'embed_reference_count':sum(bool(r['direct_embed_reference']) for r in videos),'grade_area_listing_count':len(tax),'grade_area_with_video':sum(int(r['video'])>0 for r in cov),'grade_area_with_any_candidate':sum(sum(int(r[k]) for k in ('video','quiz','simulation'))>0 for r in cov),'content_review_rows':len(q),'emergency_review_rows':len(em),'approved':0,'publication':'UNPUBLISHED'}


def local_file(path, root, max_bytes):
    root=Path(root).resolve(); candidate=Path(path)
    if not candidate.is_absolute(): candidate=Path.cwd()/candidate
    if not candidate.is_relative_to(root) or any(part.is_symlink() for part in (candidate,*candidate.parents) if part.is_relative_to(root)): raise ValueError('symlink or outside path not allowed')
    if ".." in candidate.parts: raise ValueError('parent path not allowed')
    candidate=candidate.resolve(strict=True)
    if not candidate.is_relative_to(root) or not candidate.is_file() or not 0<candidate.stat().st_size<=max_bytes:
        raise ValueError('private bounded file required')
    return candidate


def sha_file(path):
    h=sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()


def verify_receipt(source, original, record, *, root, today=None, required=()):
    """Shared byte/scope verification. No extraction or model call. Human evidence only."""
    today=today or datetime.now(timezone.utc).date(); raw=Path(root)/'data/raw'
    if not isinstance(record,dict): raise ValueError('permission record required')
    path=local_file(original,raw,p.MAX_BYTES)
    if record.get('source_id')!=source['id'] or record.get('source_url')!=source['url'] or record.get('sha256')!=sha_file(path): raise ValueError('source/sha mismatch')
    scope=record.get('scope_permissions')
    if not isinstance(scope,dict) or set(scope)!=set(SCOPES) or any(v not in ('ALLOWED','DENIED','UNKNOWN') for v in scope.values()) or any(scope.get(k)!='ALLOWED' for k in required): raise ValueError('explicit required scopes missing')
    if not all(isinstance(record.get(k),str) and record[k].strip() for k in ('evidence','reviewed_by','prepared_by','evidence_file','evidence_sha256','reviewed_on','expires_on')) or record['reviewed_by'].strip()==record['prepared_by'].strip(): raise ValueError('separate reviewer and evidence required')
    if not date.fromisoformat(record['reviewed_on'])<=today<date.fromisoformat(record['expires_on']): raise ValueError('permission expired or future')
    ev=local_file(record['evidence_file'],raw,4*1024*1024)
    if ev==path or sha_file(ev)!=record['evidence_sha256']: raise ValueError('permission evidence digest mismatch')
    return path,ev


def intake(source, original, record, *, root, today=None):
    """Verify local bytes and explicit scope declarations before extraction."""
    if record.get('allow_private_extraction') is not True: raise ValueError('explicit extraction scope required')
    path,ev=verify_receipt(source,original,record,root=root,today=today,required=('private_extraction',))
    prepared=p.extract(path,source,record)
    if sha_file(path)!=prepared['file_sha256'] or sha_file(ev)!=record['evidence_sha256']: raise ValueError('file changed during extraction')
    return prepared


def stage_preflight(source, prepared, record):
    """Additional human mapping and embedding declarations; still not approval."""
    if record.get('scope_permissions',{}).get('rag_use')!='ALLOWED' or record.get('allow_private_embedding') is not True or record.get('scope')!='education_only' or record.get('contains_emergency_procedures') is not False or not str(record.get('embedding_evidence','')).strip() or not str(record.get('mapping_evidence','')).strip() or record.get('prepared_sha256')!=p.digest(prepared).hex(): raise ValueError('education-only embedding and exact reviewed extraction required')
    mapping=record.get('category_ids_by_grade')
    if not source['grades'] or not isinstance(mapping,dict) or set(mapping)!=set(source['grades']): raise ValueError('grade mapping missing')
    for ids in mapping.values():
        if not isinstance(ids,list) or not 1<=len(ids)<=100 or len({UUID(i) for i in ids})!=len(ids): raise ValueError('invalid mapping')
    return {'source_id':source['id'],'prepared_sha256':p.digest(prepared).hex(),'sections':len(prepared['sections']),'status':'LOCAL_PRECHECK_ONLY','publication':'UNPUBLISHED','model_called':False,'database_written':False}


def receipt_digest(record):
    """Bind immutable rights to an index; exclude local path and catalog-vs-DB source ID.
    Exact source URL, bytes, evidence bytes, actors, scopes and expiry remain bound.
    """
    keys=('source_url','sha256','evidence','reviewed_by','prepared_by','evidence_sha256','reviewed_on','expires_on','scope_permissions')
    return p.digest({k:record[k] for k in keys}).hex()
