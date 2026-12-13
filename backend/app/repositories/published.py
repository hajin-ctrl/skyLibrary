"""Read-only access to the approved publication view; no public endpoint yet."""
from sqlalchemy import text

class PublishedRepository:
    def __init__(self, session): self.session = session
    def resolve(self, content_id, kind):
        # Explicit projection; bound values only. Publication may change during request;
        # callers must recheck before writes / final release.
        return self.session.execute(text('SELECT version_id, content_id, kind, title, publication_id, published_at, expires_at FROM skylibrary.published_content WHERE content_id=:content_id AND kind=:kind'),{'content_id':content_id,'kind':kind}).mappings().one_or_none()
