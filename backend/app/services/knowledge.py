"""Local, verified automotive knowledge: OBD-II dataset + troubleshooting knowledge base.

Everything returned from here is curated, locally stored data. The LLM never
adds to it; it may only reason over what is retrieved.
"""
import json
import math
import re
from functools import lru_cache
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
OBD_SOURCE = "Local curated OBD-II dataset (generic SAE J2012 definitions)"

_STOP = set("""a an the and or but if of to in on at for with without is are was were be been it its this that these
those my i me we you your our they them there here when while after before during then than so very just not no
car vehicle has have had having do does did doing make makes making also can could would should will get gets got
from by as about into out up down over under again still some any more most much many very really""".split())
_TOKEN = re.compile(r"[a-z0-9']+")
CODE_RE = re.compile(r"\b([PBCU][0-3][0-9A-F]{3})\b", re.IGNORECASE)


def _stem(t: str) -> str:
    t = t.replace("'", "")
    for suf in ("ing", "ed", "es", "s"):
        if len(t) > len(suf) + 2 and t.endswith(suf):
            return t[: -len(suf)]
    return t


def tokenize(text: str) -> list[str]:
    return [_stem(t) for t in _TOKEN.findall(text.lower()) if t not in _STOP and len(t) > 1]


@lru_cache
def _load(name: str) -> dict:
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


def all_codes() -> list[dict]:
    return _load("obd2_codes.json")["codes"]


def code_index() -> dict[str, dict]:
    return {c["code"]: c for c in all_codes()}


def lookup_code(code: str) -> dict | None:
    return code_index().get(code.strip().upper())


def search_codes(q: str | None = None, system: str | None = None, severity: str | None = None,
                 limit: int = 100, offset: int = 0) -> tuple[int, list[dict]]:
    items = all_codes()
    if system:
        items = [c for c in items if c["system"].lower() == system.lower()]
    if severity:
        items = [c for c in items if c["severity"] == severity]
    if q:
        ql = q.strip().lower()
        qtok = set(tokenize(ql))

        def score(c: dict) -> float:
            if c["code"].lower() == ql:
                return 100
            if ql in c["code"].lower():
                return 50
            hay = " ".join([c["title"], c["system"], *c["symptoms"], *c["causes"]]).lower()
            s = 10.0 if ql in hay else 0.0
            htok = set(tokenize(hay))
            s += len(qtok & htok)
            return s

        scored = [(score(c), c) for c in items]
        items = [c for s, c in sorted(scored, key=lambda x: (-x[0], x[1]["code"])) if s > 0]
    return len(items), items[offset: offset + limit]


def code_systems() -> list[str]:
    return sorted({c["system"] for c in all_codes()})


def extract_codes(text: str) -> list[str]:
    seen: list[str] = []
    for m in CODE_RE.findall(text or ""):
        c = m.upper()
        if c not in seen:
            seen.append(c)
    return seen


# ---------- knowledge base retrieval (small BM25-style scorer, no external deps) ----------
@lru_cache
def _kb_index() -> tuple[list[dict], list[dict], dict[str, float], float]:
    arts = _load("knowledge_base.json")["articles"]
    docs = []
    for a in arts:
        kw = [_stem(k.lower()) for k in a["keywords"]]
        body = tokenize(" ".join([a["title"], a["summary"], *a["causes"]]))
        docs.append({"kw": kw, "title": set(tokenize(a["title"])), "body": body})
    n = len(docs)
    df: dict[str, int] = {}
    for d in docs:
        for t in set(d["kw"]) | set(d["body"]):
            df[t] = df.get(t, 0) + 1
    idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}
    avg = sum(len(d["body"]) for d in docs) / n
    return arts, docs, idf, avg


MIN_SCORE = 4.0


def search_kb(query: str, limit: int = 3) -> list[tuple[dict, float]]:
    arts, docs, idf, _ = _kb_index()
    qtok = tokenize(query)
    if not qtok:
        return []
    scored: list[tuple[dict, float]] = []
    for a, d in zip(arts, docs):
        s = 0.0
        for t in set(qtok):
            w = idf.get(t, 0.0)
            if t in d["kw"]:
                s += 2.0 * w
            if t in d["title"]:
                s += 1.0 * w
            s += 0.5 * w * min(d["body"].count(t), 2)
        scored.append((a, s))
    scored.sort(key=lambda x: -x[1])
    if not scored or scored[0][1] < MIN_SCORE:
        return []
    top = scored[0][1]
    return [(a, round(s, 2)) for a, s in scored[:limit] if s >= max(MIN_SCORE, 0.4 * top)]


def get_article(article_id: str) -> dict | None:
    return next((a for a in _kb_index()[0] if a["id"] == article_id), None)
