"""Tool registry the factory chooses from, plus a deterministic gate on that choice.

Each tool declares (a) a precondition on the corpus and (b) intent signals that must appear in the
brief/requirements. The LLM proposes tools; a tool is attached only if the gate agrees. This is what
keeps a weather tool off an HR agent even when the small model gets enthusiastic.
"""
from __future__ import annotations

import ast
import datetime as dt
import json
import operator
import re
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Callable

from .docs import Document


@dataclass
class Tool:
    name: str
    description: str
    args: dict  # arg name -> description
    fn: Callable[..., str]
    intent: list[str] = field(default_factory=list)  # regexes over brief + requirements
    needs_csv: bool = False


# ---------- calculator: safe arithmetic only ----------
_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
    ast.Pow: operator.pow, ast.Mod: operator.mod, ast.USub: operator.neg, ast.UAdd: operator.pos,
    ast.FloorDiv: operator.floordiv,
}


def _eval(node):
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        if isinstance(node.op, ast.Pow) and abs(_eval(node.right)) > 10:
            raise ValueError("exponent too large")
        return _OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.operand))
    if isinstance(node, ast.Call) and getattr(node.func, "id", "") in ("round", "min", "max", "abs"):
        fn = {"round": round, "min": min, "max": max, "abs": abs}[node.func.id]
        return fn(*[_eval(a) for a in node.args])
    raise ValueError(f"unsupported expression element: {ast.dump(node)[:60]}")


def calculator(expression: str) -> str:
    expr = re.sub(r"(?i)\b(?:usd|inr|rs)\b\.?|\$", "", expression)
    expr = re.sub(r"(?<=\d),(?=\d)", "", expr)  # thousands separators only; keeps max(2, 5)
    expr = expr.replace("%", "/100").replace("^", "**")
    expr = re.sub(r"(?<=[\d)])\s*[x×]\s*(?=[\d(])", "*", expr)  # "3 x 4" -> 3*4, leaves max() alone
    try:
        val = _eval(ast.parse(expr.strip(), mode="eval"))
    except Exception as e:
        return f"ERROR: cannot evaluate {expression!r}: {e}"
    if isinstance(val, float):
        val = round(val, 4)
    return f"{expression} = {val}"


# ---------- current date ----------
def current_date(add_days: int | str = 0) -> str:
    today = dt.date.today()
    try:
        n = int(float(add_days or 0))
    except ValueError:
        n = 0
    out = f"Today is {today.isoformat()} ({today:%A})."
    if n:
        d = today + dt.timedelta(days=n)
        out += f" {n} days from today is {d.isoformat()} ({d:%A})."
    return out


# ---------- weather (open-meteo, keyless) ----------
def weather(location: str) -> str:
    try:
        q = urllib.parse.urlencode({"name": location, "count": 1})
        with urllib.request.urlopen(f"https://geocoding-api.open-meteo.com/v1/search?{q}", timeout=15) as r:
            geo = json.loads(r.read()).get("results") or []
        if not geo:
            return f"ERROR: unknown location {location!r}"
        g = geo[0]
        q = urllib.parse.urlencode({
            "latitude": g["latitude"], "longitude": g["longitude"],
            "current": "temperature_2m,wind_speed_10m,precipitation",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum", "forecast_days": 3,
        })
        with urllib.request.urlopen(f"https://api.open-meteo.com/v1/forecast?{q}", timeout=15) as r:
            w = json.loads(r.read())
        return f"{g['name']}, {g.get('country', '')}: current={w.get('current')} daily={w.get('daily')}"
    except Exception as e:
        return f"ERROR: weather lookup failed: {e}"


# ---------- CSV lookup (bound to the corpus at runtime) ----------
def make_csv_lookup(docs: list[Document]) -> Callable[..., str]:
    tables = {d.name: d for d in docs if d.kind == "csv"}

    def csv_lookup(query: str, column: str = "", file: str = "") -> str:
        terms = [t for t in re.findall(r"[\w\-.]+", query.lower()) if len(t) > 1]
        out = []
        for name, d in tables.items():
            if file and file not in name:
                continue
            scored = []
            for row in d.rows:
                hay = (row.get(column, "") if column in row else " ".join(map(str, row.values()))).lower()
                hits = sum(t in hay for t in terms)
                exact = any(t == str(v).lower() for t in terms for v in row.values())
                if hits:
                    scored.append((hits + (5 if exact else 0), row))
            scored.sort(key=lambda x: -x[0])
            best = scored[0][0] if scored else 0
            # only the best-matching rows: 'ballast pump mechanical seal' must not also return
            # every other pump and seal (the model then priced all of them)
            for _, row in [s for s in scored if s[0] == best][:8]:
                out.append(f"[{name}] " + "; ".join(f"{k}: {v}" for k, v in row.items()))
        return "\n".join(out) if out else f"NO MATCH in catalogue for {query!r}"

    return csv_lookup


REGISTRY: dict[str, Tool] = {
    "csv_lookup": Tool(
        "csv_lookup",
        "Exact lookup of rows in the CSV data files (catalogues, price lists, tables).",
        {"query": "words or codes to match, e.g. a part number or item name",
         "column": "optional column to search in", "file": "optional CSV file name"},
        fn=lambda **k: "csv_lookup not bound",
        intent=[r"catalog", r"look ?up", r"price list", r"\bstock\b", r"part number", r"inventory",
                r"\bsku\b", r"table", r"spreadsheet", r"\bcsv\b", r"lead time"],
        needs_csv=True,
    ),
    "calculator": Tool(
        "calculator",
        "Evaluate an arithmetic expression, e.g. '3 * 412.50 * 1.12'.",
        {"expression": "arithmetic expression using + - * / ( ) and numbers"},
        fn=calculator,
        intent=[r"calculat", r"comput", r"\btotal\b", r"\bcost", r"estimat", r"\bsum\b", r"how much",
                r"surcharge", r"discount", r"\bquote\b", r"budget amount", r"convert"],
    ),
    "current_date": Tool(
        "current_date",
        "Today's date, optionally plus N days (for deadlines and delivery dates).",
        {"add_days": "integer number of days to add to today (0 for just today)"},
        fn=current_date,
        intent=[r"\btoday\b", r"current date", r"delivery date", r"due date", r"deadline", r"how long until",
                r"from now", r"expected (?:delivery|arrival)", r"days? (?:from|until)", r"\bschedule\b"],
    ),
    "weather": Tool(
        "weather",
        "Current weather and 3-day forecast for a named place (open-meteo).",
        {"location": "city or port name"},
        fn=weather,
        intent=[r"weather", r"forecast", r"temperature", r"\bwind", r"\brain", r"sea state", r"storm",
                r"climate"],
    ),
}


def gate(name: str, text: str, docs: list[Document]) -> tuple[bool, str]:
    """Deterministic check that a tool is justified. Returns (allowed, evidence)."""
    tool = REGISTRY.get(name)
    if tool is None:
        return False, "not in registry"
    if tool.needs_csv and not any(d.kind == "csv" for d in docs):
        return False, "no CSV in the document folder"
    low = text.lower()
    for pat in tool.intent:
        m = re.search(pat, low)
        if m:
            s = max(0, m.start() - 40)
            return True, f'intent signal "{m.group(0)}" in: ...{low[s:m.end() + 40].strip()}...'
    return False, "no intent signal for this tool in the brief or requirements"


def bind(names: list[str], docs: list[Document]) -> dict[str, Tool]:
    out = {}
    for n in names:
        t = REGISTRY[n]
        if n == "csv_lookup":
            t = Tool(t.name, t.description, t.args, make_csv_lookup(docs), t.intent, t.needs_csv)
        out[n] = t
    return out
