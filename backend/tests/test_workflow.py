from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError, DBAPIError
import pytest
from app.main import app
from app.models import Session, Spec, Doc, Audit, today, engine
from app.services.validation import sodium
from app.services import activation


def draft(c, pid, days=0, version=None):
    base = next(
        i
        for i in c.get(f"/products/{pid}/specifications").json()
        if i["status"] == "ACTIVE"
    )
    res = c.post(
        f"/products/{pid}/specifications",
        json=dict(
            from_spec_id=base["id"],
            effective_date=str(today() + timedelta(days=days)),
            version=version,
            reason="QA regression",
        ),
    )
    if version:
        return res
    assert res.status_code == 201, res.text
    sid = res.json()["id"]
    cr = c.get(f"/specifications/{sid}/diff").json()["request"]["id"]
    return sid, cr


def patch(c, sid, **edits):
    item = c.get(f"/specifications/{sid}/diff").json()
    payload = {
        r["field"]: r["new_value"]
        for r in item["diff"]
        if r["field"]
        in [
            "ingredients",
            "allergens",
            "net_weight_g",
            "sodium_mg",
            "sites",
            "label_version",
        ]
    }
    payload.update(
        updated_at=item["spec"]["updated_at"],
        effective_date=item["spec"]["effective_date"],
        reason="Correct formula",
    )
    return c.patch(f"/specifications/{sid}", json={**payload, **edits})


def submit(c, sid):
    return c.post(f"/specifications/{sid}/submit").json()["status"]


def decide(c, cid, action="approve"):
    return c.post(f"/change-requests/{cid}/{action}", json={"comment": "Checked"})


def test_one_active_per_product(client):
    with pytest.raises(IntegrityError), Session.begin() as db:
        db.add(
            Spec(
                product_id=1,
                version="99.0",
                status="ACTIVE",
                effective_date=today(),
                created_by="Test",
            )
        )


def test_duplicate_version_rejected(client):
    assert draft(client, 1, version="2.0").status_code == 409


def test_blocking_allergen_prevents_approval(client):
    d = client.get("/specifications/3/diff").json()
    assert {x["rule_code"] for x in d["issues"]} == {
        "ALLERGEN_MISMATCH",
        "SODIUM_ROUNDING",
        "SITE_CHANGE",
        "LABEL_REVIEW",
    }
    assert decide(client, d["request"]["id"]).status_code == 409


def test_warning_allows_review(client):
    sid, cid = draft(client, 74)
    assert patch(client, sid, net_weight_g=205).status_code == 200
    assert submit(client, sid) == "IN_REVIEW"
    assert decide(client, cid).json()["status"] == "ACTIVE"


def test_missing_required_field(client):
    sid, _ = draft(client, 76)
    assert patch(client, sid, label_version="").status_code == 200
    assert submit(client, sid) == "VALIDATION_FAILED"


def test_expired_coa_blocks_required_doc(client):
    sid, _ = draft(client, 77)
    with Session.begin() as db:
        doc = db.get(Doc, 2)
        original = doc.expiry_date
        doc.expiry_date = today() - timedelta(days=1)
    try:
        assert submit(client, sid) == "VALIDATION_FAILED"
        assert "REQUIRED_DOC" in str(
            client.get(f"/specifications/{sid}/diff").json()["issues"]
        )
    finally:
        with Session.begin() as db:
            db.get(Doc, 2).expiry_date = original


def test_concurrent_approval_only_one_active(client):
    sid, cid = draft(client, 78)
    assert submit(client, sid) == "IN_REVIEW"
    gate = Barrier(2)

    def attempt(_):
        gate.wait()
        return decide(client, cid).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(attempt, range(2))) == [200, 409]
    with Session() as db:
        assert db.scalars(
            select(Spec.id).filter_by(product_id=78, status="ACTIVE")
        ).all() == [sid]


def test_future_effective_stays_scheduled(client):
    sid, cid = draft(client, 79, 200)
    assert submit(client, sid) == "IN_REVIEW"
    assert decide(client, cid).json()["status"] == "APPROVED_SCHEDULED"
    assert client.post("/admin/run-activation-check").json()["activated"] == 0


def test_activation_recheck_blocks_if_coa_expired(client, monkeypatch):
    sid, cid = draft(client, 80, 1)
    assert submit(client, sid) == "IN_REVIEW"
    assert decide(client, cid).json()["status"] == "APPROVED_SCHEDULED"
    monkeypatch.setattr(activation, "today", lambda: today() + timedelta(days=1))
    d = next(d for d in client.get("/supplier-documents").json() if d["id"] == 5)
    fields = {
        k: d[k]
        for k in ["issue_date", "expiry_date", "doc_number", "missing_fields_json"]
    }
    assert (
        client.patch(
            "/supplier-documents/5",
            json={**fields, "expiry_date": str(today() - timedelta(days=1))},
        ).status_code
        == 200
    )
    assert client.post("/admin/run-activation-check").json()["blocked"] == 1

    def versions():
        return client.get("/products/80/specifications").json()

    assert [v["status"] for v in versions()][:2] == ["ACTIVATION_BLOCKED", "ACTIVE"]
    client.patch("/supplier-documents/5", json=fields)
    assert client.post("/admin/run-activation-check").json()["activated"] == 1
    assert [v["status"] for v in versions()][:2] == ["ACTIVE", "SUPERSEDED"]


def test_superseded_immutable(client):
    assert patch(client, 1).status_code == 409


def test_audit_log_before_after(client):
    sid, cid = draft(client, 81)
    assert patch(client, sid, net_weight_g=999).is_success
    log = client.get(f"/audit-log?entity_type=specification&entity_id={sid}").json()
    x = next(x for x in log if x["action"] == "EDITED")
    assert (
        x["after_json"]["values"]["net_weight_g"]
        == 999
        != x["before_json"]["values"]["net_weight_g"]
    )
    with pytest.raises(DBAPIError), Session.begin() as db:
        db.execute(update(Audit).where(Audit.id == x["id"]).values(action="changed"))


def test_restart_persistence(client):
    sid, _ = draft(client, 82)
    engine.dispose()
    with TestClient(app) as fresh:
        assert fresh.get("/products/82/specifications").json()[0]["id"] == sid


def test_return_reject_terminal(client):
    sid, cid = draft(client, 83)
    assert submit(client, sid) == "IN_REVIEW"
    assert (
        decide(client, cid, "request-changes").json()["status"] == "CHANGES_REQUESTED"
    )
    assert patch(client, sid).json()["status"] == "DRAFT"
    assert submit(client, sid) == "IN_REVIEW"
    assert decide(client, cid, "reject").json()["status"] == "REJECTED"
    assert patch(client, sid).status_code == 409


def test_gb001_full_workflow(client):
    item = next(i for i in client.get("/products").json() if i["sku"] == "GB-001")
    sid, cid = draft(client, item["id"])
    assert patch(client, sid, ingredients=["Garlic", "Butter", "Soy Flour"]).is_success
    assert submit(client, sid) == "VALIDATION_FAILED"
    assert decide(client, cid).status_code == 409
    assert patch(
        client, sid, allergens=["Milk", "Soy"], label_version="L-003"
    ).is_success
    assert submit(client, sid) == "IN_REVIEW"
    assert decide(client, cid).json()["status"] == "ACTIVE"
    assert patch(client, item["spec_id"]).status_code == 409


def test_sodium_rounding():
    assert [sodium(x) for x in [0, 4.9, 5, 7.5, 140, 141, 145, 160]] == [
        0,
        0,
        5,
        10,
        140,
        140,
        150,
        160,
    ]


def test_site_only_change_and_competing_drafts(client):
    sid, cid = draft(client, 86)
    other, other_cid = draft(client, 86)
    assert patch(client, sid, sites=["IL-03", "CA-01"]).is_success
    assert submit(client, sid) == submit(client, other) == "IN_REVIEW"
    assert decide(client, cid).is_success
    assert decide(client, other_cid).status_code == 409
    assert "STALE_BASE" in str(
        client.get(f"/specifications/{other}/diff").json()["issues"]
    )


def test_only_one_upcoming_release(client):
    sid, cid = draft(client, 87, 7)
    next_id, _ = draft(client, 87, 14)
    assert submit(client, sid) == "IN_REVIEW"
    assert decide(client, cid).is_success
    assert submit(client, next_id) == "VALIDATION_FAILED"
    assert "SCHEDULE_CONFLICT" in str(
        client.get(f"/specifications/{next_id}/diff").json()["issues"]
    )


def test_replacement_document_impact(client):
    docs = client.get("/supplier-documents?status=EXPIRED").json()
    record = next(d for d in docs if d["doc_number"] == "COA-8100")
    assert len(record["products"]) == 7
    assert not record["affected"]
    assert client.patch(
        "/supplier-documents/1",
        json={
            "doc_number": "COA-8000",
            "issue_date": str(today() - timedelta(days=5)),
            "expiry_date": str(today() - timedelta(days=1)),
        },
    ).is_success
    try:
        docs = client.get("/supplier-documents?status=EXPIRED").json()
        assert len(next(d for d in docs if d["id"] == 1)["affected"]) == 7
        assert (
            client.get("/audit-log?entity_type=document&entity_id=1").json()[0][
                "action"
            ]
            == "DOCUMENT_UPDATED"
        )
    finally:
        client.patch(
            "/supplier-documents/1",
            json={
                "doc_number": "COA-8000",
                "issue_date": str(today() - timedelta(days=5)),
                "expiry_date": str(today() + timedelta(days=100)),
            },
        )
