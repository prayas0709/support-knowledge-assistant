# Support Knowledge Assistant, with evals

**Live demo:** https://support-knowledge-assistant-ufnk.onrender.com - seeded demo data, no login. Hosted on the Render free tier, so the first click after idle can take up to a minute to wake.

A support assistant that answers repeat questions **with citations**, **refuses when the docs don't cover the question**, sends the hard cases to a **human review queue**, and **measures its own quality** on an 86-question eval set.

Portfolio project built on synthetic scenario data: the "client" is fictional, the knowledge base is a public docs set (chapters of [Pro Git](https://github.com/progit/progit2), CC BY-NC-SA 3.0). It is not client work.

![UI](docs/screenshot-ask.png)

## The client problem

A support team answers the same questions all day, slowly and inconsistently, and cannot tell whether an automated answer is right. The two failure modes that cost money are a **confident wrong answer** and an **answer to something out of scope**. So this project is built around measuring both, not around the chat box.

## What I built

| Piece | What it does |
|---|---|
| `kbassist/ingest.py` | Splits 11 doc chapters into 107 citable passages (keeps code blocks whole, merges tiny intro sections). |
| `kbassist/retrieval.py` | BM25 from scratch: stemming, small synonym map, heading boost, phrase bonus, "how-to" bias toward passages with commands. |
| `kbassist/assistant.py` | Picks the most relevant paragraphs of the best passages, cites up to 3 sources, computes a confidence score, **refuses below a threshold**. |
| `kbassist/store.py`, `api.py` | SQLite log of every question, review queue, feedback, FastAPI endpoints. |
| `web/` | Chat UI with citation cards and confidence meter, review queue, quality dashboard, sources page. No build step, no CDN. |
| `evals/` | 70 answerable + 16 out-of-scope questions, dev/test split, threshold sweep, failure list. |

### The review loop
1. Refused question, low-confidence answer (confidence under threshold + 0.15) or a thumbs-down goes to the **Review queue**.
2. A reviewer approves, corrects (text required) or rejects (note required). No double review.
3. Approved and corrected answers are **served next time the same question is asked**, marked "Reviewed by a human".

## Quality (latest run, `reports/eval_report.md`)

Refusal threshold was tuned on the **dev** split only. Headline numbers are the **test** split (56 questions).

| Metric | Test |
|---|---|
| Right document ranked 1st | 84.8% |
| Right document in top 3 | 97.8% |
| Answer correct (right fact **and** right citation) | 67.4% |
| False refusals (answerable, but refused) | 10.9% |
| Wrong answers (answered, but wrong) | 21.7% |
| Out-of-scope refused | 90.0% |

Read this honestly: retrieval finds the right chapter almost always, but the **answer step is the weak link**. It is extractive, so it sometimes shows the right chapter's wrong paragraph. Caveats:
- The answer check is a substring match on the expected fact, strict on wording.
- I read the failure list while improving retrieval, so the test split is not perfectly untouched. Treat the numbers as a baseline, not a guarantee.
- Out-of-scope questions that reuse Git vocabulary ("sign commits with GPG", "cherry-pick") are the hardest refusals. Lexical coverage cannot tell them apart from in-scope ones.

## Why extractive, and what I would do next
Every sentence shown comes from the docs, so the assistant cannot invent anything (a test enforces this). `Assistant.generate` is the one seam to swap in an LLM that writes from the retrieved passages. Next steps, in order of expected value: an embedding reranker for retrieval, an LLM answer step graded by an LLM-judge plus the existing substring check, and a larger eval set built from real tickets.

## Run it
```bash
pip install -r requirements.txt
python evals/run_evals.py          # writes reports/eval_report.md
python -m uvicorn kbassist.api:app --reload
# open http://localhost:8000
pytest                             # 11 tests: retrieval, extractive guarantee, review flow, API
```

## API
`POST /api/ask {question}` -> answer, confidence, sources, status (`answered`, `answered_pending_review`, `refused`, `reviewed`)
`POST /api/feedback/{id} {helpful}` | `GET /api/review?status=` | `POST /api/review/{id} {action, answer?, note?}` | `GET /api/stats` | `GET /api/eval` | `GET /api/sources`

More: [architecture and decisions](docs/ARCHITECTURE.md), [client discovery one-pager](docs/CLIENT_DISCOVERY.md).
