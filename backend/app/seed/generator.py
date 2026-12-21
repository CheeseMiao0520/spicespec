from random import Random
from datetime import timedelta
from sqlalchemy import select, text
from fastapi.encoders import jsonable_encoder
from ..models import (
    Session,
    Product,
    Site,
    Supplier,
    Doc,
    Spec,
    Link,
    Change,
    Audit,
    Approval,
    Finding,
    today,
    now,
)
from ..services.diff import store
from ..services.validation import doc_status
from ..services.state_machine import comparison
from .demo_gb001 import BASE, PROPOSED

LINES = [
    (
        "GB",
        "Garlic Butter Seasoning",
        "Garlic Butter",
        ["Garlic", "Butter", "Sea salt"],
        ["Milk"],
    ),
    ("BBQ", "Smoky BBQ Sauce", "BBQ", ["Tomato", "Brown sugar", "Smoked paprika"], []),
    (
        "HM",
        "Honey Mustard Dressing",
        "Honey Mustard",
        ["Honey", "Mustard", "Egg yolk"],
        ["Egg"],
    ),
    (
        "TER",
        "Teriyaki Marinade",
        "Teriyaki",
        ["Soybeans", "Wheat", "Ginger"],
        ["Soy", "Wheat"],
    ),
    (
        "LP",
        "Lemon Pepper Rub",
        "Lemon Pepper",
        ["Lemon zest", "Black pepper", "Sea salt"],
        [],
    ),
]


def seed(db):
    db.execute(text("SELECT pg_advisory_xact_lock(873922)"))
    if db.scalar(select(Product.id).limit(1)):
        return
    rng = Random(2026)
    anchor = now()
    day = today()
    actors = ["Maya Chen", "Oliver Park", "Eva Brooks"]

    def event(entity, id, action, before, after, when, who=None):
        db.add(
            Audit(
                entity_type=entity,
                entity_id=id,
                action=action,
                changed_by=who or rng.choice(actors),
                before_json=jsonable_encoder(before),
                after_json=jsonable_encoder(after),
                changed_at=when,
            )
        )

    sites = ["CA-01", "TX-02", "IL-03", "CA-04", "WA-05", "TX-06", "OR-07", "OH-08"]
    for i, code in enumerate(sites):
        db.add(
            Site(
                code=code,
                name=[
                    "Sonoma",
                    "Austin",
                    "Chicago",
                    "Fresno",
                    "Seattle",
                    "Dallas",
                    "Portland",
                    "Cleveland",
                ][i]
                + " Works",
                type="co-man" if i >= 3 else "manufacturing",
                region=code[:2],
            )
        )
    names = [
        "Golden Valley",
        "Pacific Spice",
        "Orchard Lane",
        "Terra Milling",
        "Meadow Foods",
        "Summit Herbs",
        "Pioneer Farm",
        "Juniper Valley",
        "Grove Harvest",
        "Riverbank",
        "Sage Hill",
        "Red Bluff",
        "Alpine Mills",
        "Clover Field",
        "Silver Lake",
        "Westport Packing",
        "Atlas Kitchen",
        "Northgate Blends",
        "Brighton Foods",
        "Delta Works",
    ]
    suppliers = []
    for i, name in enumerate(names):
        u = Supplier(
            name=name,
            type="supplier" if i < 15 else "co-manufacturer",
            contact=f"qa{i}@example.invalid",
            status="ACTIVE",
        )
        suppliers.append(u)
        db.add(u)
    db.flush()
    for i in range(160):
        vendor = suppliers[i % 20]
        typ = [
            "COA",
            "spec_sheet",
            "audit",
            "audit",
            "spec_sheet",
            "COA",
            "audit",
            "spec_sheet",
        ][i // 20]
        expiry = day + timedelta(
            days=rng.randint(65, 360)
            if i < 100
            else -rng.randint(1, 75)
            if i < 115
            else rng.randint(1, 30)
            if 125 <= i < 145
            else 130
        )
        d = Doc(
            supplier_id=vendor.id,
            doc_type=typ,
            doc_number=f"{typ.upper()}-{8000 + i}" if i < 145 else None,
            issue_date=day - timedelta(days=150) if i < 145 else None,
            expiry_date=expiry if i < 145 else None,
            missing_fields_json=["reviewer"] if 115 <= i < 125 else [],
        )
        d.status = doc_status(d)
        db.add(d)
        db.flush()
        event(
            "document",
            d.id,
            "REGISTERED",
            None,
            dict(supplier=vendor.name, number=d.doc_number, status=d.status),
            anchor - timedelta(days=90, minutes=i),
        )
    for i in range(100):
        pref, name, cat, formula, allergens = LINES[i % 5]
        n = i // 5 + 1
        pack = "Jar" if pref in ("GB", "LP") else "Bottle"
        p = Product(
            sku=f"{pref}-{n:03}",
            name=name
            + (
                ""
                if n == 1
                or (pref, n) in [("BBQ", 14), ("HM", 7), ("TER", 3), ("LP", 9)]
                else " · " + str(n) + " oz"
            ),
            category=cat,
            brand="Sunmill Pantry",
            base_uom="g",
            packaging_spec_json={"format": pack, "case_count": 12},
            created_at=anchor - timedelta(days=115),
        )
        db.add(p)
        db.flush()
        for vendor, mat, required in [
            (suppliers[i % 15], formula[0], ["COA", "spec_sheet"]),
            (suppliers[15 + i % 5], "Packing", ["audit"]),
        ]:
            db.add(
                Link(
                    product_id=p.id,
                    supplier_id=vendor.id,
                    material_name=mat,
                    required_doc_types_json=required,
                )
            )
        last = 2 if i < 50 else 3
        prior = None
        for v in range(1, last + 1):
            when = anchor - timedelta(days=(last - v + 1) * 28, minutes=i)
            status = "ACTIVE" if v == last else "SUPERSEDED"
            s = Spec(
                product_id=p.id,
                version=f"{v}.0",
                status=status,
                effective_date=when.date(),
                created_by=actors[0],
                approved_by=actors[1],
                approved_at=when,
                created_at=when - timedelta(days=2),
                updated_at=when,
            )
            db.add(s)
            db.flush()
            data = dict(
                ingredients=formula,
                allergens=allergens,
                sodium_mg=100 + 15 * v + i,
                net_weight_g=round(n * 28.35) if n > 1 else 170,
                label_version=f"L-{v:03}",
                sites=[sites[i % 8]]
                + ([sites[(i + 1) % 8]] if i and i % 3 == 0 else []),
                process_params_json={"pack": pack},
            )
            if i == 0 and v == 2:
                data = BASE.copy()
            store(db, s, data)
            event(
                "specification",
                s.id,
                "ACTIVE",
                dict(status="IN_REVIEW"),
                dict(sku=p.sku, version=s.version, status="ACTIVE", values=data),
                when,
                actors[1],
            )
            if prior:
                prior.superseded_by_id = s.id
                prior.updated_at = when
                event(
                    "specification",
                    prior.id,
                    "SUPERSEDED",
                    dict(status="ACTIVE", version=prior.version),
                    dict(
                        sku=p.sku,
                        status="SUPERSEDED",
                        version=prior.version,
                        successor=s.id,
                    ),
                    when,
                    actors[1],
                )
            prior = s
        if i >= 70:
            continue
        status = (
            "VALIDATION_FAILED"
            if i < 8
            else "IN_REVIEW"
            if i < 20
            else "APPROVED_SCHEDULED"
            if i < 30
            else "REJECTED"
            if i < 40
            else "DRAFT"
        )
        when = anchor - timedelta(minutes=i * 39 + 6)
        date = day + timedelta(days=i - 18) if status == "APPROVED_SCHEDULED" else day
        t = Spec(
            product_id=p.id,
            version=f"{last + 1}.0",
            status=status,
            effective_date=date,
            created_by=actors[i % 3],
            created_at=when - timedelta(hours=1),
            updated_at=when,
        )
        db.add(t)
        db.flush()
        data = {**data, "net_weight_g": data["net_weight_g"] + 5}
        reason = "Adjust declared pack weight"
        if i < 8:
            data = {**data, "ingredients": formula + ["Sesame"]}
            reason = "Update seasoning blend"
        if i == 0:
            data = PROPOSED
            reason = "Add soy flour and transfer packing to Austin"
        store(db, t, data)
        if i >= 55:
            continue
        c = Change(
            product_id=p.id,
            from_spec_id=s.id,
            to_spec_id=t.id,
            status=status,
            reason=reason,
            requested_by=t.created_by,
            created_at=t.created_at,
        )
        db.add(c)
        db.flush()
        if status in ("APPROVED_SCHEDULED", "REJECTED"):
            if status == "APPROVED_SCHEDULED":
                t.approved_at = when
                t.approved_by = actors[1]
            db.add(
                Approval(
                    change_request_id=c.id,
                    approver_role="QA reviewer",
                    decision="reject" if status == "REJECTED" else "approve",
                    comment="Pack review",
                    decided_at=when,
                )
            )
        if i < 40:
            issues, diff = comparison(db, t)
            for item in issues:
                db.add(
                    Finding(
                        spec_id=t.id,
                        status="resolved" if status == "REJECTED" else "open",
                        resolved_at=when if status == "REJECTED" else None,
                        created_at=when,
                        **item,
                    )
                )
            event(
                "specification",
                t.id,
                status,
                dict(status="SUBMITTED" if i < 20 else "IN_REVIEW"),
                dict(
                    sku=p.sku,
                    version=t.version,
                    status=status,
                    diff=diff,
                    reason=reason,
                ),
                when,
            )


if __name__ == "__main__":
    with Session.begin() as db:
        seed(db)
