"""Load a document folder: PDF, Markdown, text and CSV. Unknown types are listed, not silently dropped."""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from pathlib import Path

from pypdf import PdfReader

TEXT_EXT = {".md", ".txt", ".markdown", ".rst"}


@dataclass
class Document:
    name: str  # file name, used as the citation id
    kind: str  # pdf | text | csv
    text: str
    rows: list[dict] = field(default_factory=list)  # CSV only
    columns: list[str] = field(default_factory=list)

    @property
    def words(self) -> int:
        return len(self.text.split())


def _csv_text(rows: list[dict], columns: list[str]) -> str:
    # One line per row, "col: value" pairs, so retrieval can match any field.
    return "\n".join("; ".join(f"{c}: {r.get(c, '')}" for c in columns) for r in rows)


def load_folder(folder: str | Path) -> tuple[list[Document], list[str]]:
    folder = Path(folder)
    docs: list[Document] = []
    skipped: list[str] = []
    for p in sorted(folder.rglob("*")):
        if not p.is_file() or p.name.startswith("."):
            continue
        ext = p.suffix.lower()
        name = p.relative_to(folder).as_posix()
        try:
            if ext == ".pdf":
                reader = PdfReader(str(p))
                text = "\n".join((pg.extract_text() or "") for pg in reader.pages)
                docs.append(Document(name, "pdf", text.strip()))
            elif ext in TEXT_EXT:
                docs.append(Document(name, "text", p.read_text(encoding="utf-8", errors="replace")))
            elif ext == ".csv":
                raw = p.read_text(encoding="utf-8-sig", errors="replace")
                reader = csv.DictReader(io.StringIO(raw))
                rows = [dict(r) for r in reader]
                cols = list(reader.fieldnames or [])
                docs.append(Document(name, "csv", _csv_text(rows, cols), rows, cols))
            else:
                skipped.append(name)
        except Exception as e:  # a corrupt file must not kill an unattended run
            skipped.append(f"{name} (unreadable: {e})")
    empty = [d.name for d in docs if not d.text.strip()]
    skipped += [f"{n} (no extractable text, scanned PDF?)" for n in empty]
    return [d for d in docs if d.text.strip()], skipped
