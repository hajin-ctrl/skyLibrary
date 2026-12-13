"""Private typed job requests; no private signing keys or user location data."""
from alembic import op
revision='0005_admin_runtime'
down_revision='0004_learning_runtime'
branch_labels=None
depends_on=None
def upgrade():
    op.execute('CREATE TABLE skylibrary.admin_job_requests (job_id uuid PRIMARY KEY REFERENCES skylibrary.jobs(id) ON DELETE CASCADE, payload jsonb NOT NULL)')
    op.execute('CREATE TABLE skylibrary.admin_source_evidence (source_id uuid PRIMARY KEY REFERENCES skylibrary.content_sources(id) ON DELETE RESTRICT, verified_by uuid REFERENCES skylibrary.users(id) ON DELETE SET NULL, original_sha256 bytea NOT NULL CHECK(octet_length(original_sha256)=32), original_path text NOT NULL, permission_ref text NOT NULL, review_ref text NOT NULL, expires_at timestamptz NOT NULL)')
    # Preserve the frozen view contract but strengthen eligibility in the actual database.
    op.execute("""CREATE OR REPLACE VIEW skylibrary.published_content AS
    SELECT v.id AS version_id, v.content_id, v.kind, v.title, p.id AS publication_id, p.published_at, p.expires_at
    FROM skylibrary.content_publications p JOIN skylibrary.content_versions v ON v.id=p.version_id
    JOIN skylibrary.content_reviews r ON r.id=p.review_id JOIN skylibrary.contents c ON c.id=v.content_id
    WHERE p.revoked_at IS NULL AND p.published_at<=now() AND p.expires_at>now()
      AND c.archived_at IS NULL AND v.sealed_at IS NOT NULL AND r.reviewed_hash=v.body_hash AND r.decision='approved'
      AND v.created_by IS NOT NULL AND c.created_by IS NOT NULL AND r.reviewer_id IS NOT NULL AND p.published_by IS NOT NULL
      AND r.reviewer_id<>v.created_by AND r.reviewer_id<>c.created_by AND p.published_by<>v.created_by AND p.published_by<>c.created_by AND p.published_by<>r.reviewer_id
      AND NOT EXISTS (SELECT 1 FROM skylibrary.content_reviews nr WHERE nr.version_id=v.id AND (nr.created_at,nr.id)>(r.created_at,r.id))
      AND EXISTS (SELECT 1 FROM skylibrary.content_version_sources s WHERE s.version_id=v.id)
      AND NOT EXISTS (SELECT 1 FROM skylibrary.content_version_sources s JOIN skylibrary.content_sources cs ON cs.id=s.source_id
       LEFT JOIN skylibrary.admin_source_evidence e ON e.source_id=cs.id WHERE s.version_id=v.id AND (cs.source_status<>'verified' OR cs.fetched_at IS NULL OR e.source_id IS NULL OR e.verified_by IS NULL OR e.expires_at<=now() OR e.expires_at<p.expires_at))
    """)
def downgrade():
    raise RuntimeError('Restore verified backup; destructive downgrade disabled.')
