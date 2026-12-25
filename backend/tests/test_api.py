import json
from datetime import timedelta

import pytest
from conftest import PW, login
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from app import grading
from app.api import labs as labs_api
from app.content import load_dir
from app.db import SessionLocal
from app.main import app
from app.models import Exam, LabSession, Question, RefreshToken, now
from app.config import settings

BUNDLE = load_dir(settings().content_dir)
QUESTIONS = {q["slug"]: q for q in BUNDLE["questions"]}
SECRET_FIELDS = {"answer", "explanation", "misconception", "criteria"}


def right(slug):
    q = QUESTIONS[slug]
    a = q["answer"]
    return a["accept"][0] if q["type"] == "predict" else a["model"] if q["type"] == "short" else a["value"]


def wrong(slug):
    q = QUESTIONS[slug]
    v = q["answer"].get("value")
    return {"mcq": lambda: (v + 1) % len(q["options"]), "troubleshoot": lambda: (v + 1) % len(q["options"]), "truefalse": lambda: not v,
            "multi": lambda: [i for i in range(len(q["options"])) if i not in v], "config": lambda: [1] if 1 not in v else [3],
            "predict": lambda: "nope", "short": lambda: "..."}[q["type"]]()


# ---------- content quality ----------
@pytest.mark.parametrize("slug", QUESTIONS)
def test_key_scores_full_and_wrong_answer_fails(slug):
    with SessionLocal() as db:
        q = db.scalar(select(Question).where(Question.slug == slug))
        assert grading.grade(q, {"value": right(slug)})[0] == 1.0
        assert grading.grade(q, {"value": wrong(slug)})[0] < grading.PASS


def test_selecting_everything_does_not_pass():
    for s, q in QUESTIONS.items():
        if q["type"] == "multi":
            with SessionLocal() as db:
                row = db.scalar(select(Question).where(Question.slug == s))
                assert grading.grade(row, {"value": list(range(len(q["options"])))})[0] < grading.PASS, s


def test_every_published_lesson_is_complete():
    asked = {q.get("lesson_slug") for q in BUNDLE["questions"]}
    for l in BUNDLE["lessons"]:
        kinds = {b["type"] for b in l["blocks"]}
        assert l["slug"] in asked and len(l["references"]) >= 2 and {"md", "table", "callout", "challenge"} <= kinds, l["slug"]


def test_every_track_has_lesson_questions_cards_and_concept_coverage():
    for t in BUNDLE["tracks"]:
        assert any(q["track"] == t["slug"] for q in BUNDLE["questions"]) and any(c["track"] == t["slug"] for c in BUNDLE["flashcards"])


def test_every_concept_has_enough_questions_to_be_mastered():
    from app.mastery import MIN_ATTEMPTS
    n = {c["slug"]: sum(c["slug"] in q["concepts"] for q in BUNDLE["questions"]) for c in BUNDLE["concepts"]}
    assert not {k: v for k, v in n.items() if v < MIN_ATTEMPTS}


# ---------- auth ----------
def test_everything_needs_login():
    c = TestClient(app)
    paths = app.openapi()["paths"]
    open_ok = {"/api/auth/login", "/api/auth/refresh", "/api/auth/logout", "/api/assets/{name}"}
    for p, ops in paths.items():
        if p in open_ok:
            continue
        for m in ops:
            url = p.replace("{eid}", "1").replace("{entity}", "tracks").replace("{slug}", "x").replace("{sid}", "x").replace("{mid}", "x").replace("{task}", "x")
            assert c.request(m, url, json={}).status_code == 401, f"{m} {p}"


def test_admin_area_is_admin_only(learner):
    for url in ("/api/admin/export", "/api/admin/health", "/api/admin/content/questions"):
        assert learner.get(url).status_code == 403


def test_login_is_rate_limited():
    c = TestClient(app)
    for _ in range(5):
        assert c.post("/api/auth/login", json={"email": "admin@example.com", "password": "x"}).status_code == 401
    assert c.post("/api/auth/login", json={"email": "admin@example.com", "password": PW}).status_code == 429


def test_refresh_rotates_and_replay_ends_all_sessions():
    c = login()
    h = {"X-Requested-With": "academy"}
    old = c.cookies["academy_refresh"]
    assert c.post("/api/auth/refresh").status_code == 400
    assert c.post("/api/auth/refresh", headers=h).status_code == 200
    with SessionLocal() as db:
        db.execute(update(RefreshToken).where(RefreshToken.revoked_at.is_not(None)).values(revoked_at=now() - timedelta(minutes=5)))
        db.commit()
    thief = TestClient(app, cookies={"academy_refresh": old})
    assert thief.post("/api/auth/refresh", headers=h).status_code == 401
    assert c.post("/api/auth/refresh", headers=h).status_code == 401


def test_logout_kills_the_refresh_token():
    c = login()
    tok = c.cookies["academy_refresh"]
    assert c.post("/api/auth/logout").status_code == 204
    assert TestClient(app, cookies={"academy_refresh": tok}).post("/api/auth/refresh", headers={"X-Requested-With": "academy"}).status_code == 401


# ---------- answers stay hidden ----------
def test_lesson_and_open_exam_never_expose_answers(learner):
    l = learner.get("/api/lessons/container-is-a-process").json()
    assert l["questions"] and not any(SECRET_FIELDS & set(q) for q in l["questions"])
    e = learner.post("/api/exams", json={"kind": "topic", "track": "docker", "count": 10}).json()
    assert len(e["items"]) == 10 and not any(SECRET_FIELDS & set(q) for q in e["items"])
    assert not any(SECRET_FIELDS & set(q) for q in learner.get(f"/api/exams/{e['id']}").json()["items"])
    # and practice mode cannot be used to look one up
    assert learner.post(f"/api/questions/{e['items'][0]['slug']}/answer", json={"value": 0}).status_code == 409
    done = learner.post(f"/api/exams/{e['id']}/submit").json()
    assert all(SECRET_FIELDS <= set(q) for q in done["items"]) and done["score"] == 0


def test_exam_scores_and_locks(learner):
    e = learner.post("/api/exams", json={"kind": "module", "module": "docker-isolation"}).json()
    assert len(e["items"]) == 10
    for i, q in enumerate(e["items"]):
        learner.put(f"/api/exams/{e['id']}/answer", json={"slug": q["slug"], "value": right(q["slug"]) if i < 9 else wrong(q["slug"])})
    r = learner.post(f"/api/exams/{e['id']}/submit").json()
    assert r["passed"] and 0.9 <= r["score"] < 1
    assert learner.put(f"/api/exams/{e['id']}/answer", json={"slug": e["items"][0]["slug"], "value": 0}).status_code == 409


def test_timed_exam_closes_at_the_deadline(learner):
    e = learner.post("/api/exams", json={"kind": "random", "count": 5, "minutes": 1}).json()
    with SessionLocal() as db:
        db.execute(update(Exam).values(started_at=now() - timedelta(minutes=3), deadline=now() - timedelta(minutes=2)))
        db.commit()
    assert learner.put(f"/api/exams/{e['id']}/answer", json={"slug": e["items"][0]["slug"], "value": right(e["items"][0]["slug"])}).status_code == 409
    assert learner.get(f"/api/exams/{e['id']}").json()["submitted_at"]


def test_diagnostic_covers_every_track(learner):
    e = learner.post("/api/exams", json={"kind": "diagnostic"}).json()
    assert {q["track"] for q in e["items"]} == {t["slug"] for t in BUNDLE["tracks"]} and len(e["items"]) == 22


def test_exams_are_private(learner, admin):
    e = learner.post("/api/exams", json={"kind": "random", "count": 2}).json()
    assert admin.get(f"/api/exams/{e['id']}").status_code == 404


# ---------- progress ----------
def levels(c):
    return {s["slug"]: s["level"] for s in c.get("/api/analytics").json()["skills"]}


def test_opening_a_lesson_proves_nothing(learner):
    learner.get("/api/lessons/container-is-a-process")
    learner.post("/api/study/ping", json={"lesson": "container-is-a-process"})
    assert set(levels(learner).values()) == {"unseen"}
    assert learner.post("/api/lessons/container-is-a-process/complete").status_code == 409


def test_mastery_needs_theory_and_a_passed_lab(learner, monkeypatch):
    for s, q in QUESTIONS.items():
        if "docker-namespaces" in q["concepts"]:
            r = learner.post(f"/api/questions/{s}/answer", json={"value": right(s)}).json()
            assert r["passed"] and r["explanation"]
    assert learner.post("/api/lessons/container-is-a-process/complete").status_code == 200
    assert levels(learner)["docker-namespaces"] == "proficient"
    pass_lab(learner, monkeypatch, "docker-isolation-evidence")
    assert levels(learner)["docker-namespaces"] == "mastered"


def test_repeated_mistakes_and_weak_concepts_surface(learner):
    for _ in range(2):
        learner.post("/api/questions/q-ov-rm/answer", json={"value": wrong("q-ov-rm")})
    a = learner.get("/api/analytics").json()
    assert a["mistakes"][0]["slug"] == "q-ov-rm" and a["mistakes"][0]["misses"] == 2 and a["weak"][0]["slug"] == "docker-overlay"
    assert any(r["kind"] == "weak" for r in learner.get("/api/dashboard").json()["recommendations"])
    learner.post("/api/questions/q-ov-rm/answer", json={"value": right("q-ov-rm")})
    assert not learner.get("/api/analytics").json()["mistakes"]


def test_study_time_cannot_be_inflated(learner):
    for _ in range(20):
        learner.post("/api/study/ping", json={"lesson": "cgroups-limits"})
    assert learner.get("/api/dashboard").json()["today_seconds"] <= 32


def test_spaced_repetition_intervals_grow_and_reset(learner):
    from app.api.learn import schedule
    from app.models import CardState
    s = CardState(ease=2.5, interval_days=0, reps=0, lapses=0)
    got = []
    for g in (2, 2, 2, 2):
        schedule(s, g)
        got.append(s.interval_days)
    assert got == [1, 4, 10, 25]
    schedule(s, 0)
    assert s.interval_days == 0 and s.lapses == 1 and s.due_at - s.last_at == timedelta(minutes=10) and s.ease < 2.5
    before = learner.get("/api/cards").json()
    learner.post(f"/api/cards/{before['cards'][0]['slug']}/review", json={"grade": 2})
    assert learner.get("/api/cards").json()["scheduled"] == 1


def test_project_milestone_needs_evidence(learner):
    u = "/api/projects/p-hardened-stack/milestones/image"
    assert learner.put(u, json={"done": True}).status_code == 422
    assert learner.put(u, json={"done": True, "evidence": "https://github.com/x/y/pull/1"}).json()["progress"]["image"]["done"]


# ---------- labs ----------
def fake_runner(monkeypatch, results):
    calls = []

    def f(method, path, body=None, timeout=45):
        calls.append((method, path))
        return {"results": results} if path.endswith("/check") else {}
    monkeypatch.setattr(labs_api, "runner", f)
    return calls


def pass_lab(c, monkeypatch, slug):
    lab = next(l for l in BUNDLE["labs"] if l["slug"] == slug)
    fake_runner(monkeypatch, [{"id": t["id"], "ok": True, "message": ""} for t in lab["tasks"]])
    s = c.post(f"/api/labs/{slug}/start").json()
    return c.post(f"/api/labs/sessions/{s['id']}/check").json()


def test_lab_flow_hints_and_partial_results(learner, admin, monkeypatch):
    fake_runner(monkeypatch, [{"id": "actual", "ok": True, "message": "ok"}])  # two tasks missing from the report
    v = learner.get("/api/labs/net-refused").json()
    assert v["debrief"] is None and all(not t["hints"] and t["hint_count"] for t in v["tasks"]) and not {"setup", "check"} & set(v)
    s = learner.post("/api/labs/net-refused/start").json()
    assert len(learner.post(f"/api/labs/sessions/{s['id']}/hint/healthy").json()["hints"]) == 1
    r = learner.post(f"/api/labs/sessions/{s['id']}/check").json()
    assert [x["ok"] for x in r["results"]] == [True, False, False] and not r["passed_at"] and r["debrief"] is None
    assert admin.post(f"/api/labs/sessions/{s['id']}/ticket").status_code == 404
    assert learner.post(f"/api/labs/sessions/{s['id']}/ticket").json()["ticket"]


def test_practical_exam_counts_only_labs_passed_inside_it(learner, monkeypatch):
    pass_lab(learner, monkeypatch, "terraform-review")
    e = learner.post("/api/exams", json={"kind": "practical", "track": "terraform", "count": 1}).json()
    assert learner.post(f"/api/exams/{e['id']}/submit").json()["score"] == 0
    e = learner.post("/api/exams", json={"kind": "practical", "track": "terraform", "count": 1}).json()
    pass_lab(learner, monkeypatch, "terraform-review")
    assert learner.post(f"/api/exams/{e['id']}/submit").json()["score"] == 1


def test_runner_down_is_reported_not_faked(learner):
    r = learner.post("/api/labs/net-refused/start")
    assert r.status_code == 503
    with SessionLocal() as db:
        assert db.scalar(select(LabSession)) is None


# ---------- admin ----------
def test_admin_edit_survives_reseed_and_validates(admin):
    from app import cli
    u = "/api/admin/content/tracks/linux"
    row = admin.get(u).json()
    assert admin.put(u, json={**row, "title": "Linux معدّل"}).status_code == 200
    cli.seed()
    assert admin.get(u).json()["title"] == "Linux معدّل"
    cli.seed(force=True)
    assert admin.get(u).json()["title"] == row["title"]
    q = admin.get("/api/admin/content/questions/q-ns-what").json()
    assert admin.put("/api/admin/content/questions/q-ns-what", json={**q, "answer": {"value": 9}}).status_code == 422
    assert admin.put("/api/admin/content/questions/q-ns-what", json={**q, "concepts": ["nope-x"]}).status_code == 422


def test_admin_creates_and_deletes(admin):
    u = "/api/admin/content/modules/new-module"
    assert admin.put(u + "?create=true", json={"slug": "new-module", "course": "docker-internals", "title": "جديد"}).status_code == 200
    assert admin.put(u + "?create=true", json={"slug": "new-module", "course": "docker-internals", "title": "جديد"}).status_code == 409
    assert admin.delete(u).status_code == 204


def test_export_import_round_trip_and_atomicity(admin):
    raw = admin.get("/api/admin/export").content
    r = admin.post("/api/admin/import", files={"file": ("c.json", raw)})
    assert r.status_code == 200 and r.json()["created"] == 0
    assert json.loads(admin.get("/api/admin/export").content) == json.loads(raw)
    bad = {"tracks": [{"slug": "ghost-track", "title": "x"}], "courses": [{"slug": "c1", "track": "missing-track", "title": "y"}]}
    assert admin.post("/api/admin/import", files={"file": ("c.json", json.dumps(bad))}).status_code == 422
    assert admin.get("/api/admin/content/tracks/ghost-track").status_code == 404
    from app import cli
    cli.seed(force=True)


def test_uploads_are_checked_by_content(admin):
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 64
    r = admin.post("/api/admin/assets", files={"file": ("a.png", png)})
    assert r.status_code == 201
    got = TestClient(app).get(r.json()["url"])
    assert got.status_code == 200 and got.headers["content-type"] == "image/png" and got.headers["x-content-type-options"] == "nosniff"
    assert admin.post("/api/admin/assets", files={"file": ("a.png", b"<svg onload=alert(1)>")}).status_code == 415
    assert TestClient(app).get("/api/assets/..%2f..%2fetc%2fpasswd").status_code == 404


def test_weak_secret_is_refused():
    from app.config import Settings
    with pytest.raises(ValueError):
        Settings(database_url="x", secret_key="change-me-change-me-change-me-change-me")
