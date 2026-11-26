"""Deterministic text matching used by the guard, the eval generator and the judge.

These checks are the backbone of the 'distrust the pipeline' design: an LLM claim (a quote, a key
fact, a grounded answer) is only accepted if it survives these string-level checks.
"""
from __future__ import annotations

import re

WORD_NUM = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "eighteen": 18, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
    "ninety": 90, "hundred": 100,
}
STOP = set(
    "a an the of to in on for and or is are was were be been by with as at it its this that these those "
    "from what which who whom how do does did i my me we our you your can could may might must shall "
    "should will would if any not no there their they them he she his her per each all also than then so "
    "up out about into over under after before only just more most such".split()
)
_NUM = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{2,3})+|\d+(?:\.\d+)?)(?![\w])")
_TOK = re.compile(r"[a-z0-9]+(?:[.\-/][a-z0-9]+)*")


def norm_number(s: str) -> str:
    s = s.replace(",", "")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def numbers(text: str) -> set[str]:
    low = text.lower()
    out = {norm_number(m.group(1)) for m in _NUM.finditer(low)}
    # also catch numbers glued to letters/units, e.g. "26mm", "usd220", "me-1107"
    out |= {norm_number(m) for m in re.findall(r"\d+(?:\.\d+)?", low.replace(",", ""))}
    for w, n in WORD_NUM.items():
        if re.search(rf"\b{w}\b", low):
            out.add(str(n))
    return out


def norm(text: str) -> str:
    t = text.lower().replace("–", "-").replace("—", "-").replace("’", "'")
    t = t.replace("$", " usd ").replace("₹", " inr ").replace("_", " ")  # $388 == USD 388; csv col names
    t = re.sub(r"(\d),(?=\d)", r"\1", t)
    t = re.sub(r"[^a-z0-9.\-/%' ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def content_tokens(text: str) -> list[str]:
    return [t for t in _TOK.findall(norm(text)) if t not in STOP and len(t) > 1]


RATE = {"daily": "day", "days": "day", "weekly": "week", "weeks": "week", "monthly": "month",
        "months": "month", "yearly": "year", "annually": "year", "years": "year", "nightly": "night",
        "nights": "night", "hourly": "hour", "hours": "hour"}


def _stem(t: str) -> str:
    t = RATE.get(t, t)  # "INR 1,800 per day" == "a daily allowance of INR 1,800"
    return t[:5] if t.isalpha() else t


def token_coverage(needle: str, hay: str) -> float:
    nt = content_tokens(needle)
    if not nt:
        return 0.0
    hs = {_stem(t) for t in content_tokens(hay)}
    return sum(_stem(t) in hs for t in nt) / len(nt)


def _fact_in(window: str, fact: str, min_cov: float) -> bool:
    fnums = numbers(fact)
    if fnums and not fnums <= numbers(window):
        return False
    words = [t for t in content_tokens(fact) if not t.replace(".", "").isdigit()]
    if not words:
        return bool(fnums)
    hs = {_stem(t) for t in content_tokens(window)}
    cov = sum(_stem(t) in hs for t in words) / len(words)
    return cov >= (min_cov if fnums else max(min_cov, 0.8))


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?;])\s+|\n+", text) if s.strip()]


def _units(fact: str) -> list[tuple[str, str]]:
    """(number, the content word right after it) pairs, e.g. '5 days of unused leave' -> ('5','days')."""
    toks = [t for t in _TOK.findall(norm(fact)) if t not in STOP]  # keeps 1-char numbers like '5'
    out = []
    for i, t in enumerate(toks):
        if t.replace(".", "").isdigit():
            nxt = next((u for u in toks[i + 1:] if not u.replace(".", "").isdigit()), None)
            if nxt:
                out.append((norm_number(t), nxt))
    return out


def contains_fact(text: str, fact: str, min_cov: float = 0.7) -> bool:
    """A key fact counts as stated when (1) each of its numbers shares a sentence with the word that
    follows it in the fact ('5' with 'days'), and (2) within one sentence or two adjacent ones, all
    its numbers and most of its words appear. Numbers are the strict part ('24 days' vs '25 days'
    must fail), and (1) stops a '5' elsewhere in the answer from satisfying '5 days of leave'."""
    sents = _sentences(text) or [text]
    for n, unit in _units(fact):
        if not any(n in numbers(s) and _stem(unit) in {_stem(t) for t in content_tokens(s)} for s in sents):
            return False
    windows = sents + [a + " " + b for a, b in zip(sents, sents[1:])]
    return any(_fact_in(w, fact, min_cov) for w in windows)


def quote_in(quote: str, text: str) -> bool:
    """Was this 'verbatim' quote really taken from the text? Exact match after normalisation, or
    near-total token coverage for quotes long enough to make that meaningful."""
    q, t = norm(quote), norm(text)
    if len(q) < 12:
        return False
    if q in t:
        return True
    return len(content_tokens(q)) >= 5 and token_coverage(q, t) >= 0.9 and numbers(q) <= numbers(t)


GENERIC = set(
    "question questions policy policies information info assistance help helping details detail process "
    "processes procedure procedures rules rule guidance general related matters queries query issues issue "
    "support answer answers employee employees staff arrangement arrangements guideline guidelines "
    "requirement requirements option options handling management overview basics topic topics concern "
    "concerns aspects general specific various".split()
)


def anchor_terms(topic: str) -> list[str]:
    toks = []
    for t in content_tokens(topic):
        toks.extend(p for p in re.split(r"[\-/.]", t) if len(p) > 1)
    return [t for t in toks if t not in GENERIC and t not in STOP]


def anchor_coverage(topic: str, text: str) -> tuple[float, list[str]]:
    """Share of a topic's key terms (4-char prefix match) present in a passage, plus the missing ones.
    A passage that never mentions 'salary', 'credit' or 'date' cannot be evidence for
    'salary credit date', however confident the LLM is."""
    terms = anchor_terms(topic)
    if not terms:
        return 1.0, []
    have = set()
    for t in content_tokens(text):
        for p in re.split(r"[\-/.]", t):
            if len(p) > 1:
                have.add(p[:4])
    missing = [t for t in terms if t[:4] not in have]
    return 1 - len(missing) / len(terms), missing


def _derivable(n: str, user_vals: set[str], ev_vals: set[str]) -> bool:
    """True if n = (a number the USER gave) op (a number in the evidence), e.g. 9 months x 2 days = 18.
    One operand must come from the question, which keeps the set of accepted values small."""
    try:
        target = float(n)
        us = [float(u) for u in user_vals]
        es = [float(e) for e in ev_vals]
    except ValueError:
        return False
    for u in us:
        for e in es:
            for v in (u * e, u + e, u - e, e - u, (u / e) if e else None, (e / u) if u else None):
                if v is not None and abs(v - target) < 1e-6 * max(1.0, abs(target)) + 0.005:
                    return True
    return False


def unsupported_numbers(answer: str, evidence: str, ignore: set[str] | None = None,
                        derive_from: set[str] | None = None) -> set[str]:
    """Numbers stated in an answer that appear nowhere in the evidence: the cheapest hallucination
    detector there is. Small ordinals (1-3) are ignored because they occur in phrasing; a value
    derived from a user-supplied number and an evidence number by one arithmetic step is allowed."""
    ev = numbers(evidence)
    known = ev | (ignore or set()) | (derive_from or set())
    out = set()
    for n in numbers(answer):
        if n in known or n in {"0", "1", "2", "3"}:
            continue
        if derive_from and _derivable(n, derive_from, ev):
            continue
        out.add(n)
    return out
