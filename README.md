# SpiceSpec

**Food Specification & Document Control System** · React, TypeScript, FastAPI, SQLAlchemy and PostgreSQL 16

A quality reviewer needs to know whether a formula change can go live across manufacturing sites. SpiceSpec compares each proposed revision with its source, blocks mismatches and preserves the released version until approval succeeds.

## Two-minute demo

https://github.com/user-attachments/assets/1323a122-4bbd-4ada-8aad-5cbae1194bd9

[Download MP4](docs/SpiceSpec_Demo.mp4) · [GB-001 comparison](docs/gb001.png) · [Dashboard](docs/dashboard.png) · [History](docs/history.png) · [Documents](docs/documents.png) · [Audit](docs/audit.png)

All data, companies, operators and operational records are **synthetic**. These checks implement an illustrative internal control policy. They do not determine legal compliance. Use this work sample locally with demo data only.

## Run locally

Install Docker with the Compose v2 plugin. From the repository root run

```sh
docker compose up --build
```

Open [the workspace](http://localhost:8000) after application startup completes. [Interactive API docs](http://localhost:8000/docs) run on the same port. The first run downloads packages and images. Postgres uses a named volume. The app runs Alembic, seeds an empty catalog once and checks due releases on startup. The web server listens only on the host loopback interface. Change the host port with the SPICE_PORT environment variable.

| Command | Effect |
| --- | --- |
| `make up` | Build, run detached and wait for health checks |
| `make seed` | Migrate and initialize an empty database without resetting existing products |
| `make test` | Run pytest against a disposable schema on the Compose database |
| `make down` | Stop the containers and keep data |
| `docker compose restart app` | Restart the API and run the due-date check again |

The demo is stateful. To replay it without touching an existing volume, stop the first stack and use a different Compose project name such as `docker compose -p spice-replay up --build`.

## Try the GB-001 release

1. Open **Review blockers**, then **GB-001 · Garlic Butter Seasoning**. Revision 2.0 is active. The proposed 3.0 adds Soy Flour but the allergen record lists Milk. Approval is disabled. The server refuses direct approval too.
2. Compare the label revision, transfer from CA-01 to TX-02 and sodium per serving from 130 to 160 mg. Open **Edit revision**, enter **Milk, Soy** under allergens and change the label to **L-003**. Save the draft.
3. Submit for review. Switch to Oliver Park with the operator selector. Inspect the two remaining warnings, then approve. The current version switches atomically. Open **Version history** to check that 2.0 points to 3.0.
4. In **Supplier docs**, filter expired documents. COA-8100 has seven linked products but a valid replacement covers them. To simulate a lapse, search for COA-8000, set yesterday as its expiry and save. Review affected products, then restore its original expiry.
5. In **Audit trail**, search GB-001 and inspect the Active event. Compare its before and after snapshots and follow the related events.

To test a future release, clone an active specification, select tomorrow in UTC, enter a reason and submit it for review. Approval schedules the revision. When due, **Change control → Run activation check** rechecks the current evidence. Expire a required document before that check to demonstrate an activation block. Correct the evidence and run the check again. The test suite also exercises this case with a simulated due date.

## Architecture

![Browser, API, release checks and Postgres](docs/architecture.png)

The React client uses the same-origin /api prefix. FastAPI also exposes the unprefixed routes in /docs. Clone creates both a draft and a change request. PATCH /specifications/{id} saves corrections. GET /change-requests lists the working queue. Editing a draft requires its current updated_at value. POST actions perform server-side transitions. The X-Actor header selects a simulated actor for traceability. It provides no authentication.

![SpiceSpec relational model](docs/er-diagram.png)

The 12 tables are defined in [models.py](backend/app/models.py). Solid edges show foreign keys. Dashed edges represent audit references. One master revision owns its formula and label. The specification_sites join stores per-site process settings. Product suppliers define required document types per material. Each revision owns values and validation findings. Change requests connect the base to the proposal and retain approval decisions.

## Release rules

- A draft moves through submission to validation failure or review. Failed and returned versions become drafts on edit. Rejected and superseded versions are terminal. Scheduled revisions can be activated or blocked. Blocked activations can be retried or rejected.
- Writers lock the product row before the specification. The service checks the current state and original base again, locks relevant document rows and revalidates before release. Partial unique indexes limit a SKU to one ACTIVE and one APPROVED_SCHEDULED revision. A competing approval returns HTTP 409. Archiving and activation share a single transaction.
- Missing required fields, a formula/allergen mismatch, unavailable required evidence, a stale base and a conflicting scheduled release block approval. An explicit empty list means no identified allergens. A missing allergen field is invalid.
- The controlled vocabulary covers milk, egg, fish, Crustacean shellfish, tree nuts, peanuts, wheat, soybeans and sesame. The checker matches example ingredient terms. Compound ingredients, exemptions, species-specific declarations and cross-contact require specialist review. A separate Contains statement is not universally required. See [FDA food allergens](https://www.fda.gov/food/nutrition-food-labeling-and-critical-foods/food-allergies).
- Site transfers, net weight changes, a revised formula with an unchanged label reference and sodium rounding-band changes generate review notes. Sodium below 5 mg per serving displays as zero. From 5 through 140 mg the increment is 5 mg, above 140 mg it is 10 mg. See [21 CFR 101.9(c)(4)](https://www.law.cornell.edu/cfr/text/21/101.9).
- Each required supplier and document type needs at least one issued, complete record valid through today. Within 30 days of expiry it still qualifies. Earlier expired copies do not block release. Coverage is supplier/type based, without lot-level COA matching. Changing document metadata updates impact counts immediately. A release is always checked again before approval and activation.
- UTC calendar dates govern release. Due-date checks run at startup and on demand. Production operation would require a scheduler. A failed check retains the prior active version and records findings. A PostgreSQL trigger rejects updates, deletes and truncation on the event table. This local demo does not protect against privileged database administrators.

## Reproducible fixtures

The [generator](backend/app/seed/generator.py) uses seed 2026 and relative dates anchored to first startup. Counts refer to a fresh database. Dates and status counts evolve as the demo is used.

| Entity | Fresh state |
| --- | --- |
| Catalog | 100 SKUs across five lines, eight sites, 15 suppliers and five co-manufacturers |
| Specifications | 320 total. 100 active, 150 superseded, 30 draft, 12 in review, eight failed, ten scheduled and ten rejected |
| Documents | 160 slots. 100 valid, 15 expired, ten incomplete, 20 expiring soon and 15 missing |
| Changes | 55 persisted requests plus 15 unsubmitted draft specimens that get a request on first edit, validation or submission |
| History | 600 initial events, plus new events for live operations |

## Local development without containers

Use Python 3.12, Node 24 and a dedicated PostgreSQL 16 database. Give the development role schema creation privileges for tests. Substitute the credentials and address of your local database.

```sh
cd frontend
npm ci
npm run build
cd ../backend
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL='postgresql+psycopg://user:password@localhost:5432/spicespec'
alembic upgrade head
python -m pytest -q
python -m uvicorn app.main:app --port 8000
```

For hot reload run `npm run dev` from frontend in another terminal. Tests use a random schema and remove only that schema. They cover concurrent approval, duplicate versions, correction, rejection, evidence replacement, scheduled activation, immutable history, persistence and the GB-001 release.

## Scope and credits

This is a local portfolio prototype. Documents are metadata only. Demo identities do not enforce separation of duties. There is no external messaging, production authentication, file parsing or regulatory certification. The tour uses captured browser states and synthetic English narration. Original character illustrations are generated artwork packaged in SVGs with embedded PNGs. Fonts and icons come from DM Sans, Fraunces and Lucide.
