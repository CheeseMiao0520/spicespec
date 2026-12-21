from sqlalchemy import select
from ..models import Product, Spec, Site, SpecSite, Link, Supplier, Change
from ..services.state_machine import get
from ..services.diff import values
from .shared import router, DB, asdict


@router.get("/products")
def products(db: DB, search: str = "", category: str = "", site: str = ""):
    q = (
        select(Product, Spec)
        .join(Spec)
        .filter(Spec.status == "ACTIVE")
        .order_by(Product.id)
    )
    if search:
        q = q.where(
            Product.name.ilike(f"%{search}%") | Product.sku.ilike(f"%{search}%")
        )
    if category:
        q = q.where(Product.category == category)
    sites = {}
    for sid, code in db.execute(
        select(SpecSite.spec_id, Site.code).join(Site).order_by(Site.code)
    ):
        sites.setdefault(sid, []).append(code)
    return [
        {
            **asdict(p),
            "spec_id": s.id,
            "version": s.version,
            "sites": sites.get(s.id, []),
            "status": s.status,
        }
        for p, s in db.execute(q)
        if not site or site in sites[s.id]
    ]


@router.get("/products/{id}/specifications")
def history(id: int, db: DB):
    return [
        {**asdict(s), "values": values(db, s), "change_id": c}
        for s, c in db.execute(
            select(Spec, Change.id)
            .outerjoin(Change, Change.to_spec_id == Spec.id)
            .where(Spec.product_id == id)
            .order_by(Spec.id.desc())
        )
    ]


@router.get("/products/{id}")
def product(id: int, db: DB):
    return {
        **asdict(get(db, Product, id)),
        "links": [
            {**asdict(l), "supplier": u.name, "type": u.type}
            for l, u in db.execute(
                select(Link, Supplier).join(Supplier).filter(Link.product_id == id)
            )
        ],
        "versions": history(id, db),
    }
