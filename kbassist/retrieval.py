"""BM25 retrieval with light stemming and a tiny synonym map. No external services."""
from __future__ import annotations
import math, re
from collections import Counter
from .ingest import Chunk

STOP = set("""a an and are as at be but by can could do does did for from how i if in into is it its me my of on or
our should so than that the their then there these they this to up us was we what when where which who why will with
would you your get use using want need way difference between mistake mistakenly keep stop step certain
much many make also ready tell know just really please best good""".split())

# Words people use in support questions mapped to the words the docs use.
SYNONYMS = {
    "undo": ["restore", "revert", "amend"], "delete": ["remove"], "erase": ["remove"],
    "rename": ["move"], "download": ["clone", "fetch"], "upload": ["push"], "copy": ["clone"],
    "shortcut": ["alias"], "ignore": ["gitignore"], "label": ["tag"], "bookmark": ["tag"],
    "temporarily": ["stash"], "shelve": ["stash"], "combine": ["merge"], "latest": ["recent"],
}


def stem(w: str) -> str:
    for suf in ("ations", "ation", "ings", "ing", "ies", "ied", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            return w[: -len(suf)] + ("y" if suf in ("ies", "ied") else "")
    return w


def tokens(text: str, expand: bool = False) -> list[str]:
    words = re.findall(r"[a-z][a-z0-9_.-]*", text.lower())
    out = []
    for w in words:
        for part in re.split(r"[-_.]+", w):
            if len(part) < 2 or part in STOP:
                continue
            out.append(stem(part))
            if expand:
                out += [stem(s) for s in SYNONYMS.get(part, [])]
    return out


class Index:
    def __init__(self, chunks: list[Chunk], k1: float = 1.4, b: float = 0.6):
        self.chunks, self.k1, self.b = chunks, k1, b
        # Section titles count three times: a heading is the strongest topic signal.
        self.docs = [Counter(tokens(c.text) + tokens(c.section) * 2 + tokens(c.doc_title)) for c in chunks]
        self.len = [sum(d.values()) for d in self.docs]
        self.seq = [tokens(c.text) for c in chunks]
        self.bigrams = [set(zip(t, t[1:])) for t in self.seq]
        self.code = ["```" in c.text for c in chunks]
        self.avg = sum(self.len) / len(self.len)
        df = Counter(t for d in self.docs for t in d)
        n = len(chunks)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self.max_idf = max(self.idf.values())

    def search(self, query: str, k: int = 5):
        q = tokens(query, expand=True)
        base = set(tokens(query))
        howto = bool(re.search(r"\b(how|command)\b", query.lower()))
        qset = [t for t in dict.fromkeys(q) if t in self.idf]
        scored = []
        for i, d in enumerate(self.docs):
            s = 0.0
            for t in qset:
                f = d.get(t, 0)
                if f:
                    w = 1.0 if t in base else 0.5  # synonyms count for less
                    s += w * self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg))
            if s > 0:
                # Phrase match: adjacent question words ("annotated tag") appearing together in the chunk.
                qb = list(zip(tokens(query), tokens(query)[1:]))
                s *= 1 + 0.12 * sum(bg in self.bigrams[i] for bg in qb)
                if self.code[i] and howto:  # how-to questions want the chunk with the command in it
                    s *= 1.15
                scored.append((s, i))
        scored.sort(reverse=True)
        return [(s, self.chunks[i], self.coverage(query, i)) for s, i in scored[:k]]

    def coverage(self, query: str, i: int) -> float:
        """Share of the question's information (idf mass) that this chunk contains.
        Out-of-scope questions usually match only generic words, so coverage is low."""
        base = list(dict.fromkeys(tokens(query)))
        # A word the docs never use is evidence the question is off-topic: weight it as rare.
        w = {t: self.idf.get(t, self.max_idf * 0.8) for t in base}
        total = sum(w.values())
        if not total:
            return 0.0
        # Credit a synonym hit, so "undo" is covered by a chunk that says "restore".
        def present(t):
            return t in self.docs[i] or any(stem(x) in self.docs[i] for x in SYNONYMS.get(t, []))
        return sum(w[t] for t in base if present(t)) / total
