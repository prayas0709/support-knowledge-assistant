import pytest
from fastapi.testclient import TestClient
from kbassist.api import create_app


@pytest.fixture()
def client(tmp_path):
    return TestClient(create_app(str(tmp_path / "t.db")))


def ask(c, q):
    r = c.post("/api/ask", json={"question": q})
    assert r.status_code == 200, r.text
    return r.json()


def test_answers_with_citations(client):
    r = ask(client, "How do I list my stashes?")
    assert r["answered"] and r["sources"] and "git stash list" in r["answer"]
    assert r["sources"][0]["url"].startswith("https://github.com/progit/progit2/")


def test_refuses_and_queues_out_of_scope(client):
    r = ask(client, "What does GitHub Copilot cost per month?")
    assert not r["answered"] and r["status"] == "refused" and r["sources"] == []
    q = client.get("/api/review").json()
    assert len(q) == 1 and q[0]["reason"] == "low_coverage"


def test_validation(client):
    assert client.post("/api/ask", json={"question": "hi"}).status_code == 422
    assert client.post("/api/ask", json={}).status_code == 422


def test_review_correct_then_served_next_time(client):
    q = "How do I use git bisect to find a bad commit?"
    first = ask(client, q)
    assert not first["answered"]
    rid = client.get("/api/review").json()[0]["id"]
    # a correction needs text; a rejection needs a note
    assert client.post(f"/api/review/{rid}", json={"action": "correct"}).status_code == 422
    assert client.post(f"/api/review/{rid}", json={"action": "reject"}).status_code == 422
    ok = client.post(f"/api/review/{rid}", json={"action": "correct", "answer": "Use `git bisect start`, then mark commits good or bad."})
    assert ok.status_code == 200 and ok.json()["review_status"] == "corrected"
    assert client.post(f"/api/review/{rid}", json={"action": "approve"}).status_code == 409  # no double review
    again = ask(client, q.upper())  # same question, different casing
    assert again["answered"] and again["reviewed_by_human"] and "git bisect start" in again["answer"]
    assert client.get("/api/review").json() == []


def test_thumbs_down_queues_an_answered_question(client):
    r = ask(client, "How do I create an annotated tag?")
    assert r["answered"]
    assert client.post(f"/api/feedback/{r['id']}", json={"helpful": False}).status_code == 200
    items = client.get("/api/review").json()
    assert any(i["id"] == r["id"] and i["reason"] == "thumbs_down" for i in items)
    assert client.post("/api/feedback/9999", json={"helpful": True}).status_code == 404


def test_stats_and_sources(client):
    ask(client, "How do I list my stashes?")
    s = client.get("/api/stats").json()
    assert s["total"] == 1
    assert len(client.get("/api/sources").json()) == 11
    assert client.get("/").status_code == 200
