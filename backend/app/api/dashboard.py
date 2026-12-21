from collections import Counter
from sqlalchemy import select
from ..models import Spec, Site, Doc, Audit, today
from ..services.validation import doc_status
from .shared import router, DB
from .change_requests import queue


@router.get("/dashboard/summary")
def summary(db: DB):
    specs = Counter(db.scalars(select(Spec.status)))
    docs = Counter(doc_status(d) for d in db.scalars(select(Doc)))
    return dict(
        products=specs["ACTIVE"],
        pending=specs["IN_REVIEW"],
        blocking=specs["VALIDATION_FAILED"] + specs["ACTIVATION_BLOCKED"],
        expired=docs["EXPIRED"],
        specs=specs,
        docs=docs,
        today=today(),
        sites=db.scalars(select(Site.code).order_by(Site.id)).all(),
        recent=db.scalars(
            select(Audit).order_by(Audit.changed_at.desc(), Audit.id.desc()).limit(5)
        ).all(),
        queue=queue(db),
    )
