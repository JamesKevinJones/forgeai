"""Render the synthetic demo sources in demos/_synthesis/ into the doc folders the factory reads.

Markdown sources become PDFs (so the factory exercises its PDF loader); the CSV is copied as-is.
Run: uv run python demos/make_docs.py
"""
import shutil
from pathlib import Path

from fpdf import FPDF

HERE = Path(__file__).parent
SETS = {"hr": HERE / "hr" / "docs", "procurement": HERE / "procurement" / "docs",
        "hr_v2": HERE / "hr_v2" / "docs"}  # hr_v2 = changed leave policy, for regression mode


def md_to_pdf(src: Path, dst: Path) -> None:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    for raw in src.read_text(encoding="utf-8-sig").splitlines():
        line = raw.rstrip()
        if not line:
            pdf.ln(3)
            continue
        if line.startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            pdf.set_font("Helvetica", "B", {1: 15, 2: 12}.get(level, 11))
            pdf.multi_cell(0, 7, line.lstrip("# ").strip(), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1)
            continue
        pdf.set_font("Helvetica", "", 10)
        text = "  - " + line[2:] if line.startswith("- ") else line
        pdf.multi_cell(0, 5, text, new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(dst))


def main() -> None:
    for name, out in SETS.items():
        out.mkdir(parents=True, exist_ok=True)
        for src in sorted((HERE / "_synthesis" / name).iterdir()):
            if src.suffix == ".md":
                md_to_pdf(src, out / (src.stem + ".pdf"))
            else:
                shutil.copy(src, out / src.name)
            print(f"{name}: {src.name}")


if __name__ == "__main__":
    main()
