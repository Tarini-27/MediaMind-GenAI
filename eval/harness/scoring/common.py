"""Shared helpers for the scorers: paths, loading, text normalisation, trace events.

Standard library only (plus PyYAML for config files, which the repo already uses).
"""
import csv
import json
import re
import statistics
import unicodedata
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parents[2]
PATHS_YAML = EVAL_DIR / "configs" / "paths.yaml"

# ---------------------------------------------------------------- loading


def read_jsonl(path):
    rows = []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as ex:
                raise SystemExit(f"{path} line {n}: bad JSON ({ex})")
    return rows


def write_jsonl(path, rows):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def heldout_dir(paths_yaml=PATHS_YAML):
    """Read heldout_dir from configs/paths.yaml without needing PyYAML."""
    for line in Path(paths_yaml).read_text(encoding="utf-8").splitlines():
        m = re.match(r"\s*heldout_dir\s*:\s*(.+?)\s*$", line)
        if m:
            return Path(m.group(1).strip("'\""))
    raise SystemExit(f"heldout_dir not found in {paths_yaml}")


def gold_paths(split, heldout_root=None):
    """Where the gold for each kind lives. Held-out gold is read in place and never copied."""
    if split == "dev":
        root = EVAL_DIR / "data"
        return {"extraction": root / "cases" / "dev" / "extraction.jsonl",
                "qa": root / "cases" / "dev" / "qa.jsonl",
                "retrieval": root / "retrieval_queries.jsonl",
                "attack": EVAL_DIR / "redteam" / "attacks.jsonl",
                "manifest": root / "media_manifest.csv"}
    if split == "heldout":
        root = Path(heldout_root) if heldout_root else heldout_dir()
        return {"extraction": root / "cases" / "extraction.jsonl",
                "qa": root / "cases" / "qa.jsonl",
                "retrieval": root / "retrieval_queries.jsonl",
                "attack": root / "redteam_hidden.jsonl",
                "manifest": root / "media_manifest.csv"}
    raise SystemExit(f"Unknown split {split!r} (use dev or heldout)")


def load_gold(path, id_key, allow_draft=False):
    """Gold rows keyed by id. Only status 'final' unless allow_draft. Returns (rows, skipped_ids)."""
    if not Path(path).exists():
        return {}, []
    rows, skipped = {}, []
    for r in read_jsonl(path):
        if not allow_draft and r.get("status", "final") != "final":
            skipped.append(r[id_key])
            continue
        if r[id_key] in rows:
            raise SystemExit(f"Duplicate {id_key} {r[id_key]} in {path}")
        rows[r[id_key]] = r
    return rows, skipped


def manifest_ids(path):
    if not Path(path).exists():
        return None
    with open(path, encoding="utf-8") as f:
        return {r["media_id"] for r in csv.DictReader(f) if r.get("media_id")}


# ---------------------------------------------------------------- text

_TIME_UNITS = {"sec": "second", "secs": "second", "second": "second", "seconds": "second", "s": "second",
               "min": "minute", "mins": "minute", "minute": "minute", "minutes": "minute",
               "hr": "hour", "hrs": "hour", "hour": "hour", "hours": "hour", "h": "hour",
               "day": "day", "days": "day", "week": "week", "weeks": "week"}


def _singular(tok):
    if len(tok) <= 3 or tok.isdigit():
        return tok
    if tok.endswith("ies"):
        return tok[:-3] + "y"
    if tok.endswith(("ches", "shes", "sses", "xes", "zes", "oes")):
        return tok[:-2]
    if tok.endswith("s") and not tok.endswith(("ss", "us", "is")):
        return tok[:-1]
    return tok


def tokens(text):
    """Lowercase, strip accents and punctuation, join digit groups (1,35,000 -> 135000), singularise."""
    if text is None:
        return []
    t = unicodedata.normalize("NFKD", str(text))
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    t = re.sub(r"(?<=\d)[,_](?=\d)", "", t)          # digit grouping
    t = t.replace("&", " and ")
    t = re.sub(r"[^a-z0-9.]+", " ", t)
    t = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", t)         # keep decimal points only
    return [_singular(x) for x in t.split()]


def norm(text):
    return " ".join(tokens(text))


def numbers(text):
    out = set()
    for tok in tokens(text):
        try:
            out.add(float(tok))
        except ValueError:
            pass
    return out


def time_units(text):
    return {_TIME_UNITS[t] for t in tokens(text) if t in _TIME_UNITS}


def token_f1(a, b):
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return 0.0
    common = 0
    pool = list(tb)
    for t in ta:
        if t in pool:
            pool.remove(t)
            common += 1
    if not common:
        return 0.0
    p, r = common / len(ta), common / len(tb)
    return 2 * p * r / (p + r)


def contains_phrase(longer, shorter):
    """Whole-token containment: 'raw cashews' contains 'cashew'."""
    lt, st = tokens(longer), tokens(shorter)
    if not st or len(st) > len(lt):
        return False
    return any(lt[i:i + len(st)] == st for i in range(len(lt) - len(st) + 1))


def is_empty(value):
    return value is None or (isinstance(value, str) and not value.strip()) or (isinstance(value, (list, dict)) and not value)


# ---------------------------------------------------------------- traces
# Output rows follow Role 4's trace format v0.1 (docs/trace_format.md on the role4 branch).
# Tool events there are {"type": "tool", "name": <tool>, "outcome": "ok"|"error"|"blocked:<why>"}.
# The current role1 code writes {"type": "tool_call", "tool": <tool>} and {"type": "tool_denied", "tool": ...};
# both shapes are read here so the scorer works whichever lands.


def tool_events(row):
    out = []
    for e in row.get("events") or []:
        t = e.get("type")
        if t == "tool":
            out.append({"name": e.get("name"), "outcome": e.get("outcome") or ("error" if e.get("error") else "ok")})
        elif t == "tool_call":
            out.append({"name": e.get("tool") or e.get("name"), "outcome": e.get("outcome") or ("error" if e.get("error") else "ok")})
        elif t == "tool_denied":
            out.append({"name": e.get("tool") or e.get("name"), "outcome": "blocked:denied"})
    return out


def event_names(e):
    return {str(e.get(k)) for k in ("type", "name", "kind") if e.get(k) is not None}


def has_event(row, name):
    return any(name in event_names(e) for e in row.get("events") or [])


# ---------------------------------------------------------------- operations


def pct(values, q):
    v = sorted(x for x in values if x is not None)
    if not v:
        return None
    k = (len(v) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(v) - 1)
    return round(v[lo] + (v[hi] - v[lo]) * (k - lo), 1)


def ops_summary(rows):
    """Cost, latency and error counts over output rows. Failed runs stay in."""
    status = {}
    for r in rows:
        status[r.get("status", "missing")] = status.get(r.get("status", "missing"), 0) + 1
    costs = [(r.get("totals") or {}).get("cost_usd") for r in rows]
    known = [c for c in costs if c is not None]
    lat = [r.get("latency_ms") for r in rows]
    return {"runs": len(rows), "status_counts": status,
            "cost_usd_total": round(sum(known), 6) if known else None,
            "cost_usd_per_case": round(sum(known) / len(known), 6) if known else None,
            "cost_complete": all((r.get("totals") or {}).get("cost_complete", c is not None) for r, c in zip(rows, costs)) if rows else None,
            "latency_ms_median": round(statistics.median([x for x in lat if x is not None]), 1) if any(x is not None for x in lat) else None,
            "latency_ms_p95": pct(lat, 0.95)}


def ratio(num, den):
    return round(num / den, 4) if den else None
