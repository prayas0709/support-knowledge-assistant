"""Answering: pick the best passage, cite it, or refuse.

The generator is extractive on purpose: every sentence shown comes from the docs, so
nothing can be invented. `Assistant.generate` is the single seam to swap in an LLM later.
"""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from .ingest import Chunk, load_chunks, _split_blocks
from .retrieval import Index, tokens

REFUSAL = ("I can't answer that from the documentation I have (Pro Git: basics, branching, remotes, "
           "tags, stash). I've sent your question to a human reviewer.")


@dataclass
class Answer:
    question: str
    answered: bool
    text: str
    confidence: float
    sources: list[dict] = field(default_factory=list)
    reason: str = ""


class Assistant:
    def __init__(self, chunks: list[Chunk] | None = None, refuse_below: float = 0.55, review_below: float = 0.70):
        self.chunks = chunks or load_chunks()
        self.index = Index(self.chunks)
        self.refuse_below = refuse_below   # under this coverage: refuse
        self.review_below = review_below   # under this: answer, but queue for a human check

    def retrieve(self, question: str, k: int = 3):
        return self.index.search(question, k)

    def confidence(self, question: str, hits) -> float:
        if not hits:
            return 0.0
        return round(hits[0][2], 3)

    def trim(self, question: str, text: str, limit: int = 900) -> str:
        """Keep the most relevant units (in original order) up to `limit` characters.
        A unit is a paragraph plus the code block that follows it, so commands stay with their explanation."""
        if len(text) <= limit:
            return text
        units: list[str] = []
        for block in _split_blocks(text):
            if block.startswith("```") and units:
                units[-1] += "\n\n" + block
            else:
                units.append(block)
        q = set(tokens(question, expand=True))
        def score(u):  # question-word overlap, with a bonus for units that carry a command
            return len(q & set(tokens(u))) + (0.5 if "```" in u else 0)
        ranked = sorted(range(len(units)), key=lambda i: (-score(units[i]), i))
        keep, size = set(), 0
        best = score(units[ranked[0]])
        for i in ranked:
            if keep and (size + len(units[i]) > limit or score(units[i]) < 0.5 * best):
                continue  # drop paragraphs that mostly don't match the question
            keep.add(i)
            size += len(units[i])
        return "\n\n".join(units[i] for i in sorted(keep))

    def generate(self, question: str, hits) -> str:
        # Pool the top hits from the same document, then keep the most relevant paragraphs.
        top_doc = hits[0][1].doc
        pooled = "\n\n".join(c.text for _, c, _ in hits if c.doc == top_doc)
        return self.trim(question, pooled)

    def ask(self, question: str) -> Answer:
        question = question.strip()
        hits = self.retrieve(question)
        conf = self.confidence(question, hits)
        sources = [{"id": c.id, "doc": c.doc_title, "section": c.section, "url": c.url, "score": round(s, 2)}
                   for s, c, _ in hits]
        if not hits or conf < self.refuse_below:
            return Answer(question, False, REFUSAL, conf, sources[:1], "low_coverage")
        reason = "needs_review" if conf < self.review_below else "ok"
        return Answer(question, True, self.generate(question, hits), conf, sources, reason)
