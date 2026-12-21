from sqlalchemy import select
from ..models import Audit
from .shared import router, DB


@router.get("/audit-log")
def events(db: DB, entity_type: str = "", entity_id: int | None = None):
    q = select(Audit).order_by(Audit.changed_at.desc(), Audit.id.desc())
    if entity_type:
        q = q.where(Audit.entity_type == entity_type)
    if entity_id:
        q = q.where(Audit.entity_id == entity_id)
    return db.scalars(q).all()
