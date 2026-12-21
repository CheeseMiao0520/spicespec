import os
from datetime import datetime, timezone
from sqlalchemy import (
    Column as C,
    String as S,
    Integer as I,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    UniqueConstraint,
    text,
    create_engine,
)
from sqlalchemy.dialects.postgresql import JSONB as J
from sqlalchemy.orm import DeclarativeBase, sessionmaker


def now():
    return datetime.now(timezone.utc)


def today():
    return now().date()


engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)
Session = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    id = C(I, primary_key=True)


def fk(table, nullable=False):
    return C(I, ForeignKey(table + ".id"), nullable=nullable, index=True)


def string():
    return C(S, nullable=False)


def stamp():
    return C(DateTime(timezone=True), default=now, nullable=False)


class Site(Base):
    __tablename__ = "sites"
    code = C(S, unique=True, nullable=False)
    name = string()
    type = string()
    region = string()
    active = C(Boolean, default=True, nullable=False)


class Supplier(Base):
    __tablename__ = "suppliers"
    name = string()
    type = string()
    contact = string()
    status = string()


class Product(Base):
    __tablename__ = "products"
    sku = C(S, unique=True, nullable=False)
    name = string()
    brand = string()
    category = string()
    base_uom = string()
    packaging_spec_json = C(J)
    created_at = stamp()


class Spec(Base):
    __tablename__ = "specifications"
    product_id = fk("products")
    version = string()
    status = string()
    effective_date = C(Date, nullable=False)
    superseded_by_id = fk("specifications", True)
    approved_by = C(S)
    approved_at = C(DateTime(timezone=True))
    created_by = string()
    created_at = stamp()
    updated_at = stamp()
    __table_args__ = (
        UniqueConstraint("product_id", "version"),
        Index(
            "one_active_spec_per_product",
            "product_id",
            unique=True,
            postgresql_where=text("status='ACTIVE'"),
        ),
        Index(
            "one_future_spec",
            "product_id",
            unique=True,
            postgresql_where=text("status='APPROVED_SCHEDULED'"),
        ),
    )


class Doc(Base):
    __tablename__ = "supplier_documents"
    supplier_id = fk("suppliers")
    doc_type = string()
    doc_number = C(S, unique=True)
    issue_date = C(Date)
    expiry_date = C(Date)
    status = string()
    missing_fields_json = C(J, nullable=False, default=list)


class Value(Base):
    __tablename__ = "spec_values"
    spec_id = fk("specifications")
    field_name = string()
    field_value = C(J, nullable=False)
    unit = C(S)
    source_doc_id = fk("supplier_documents", True)
    __table_args__ = (UniqueConstraint("spec_id", "field_name"),)


class SpecSite(Base):
    __tablename__ = "specification_sites"
    spec_id = fk("specifications")
    site_id = fk("sites")
    process_params_json = C(J)
    site_overrides_json = C(J)
    __table_args__ = (UniqueConstraint("spec_id", "site_id"),)


class Link(Base):
    __tablename__ = "product_suppliers"
    product_id = fk("products")
    supplier_id = fk("suppliers")
    material_name = string()
    required_doc_types_json = C(J, nullable=False)
    __table_args__ = (UniqueConstraint("product_id", "supplier_id", "material_name"),)


class Change(Base):
    __tablename__ = "change_requests"
    product_id = fk("products")
    from_spec_id = fk("specifications")
    to_spec_id = fk("specifications")
    reason = string()
    status = string()
    requested_by = string()
    created_at = stamp()
    __table_args__ = (UniqueConstraint("to_spec_id"),)


class Approval(Base):
    __tablename__ = "approvals"
    change_request_id = fk("change_requests")
    approver_role = string()
    decision = string()
    comment = string()
    decided_at = stamp()


class Finding(Base):
    __tablename__ = "validation_findings"
    spec_id = fk("specifications")
    rule_code = string()
    severity = string()
    field_name = string()
    message = string()
    status = string()
    created_at = stamp()
    resolved_at = C(DateTime(timezone=True))


class Audit(Base):
    __tablename__ = "audit_log"
    entity_type = string()
    entity_id = C(I, nullable=False, index=True)
    action = string()
    changed_by = string()
    changed_at = stamp()
    before_json = C(J)
    after_json = C(J)
