from sqlalchemy import select
from fastapi.responses import JSONResponse
from fastapi import Body
from typing import Literal
from ..models import Product, Spec, Change
from ..schemas import Decision
from ..services.state_machine import decide
from .shared import router, DB, Actor, asdict


@router.get("/change-requests")
def queue(db: DB):
    q = (
        select(Spec, Product, Change)
        .join(Product, Spec.product_id == Product.id)
        .outerjoin(Change, Change.to_spec_id == Spec.id)
        .where((Change.id != None) | (Spec.status == "DRAFT"))
        .order_by(Spec.updated_at.desc())
    )
    return [
        {
            **asdict(s),
            "sku": p.sku,
            "name": p.name,
            "change_id": c.id if c else None,
            "reason": c.reason if c else "Review draft",
        }
        for s, p, c in db.execute(q)
    ]


@router.post("/change-requests/{id}/{action}")
def decision(
    id: int,
    action: Literal["approve", "request-changes", "reject"],
    db: DB,
    user: Actor,
    p: Decision = Body(default=Decision()),
):
    s, blocked = decide(db, id, action, user, p.comment)
    if blocked:
        return JSONResponse(
            {"detail": "Approval blocked. Resolve the new findings and resubmit."},
            status_code=409,
        )
    return s
