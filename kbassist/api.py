"""FastAPI app: /api/ask, review queue, stats, sources, latest eval report, and the web UI."""
import json
from pathlib import Path
from typing import Literal, Optional
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .assistant import Assistant
from .store import Store

ROOT = Path(__file__).resolve().parent.parent
REFUSE_FALLBACK, REVIEW_FALLBACK = 0.6, 0.75  # tau from reports/eval_results.json (tuned on dev split)


def _tau() -> float:
    try:
        return json.loads((ROOT / "reports/eval_results.json").read_text())["tau_chosen_on_dev"]
    except Exception:
        return REFUSE_FALLBACK


def create_app(db_path: str | None = None) -> FastAPI:
    tau = _tau()
    assistant = Assistant(refuse_below=tau, review_below=round(tau + 0.15, 2))
    store = Store(db_path)
    app = FastAPI(title="Support Knowledge Assistant", version="1.0")

    class AskIn(BaseModel):
        question: str = Field(min_length=3, max_length=500)

    class FeedbackIn(BaseModel):
        helpful: bool

    class ResolveIn(BaseModel):
        action: Literal["approve", "correct", "reject"]
        answer: Optional[str] = Field(default=None, max_length=4000)
        note: Optional[str] = Field(default=None, max_length=1000)

    def row(r):
        return dict(r) if r else None

    @app.post("/api/ask")
    def ask(body: AskIn):
        q = body.question.strip()
        cur = store.curated(q)
        if cur:  # a human already answered this exact question
            text = cur["reviewer_answer"] or cur["answer"]
            qid = store.log(q, True, text, 1.0, cur["top_source"], "curated")
            return {"id": qid, "answered": True, "answer": text, "confidence": 1.0, "reviewed_by_human": True,
                    "sources": [], "status": "reviewed"}
        a = assistant.ask(q)
        review = "pending" if a.reason in ("low_coverage", "needs_review") else "none"
        qid = store.log(q, a.answered, a.text, a.confidence, a.sources[0]["section"] if a.sources else None,
                        a.reason, review)
        return {"id": qid, "answered": a.answered, "answer": a.text, "confidence": a.confidence,
                "reviewed_by_human": False, "sources": a.sources if a.answered else [],
                "status": {"ok": "answered", "needs_review": "answered_pending_review", "low_coverage": "refused"}[a.reason]}

    @app.post("/api/feedback/{qid}")
    def feedback(qid: int, body: FeedbackIn):
        if not store.feedback(qid, body.helpful):
            raise HTTPException(404, "unknown question id")
        return {"ok": True}

    @app.get("/api/review")
    def review(status: Literal["pending", "approved", "corrected", "rejected"] = "pending"):
        return [row(r) for r in store.queue(status)]

    @app.post("/api/review/{qid}")
    def resolve(qid: int, body: ResolveIn):
        r = store.get(qid)
        if not r:
            raise HTTPException(404, "unknown question id")
        if r["review_status"] != "pending":
            raise HTTPException(409, "already reviewed")
        if body.action == "correct" and not (body.answer and body.answer.strip()):
            raise HTTPException(422, "a correction needs answer text")
        if body.action == "reject" and not (body.note and body.note.strip()):
            raise HTTPException(422, "rejecting needs a short note explaining why")
        return row(store.resolve(qid, body.action, body.answer.strip() if body.answer else None, body.note))

    @app.get("/api/stats")
    def stats():
        return store.stats()

    @app.get("/api/sources")
    def sources():
        seen = {}
        for c in assistant.chunks:
            d = seen.setdefault(c.doc, {"doc": c.doc_title, "url": c.url, "chunks": 0})
            d["chunks"] += 1
        return list(seen.values())

    @app.get("/api/eval")
    def eval_report():
        p = ROOT / "reports/eval_results.json"
        if not p.exists():
            return JSONResponse({"error": "run python evals/run_evals.py first"}, status_code=404)
        return json.loads(p.read_text())

    @app.get("/api/health")
    def health():
        return {"ok": True, "chunks": len(assistant.chunks), "refuse_below": assistant.refuse_below}

    app.mount("/static", StaticFiles(directory=ROOT / "web"), name="static")

    @app.get("/")
    def index():
        return FileResponse(ROOT / "web/index.html")

    return app


app = create_app()
