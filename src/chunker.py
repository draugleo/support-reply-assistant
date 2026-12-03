from __future__ import annotations

import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "corpus"
OUT = ROOT / "data" / "chunks.jsonl"

PREFIX = {"policies": "pol", "products": "prd", "tickets": "tkt"}
TICKET_RE = re.compile(r"^Ticket (FT-\d{5}):\s*(.+)$")


@dataclass
class Chunk:
    id: str
    doc_type: str
    source: str
    title: str
    heading: str
    text: str
    words: int


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def split_sections(markdown: str) -> tuple[str, str, list[tuple[str, str]]]:
    title, preamble_lines, sections = "", [], []
    current: tuple[str, list[str]] | None = None
    for line in markdown.splitlines():
        if line.startswith("# ") and not title:
            title = line[2:].strip()
        elif line.startswith("## "):
            if current:
                sections.append((current[0], "\n".join(current[1]).strip()))
            current = (line[3:].strip(), [])
        elif current:
            current[1].append(line)
        else:
            preamble_lines.append(line)
    if current:
        sections.append((current[0], "\n".join(current[1]).strip()))
    preamble = "\n".join(
        l for l in preamble_lines if not l.startswith("Last updated:")
    ).strip()
    return title, preamble, sections


def chunk_file(path: Path) -> list[Chunk]:
    folder = path.parent.name
    prefix = PREFIX[folder]
    doc_type = {"pol": "policy", "prd": "product", "tkt": "ticket"}[prefix]
    source = path.relative_to(ROOT).as_posix()
    title, preamble, sections = split_sections(path.read_text(encoding="utf-8"))
    chunks: list[Chunk] = []

    def add(chunk_id: str, heading: str, body: str, header: str) -> None:
        text = f"{header}\n\n{body}".strip()
        chunks.append(
            Chunk(chunk_id, doc_type, source, title, heading, text, len(text.split()))
        )

    if prefix == "pol" and preamble:
        add(f"pol:{path.stem}:intro", "Introduction", preamble, title)

    for heading, body in sections:
        if prefix == "tkt":
            m = TICKET_RE.match(heading)
            if not m:
                raise ValueError(f"{source}: unexpected ticket heading {heading!r}")
            ticket_id, ticket_title = m.groups()
            add(f"tkt:{ticket_id}", ticket_title, body,
                f"Past support ticket {ticket_id}: {ticket_title}")
        else:
            add(f"{prefix}:{path.stem}:{slugify(heading)}", heading, body,
                f"{title} > {heading}")
    return chunks


def build_chunks() -> list[Chunk]:
    chunks: list[Chunk] = []
    for folder in ("policies", "products", "tickets"):
        for path in sorted((CORPUS / folder).glob("*.md")):
            chunks.extend(chunk_file(path))
    ids = [c.id for c in chunks]
    dupes = sorted({i for i in ids if ids.count(i) > 1})
    if dupes:
        raise ValueError(f"duplicate chunk ids: {dupes}")
    return chunks


def main() -> int:
    chunks = build_chunks()
    OUT.parent.mkdir(exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        for c in chunks:
            f.write(json.dumps(asdict(c), ensure_ascii=False) + "\n")
    for doc_type in ("policy", "product", "ticket"):
        sizes = sorted(c.words for c in chunks if c.doc_type == doc_type)
        print(f"{doc_type:8} {len(sizes):4} chunks, words min {sizes[0]}, "
              f"median {sizes[len(sizes) // 2]}, max {sizes[-1]}")
    print(f"total    {len(chunks):4} chunks -> {OUT.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
