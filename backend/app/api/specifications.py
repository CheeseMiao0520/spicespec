from fastapi import HTTPException
from sqlalchemy import select
from ..models import Spec, Product, Change
from ..schemas import Clone, Edit
from ..services.state_machine import (
    get,
    clone,
    edit,
    lock_spec,
    submit,
    comparison,
    reconcile,
    require,
    change,
)
from ..services.activation import run
from .shared import router, DB, Actor


def ensure_request(db, s):
    if s.status == "DRAFT" and not change(db, s):
        base = db.scalar(
            select(Spec).filter_by(product_id=s.product_id, status="ACTIVE")
        )
        db.add(
            Change(
                product_id=s.product_id,
                from_spec_id=base.id,
                to_spec_id=s.id,
                reason="Review draft",
                status="DRAFT",
                requested_by=s.created_by,
            )
        )
        db.flush()


@router.post("/products/{id}/specifications", status_code=201)
def create(id: int, p: Clone, db: DB, user: Actor):
    return clone(db, id, p, user)


@router.patch("/specifications/{id}")
def update(id: int, p: Edit, db: DB, user: Actor):
    s = lock_spec(db, id)
    ensure_request(db, s)
    edit(db, s, p, user)
    return s


@router.post("/specifications/{id}/submit")
def send(id: int, db: DB, user: Actor):
    s = lock_spec(db, id)
    ensure_request(db, s)
    submit(db, s, user)
    return s


@router.post("/specifications/{id}/validate")
def validate(id: int, db: DB, user: Actor):
    s = lock_spec(db, id)
    require(s.status not in ["SUPERSEDED", "REJECTED"])
    ensure_request(db, s)
    blocked, diff = reconcile(db, s, user)
    return dict(blocked=blocked, diff=diff)


@router.get("/specifications/{id}/diff")
def compare(id: int, db: DB, against: int | None = None):
    s = get(db, Spec, id)
    c = change(db, s)
    base = (
        get(db, Spec, against)
        if against
        else db.get(Spec, c.from_spec_id)
        if c
        else db.scalar(select(Spec).filter_by(product_id=s.product_id, status="ACTIVE"))
    )
    if base.product_id != s.product_id:
        raise HTTPException(422, "Choose versions of the same product")
    errors, rows = comparison(db, s, base=base)
    return dict(
        product=get(db, Product, s.product_id),
        spec=s,
        base=base,
        request=c,
        diff=rows,
        issues=errors,
    )


@router.post("/admin/run-activation-check")
def activate(db: DB, user: Actor):
    return run(db, user)
