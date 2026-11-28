from fastapi.testclient import TestClient
from types import SimpleNamespace

from app.main import app
from app.api.dependencies import get_current_user
from app.database.session import get_db

client = TestClient(app)


def test_liveness_route():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "api"}


def test_repository_routes_require_authentication():
    response = client.get("/api/v1/repositories")
    assert response.status_code == 401


def test_repository_search_is_authenticated_and_returns_ranked_chunks(monkeypatch):
    repository = SimpleNamespace(id="repo-1", owner_id="owner-1")

    class FakeSession:
        def get(self, model, record_id):
            return repository if record_id == repository.id else None

    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id="owner-1", is_active=True)
    app.dependency_overrides[get_db] = lambda: FakeSession()
    monkeypatch.setattr(
        "app.api.v1.repositories.search_repository",
        lambda repository_id, owner_id, query, limit: [{
            "repository_id": repository_id,
            "path": "src/auth.py",
            "start_line": 4,
            "end_line": 8,
            "text": "def login(): pass",
            "score": 0.75,
        }],
    )
    try:
        response = client.post("/api/v1/repositories/repo-1/search", json={"query": "login handler"})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()[0]["path"] == "src/auth.py"
    assert response.json()[0]["score"] == 0.75


def test_repository_pull_requests_route_returns_github_items(monkeypatch):
    repository = SimpleNamespace(id="repo-1", owner_id="owner-1", source="github")

    class FakeSession:
        def get(self, model, record_id):
            return repository if record_id == repository.id else None

    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id="owner-1", is_active=True)
    app.dependency_overrides[get_db] = lambda: FakeSession()
    monkeypatch.setattr(
        "app.api.v1.repositories.list_github_pull_requests",
        lambda repository, owner: [{
            "number": 42,
            "title": "Fix startup issue",
            "state": "open",
            "merged": False,
            "draft": False,
            "author": "octocat",
            "head_branch": "fix/startup",
            "base_branch": "main",
            "url": "https://github.com/acme/app/pull/42",
            "created_at": "2026-11-20T10:00:00Z",
            "updated_at": "2026-11-20T11:00:00Z",
        }],
    )
    try:
        response = client.get("/api/v1/repositories/repo-1/pull-requests")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()[0]["number"] == 42
    assert response.json()[0]["title"] == "Fix startup issue"
