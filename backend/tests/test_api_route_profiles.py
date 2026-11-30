"""Check that assembling one API profile cannot alter another profile's routes.

Plain language:
    The local tools and public reader interface must keep their own available
    URLs. Two public applications must also keep separate request counters.

Technical role:
    Exercise app factories and public rate-limit middleware with fake answering
    and ledger dependencies, without loading a corpus or calling a provider.
"""

from archivist.api import public_routes

from fastapi.testclient import TestClient

from archivist.api import web_api
from archivist.config.exposure_profile import ExposureSettings


def test_creating_public_apps_leaves_development_registration_unchanged():
    development = web_api.create_app(ExposureSettings.development())
    routes_before = tuple(development.routes)
    public_one = web_api.create_app(ExposureSettings.public_demo(monthly_budget_usd="5.00"))
    public_two = web_api.create_app(ExposureSettings.public_demo(monthly_budget_usd="5.00"))

    assert public_one is not public_two
    assert public_one is not development
    assert web_api.create_app(ExposureSettings.development()) is development
    assert tuple(development.routes) == routes_before
    for public in (public_one, public_two):
        paths = {route.path for route in public.routes}
        assert "/api/projects/current/question" in paths
        assert "/api/projects/{project_id}/question" not in paths
        assert "/api/projects" not in paths
        assert "/api/costs/settings" not in paths


def test_public_apps_keep_independent_request_counters(monkeypatch):
    class FakeLedger:
        def record_public_request_observation(self, **_fields):
            pass

    calls = []

    def fake_question(request, _settings):
        calls.append(request.question)
        return {"answer": "Synthetic response.", "sources": []}

    monkeypatch.setattr(public_routes, "UsageLedger", FakeLedger)
    monkeypatch.setattr(public_routes, "_run_public_question", fake_question)
    settings = ExposureSettings.public_demo(
        monthly_budget_usd="5.00", requests_per_minute=1, global_requests_per_minute=10
    )
    first = TestClient(web_api.create_app(settings))
    second = TestClient(web_api.create_app(settings))
    url = "/api/projects/current/question"
    payload = {"question": "Synthetic question?"}

    assert first.post(url, json=payload).status_code == 200
    blocked = first.post(url, json=payload)
    assert blocked.status_code == 429
    assert blocked.json()["detail"]["code"] == "request_limit"
    assert second.post(url, json=payload).status_code == 200
    assert second.post(url, json=payload).status_code == 429
    assert calls == ["Synthetic question?", "Synthetic question?"]
