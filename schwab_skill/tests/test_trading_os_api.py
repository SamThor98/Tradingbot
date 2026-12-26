"""OS dashboard routes on the local FastAPI app."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from webapp.db import Base
from webapp.models import User


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("WEB_API_KEY", "test-key-123")
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    db.add(User(id="local", email=None, auth_provider="local_dashboard"))
    db.commit()
    db.close()

    from core.trading_os.local_db import get_os_db
    from webapp import main as webapp_main
    from webapp.db import get_db

    def override_db():
        session = Session()
        try:
            yield session
        finally:
            session.close()

    webapp_main.app.dependency_overrides[get_db] = override_db
    webapp_main.app.dependency_overrides[get_os_db] = override_db
    with TestClient(webapp_main.app) as test_client:
        yield test_client
    webapp_main.app.dependency_overrides.clear()


def test_os_page_and_home(client: TestClient) -> None:
    redirect = client.get("/os", follow_redirects=False)
    assert redirect.status_code == 302
    assert redirect.headers["location"] == "/?screen=backtest&section=os"
    slash = client.get("/os/", follow_redirects=False)
    assert slash.status_code == 302
    page = client.get("/os")
    assert page.status_code == 200
    assert 'id="osHome"' in page.text
    assert 'id="osLibrary"' in page.text
    assert "TradingBot OS" in page.text
    home = client.get("/api/os/home")
    assert home.status_code == 200
    body = home.json()
    assert body["ok"] is True
    streams = body["data"]["streams"]
    assert streams["trading"]["primary"] is True
    assert streams["job_hunt"]["placeholder"] is True
    assert streams["errands"]["placeholder"] is True
    runs = client.get("/api/os/runs")
    assert runs.status_code == 200
    assert runs.json()["ok"] is True
