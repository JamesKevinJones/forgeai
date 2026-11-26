"""Load prompt templates from prompts/*.md. Templates use $name placeholders (string.Template)."""
from pathlib import Path
from string import Template

DIR = Path(__file__).parent / "prompts"


def render(_template: str, /, **kw) -> str:
    return Template((DIR / f"{_template}.md").read_text(encoding="utf-8")).safe_substitute(**kw)
