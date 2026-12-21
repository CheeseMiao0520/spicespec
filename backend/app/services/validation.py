"""Illustrative internal release policy for the synthetic catalog."""

import re
from decimal import Decimal, ROUND_HALF_UP
from sqlalchemy import select
from ..models import Doc, Link, Supplier, Spec, today

ALLERGENS = {
    "Milk": "milk|butter|whey|cream|casein|cheese",
    "Egg": "eggs?|albumen",
    "Fish": "fish|cod|salmon|anchovy|anchovies",
    "Crustacean shellfish": "crustacean shellfish|shrimp|lobster|crab|prawn",
    "Tree nuts": "tree nuts?|walnuts?|almonds?|pecans?|cashews?|pistachios?|hazelnuts?",
    "Peanuts": "peanuts?",
    "Wheat": "wheat",
    "Soy": "soy|soya|soybeans?",
    "Sesame": "sesame|tahini",
}


def sodium(mg):
    if mg is None:
        return None
    if mg < 5:
        return 0
    step = 5 if mg <= 140 else 10
    return (
        int((Decimal(str(mg)) / step).quantize(Decimal(1), rounding=ROUND_HALF_UP))
        * step
    )


def doc_status(d, day=None):
    day = day or today()
    if not d.doc_number:
        return "MISSING"
    if (
        d.missing_fields_json
        or not d.issue_date
        or not d.expiry_date
        or d.issue_date > day
    ):
        return "INCOMPLETE"
    days = (d.expiry_date - day).days
    return "EXPIRED" if days < 0 else "EXPIRING" if days <= 30 else "VALID"


def documents(db, pid, lock=False):
    links = db.scalars(select(Link).filter_by(product_id=pid)).all()
    q = (
        select(Doc)
        .where(Doc.supplier_id.in_([l.supplier_id for l in links]))
        .order_by(Doc.id)
    )
    docs = db.scalars(q.with_for_update() if lock else q).all()
    return links, docs


def check(db, s, data, base, old, lock=False):
    errors = []

    def add(code, key, msg, warn=False):
        errors.append(
            dict(
                rule_code=code,
                field_name=key,
                message=msg,
                severity="warning" if warn else "blocking",
            )
        )

    for k in [
        "ingredients",
        "allergens",
        "sodium_mg",
        "net_weight_g",
        "label_version",
        "sites",
    ]:
        if data.get(k) is None or data[k] == "" or (data[k] == [] and k != "allergens"):
            add("REQUIRED", k, "Enter " + k.replace("_", " ") + ".")
    for name, pattern in ALLERGENS.items():
        if re.search(
            r"\b(" + pattern + r")\b", ", ".join(data.get("ingredients") or []), re.I
        ) and not re.search(
            r"\b(" + pattern + r")\b", ", ".join(data.get("allergens") or []), re.I
        ):
            add(
                "ALLERGEN_MISMATCH",
                "allergens",
                f"{name} is present in the formula but missing from the allergen record.",
            )
    if (
        s.status not in ("ACTIVE", "SUPERSEDED", "REJECTED")
        and base
        and base.status != "ACTIVE"
    ):
        add(
            "STALE_BASE",
            "version",
            "The base version has changed. Clone the current active version.",
        )
    if s.status not in ("ACTIVE", "SUPERSEDED", "REJECTED") and db.scalar(
        select(Spec.id).where(
            Spec.product_id == s.product_id,
            Spec.status == "APPROVED_SCHEDULED",
            Spec.id != s.id,
        )
    ):
        add(
            "SCHEDULE_CONFLICT",
            "effective_date",
            "A different version is scheduled for this product.",
        )
    links, docs = documents(db, s.product_id, lock)
    for link in links:
        for typ in link.required_doc_types_json:
            if not any(
                d.supplier_id == link.supplier_id
                and d.doc_type == typ
                and doc_status(d) in ("VALID", "EXPIRING")
                for d in docs
            ):
                add(
                    "REQUIRED_DOC",
                    "documents",
                    f"{db.get(Supplier, link.supplier_id).name} needs a valid {typ} for {link.material_name}.",
                )
    if base:
        for key, code, msg in [
            ("sites", "SITE_CHANGE", "Confirm the manufacturing site transfer."),
            ("net_weight_g", "WEIGHT_CHANGE", "Check the pack size and label."),
        ]:
            if data[key] != old[key]:
                add(code, key, msg, True)
        if (
            data["ingredients"] != old["ingredients"]
            and data["label_version"] == old["label_version"]
        ):
            add(
                "LABEL_REVIEW",
                "label_version",
                "The formula changed without a label revision.",
                True,
            )
        a, b = old["sodium_mg"], data["sodium_mg"]
        if (
            b is not None
            and a is not None
            and ((a < 5) != (b < 5) or (a <= 140) != (b <= 140))
        ):
            add(
                "SODIUM_ROUNDING",
                "sodium_mg",
                f"Check sodium per serving. Label values {sodium(a)} → {sodium(b)} mg.",
                True,
            )
    return errors
