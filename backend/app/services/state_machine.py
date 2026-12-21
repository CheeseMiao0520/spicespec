from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from sqlalchemy import select, delete
from ..models import (
    Spec,
    Product,
    Change,
    Finding,
    Approval,
    Audit,
    Value,
    SpecSite,
    now,
    today,
)
from .diff import values, store, rows
from .validation import check

TRANSITIONS = {
    "DRAFT": {"SUBMITTED"},
    "SUBMITTED": {"VALIDATION_FAILED", "IN_REVIEW"},
    "VALIDATION_FAILED": {"DRAFT"},
    "CHANGES_REQUESTED": {"DRAFT"},
    "IN_REVIEW": {"APPROVED_SCHEDULED", "ACTIVE", "CHANGES_REQUESTED", "REJECTED"},
    "APPROVED_SCHEDULED": {"ACTIVE", "ACTIVATION_BLOCKED"},
    "ACTIVATION_BLOCKED": {"APPROVED_SCHEDULED", "REJECTED"},
    "ACTIVE": {"SUPERSEDED"},
}
EDITABLE = {"DRAFT", "CHANGES_REQUESTED", "VALIDATION_FAILED"}


def require(condition, msg="This version is no longer eligible for that action."):
    if not condition:
        raise HTTPException(409, msg)


def get(db, cls, id):
    obj = db.get(cls, id)
    if not obj:
        raise HTTPException(404, "Record not found")
    return obj


def lock_spec(db, sid):
    # All writers lock the same parent first, including competing revisions.
    pid = db.scalar(select(Spec.product_id).filter_by(id=sid))
    if pid is None:
        raise HTTPException(404, "Specification not found")
    db.scalar(select(Product).filter_by(id=pid).with_for_update())
    return db.scalar(
        select(Spec)
        .filter_by(id=sid)
        .with_for_update()
        .execution_options(populate_existing=True)
    )


def audit(db, entity, id, action, user, before, after):
    db.add(
        Audit(
            entity_type=entity,
            entity_id=id,
            action=action,
            changed_by=user,
            before_json=jsonable_encoder(before),
            after_json=jsonable_encoder(after),
        )
    )


def change(db, s):
    return db.scalar(
        select(Change)
        .filter_by(to_spec_id=s.id)
        .execution_options(populate_existing=True)
    )


def snapshot(db, s):
    return dict(
        sku=db.get(Product, s.product_id).sku,
        version=s.version,
        status=s.status,
        effective_date=s.effective_date,
        approved_by=s.approved_by,
        approved_at=s.approved_at,
        superseded_by_id=s.superseded_by_id,
        values=values(db, s),
    )


def move(db, s, target, user, extra=None):
    require(target in TRANSITIONS.get(s.status, set()))
    before = snapshot(db, s)
    s.status = target
    s.updated_at = now()
    c = change(db, s)
    if c:
        c.status = target
    if target in ("APPROVED_SCHEDULED", "ACTIVE") and not s.approved_at:
        s.approved_by = user
        s.approved_at = now()
    if target == "SUPERSEDED":
        s.superseded_by_id = extra["successor"]
    db.flush()
    audit(
        db,
        "specification",
        s.id,
        target,
        user,
        before,
        {
            **snapshot(db, s),
            "reason": c.reason if c else "Replaced by approved revision",
            **(extra or {}),
        },
    )


def comparison(db, s, lock=False, base=None):
    c = change(db, s)
    base = base or (db.get(Spec, c.from_spec_id) if c else None)
    old = values(db, base) if base else {}
    new = values(db, s)
    issues = check(db, s, new, base, old, lock)
    return issues, rows(old, new, issues)


def reconcile(db, s, user):
    issues, diff = comparison(db, s, True)
    for f in db.scalars(select(Finding).filter_by(spec_id=s.id, status="open")):
        f.status = "resolved"
        f.resolved_at = now()
    for item in issues:
        db.add(Finding(spec_id=s.id, status="open", **item))
    audit(
        db,
        "specification",
        s.id,
        "VALIDATED",
        user,
        None,
        dict(
            sku=db.get(Product, s.product_id).sku,
            version=s.version,
            diff=diff,
            findings=issues,
        ),
    )
    return any(i["severity"] == "blocking" for i in issues), diff


def clone(db, pid, p, user):
    base = lock_spec(db, p.from_spec_id)
    require(
        base.product_id == pid and base.status == "ACTIVE",
        "Choose the current active specification.",
    )
    vs = db.scalars(select(Spec.version).filter_by(product_id=pid)).all()
    v = p.version or str(max(int(x.split(".")[0]) for x in vs) + 1) + ".0"
    require(v not in vs, "Duplicate version")
    s = Spec(
        product_id=pid,
        version=v,
        status="DRAFT",
        effective_date=p.effective_date,
        created_by=user,
    )
    db.add(s)
    db.flush()
    store(db, s, values(db, base))
    db.add(
        Change(
            product_id=pid,
            from_spec_id=base.id,
            to_spec_id=s.id,
            reason=p.reason,
            status="DRAFT",
            requested_by=user,
        )
    )
    audit(
        db,
        "specification",
        s.id,
        "CLONED",
        user,
        snapshot(db, base),
        {**snapshot(db, s), "reason": p.reason},
    )
    return s


def edit(db, s, p, user):
    require(s.status in EDITABLE)
    require(
        s.updated_at.isoformat().replace("+00:00", "Z")
        == p.updated_at.replace("+00:00", "Z"),
        "Someone else edited this version. Reload first.",
    )
    before = snapshot(db, s)
    c = change(db, s)
    before["reason"] = c.reason
    if s.status != "DRAFT":
        move(db, s, "DRAFT", user)
    data = p.model_dump(exclude={"effective_date", "reason", "updated_at"})
    for key in ["ingredients", "allergens"]:
        if data[key] is not None:
            data[key] = [x for x in data[key] if x]
    data["site_parameters"] = before["values"]["site_parameters"]
    data["process_params_json"] = before["values"]["process_params_json"]
    db.execute(delete(Value).filter_by(spec_id=s.id))
    db.execute(delete(SpecSite).filter_by(spec_id=s.id))
    store(db, s, data)
    s.effective_date = p.effective_date
    s.updated_at = now()
    c.reason = p.reason
    audit(
        db,
        "specification",
        s.id,
        "EDITED",
        user,
        before,
        {**snapshot(db, s), "reason": p.reason},
    )
    reconcile(db, s, user)


def submit(db, s, user):
    move(db, s, "SUBMITTED", user)
    blocked, diff = reconcile(db, s, user)
    move(db, s, "VALIDATION_FAILED" if blocked else "IN_REVIEW", user, dict(diff=diff))


def activate(db, s, user, diff):
    old = db.scalar(
        select(Spec)
        .filter_by(product_id=s.product_id, status="ACTIVE")
        .with_for_update()
    )
    require(old and old.id == change(db, s).from_spec_id, "Base version changed.")
    move(db, old, "SUPERSEDED", user, dict(successor=s.id))
    move(db, s, "ACTIVE", user, dict(diff=diff))


def decide(db, cid, action, user, comment):
    sid = get(db, Change, cid).to_spec_id
    s = lock_spec(db, sid)
    require(
        s.status == "IN_REVIEW"
        or (s.status == "ACTIVATION_BLOCKED" and action == "reject")
    )
    if action == "approve":
        blocked, diff = reconcile(db, s, user)
        if blocked:
            move(
                db,
                s,
                "CHANGES_REQUESTED",
                user,
                dict(diff=diff, reason="Approval blocked after revalidation"),
            )
            return s, True
        if s.effective_date > today():
            move(db, s, "APPROVED_SCHEDULED", user, dict(diff=diff))
        else:
            activate(db, s, user, diff)
    else:
        move(
            db,
            s,
            "REJECTED" if action == "reject" else "CHANGES_REQUESTED",
            user,
            dict(comment=comment),
        )
    a = Approval(
        change_request_id=cid,
        approver_role="QA reviewer",
        decision=action,
        comment=comment,
    )
    db.add(a)
    db.flush()
    audit(
        db,
        "approval",
        a.id,
        action.upper().replace("-", "_"),
        user,
        dict(change_request=cid),
        {
            **snapshot(db, s),
            "spec_id": s.id,
            "reason": change(db, s).reason,
            "comment": comment,
        },
    )
    return s, False
