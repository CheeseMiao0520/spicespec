from sqlalchemy import select
from fastapi import HTTPException
from ..models import Product, Link, Doc, Supplier
from ..schemas import Document
from ..services.validation import doc_status
from ..services.state_machine import audit
from .shared import router, DB, Actor, asdict


@router.get("/supplier-documents")
def docs(db: DB, status: str = ""):
    links = {}
    for l, p in db.execute(select(Link, Product).join(Product)):
        for typ in l.required_doc_types_json:
            links.setdefault((l.supplier_id, typ), []).append(
                dict(id=p.id, sku=p.sku, material=l.material_name)
            )
    records = db.execute(
        select(Doc, Supplier.name).join(Supplier).order_by(Doc.id)
    ).all()
    good = {
        (d.supplier_id, d.doc_type)
        for d, _ in records
        if doc_status(d) in ("VALID", "EXPIRING")
    }
    result = []
    for d, name in records:
        key = (d.supplier_id, d.doc_type)
        tag = doc_status(d)
        if status and tag != status:
            continue
        result.append(
            {
                **asdict(d),
                "supplier": name,
                "status": tag,
                "products": links.get(key, []),
                "affected": [] if key in good else links.get(key, []),
            }
        )
    return result


@router.patch("/supplier-documents/{id}")
def patch(id: int, p: Document, db: DB, user: Actor):
    d = db.scalar(select(Doc).filter_by(id=id).with_for_update())
    if not d:
        raise HTTPException(404, "Document not found")
    if p.issue_date and p.expiry_date and p.issue_date > p.expiry_date:
        raise HTTPException(422, "Expiry precedes issue date")
    before = {**asdict(d), "status": doc_status(d)}
    for k, v in p.model_dump().items():
        setattr(d, k, v or None if k == "doc_number" else v)
    d.status = doc_status(d)
    db.flush()
    audit(db, "document", id, "DOCUMENT_UPDATED", user, before, asdict(d))
    return d
