"""Extra emergency gate. Attestation is a human review record, not automatic certification."""
import json
from sqlalchemy import select
from backend.app.core.auth_crypto import now
from backend.app.models.schema import TABLES as T
from backend.app.repositories.learning import LearningRepository

CHECKS={'source_identity','freshness','usage_permission','grade_fit','taxonomy_fit','factual_accuracy','safety','accessibility','expert_protocol','branches','prohibitions'}

def validate_attestation(note,body_hash,source_ids):
    x=json.loads(note)
    if not isinstance(x,dict) or x.get('schema')!='emergency-review-v1' or x.get('protocol_sha256')!=body_hash or set(x.get('checks',{}))!=CHECKS or any(v!='PASS' for v in x['checks'].values()): raise ValueError('review evidence required')
    for k in ('expert_credential_ref','review_evidence_ref'):
        if not isinstance(x.get(k),str) or not x[k].strip():raise ValueError('review evidence required')
    rights=x.get('source_rights')
    if not isinstance(rights,dict) or set(rights)!=set(source_ids):raise ValueError('source rights required')
    for r in rights.values():
        if not isinstance(r,dict) or r.get('online_guidance') is not True or r.get('offline_distribution') is not True or not isinstance(r.get('evidence_ref'),str) or not r['evidence_ref'].strip():raise ValueError('rights required')

def approval_expiry(s,vid):
    repo=LearningRepository(s);repo.resolve('emergency',version_id=vid)
    V,P,R,S,VS,C=(T[k] for k in ('content_versions','content_publications','content_reviews','content_sources','content_version_sources','contents'))
    row=repo.one(select(V.c.body_hash,V.c.created_by,C.c.created_by.label('content_author'),P.c.expires_at,P.c.published_by,R.c.reviewer_id,R.c.review_note).select_from(V.join(C,C.c.id==V.c.content_id).join(P,P.c.version_id==V.c.id).join(R,R.c.id==P.c.review_id)).where(V.c.id==vid,P.c.revoked_at.is_(None)))
    if not row or not row['expires_at'] or row['expires_at']<=now() or not row['reviewer_id'] or not row['published_by'] or not row['created_by'] or not row['content_author'] or row['reviewer_id'] in (row['created_by'],row['content_author']) or row['published_by'] in (row['reviewer_id'],row['created_by'],row['content_author']):raise ValueError('independent expiring approval required')
    sources=repo.rows(select(S.c.id,S.c.canonical_url,S.c.license_note,VS.c.locator).select_from(VS.join(S,VS.c.source_id==S.c.id)).where(VS.c.version_id==vid))
    if not sources or any(not x['license_note'] or not x['locator'] for x in sources):raise ValueError('source evidence required')
    validate_attestation(row['review_note'],bytes(row['body_hash']).hex(),[str(x['id']) for x in sources])
    # Online use and bundle reconstruction must also recheck the source proof bytes.
    # An already-offline device cannot see a new revocation until reconnection/expiry.
    from backend.app.models.admin_runtime import source_evidence
    from backend.app.services.admin_content import stored_scope,raw_path,ROOT
    from backend.app.content.task22 import verify_receipt
    for source in {x['id']:x for x in sources}.values():
        ev=repo.one(select(source_evidence).where(source_evidence.c.source_id==source['id']))
        if not ev or not ev['verified_by'] or ev['expires_at']<row['expires_at'] or ev['expires_at']<=now():raise ValueError('source approval expired')
        rec=stored_scope(ev)
        if rec['sha256']!=bytes(ev['original_sha256']).hex() or rec['reviewed_by']!=str(ev['verified_by']):raise ValueError('source approval changed')
        verify_receipt({'id':str(source['id']),'url':source['canonical_url']},raw_path(ev['original_path']),rec,root=ROOT,required=('online_display','offline_distribution','adaptation'))
    return row['expires_at']
