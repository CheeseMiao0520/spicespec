from sqlalchemy import select
from ..models import Spec, today
from .state_machine import lock_spec, move, reconcile, activate


def run(db, user="Startup check"):
    due = db.scalars(
        select(Spec.id)
        .where(
            Spec.status.in_(["APPROVED_SCHEDULED", "ACTIVATION_BLOCKED"]),
            Spec.effective_date <= today(),
        )
        .order_by(Spec.product_id, Spec.id)
    ).all()
    result = {"activated": 0, "blocked": 0}
    for sid in due:
        s = lock_spec(db, sid)
        if s.status not in ("APPROVED_SCHEDULED", "ACTIVATION_BLOCKED"):
            continue
        blocked, diff = reconcile(db, s, user)
        if blocked:
            if s.status == "APPROVED_SCHEDULED":
                move(db, s, "ACTIVATION_BLOCKED", user, dict(diff=diff))
            result["blocked"] += 1
        else:
            if s.status == "ACTIVATION_BLOCKED":
                move(db, s, "APPROVED_SCHEDULED", user)
            activate(db, s, user, diff)
            result["activated"] += 1
    return result
