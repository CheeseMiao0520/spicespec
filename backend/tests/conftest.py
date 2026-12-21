"""Build an isolated schema, including production migrations, for each test run."""

import os, uuid
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from alembic import command
from alembic.config import Config

original = os.environ["DATABASE_URL"]
name = "qa_" + uuid.uuid4().hex
os.environ["DATABASE_URL"] = (
    make_url(original)
    .update_query_dict({"options": f"-csearch_path={name}"})
    .render_as_string(hide_password=False)
)
from app.main import app
from app.models import engine
from fastapi.testclient import TestClient


@pytest.fixture(scope="session")
def client():
    admin = create_engine(original)
    with admin.begin() as conn:
        conn.execute(text("CREATE SCHEMA " + name))
    try:
        command.upgrade(Config("alembic.ini"), "head")
        with TestClient(app) as c:
            yield c
    finally:
        engine.dispose()
        with admin.begin() as conn:
            conn.execute(text("DROP SCHEMA " + name + " CASCADE"))
        admin.dispose()
