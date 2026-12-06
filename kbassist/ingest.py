"""Turn AsciiDoc source files into small, citable chunks.

Each chunk keeps its document, heading path and a stable id so an answer can
point at the exact section it came from.
"""
from __future__ import annotations
import json, re
from dataclasses import dataclass, asdict
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
MAX_CHARS = 1400
MIN_CHARS = 450
REPO = "https://github.com/progit/progit2/blob/main/book/"


@dataclass
class Chunk:
    id: str
    doc: str
    doc_title: str
    section: str
    text: str
    url: str


def clean(text: str) -> str:
    out, in_code = [], False
    for line in text.splitlines():
        s = line.strip()
        if s == "----":
            in_code = not in_code
            out.append("```")
            continue
        if not in_code:
            if re.match(r"^\[\[.*\]\]$", s) or s.startswith(("[source", "[TIP]", "[NOTE]", "[WARNING]", "[CAUTION]", "image::", "//", "ifdef", "endif", "ifndef", "====")) and not s.startswith("===="):
                continue
            if s in ("====", "----"):
                continue
            line = re.sub(r"<<[^,>]+,([^>]+)>>", r"\1", line)
            line = re.sub(r"<<[^>]+>>", "", line)
            line = re.sub(r"\(\(\(.*?\)\)\)", "", line)
            line = re.sub(r"^\.(\w)", r"\1", line)
        out.append(line.rstrip())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


def _split_blocks(body: str) -> list[str]:
    """Paragraph blocks that never cut a code fence in half."""
    blocks, cur, in_code = [], [], False
    for line in body.splitlines():
        if line.strip() == "```":
            in_code = not in_code
        cur.append(line)
        if not in_code and not line.strip() and cur:
            blocks.append("\n".join(cur).strip())
            cur = []
    if cur:
        blocks.append("\n".join(cur).strip())
    return [b for b in blocks if b]


def chunk_document(slug: str, title: str, relpath: str, raw: str) -> list[Chunk]:
    sections: list[tuple[str, list[str]]] = []
    current, buf = title, []
    for line in raw.splitlines():
        m = re.match(r"^(={3,6})\s+(.*)$", line)
        if m:
            if buf:
                sections.append((current, buf))
            current, buf = m.group(2).strip(), []
        else:
            buf.append(line)
    sections.append((current, buf))

    chunks: list[Chunk] = []
    carry = ""  # tiny intro sections ride along with the next section instead of becoming noisy chunks
    for name, lines in sections:
        body = clean("\n".join(lines))
        if len(body) < 40:
            continue
        if len(body) < MIN_CHARS and (name, lines) is not sections[-1]:
            carry += body + "\n\n"
            continue
        body, carry = carry + body, ""
        pieces, cur = [], ""
        for block in _split_blocks(body):
            if cur and len(cur) + len(block) > MAX_CHARS:
                pieces.append(cur.strip())
                cur = ""
            cur += block + "\n\n"
        if cur.strip():
            pieces.append(cur.strip())
        for i, piece in enumerate(pieces):
            chunks.append(Chunk(
                id=f"{slug}#{len(chunks):02d}", doc=slug, doc_title=title,
                section=name if len(pieces) == 1 else f"{name} (part {i + 1})",
                text=piece, url=REPO + relpath))
    return chunks


def load_chunks(data_dir: Path = DATA) -> list[Chunk]:
    sources = json.loads((data_dir / "sources.json").read_text())
    chunks: list[Chunk] = []
    for slug, (title, rel) in sources.items():
        raw = (data_dir / "docs" / f"{slug}.adoc").read_text(encoding="utf-8")
        chunks.extend(chunk_document(slug, title, rel, raw))
    return chunks


if __name__ == "__main__":
    cs = load_chunks()
    print(f"{len(cs)} chunks from {len({c.doc for c in cs})} documents")
    print(json.dumps(asdict(cs[3]), indent=2)[:600])
