"""Update #19: pattern history and official past papers in the exam library. Run with:  pytest -q"""
import json
from urllib.parse import urlparse

import pytest
from fastapi.testclient import TestClient

from app.core.catalog import CatalogError, CatalogExam, get_catalog, load_catalog
from app.main import app
from app.routes import catalog as catalog_routes


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def auth(client):
    email = "ravi@test.com"
    client.post("/api/auth/register", json={"name": "Ravi", "email": email, "password": "secret123"})
    token = client.post("/api/auth/login", data={"username": email, "password": "secret123"}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _demo(**changes) -> dict:
    exam = {
        "id": "demo",
        "name": "Demo Exam",
        "short_name": "Demo",
        "category": "civil_services",
        "conducting_body": "Demo Commission",
        "description": "A demo.",
        "eligibility": "Anyone.",
        "official_url": "https://example.gov.in",
        "last_verified": "2026-12-12",
        "version": 1,
        "stages": [
            {"name": "Prelims", "papers": [{"name": "GS I", "questions": 100, "marks": 200, "duration_min": 120}]},
            {"name": "Interview"},
        ],
        "subjects": [{"name": "Polity", "topics": ["Constitution"]}],
        "pattern_history": [
            {"year": 2011, "title": "Aptitude paper added", "details": "Paper II replaced the optional."},
            {"year": 2015, "title": "Paper II qualifying", "details": "33% needed.", "source_url": "https://example.gov.in/n.pdf"},
        ],
        "past_papers": [
            {"year": 2023, "stage": "Prelims", "paper": "GS I", "title": "Prelims 2023: GS I", "url": "https://example.gov.in/2023.pdf"},
            {"year": 2024, "stage": "Prelims", "paper": "GS I", "title": "Prelims 2024: GS I", "url": "https://example.gov.in/2024.pdf"},
            {"year": 2024, "stage": "Interview", "title": "Interview 2024 guide", "url": "https://example.gov.in/i.pdf"},
        ],
    }
    exam.update(changes)
    return exam


# ---------- the library files ----------
PAPER = {"year": 2024, "stage": "Prelims", "paper": "GS I", "title": "T", "url": "https://example.gov.in/x.pdf"}


@pytest.mark.parametrize(
    "changes, message",
    [
        ({"past_papers": [{**PAPER, "stage": "Mains"}]}, 'stage "Mains" is not one of'),
        ({"past_papers": [{**PAPER, "paper": "GS II"}]}, 'paper "GS II" is not in stage'),
        ({"past_papers": [{**PAPER, "url": "http://example.gov.in/x.pdf"}]}, "https://"),
        ({"past_papers": [PAPER, {**PAPER, "title": "Again"}]}, "listed twice"),
        ({"past_papers": [{**PAPER, "year": 1890}]}, "year"),
        ({"pattern_history": [{"year": 2015, "title": "T", "details": "D", "source_url": "http://x.gov.in"}]}, "https://"),
        ({"pattern_history": [{"year": 2015, "title": "T", "details": ""}]}, "details"),
    ],
)
def test_bad_history_or_papers_are_refused(tmp_path, changes, message):
    (tmp_path / "demo.json").write_text(json.dumps(_demo(**changes)), encoding="utf-8")
    with pytest.raises(CatalogError) as exc:
        load_catalog(tmp_path)
    assert "demo.json" in str(exc.value) and message in str(exc.value)


def _official(url: str) -> bool:
    host = urlparse(url).hostname or ""
    # Government sites, plus the two banking exam bodies (SBI moved from sbi.co.in to sbi.bank.in).
    return host.endswith((".gov.in", ".nic.in")) or host in ("ibps.in", "www.ibps.in", "sbi.co.in", "sbi.bank.in")


def test_every_exam_has_a_pattern_history_from_official_sources():
    for exam in get_catalog().values():
        # At least 2: CDS has changed little, and we only list changes we could verify.
        assert len(exam.pattern_history) >= 2, f"{exam.id}: needs a pattern history"
        for c in exam.pattern_history:
            assert c.source_url is None or _official(c.source_url), f"{exam.id}: {c.source_url}"


def test_past_papers_link_only_to_official_sites():
    for exam in get_catalog().values():
        for p in exam.past_papers:
            assert _official(p.url), f"{exam.id}: {p.url} is not an official site"


# ---------- the API ----------
@pytest.fixture
def demo_library(monkeypatch):
    library = {"demo": CatalogExam.model_validate(_demo())}
    monkeypatch.setattr(catalog_routes, "get_catalog", lambda: library)
    return library


def test_detail_has_history_newest_first(client, auth, demo_library):
    detail = client.get("/api/catalog/exams/demo", headers=auth).json()
    assert [c["year"] for c in detail["pattern_history"]] == [2015, 2011]
    assert detail["pattern_history"][1]["source_url"] is None


def test_past_papers_are_newest_first_with_marks_from_the_pattern(client, auth, demo_library):
    papers = client.get("/api/catalog/exams/demo", headers=auth).json()["past_papers"]
    assert [p["title"] for p in papers] == ["Prelims 2024: GS I", "Interview 2024 guide", "Prelims 2023: GS I"]
    gs = papers[0]
    assert (gs["total_marks"], gs["total_questions"], gs["duration_min"]) == (200, 100, 120)
    # A whole stage (no single paper) has no marks to fill in.
    assert papers[1]["paper"] is None and papers[1]["total_marks"] is None


def test_exams_without_papers_still_work(client, auth, monkeypatch):
    library = {"demo": CatalogExam.model_validate(_demo(past_papers=[], pattern_history=[]))}
    monkeypatch.setattr(catalog_routes, "get_catalog", lambda: library)
    detail = client.get("/api/catalog/exams/demo", headers=auth).json()
    assert detail["past_papers"] == [] and detail["pattern_history"] == []


def test_history_needs_login(client, demo_library):
    assert client.get("/api/catalog/exams/demo").status_code == 401
