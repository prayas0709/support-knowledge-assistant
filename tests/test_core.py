import json
from pathlib import Path
from kbassist.assistant import Assistant
from kbassist.ingest import load_chunks

ROOT = Path(__file__).resolve().parent.parent
CHUNKS = load_chunks()


def test_chunks_have_ids_and_urls():
    assert len(CHUNKS) > 80
    assert len({c.id for c in CHUNKS}) == len(CHUNKS)
    assert all(c.url.endswith(".asc") and c.text for c in CHUNKS)


def test_code_fences_are_never_split():
    assert all(c.text.count("```") % 2 == 0 for c in CHUNKS)


def test_eval_labels_are_valid():
    """Every expected fact must actually exist in the document it is labelled with."""
    rows = [json.loads(l) for l in (ROOT / "evals/eval_set.jsonl").read_text().splitlines()]
    assert len(rows) >= 50 and sum(not r["answerable"] for r in rows) >= 10
    for r in rows:
        if r["answerable"]:
            text = "\n".join(c.text for c in CHUNKS if c.doc == r["doc"]).lower()
            assert any(m.lower() in text for m in r["must"]), r["q"]


def test_answer_is_extractive():
    """Nothing in an answer may be invented: every line comes from the cited document."""
    a = Assistant(CHUNKS)
    r = a.ask("How do I rename a branch?")
    doc_text = "\n".join(c.text for c in CHUNKS if c.doc == r.sources[0]["id"].split("#")[0])
    for line in (l.strip() for l in r.text.splitlines() if l.strip()):
        assert line in doc_text


def test_refuses_unknown_topic_and_gibberish():
    a = Assistant(CHUNKS)
    assert not a.ask("What does GitHub Copilot cost?").answered
    assert not a.ask("zzz qqq xxyy").answered
