"""Update #22: "Syllabus updated" notice for exams added from the library. Run with:  pytest -q"""
import copy
import json

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient

from app.core import priority as priority_module
from app.core.catalog import CatalogError, CatalogExam, get_catalog, load_catalog
from app.core.library_update import pending_changes
from app.main import app
from app.routes import catalog as catalog_routes
from app.routes import library_update as update_routes
from app.schemas import syllabus as syllabus_schemas


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def make_user(client, name="Ravi", email="ravi@test.com"):
    client.post("/api/auth/register", json={"name": name, "email": email, "password": "secret123"})
    token = client.post("/api/auth/login", data={"username": email, "password": "secret123"}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def auth(client):
    return make_user(client)


V1 = {
    "id": "demo",
    "name": "Demo Exam",
    "short_name": "Demo",
    "category": "ssc",
    "conducting_body": "Demo Commission",
    "description": "A demo.",
    "eligibility": "Anyone.",
    "official_url": "https://example.gov.in",
    "last_verified": "2026-12-01",
    "version": 1,
    "stages": [{"name": "Only stage"}],
    "subjects": [
        {"name": "Maths", "topics": ["Algebra", "Geometry", "Statistics", "Trains"]},
        {"name": "English", "topics": ["Grammar"]},
    ],
}


def v2():
    """Version 2: Probability added, Trains dropped, Geometry renamed, a new subject."""
    exam = copy.deepcopy(V1)
    exam["version"] = 2
    exam["subjects"] = [
        {"name": "Maths", "topics": ["Algebra", "Geometry and Mensuration", "Statistics", "Probability"]},
        {"name": "English", "topics": ["Grammar"]},
        {"name": "Computers", "topics": ["MS Office"]},
    ]
    exam["changelog"] = [
        {
            "version": 2,
            "date": "2026-12-12",
            "summary": "New notice: probability and a computer section added.",
            "added": [{"subject": "Maths", "topic": "Probability"}, {"subject": "Computers", "topic": "MS Office"}],
            "removed": [{"subject": "Maths", "topic": "Trains"}],
            "renamed": [{"subject": "Maths", "old": "Geometry", "new": "Geometry and Mensuration"}],
        }
    ]
    return exam


@pytest.fixture
def library(monkeypatch):
    """The library as a dict we can swap between versions during a test."""
    current = {"demo": CatalogExam.model_validate(V1)}
    for module in (catalog_routes, priority_module, update_routes, syllabus_schemas):
        monkeypatch.setattr(module, "get_catalog", lambda: current)

    def publish(data):
        current["demo"] = CatalogExam.model_validate(data)

    return publish


def add_demo(client, auth):
    return client.post("/api/catalog/exams/demo/add", json={}, headers=auth).json()


def my_topics(client, auth, exam_id):
    out = {}
    for s in client.get(f"/api/exams/{exam_id}/subjects", headers=auth).json():
        for t in client.get(f"/api/subjects/{s['id']}/topics", headers=auth).json():
            out[(s["name"], t["name"])] = t
    return out


def get_update(client, auth, exam_id):
    r = client.get(f"/api/exams/{exam_id}/library-update", headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


def apply(client, auth, exam_id, **body):
    return client.post(f"/api/exams/{exam_id}/library-update", json=body, headers=auth)


# ---------- the library files ----------
def _broken(**changes):
    exam = v2()
    exam.update(changes)
    return exam


@pytest.mark.parametrize(
    "data, message",
    [
        (_broken(changelog=[]), "changelog must have exactly one entry"),  # version 2 without saying why
        (_broken(version=3), "changelog must have exactly one entry"),  # version 3 but only a v2 entry
        ({**V1, "changelog": v2()["changelog"]}, "changelog must have exactly one entry"),  # entry beyond version
        (_broken(changelog=[{**v2()["changelog"][0], "date": "12-12-2026"}]), "date"),
        (_broken(changelog=[{**v2()["changelog"][0], "added": [{"subject": "Maths", "topic": "Calculus"}]}]), "is not in subject"),
        (_broken(changelog=[{**v2()["changelog"][0], "removed": [{"subject": "Maths", "topic": "Algebra"}]}]), "is still in subject"),
        (_broken(changelog=[{**v2()["changelog"][0], "renamed": [{"subject": "Maths", "old": "A", "new": "B"}]}]), "is not in subject"),
    ],
)
def test_a_bad_changelog_is_refused(tmp_path, data, message):
    (tmp_path / "demo.json").write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(CatalogError) as exc:
        load_catalog(tmp_path)
    assert "demo.json" in str(exc.value) and message in str(exc.value)


def test_real_library_files_have_complete_changelogs():
    for exam in get_catalog().values():
        assert sorted(c.version for c in exam.changelog) == list(range(2, exam.version + 1)), exam.id


# ---------- combining several versions ----------
def _chain(*entries, subjects):
    data = copy.deepcopy(V1)
    data["version"] = len(entries) + 1
    data["subjects"] = subjects
    data["changelog"] = [{"version": i + 2, "date": "2026-12-12", "summary": "x", **e} for i, e in enumerate(entries)]
    return CatalogExam.model_validate(data)


def test_added_then_removed_reaches_nobody():
    exam = _chain(
        {"added": [{"subject": "Maths", "topic": "Calculus"}]},
        {"removed": [{"subject": "Maths", "topic": "Calculus"}]},
        subjects=[{"name": "Maths", "topics": ["Algebra"]}],
    )
    p = pending_changes(exam, 1)
    assert (p.added, p.removed, p.renamed) == ([], [], {})
    assert pending_changes(exam, 2).removed == [("Maths", "Calculus")]  # but someone on v2 has it


def test_renamed_twice_is_one_rename_and_renamed_then_removed_is_a_removal():
    twice = _chain(
        {"renamed": [{"subject": "Maths", "old": "Algebra", "new": "Algebra I"}]},
        {"renamed": [{"subject": "Maths", "old": "Algebra I", "new": "Basic algebra"}]},
        subjects=[{"name": "Maths", "topics": ["Basic algebra"]}],
    )
    assert pending_changes(twice, 1).renamed == {("Maths", "Algebra"): "Basic algebra"}
    gone = _chain(
        {"renamed": [{"subject": "Maths", "old": "Algebra", "new": "Algebra I"}]},
        {"removed": [{"subject": "Maths", "topic": "Algebra I"}]},
        subjects=[{"name": "Maths", "topics": ["Geometry"]}],
    )
    p = pending_changes(gone, 1)
    assert (p.removed, p.renamed) == ([("Maths", "Algebra")], {})


def test_removed_then_added_back_is_nothing_and_added_then_renamed_adds_the_new_name():
    back = _chain(
        {"removed": [{"subject": "Maths", "topic": "Algebra"}]},
        {"added": [{"subject": "Maths", "topic": "Algebra"}]},
        subjects=[{"name": "Maths", "topics": ["Algebra"]}],
    )
    assert (pending_changes(back, 1).added, pending_changes(back, 1).removed) == ([], [])
    renamed_new = _chain(
        {"added": [{"subject": "Maths", "topic": "Calc"}]},
        {"renamed": [{"subject": "Maths", "old": "Calc", "new": "Calculus"}]},
        subjects=[{"name": "Maths", "topics": ["Algebra", "Calculus"]}],
    )
    assert pending_changes(renamed_new, 1).added == [("Maths", "Calculus")]


# ---------- the API ----------
def test_no_notice_while_the_library_is_unchanged(client, auth, library):
    exam = add_demo(client, auth)
    assert (exam["catalog_version"], exam["update_available"]) == (1, False)
    assert get_update(client, auth, exam["id"])["update_available"] is False


def test_hand_made_and_other_users_exams_are_404(client, auth, library):
    mine = client.post("/api/exams", json={"name": "Mine"}, headers=auth).json()
    assert mine["update_available"] is False and mine["catalog_version"] is None
    assert client.get(f"/api/exams/{mine['id']}/library-update", headers=auth).status_code == 404
    exam = add_demo(client, auth)
    other = make_user(client, "Sita", "sita@test.com")
    assert client.get(f"/api/exams/{exam['id']}/library-update", headers=other).status_code == 404
    assert apply(client, other, exam["id"]).status_code == 404


def test_a_new_version_shows_what_changed_for_you(client, auth, library):
    exam = add_demo(client, auth)
    library(v2())
    listed = client.get("/api/exams", headers=auth).json()
    assert listed[0]["update_available"] is True

    u = get_update(client, auth, exam["id"])
    assert (u["your_version"], u["latest_version"]) == (1, 2)
    assert [n["summary"] for n in u["notes"]] == ["New notice: probability and a computer section added."]
    assert [(a["subject"], a["topic"], a["new_subject"]) for a in u["added"]] == [
        ("Maths", "Probability", False),
        ("Computers", "MS Office", True),
    ]
    assert [(r["topic"], r["status"]) for r in u["removed"]] == [("Trains", "not_started")]
    assert [(r["old"], r["new"]) for r in u["renamed"]] == [("Geometry", "Geometry and Mensuration")]


def test_only_what_affects_your_copy_is_listed(client, auth, library):
    exam = add_demo(client, auth)
    topics = my_topics(client, auth, exam["id"])
    maths_id = topics[("Maths", "Algebra")]["subject_id"]
    client.post(f"/api/subjects/{maths_id}/topics", json={"name": "probability"}, headers=auth)  # already added by hand
    client.delete(f"/api/topics/{topics[('Maths', 'Trains')]['id']}", headers=auth)  # already deleted
    library(v2())
    u = get_update(client, auth, exam["id"])
    assert [a["topic"] for a in u["added"]] == ["MS Office"]
    assert u["removed"] == []


def test_apply_what_you_picked_and_keep_progress(client, auth, library, fake_db):
    exam = add_demo(client, auth)
    topics = my_topics(client, auth, exam["id"])
    geometry, trains = topics[("Maths", "Geometry")], topics[("Maths", "Trains")]
    client.patch(f"/api/topics/{geometry['id']}", json={"status": "done", "today": "2026-12-12"}, headers=auth)
    note = client.post("/api/notes", json={"title": "Trains tricks", "content": "x", "topic_id": trains["id"]}, headers=auth).json()
    library(v2())

    r = apply(
        client, auth, exam["id"],
        add=[{"subject": "Computers", "topic": "MS Office"}],  # Probability NOT picked
        rename=[{"subject": "Maths", "old": "Geometry"}],
        remove=[{"subject": "Maths", "topic": "Trains"}],
    )
    assert r.status_code == 200, r.text
    assert r.json() == {"added": 1, "renamed": 1, "removed": 1}

    after = my_topics(client, auth, exam["id"])
    renamed = after[("Maths", "Geometry and Mensuration")]
    assert renamed["id"] == geometry["id"] and renamed["status"] == "done"  # same topic, progress kept
    assert renamed["next_revision_at"] == "2026-12-13"
    assert ("Maths", "Trains") not in after and ("Maths", "Probability") not in after
    assert after[("Computers", "MS Office")]["status"] == "not_started"
    # The note about the removed topic is kept, just unlinked from it.
    kept = fake_db._db["notes"].find_one({"_id": ObjectId(note["id"])})
    assert kept is not None and kept["topic_id"] is None

    # Up to date now: the notice is gone, and nothing more can be applied.
    assert client.get("/api/exams", headers=auth).json()[0]["update_available"] is False
    assert get_update(client, auth, exam["id"])["update_available"] is False
    assert apply(client, auth, exam["id"], add=[{"subject": "Maths", "topic": "Probability"}]).status_code == 400


def test_dismiss_keeps_your_syllabus_as_it_is(client, auth, library):
    exam = add_demo(client, auth)
    before = my_topics(client, auth, exam["id"])
    library(v2())
    assert apply(client, auth, exam["id"]).json() == {"added": 0, "renamed": 0, "removed": 0}
    assert my_topics(client, auth, exam["id"]).keys() == before.keys()
    assert get_update(client, auth, exam["id"])["update_available"] is False
    assert apply(client, auth, exam["id"]).status_code == 200  # dismissing again is harmless


def test_picks_that_are_not_part_of_the_update_change_nothing(client, auth, library):
    exam = add_demo(client, auth)
    library(v2())
    r = apply(
        client, auth, exam["id"],
        add=[{"subject": "Computers", "topic": "MS Office"}, {"subject": "Maths", "topic": "Hacking"}],
    )
    assert r.status_code == 400
    assert ("Computers", "MS Office") not in my_topics(client, auth, exam["id"])  # checked before changing anything
    assert get_update(client, auth, exam["id"])["update_available"] is True


def test_a_later_version_only_brings_what_is_new_since_yours(client, auth, library):
    exam = add_demo(client, auth)
    library(v2())
    apply(client, auth, exam["id"], add=[{"subject": "Maths", "topic": "Probability"}])  # now on v2
    v3 = v2()
    v3["version"] = 3
    v3["subjects"][0]["topics"].append("Calculus")
    v3["changelog"].append(
        {"version": 3, "date": "2026-12-20", "summary": "Calculus added.", "added": [{"subject": "Maths", "topic": "Calculus"}]}
    )
    library(v3)
    u = get_update(client, auth, exam["id"])
    assert (u["your_version"], [n["version"] for n in u["notes"]]) == (2, [3])
    assert [a["topic"] for a in u["added"]] == ["Calculus"]
    assert u["removed"] == [] and u["renamed"] == []  # v2's changes were already reviewed
