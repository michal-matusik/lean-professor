#!/usr/bin/env python3
"""Lean study ledger: one append-only log, a living concept map, sealed questions.

Everything is derived from log.jsonl. Missing or malformed entries produce
warnings (see `doctor`), never crashes. Standard library only (pytest is needed
only to grade pytest items).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOG = ROOT / "log.jsonl"
MAP = ROOT / "map.md"
SOURCES = ROOT / "sources.md"
RULES = ROOT / "RULES.md"
SEALED = ROOT / "sealed"
WORK = ROOT / "work"
ARCHIVE = ROOT / "archive"

PASS = 0.8                      # ratio needed for a pass
FIRST_REVIEW_DAYS = 2           # first delayed review after mastery
MAX_INTERVAL_DAYS = 60
KINDS = ("practice", "homework", "review", "quiz", "exam", "project", "diagnostic", "practice-exam")
UNGRADED = ("diagnostic", "practice-exam")
GRADERS = ("pytest", "rubric", "exact")
ASSIST = ("none", "hints", "external", "solution")
LEVELS = ("new", "learning", "mastered", "retained")
IGNORE = {"__pycache__", ".pytest_cache", ".DS_Store"}

WARN: list[str] = []


# ----------------------------------------------------------------- time ---
def now() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_ts(value) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.astimezone()   # naive input = local time


def local(dt: datetime | None) -> str:
    return dt.astimezone().strftime("%Y-%m-%d %H:%M") if dt else "-"


def day(dt: datetime) -> str:
    return dt.astimezone().strftime("%Y-%m-%d")


# ------------------------------------------------------------------ log ---
def read_log() -> list[dict]:
    events = []
    if not LOG.exists():
        return events
    for n, line in enumerate(LOG.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            WARN.append(f"log.jsonl line {n}: not valid JSON, skipped")
            continue
        if not isinstance(ev, dict) or "type" not in ev:
            WARN.append(f"log.jsonl line {n}: no 'type', skipped")
            continue
        ev["_ts"] = parse_ts(ev.get("ts"))
        ev["_seq"] = n
        if ev["_ts"] is None:
            WARN.append(f"log.jsonl line {n}: bad or missing 'ts', skipped")
            continue
        ev.setdefault("id", f"L{n:05d}")
        events.append(ev)
    events.sort(key=lambda e: e["_ts"])
    return events


def append(ev_type: str, **fields) -> dict:
    count = 0
    if LOG.exists():
        count = sum(1 for line in LOG.read_text(encoding="utf-8").splitlines() if line.strip())
    ev = {"id": f"E{count + 1:05d}", "ts": iso(now()), "type": ev_type}
    ev.update({k: v for k, v in fields.items() if v is not None})
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(ev, ensure_ascii=False) + "\n")
    return ev


def die(msg: str) -> None:
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(2)


# ------------------------------------------------------------------ map ---
CONCEPT_RE = re.compile(r"^\s*[-*]\s*`([^`]+)`\s*(.*)$")


def read_map() -> tuple[dict, list[str]]:
    """Parse map.md tolerantly. Returns ({id: info}, order)."""
    concepts, order, module = {}, [], "(no module)"
    if not MAP.exists():
        WARN.append("map.md missing: concepts will come from the log only")
        return concepts, order
    for line in MAP.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            module = line[3:].strip()
            continue
        m = CONCEPT_RE.match(line)
        if not m:
            continue
        cid, rest = m.group(1).strip(), m.group(2)
        parts = [p.strip() for p in rest.split("|")]
        info = {"module": module, "title": parts[0].strip(" -—"), "needs": [], "src": [], "goal": "", "read": ""}
        for p in parts[1:]:
            key, _, val = p.partition(":")
            key, val = key.strip().lower(), val.strip()
            if key == "needs":
                info["needs"] = [x.strip() for x in val.split(",") if x.strip()]
            elif key in ("src", "source", "sources"):
                info["src"] = [x.strip() for x in val.split(",") if x.strip()]
            elif key == "goal":
                info["goal"] = val
            elif key == "read":
                info["read"] = val
        if cid in concepts:
            WARN.append(f"map.md: concept `{cid}` listed twice; later line wins")
        else:
            order.append(cid)
        concepts[cid] = info
    return concepts, order


def read_source_ids() -> set[str]:
    if not SOURCES.exists():
        return set()
    return set(re.findall(r"^\s*[-*]\s*`([^`]+)`", SOURCES.read_text(encoding="utf-8"), re.M))


def file_hash(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16] if path.exists() else None


def dir_hash(path: Path) -> str | None:
    if not path.is_dir():
        return None
    h = hashlib.sha256()
    for f in sorted(p for p in path.rglob("*") if p.is_file()):
        rel = f.relative_to(path)
        if IGNORE & set(rel.parts):
            continue
        h.update(str(rel).encode())
        h.update(b"\0")
        h.update(f.read_bytes())
    return h.hexdigest()[:16]


# ---------------------------------------------------------------- model ---
class State:
    """Everything derived from the log."""

    def __init__(self):
        self.events = read_log()
        self.concepts, self.order = read_map()
        self.items: dict[str, dict] = {}        # item -> latest seal event
        self.shown: dict[str, dict] = {}        # item -> first shown event
        self.exposed_sources: dict[str, datetime] = {}
        self.exposed_items: dict[str, datetime] = {}
        self.hints = defaultdict(list)
        self.subs = defaultdict(list)           # item -> submit events
        self.sub_by_id: dict[str, dict] = {}
        self.grades: dict[str, dict] = {}       # submission id -> latest graded event
        self.corrections: dict[str, dict] = {}  # graded id -> correction
        self.plans: dict[str, dict] = {}
        self.attend = []
        self.changes = []
        self.term_events, self.reschedules, self.retakes, self.amends = [], [], [], []
        self.extensions, self.withdrawals, self.incompletes, self.regrades = [], [], [], []
        for ev in self.events:
            t, item = ev["type"], ev.get("item")
            if t == "sealed" and item:
                self.items[item] = ev
            elif t == "shown" and item:
                self.shown.setdefault(item, ev)
            elif t == "exposed":
                if item:
                    self.exposed_items.setdefault(item, ev["_ts"])
                if ev.get("source"):
                    self.exposed_sources.setdefault(ev["source"], ev["_ts"])
            elif t == "hint" and item:
                self.hints[item].append(ev)
            elif t == "submitted" and item:
                self.subs[item].append(ev)
                self.sub_by_id[ev["id"]] = ev
            elif t == "graded" and ev.get("submission"):
                self.grades[ev["submission"]] = ev
            elif t == "correction" and ev.get("event"):
                self.corrections[ev["event"]] = ev
            elif t == "plan":
                self.plans[ev["id"]] = ev
            elif t == "attend":
                self.attend.append(ev)
            elif t == "change":
                self.changes.append(ev)
            elif t == "term":
                self.term_events.append(ev)
            elif t == "reschedule":
                self.reschedules.append(ev)
            elif t == "retake":
                self.retakes.append(ev)
            elif t == "syllabus_amend":
                self.amends.append(ev)
            elif t == "extension":
                self.extensions.append(ev)
            elif t == "withdraw":
                self.withdrawals.append(ev)
            elif t == "incomplete":
                self.incompletes.append(ev)
            elif t == "regrade":
                self.regrades.append(ev)
        for item, ev in self.shown.items():
            src = self.items.get(item, {}).get("source")
            if src:
                self.exposed_sources.setdefault(src, ev["_ts"])
        # concepts referenced in the log but missing from the map: auto-add
        for seal in self.items.values():
            for c in seal.get("concepts", []):
                if c not in self.concepts:
                    self.concepts[c] = {"module": "(unmapped)", "title": c, "needs": [], "src": [], "goal": "", "read": ""}
                    self.order.append(c)
        self.attempts = self._attempts()
        self.progress = {c: self._concept(c) for c in self.order}

    # -- attempts --------------------------------------------------------
    def _attempts(self) -> list[dict]:
        out = []
        for item, subs in self.subs.items():
            seal = self.items.get(item, {})
            for i, sub in enumerate(subs):
                g = self.grades.get(sub["id"])
                if not g or g.get("score") is None:
                    continue
                corr = self.corrections.get(g["id"])
                score = corr["score"] if corr else g["score"]
                mx = g.get("max") or seal.get("max") or 1
                shown = self.shown.get(item)
                outside = self.exposed_items.get(item)
                hints_before = [h for h in self.hints[item] if h["_ts"] <= sub["_ts"]]
                assistance = sub.get("assistance", "none")
                unaided = assistance == "none" and not hints_before
                novel = i == 0 and not (outside and shown and outside <= shown["_ts"])
                out.append({
                    "item": item, "concepts": seal.get("concepts", []),
                    "kind": seal.get("kind", "practice"), "ts": sub["_ts"],
                    "score": score, "max": mx, "ratio": (score / mx) if mx else 0,
                    "unaided": unaided, "novel": novel, "qualifying": unaided and novel,
                    "graded_id": g["id"], "corrected": bool(corr),
                })
        out.sort(key=lambda a: a["ts"])
        return out

    # -- concept state machine ------------------------------------------
    def _concept(self, cid: str) -> dict:
        st = {"level": "new", "passes": [], "due": None, "interval": None,
              "last": None, "attempts": 0, "fails": 0, "lapses": 0, "mastery_items": set()}
        for a in self.attempts:
            if cid not in a["concepts"]:
                continue
            st["attempts"] += 1
            st["last"] = a
            ok = a["ratio"] >= PASS
            if not a["qualifying"]:
                if st["level"] == "new":
                    st["level"] = "learning"
                continue
            if not ok:
                st["fails"] += 1
                if st["level"] in ("mastered", "retained"):
                    st["lapses"] += 1
                st["level"] = "learning"
                st["passes"] = []
                st["interval"] = None
                st["due"] = a["ts"] + timedelta(days=1)
                continue
            if st["level"] in ("new", "learning"):
                days = {day(t) for _, t in st["passes"]}
                items = {i for i, _ in st["passes"]}
                if a["item"] not in items and day(a["ts"]) not in days:
                    st["passes"].append((a["item"], a["ts"]))
                st["level"] = "learning"
                if len(st["passes"]) >= 2:
                    st["level"] = "mastered"
                    st["mastery_items"] = {i for i, _ in st["passes"]}
                    st["interval"] = FIRST_REVIEW_DAYS
                    st["due"] = a["ts"] + timedelta(days=FIRST_REVIEW_DAYS)
                else:
                    st["due"] = None
            else:  # mastered / retained: only a delayed pass on a different item counts
                delayed = st["due"] is not None and a["ts"] >= st["due"] - timedelta(hours=12)
                if delayed and a["item"] not in st["mastery_items"] and a["kind"] in ("review", "quiz", "exam", "homework", "project", "practice-exam"):
                    st["level"] = "retained"
                    st["interval"] = min((st["interval"] or FIRST_REVIEW_DAYS) * 2, MAX_INTERVAL_DAYS)
                    st["due"] = a["ts"] + timedelta(days=st["interval"])
                    st["mastery_items"].add(a["item"])
        return st

    def solid(self, cid: str) -> bool:
        return self.progress.get(cid, {}).get("level") in ("mastered", "retained")

    def unmet(self, cid: str) -> list[str]:
        return [n for n in self.concepts.get(cid, {}).get("needs", []) if not self.solid(n)]


# ------------------------------------------------------------- commands ---
def cmd_seal(args):
    path = SEALED / args.item
    st = State()
    if args.item in st.shown:
        die(f"{args.item} was already shown. A changed question needs a new item id (e.g. {args.item}-v2).")
    if not (path / "prompt.md").exists():
        die(f"{path}/prompt.md is required")
    for c in args.concept:
        if c not in st.concepts:
            print(f"note: concept `{c}` is not in map.md yet; it will appear as (unmapped). Add it and log a `change`.")
    if args.source and args.source not in read_source_ids():
        print(f"note: source `{args.source}` is not in sources.md; add it.")
    blocked = gate_block(st, args.concept, args.kind)
    if blocked:
        die(blocked)
    if args.kind in ("quiz", "exam", "diagnostic", "practice-exam") and not args.group:
        die(f"{args.kind} items need --group (the obligation id from `term show`, e.g. M1-exam-1, M1-diagnostic)")
    if args.kind in ("quiz", "exam") and args.source and args.source in st.exposed_sources:
        die(f"source {args.source} was already seen; exams must use unseen material")

    if args.grader == "pytest":
        tests = sorted(path.glob("test_*.py"))
        if not tests:
            die("pytest items need test_*.py in the item folder")
        if not (path / "reference").is_dir():
            die("pytest items need reference/ with a correct solution")
        ref = run_pytest(path, path / "reference")
        if ref["error"]:
            die(f"reference run failed: {ref['error']}")
        if ref["passed"] != ref["total"]:
            die(f"reference fails its own tests ({ref['passed']}/{ref['total']}): {ref['failed']}")
        mx = ref["total"]
        if (path / "wrong").is_dir():
            bad = run_pytest(path, path / "wrong")
            if not bad["error"] and bad["passed"] == bad["total"]:
                die("the plausible wrong answer passes every test; tests are too weak")
            print(f"wrong answer caught: {bad['passed']}/{bad['total']} tests passed")
        else:
            print("warning: no wrong/ answer; tests not checked for discriminating power")
    elif args.grader == "rubric":
        crit = read_rubric(path)
        if not crit:
            die("rubric.md needs lines like: - mechanism (3): explains why ...")
        if not (path / "reference.md").exists():
            die("rubric items need reference.md (a model answer)")
        mx = sum(crit.values())
    else:  # exact
        try:
            expected = json.loads((path / "expected.json").read_text())
        except (OSError, json.JSONDecodeError):
            die("exact items need a valid expected.json")
        mx = len([k for k in expected if not k.startswith("_")])
        if not mx:
            die("expected.json has no keys")

    ev = append("sealed", item=args.item, concepts=args.concept, kind=args.kind, grader=args.grader,
                source=args.source, origin=args.origin, max=mx, minutes=args.minutes,
                hash=dir_hash(path), by=args.by, group=args.group,
                due=iso(parse_ts(args.due)) if args.due else None)
    print(f"sealed {args.item}  max={mx}  hash={ev['hash']}  ({ev['id']})")


def cmd_show(args):
    st = State()
    seal = st.items.get(args.item) or die(f"{args.item} is not sealed")
    path = SEALED / args.item
    if dir_hash(path) != seal.get("hash"):
        die(f"{args.item} changed after sealing; publish it as a new item id")
    if seal.get("kind") in ("quiz", "exam"):
        if args.item in st.exposed_items:
            die("this item was seen before; seal a different one")
        for t in terms(st).values():
            o = t.ob(seal.get("group"))
            if o and now() < o["due"] - OPEN_EARLY:
                die(f"{o['id']} opens at {local(o['due'])}; not before")
    if args.item not in st.shown:
        append("shown", item=args.item)
    (WORK / args.item).mkdir(parents=True, exist_ok=True)
    print((path / "prompt.md").read_text(encoding="utf-8").rstrip())
    g = seal.get("grader")
    print("\n---")
    print(f"item: {args.item} · kind: {seal.get('kind')} · concepts: {', '.join(seal.get('concepts', []))}"
          f" · max: {seal.get('max')} · est. {seal.get('minutes') or '?'} min")
    where = {"pytest": "solution.py (plus any helper files)", "rubric": "answer.md", "exact": "answers.json"}[g]
    print(f"Put your work in work/{args.item}/{where}")
    if g == "rubric":
        print("Rubric criteria: " + ", ".join(f"{k} ({v})" for k, v in read_rubric(path).items()))


def cmd_hint(args):
    st = State()
    if args.item not in st.shown:
        die("hints only for shown items")
    seal = st.items.get(args.item, {})
    if seal.get("kind") in ("quiz", "exam", "diagnostic", "practice-exam"):
        die("no hints on quizzes, exams, diagnostics or practice exams")
    work = WORK / args.item
    whash = dir_hash(work) if work.is_dir() and any(work.iterdir()) else None
    prev = st.hints[args.item]
    wait = max(5, (seal.get("minutes") or 15) // 3)
    elapsed = (now() - st.shown[args.item]["_ts"]).total_seconds() / 60
    problems = []
    if not whash:
        problems.append("no written attempt in work/ yet")
    elif prev and prev[-1].get("work_hash") == whash:
        problems.append("attempt unchanged since the last hint; revise it first")
    if elapsed < wait and not prev:
        problems.append(f"only {elapsed:.0f} of {wait} minutes of independent struggle so far")
    if problems and not args.override:
        die("hint withheld: " + "; ".join(problems) + ". (Use --override REASON only if truly stuck.)")
    n = len(prev) + 1
    append("hint", item=args.item, n=n, text=args.text, work_hash=whash, override=args.override)
    print(f"hint {n} logged for {args.item} (attempt now counts as assisted)")


def cmd_expose(args):
    append("exposed", item=args.item, source=args.source, reason=args.reason)
    print("exposure logged")


def cmd_submit(args):
    st = State()
    if args.item not in st.items:
        die(f"{args.item} is not sealed")
    if args.item not in st.shown:
        die(f"{args.item} was never shown")
    src = Path(args.path) if args.path else WORK / args.item
    if not src.exists():
        die(f"{src} not found")
    assistance = args.assistance
    if assistance == "none" and st.hints[args.item]:
        assistance = "hints"
        print("note: hints were logged, recording assistance=hints")
    ev = append("submitted", item=args.item, assistance=assistance, minutes=args.minutes,
                hash=dir_hash(src) if src.is_dir() else file_hash(src), commit=args.commit)
    dest = ARCHIVE / args.item / ev["id"]
    dest.parent.mkdir(parents=True, exist_ok=True)
    if src.is_dir():
        shutil.copytree(src, dest, ignore=shutil.ignore_patterns(*IGNORE))
    else:
        dest.mkdir()
        shutil.copy2(src, dest / src.name)
    print(f"submitted {args.item} as {ev['id']} (archived copy in archive/{args.item}/{ev['id']})")


def read_rubric(path: Path) -> dict[str, int]:
    f = path / "rubric.md"
    if not f.exists():
        return {}
    return {m.group(1): int(m.group(2)) for m in
            re.finditer(r"^\s*[-*]\s*([\w.-]+)\s*\((\d+)\)", f.read_text(encoding="utf-8"), re.M)}


def run_pytest(item_dir: Path, solution_dir: Path) -> dict:
    res = {"passed": 0, "total": 0, "failed": [], "skipped": 0, "error": None}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for f in solution_dir.iterdir():
            if f.name in IGNORE:
                continue
            (shutil.copytree if f.is_dir() else shutil.copy2)(f, tmp / f.name)
        for f in list(item_dir.glob("test_*.py")) + list(item_dir.glob("conftest.py")):
            shutil.copy2(f, tmp / f.name)
        try:
            subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                            "--junitxml=report.xml"], cwd=tmp, capture_output=True, timeout=120)
        except subprocess.TimeoutExpired:
            res["error"] = "timeout"
            return res
        report = tmp / "report.xml"
        if not report.exists():
            res["error"] = "pytest produced no report (is pytest installed?)"
            return res
        for case in ET.parse(report).getroot().iter("testcase"):
            name = case.get("name")
            if case.find("skipped") is not None:
                res["skipped"] += 1
                continue
            res["total"] += 1
            if case.find("failure") is not None or case.find("error") is not None:
                res["failed"].append(name)
            else:
                res["passed"] += 1
        if res["total"] == 0:
            res["error"] = f"no tests ran ({res['skipped']} skipped; missing dependency?)"
    return res


def cmd_grade(args):
    st = State()
    seal = st.items.get(args.item) or die(f"{args.item} is not sealed")
    subs = st.subs.get(args.item) or die(f"{args.item} has no submission")
    sub = subs[-1]
    path = SEALED / args.item
    if dir_hash(path) != seal.get("hash"):
        die("sealed files changed after sealing; grading refused. Log an `expose`/new item instead.")
    sub_dir = ARCHIVE / args.item / sub["id"]
    g = seal.get("grader")
    detail = None
    if g == "pytest":
        r = run_pytest(path, sub_dir)
        if r["error"]:
            die(f"grading run failed, submission stays pending: {r['error']}")
        score, mx, detail = r["passed"], r["total"], {"failed": r["failed"]}
    elif g == "rubric":
        crit = read_rubric(path)
        if not args.marks:
            die("rubric grading needs --marks '{\"criterion\": points, ...}' for: " + ", ".join(crit))
        marks = json.loads(args.marks)
        missing = set(crit) - set(marks)
        if missing:
            die(f"missing marks for {sorted(missing)}")
        for k, v in marks.items():
            if k not in crit or not isinstance(v, int) or not 0 <= v <= crit[k]:
                die(f"bad mark {k}={v} (allowed 0..{crit.get(k)})")
        if not args.feedback:
            die("rubric grades need --feedback quoting the answer per criterion")
        score, mx, detail = sum(marks.values()), sum(crit.values()), {"marks": marks}
    else:
        expected = json.loads((path / "expected.json").read_text())
        tol = float(expected.get("_tol", 1e-6))
        f = sub_dir / "answers.json"
        try:
            got = json.loads(f.read_text())
        except (OSError, json.JSONDecodeError):
            die("submission needs a valid answers.json")
        wrong = []
        for k, v in expected.items():
            if k.startswith("_"):
                continue
            gv = got.get(k)
            ok = (isinstance(v, (int, float)) and isinstance(gv, (int, float)) and abs(gv - v) <= tol) or gv == v
            if not ok:
                wrong.append(k)
        mx = len([k for k in expected if not k.startswith("_")])
        score, detail = mx - len(wrong), {"wrong": wrong}
    ev = append("graded", item=args.item, submission=sub["id"], score=score, max=mx, by=args.by or g,
                detail=detail, feedback=args.feedback)
    pct = 100 * score / mx if mx else 0
    print(f"{args.item}: {score}/{mx} ({pct:.0f}%) {'PASS' if pct >= PASS * 100 else 'below pass'}  ({ev['id']})")
    if detail:
        print(json.dumps(detail))


def term_of_item(st: "State", item: str):
    seal = st.items.get(item, {})
    for t in terms(st).values():
        if t.owns(seal):
            return t
    return None


def cmd_correct(args):
    st = State()
    g = next((e for e in st.events if e["id"] == args.event and e["type"] == "graded"), None)
    if not g:
        die(f"{args.event} is not a graded event")
    t = term_of_item(st, g.get("item"))
    if t and now() >= t.locked_at:
        die(f"{t.code} grades are final (locked {local(t.locked_at)})")
    fresh = now() - g["_ts"] <= timedelta(hours=SELF_FIX_HOURS)
    request = next((r for r in st.regrades if r.get("event") == args.event), None)
    if not (fresh or request):
        die(f"corrections after {SELF_FIX_HOURS}h need a regrade request first (`regrade {args.event} --reason ...`, "
            f"within {REGRADE_DAYS} days of the grade)")
    append("correction", event=args.event, score=args.score, reason=args.reason,
           regrade=request["id"] if request else None)
    print("correction logged")


def cmd_regrade(args):
    st = State()
    g = next((e for e in st.events if e["id"] == args.event and e["type"] == "graded"), None)
    if not g:
        die(f"{args.event} is not a graded event")
    if now() - g["_ts"] > timedelta(days=REGRADE_DAYS):
        die(f"regrade window closed ({REGRADE_DAYS} days after the grade)")
    t = term_of_item(st, g.get("item"))
    if t and now() >= t.locked_at:
        die(f"{t.code} grades are final")
    append("regrade", event=args.event, reason=args.reason)
    print("regrade requested. Re-grade in a fresh session (ideally a different model), then `correct` or confirm.")


def cmd_extension(args):
    st = State()
    for code, t in terms(st).items():
        o = t.ob(args.obligation)
        if not o:
            continue
        if t.results(now())["locked"]:
            die("term is closed")
        used = sum(int(x.get("days", 0)) for x in t.extensions)
        budget = t.ev.get("emergency_days", 3)
        if used + args.days > budget:
            die(f"emergency budget for {code}: {budget} days, {used} used")
        append("extension", module=code, obligation=o["id"], days=args.days, reason=args.reason)
        print(f"{o['id']} extended by {args.days} day(s) ({used + args.days}/{budget} emergency days used)")
        return
    die(f"no obligation {args.obligation}")


def cmd_withdraw(args):
    st = State()
    t = terms(st).get(args.module) or die(f"no contract for {args.module}")
    at = now()
    span = (t.end - t.start).days + 1
    cutoff = local_at(t.start + timedelta(days=int(span * 0.6)))
    if at > cutoff:
        die(f"withdrawal deadline passed ({local(cutoff)})")
    if any(r[1] == "done" for r in t.results(at)["rows"] if r[0]["kind"] == "exam"):
        die("can't withdraw after taking the exam")
    append("withdraw", module=args.module, reason=args.reason)
    print(f"{args.module} withdrawn (W). Re-enroll later with a new `term create`; the gate to later modules stays.")


def cmd_incomplete(args):
    st = State()
    t = terms(st).get(args.module) or die(f"no contract for {args.module}")
    at = now()
    if t.incomplete:
        die("an incomplete was already granted for this term")
    if at.date() > t.end:
        die("incompletes must be requested before the term ends")
    if (at.date() - t.start).days < 0.6 * ((t.end - t.start).days + 1):
        die("too early for an incomplete; use `extension` or `withdraw`")
    until = datetime.fromisoformat(args.until).date()
    if not (t.end < until <= t.end + timedelta(days=14)):
        die("--until must be after the term end and at most 14 days later")
    append("incomplete", module=args.module, until=until.isoformat(), reason=args.reason)
    write_syllabus(State(), args.module)
    print(f"{args.module} incomplete until {until}: remaining deadlines shifted; transcript shows I until done")


def cmd_release(args):
    """Release a whole homework set at once (all items sealed with --group GROUP)."""
    st = State()
    items = sorted(i for i, s in st.items.items() if s.get("group") == args.group)
    if not items:
        die(f"nothing sealed with --group {args.group}")
    if any(st.items[i].get("kind") in ("quiz", "exam") for i in items):
        die("quizzes and exams are opened one item at a time with `show`, in their slot")
    for i in items:
        if dir_hash(SEALED / i) != st.items[i].get("hash"):
            die(f"{i} changed after sealing")
    for n, i in enumerate(items, 1):
        if i not in st.shown:
            append("shown", item=i)
        (WORK / i).mkdir(parents=True, exist_ok=True)
        s = st.items[i]
        print(f"\n## {n}. {i}  ({s.get('max')} pts, ~{s.get('minutes') or '?'} min)\n")
        print((SEALED / i / "prompt.md").read_text(encoding="utf-8").rstrip())
        where = {"pytest": "solution.py", "rubric": "answer.md", "exact": "answers.json"}.get(s.get("grader"), "")
        print(f"\n→ work/{i}/{where}")


def cmd_plan(args):
    due = parse_ts(args.due)
    if not due:
        die("--due must be ISO, e.g. 2026-12-09T19:00-05:00")
    ev = append("plan", title=args.title, due=iso(due), minutes=args.minutes)
    print(f"planned {ev['id']}: {args.title} @ {local(due)}")


def cmd_attend(args):
    phases = [p.strip() for p in args.phases.split(",")] if args.phases else None
    if phases and set(phases) - set(PHASES):
        die(f"unknown phase(s) {sorted(set(phases) - set(PHASES))}; allowed: {', '.join(PHASES)}")
    append("attend", minutes=args.minutes, note=args.note, plan=args.plan, phases=phases)
    print(f"logged {args.minutes} min")


def cmd_change(args):
    append("change", what=args.what, reason=args.reason,
           map=file_hash(MAP), sources=file_hash(SOURCES), rules=file_hash(RULES))
    print("change logged")


# ------------------------------------------------------------- contract ---
# A term contract fixes the rigour for one module: timetable, weekly quiz,
# homework quota, exam date, pass mark, late penalty, retakes, notice period.
# It is created once and changed only by `reschedule` (with notice) or `retake`.
WEEKDAYS = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}
PHASES = ("review", "preview", "teach", "guided", "independent", "apply", "wrap")
CORE_PHASES = {"review", "teach", "independent", "wrap"}
DEFAULT_WEIGHTS = {"homework": 30, "quiz": 20, "exam": 40, "project": 10}
QUIZ_WINDOW = timedelta(hours=24)     # a quiz started within 24h of its slot is on time
OPEN_EARLY = timedelta(hours=1)       # quizzes/exams can't be opened earlier than this


def module_code(module_name: str) -> str:
    return module_name.split()[0] if module_name else ""


def parse_slot(text: str):
    parts = text.split()
    try:
        key = parts[0][:3].lower()
        wd = -1 if key in ("dai", "eve") else WEEKDAYS[key]       # "Daily"/"Every" = every day
        hh, mm = (int(x) for x in parts[1].split(":"))
        dur = int(parts[2]) if len(parts) > 2 else 60
    except (KeyError, IndexError, ValueError):
        die(f"bad slot '{text}', expected e.g. 'Mon 19:00 90'")
    return wd, hh, mm, dur


def local_at(d, hh=23, mm=59) -> datetime:
    return datetime(d.year, d.month, d.day, hh, mm).astimezone()   # local time incl. DST


def letter(pct: float) -> str:
    return "A" if pct >= 90 else "B" if pct >= 80 else "C" if pct >= 70 else "D" if pct >= 60 else "F"


class Term:
    def __init__(self, ev: dict, st: "State"):
        self.ev, self.st = ev, st
        self.code = ev["module"]
        self.start = datetime.fromisoformat(ev["start"]).date()
        self.end = datetime.fromisoformat(ev["end"]).date()
        self.pass_mark = ev.get("pass", 70)
        self.penalty = ev.get("late_penalty", 10)
        self.weights = ev.get("weights") or DEFAULT_WEIGHTS
        self.moves = {r["obligation"]: parse_ts(r["to"]) for r in st.reschedules if r.get("module") == self.code}
        later = [t for t in st.term_events if t.get("module") == self.code and t.get("_seq", 0) > ev.get("_seq", 0)]
        nxt = min((t.get("_seq", 0) for t in later), default=10 ** 9)
        mine = lambda evs: [x for x in evs if x.get("module") == self.code and ev.get("_seq", 0) < x.get("_seq", 0) < nxt]
        self.extensions = mine(st.extensions)
        self.withdrawn = (mine(st.withdrawals) or [None])[-1]
        self.incomplete = (mine(st.incompletes) or [None])[-1]
        self.original_end = self.end
        if self.incomplete:
            self.end = datetime.fromisoformat(self.incomplete["until"]).date()
        self.locked_at = local_at(self.end + timedelta(days=LOCK_DAYS))
        self.syllabus = [dict(c) for c in ev.get("syllabus", [])]
        for a in st.amends:                       # ratchet: only additions and splits
            if a.get("module") != self.code:
                continue
            if a.get("split"):
                idx = next((i for i, c in enumerate(self.syllabus) if c["id"] == a["split"]), None)
                if idx is not None:
                    old = self.syllabus.pop(idx)
                    for j, nid in enumerate(a.get("into", [])):
                        self.syllabus.insert(idx + j, {"id": nid, "title": nid, "intro_by": old.get("intro_by"),
                                                       "split_from": old["id"]})
            for nid in a.get("add", []):
                if nid not in self.ids():
                    self.syllabus.append({"id": nid, "title": nid, "intro_by": a.get("intro_by")})
        self.obs = self._obligations()

    def ids(self) -> list[str]:
        return [c["id"] for c in self.syllabus]

    def _obligations(self) -> list[dict]:
        obs, d = [], self.start
        while d <= self.original_end:
            week = (d - self.start).days // 7 + 1
            for slot in self.ev.get("blocks", []):
                wd, hh, mm, dur = parse_slot(slot)
                if wd in (-1, d.weekday()):
                    obs.append({"id": f"{self.code}-block-{d:%m%d}-{hh:02d}{mm:02d}", "kind": "block",
                                "due": local_at(d, hh, mm), "minutes": dur, "week": week})
            quiz = self.ev.get("quiz") or []
            slots = [quiz] if isinstance(quiz, str) else quiz
            weekly_ids = isinstance(quiz, str)            # old single-slot contracts keep their ids
            for slot in slots:
                wd, hh, mm, dur = parse_slot(slot)
                if wd in (-1, d.weekday()) and d > self.start:
                    qid = f"{self.code}-quiz-w{week}" if weekly_ids else f"{self.code}-quiz-{d:%m%d}"
                    obs.append({"id": qid, "kind": "quiz", "due": local_at(d, hh, mm), "minutes": dur, "week": week})
            d += timedelta(days=1)
        period = self.ev.get("hw_every_days") or 7
        total = (self.original_end - self.start).days + 1
        stub = max(2, period // 2 + 1)                              # a short final stub joins the previous period
        n_per = total // period + (1 if total % period >= stub else 0) or 1
        self.period = period
        for w in range(1, n_per + 1):
            if self.ev.get("hw_per_week"):
                last = self.original_end if w == n_per else self.start + timedelta(days=period * w - 1)
                tag = f"w{w}" if period == 7 else f"p{w}"
                due = local_at(last)
                exam = parse_ts(self.ev.get("exam"))
                if exam and w == n_per and due > exam:
                    due = local_at(exam.astimezone().date() - timedelta(days=1))   # final homework: evening before the exam
                obs.append({"id": f"{self.code}-hw-{tag}", "kind": "homework", "due": due,
                            "count": self.ev["hw_per_week"], "week": w})
        if self.ev.get("exam"):
            obs.append({"id": f"{self.code}-exam-1", "kind": "exam", "due": parse_ts(self.ev["exam"]), "attempt": 1})
        for r in self.st.retakes:
            if r.get("module") == self.code:
                obs.append({"id": r["obligation"], "kind": "exam", "due": parse_ts(r["at"]), "attempt": r["attempt"]})
        first = sorted((o for o in obs if o["kind"] == "block"), key=lambda o: o["due"])
        if self.ev.get("diagnostic", True):
            obs.append({"id": f"{self.code}-diagnostic", "kind": "diagnostic",
                        "due": local_at(first[0]["due"].astimezone().date() if first else self.start)})
        exam_ev = parse_ts(self.ev.get("exam"))
        if exam_ev and self.ev.get("practice_exam", True):
            pday = exam_ev.astimezone().date() - timedelta(days=3)
            if pday > self.start:
                et = exam_ev.astimezone()
                obs.append({"id": f"{self.code}-practice-exam", "kind": "practice-exam",
                            "due": local_at(pday, et.hour, et.minute)})   # same time of day as the exam
        shift = None
        if self.incomplete:
            shift = local_at(self.end) - local_at(self.original_end)
            granted = parse_ts(self.incomplete.get("ts")) or self.incomplete["_ts"]
        ext = defaultdict(int)
        for x in self.extensions:
            ext[x["obligation"]] += int(x.get("days", 0))
        for o in obs:
            o["original"] = o["due"]
            if o["id"] in self.moves:
                o["due"] = self.moves[o["id"]]
            if ext.get(o["id"]):
                o["due"] = o["due"] + timedelta(days=ext[o["id"]])
                o["extended"] = ext[o["id"]]
            if shift and o["due"] > granted and o["kind"] != "block":
                o["due"] = o["due"] + shift
        return sorted(obs, key=lambda o: o["due"])

    def ob(self, oid):
        return next((o for o in self.obs if o["id"] == oid), None)

    # ---- per-obligation results ------------------------------------------
    def late_factor(self, when: datetime, due: datetime) -> tuple[float, int]:
        if when <= due:
            return 1.0, 0
        days = int((when - due).total_seconds() // 86400) + 1
        return max(0.0, 1 - self.penalty / 100 * days), days

    def group_result(self, group: str, at: datetime) -> dict:
        """Score of a quiz/exam group: items sealed with --group GROUP."""
        items = [i for i, s in self.st.items.items() if s.get("group") == group]
        got = [a for a in self.st.attempts if a["item"] in items and a["novel"]]
        shown = [self.st.shown[i]["_ts"] for i in items if i in self.st.shown]
        if not got:
            return {"state": "pending" if shown else "not taken"}
        score = sum(a["score"] for a in got)
        mx = sum(a["max"] for a in got)
        ungraded = [i for i in items if i in self.st.shown and not any(a["item"] == i for a in got)]
        return {"state": "graded" if not ungraded else "partly graded", "ratio": score / mx if mx else 0,
                "started": min(shown) if shown else None, "score": score, "max": mx}

    def results(self, at: datetime) -> dict:
        cats = defaultdict(list)       # category -> list of (pct, label)
        rows = []
        for o in self.obs:
            if o["kind"] == "block":
                mins = sum(a.get("minutes") or 0 for a in self.st.attend if day(a["_ts"]) == day(o["due"]))
                if mins >= o["minutes"] / 2:
                    state = "attended"
                elif o["due"] > at:
                    state = "upcoming"
                elif local_at(o["due"].astimezone().date()) > at:
                    state = "today"
                else:
                    state = "missed"
                rows.append((o, state, None))
            elif o["kind"] in UNGRADED:
                r = self.group_result(o["id"], at)
                if r["state"] in ("graded", "partly graded"):
                    rows.append((o, "done", (100 * r["ratio"], f"{r['score']:g}/{r['max']} (ungraded)")))
                else:
                    rows.append((o, "upcoming" if at < o["due"] else "overdue", None))
            elif o["kind"] in ("quiz", "exam"):
                r = self.group_result(o["id"], at)
                if r["state"] in ("graded", "partly graded"):
                    factor, days = self.late_factor(r["started"], o["due"] + QUIZ_WINDOW) if o["kind"] == "quiz" \
                        else self.late_factor(r["started"], o["due"] + timedelta(hours=2))
                    pct = 100 * r["ratio"] * factor
                    if o["kind"] == "exam" and o.get("attempt", 1) > 1:
                        pct = min(pct, self.pass_mark)          # retakes are capped at the pass mark
                    label = f"{r['score']:g}/{r['max']}" + (f", {days}d late" if days else "")
                    if o["kind"] == "exam" and self.syllabus:
                        covered = {c for i, sl in self.st.items.items() if sl.get("group") == o["id"]
                                   for c in sl.get("concepts", [])}
                        missing = [c for c in self.ids() if c not in covered]
                        o["full_coverage"] = not missing
                        if missing:
                            label += f", misses {', '.join(missing)} (doesn't count for passing)"
                    rows.append((o, "done", (pct, label)))
                    cats[o["kind"]].append((pct, o))
                elif at > o["due"] + QUIZ_WINDOW + timedelta(days=7):
                    rows.append((o, "missed", (0.0, "missed")))
                    cats[o["kind"]].append((0.0, o))
                else:
                    rows.append((o, "upcoming" if at < o["due"] else ("overdue" if r["state"] == "not taken" else r["state"]), None))
            elif o["kind"] == "homework":
                week_items = []
                for item, s in self.st.items.items():
                    if s.get("kind") != "homework" or not self.owns(s):
                        continue
                    if s.get("group"):
                        if s["group"] == o["id"]:
                            week_items.append(item)
                        continue
                    week = s.get("week") or self.week_of(s["_ts"])
                    if week == o["week"]:
                        week_items.append(item)
                parts, late = [], 0
                for item in week_items:
                    a = next((a for a in self.st.attempts if a["item"] == item and a["novel"]), None)
                    if a:
                        due = parse_ts(self.st.items[item].get("due")) or o["due"]
                        factor, days = self.late_factor(a["ts"], due)
                        parts.append(100 * a["ratio"] * factor)
                        late = max(late, days)
                need = o["count"]
                if at > o["due"] or len(parts) >= need:
                    parts_n = sorted(parts, reverse=True)[:need] + [0.0] * max(0, need - len(parts))
                    pct = sum(parts_n) / need
                    lab = f"{len(parts)}/{need} done" + (f", up to {late}d late" if late else "")
                    rows.append((o, "done" if len(parts) >= need else "short", (pct, lab)))
                    cats["homework"].append((pct, o))
                else:
                    rows.append((o, "upcoming", (None, f"{len(parts)}/{need} done")))
        for item, s in self.st.items.items():
            if s.get("kind") == "project" and self.owns(s):
                a = next((a for a in self.st.attempts if a["item"] == item and a["novel"]), None)
                if a:
                    due = parse_ts(s.get("due"))
                    factor, _ = self.late_factor(a["ts"], due) if due else (1.0, 0)
                    cats["project"].append((100 * a["ratio"] * factor, {"id": item}))
        blocks = [r for r in rows if r[0]["kind"] == "block" and r[1] not in ("upcoming", "today")]
        attendance = 100 * sum(r[1] == "attended" for r in blocks) / len(blocks) if blocks else None
        cat_pct = {}
        for k, v in cats.items():
            if k == "exam":
                cat_pct[k] = max(p for p, _ in v)
            else:
                cat_pct[k] = sum(p for p, _ in v) / len(v)
        if attendance is not None and "attendance" in self.weights:
            cat_pct["attendance"] = attendance
        used = {k: w for k, w in self.weights.items() if k in cat_pct}
        grade = sum(cat_pct[k] * w for k, w in used.items()) / sum(used.values()) if used else None
        coverage = 100 * sum(used.values()) / sum(self.weights.values()) if self.weights else 0
        exam_scores = [p for p, _ in cats.get("exam", [])]
        valid = [p for p, o in cats.get("exam", []) if o.get("full_coverage", True)]
        passed = bool(valid) and max(valid) >= self.pass_mark and grade is not None and grade >= self.pass_mark
        attempts = len([o for o in self.obs if o["kind"] == "exam"])
        failed_out = bool(exam_scores) and not passed and attempts >= 1 + self.ev.get("retakes", 1) \
            and all(r[1] in ("done", "missed") for r in rows if r[0]["kind"] == "exam")
        if self.withdrawn:
            passed = failed_out = False
        return {"rows": rows, "cats": cat_pct, "grade": grade, "coverage": coverage,
                "attendance": attendance, "passed": passed, "failed_out": failed_out,
                "withdrawn": bool(self.withdrawn), "locked": at >= self.locked_at}

    def owns(self, seal: dict) -> bool:
        if str(seal.get("group", "")).startswith(self.code + "-"):
            return True
        return any(module_code(self.st.concepts.get(c, {}).get("module", "")) == self.code
                   for c in seal.get("concepts", []))

    def week_of(self, ts: datetime) -> int:
        weeks = [o["week"] for o in self.obs if o["kind"] == "homework"] or [1]
        period = getattr(self, "period", 7)
        return min(max(1, (ts.astimezone().date() - self.start).days // period + 1), max(weeks))


LOCK_DAYS = 7          # final grades lock this many days after term end
REGRADE_DAYS = 7       # a regrade can be requested this many days after a grade
SELF_FIX_HOURS = 48    # the grader may correct its own grade within this window
GPA_POINTS = {"A": 4.0, "B": 3.0, "C": 2.0, "D": 1.0, "F": 0.0}


def all_terms(st: "State") -> list[Term]:
    out = []
    for ev in st.term_events:
        try:
            out.append(Term(ev, st))
        except (KeyError, ValueError, TypeError):
            pass
    return out


def terms(st: "State") -> dict[str, Term]:
    out = {}
    for ev in st.term_events:
        try:
            out[ev["module"]] = Term(ev, st)
        except (KeyError, ValueError, TypeError) as e:
            WARN.append(f"term event {ev.get('id')}: unreadable ({e}), ignored")
    return out


def gate_block(st: "State", concepts: list[str], kind: str) -> str | None:
    """Hard gate: no new-material items for a module while an earlier contracted module is unpassed."""
    if kind in ("exam", "review", "quiz", "diagnostic", "practice-exam"):
        return None
    modules = []
    for c in st.order:
        m = module_code(st.concepts[c]["module"])
        if m and m not in modules:
            modules.append(m)
    ts = terms(st)
    at = now()
    for c in concepts:
        m = module_code(st.concepts.get(c, {}).get("module", ""))
        if m not in modules:
            continue
        for earlier in modules[:modules.index(m)]:
            t = ts.get(earlier)
            if t and not t.results(at)["passed"]:
                return f"module {earlier} is under contract and not passed yet; finish it (or pass its exam) before new {m} material"
    return None


def check_env() -> dict:
    out = {}
    for mod in ("pytest", "numpy", "torch", "matplotlib"):
        try:
            r = subprocess.run([sys.executable, "-c", f"import {mod}"], capture_output=True, timeout=60)
            out[mod] = r.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            out[mod] = False
    return out


def cmd_term(args):
    st = State()
    if args.action == "show":
        for code, t in terms(st).items():
            if args.module and code != args.module:
                continue
            e = t.ev
            print(f"TERM {code}: {e['start']} → {e['end']} · pass {t.pass_mark}% · late −{t.penalty}%/day · "
                  f"retakes {e.get('retakes', 1)} · notice {e.get('notice_hours', 48)}h · reschedules ≤{e.get('max_reschedules', 3)}")
            q = e.get("quiz") or []
            q = ", ".join([q] if isinstance(q, str) else q) or "-"
            print(f"  blocks: {', '.join(e.get('blocks', []))} · quizzes: {q} · "
                  f"homework: {e.get('hw_per_week') or 0} every {e.get('hw_every_days') or 7} days · exam: {local(parse_ts(e.get('exam')))}")
            print("  weights: " + ", ".join(f"{k} {v}%" for k, v in t.weights.items()))
            print("  syllabus (fixed): " + ", ".join(f"{c['id']} (by {c.get('intro_by') or '-'})" for c in t.syllabus))
            for o in t.obs:
                moved = f" (emergency +{o['extended']}d)" if o.get("extended") else (" (moved)" if o["due"] != o["original"] else "")
                print(f"  {local(o['due'])}  {o['kind']:<8} {o['id']}{moved}")
        return
    # create
    prev = terms(st).get(args.module)
    if prev:
        r = prev.results(now())
        if not (r["withdrawn"] or r["failed_out"] or (r["locked"] and not r["passed"])):
            die(f"{args.module} already has a contract; use `reschedule`, `retake`, `extension`, `withdraw` or `incomplete`")
        print(f"note: re-enrolling in {args.module} (previous attempt: "
              f"{'W' if r['withdrawn'] else 'F'}); it stays on the transcript")
    codes = {module_code(i["module"]) for i in st.concepts.values()}
    if args.module not in codes:
        die(f"no module '{args.module}' in map.md (module headings look like '## M1 Tensors')")
    start, end = parse_ts(args.start), parse_ts(args.end)
    exam = parse_ts(args.exam) if args.exam else None
    if not start or not end or end <= start:
        die("--start/--end must be dates with end after start")
    if exam and not (start <= exam <= end + timedelta(days=1)):
        die("exam must fall inside the term")
    for b in args.block:
        parse_slot(b)
    for q in args.quiz or []:
        parse_slot(q)
    concepts = [c for c in st.order if module_code(st.concepts[c]["module"]) == args.module]
    if not concepts:
        die(f"module {args.module} has no concepts in map.md")
    total = (end.date() - start.date()).days + 1
    content_days = max(len(concepts), int(total * 0.7))     # last ~30% of the term is for consolidation and the exam
    syllabus = []
    for i, c in enumerate(concepts):
        info = st.concepts[c]
        intro = start.date() + timedelta(days=max(0, (i + 1) * content_days // len(concepts) - 1))
        syllabus.append({"id": c, "title": info["title"], "goal": info["goal"], "needs": info["needs"],
                         "src": info["src"], "read": info.get("read", ""), "intro_by": intro.isoformat()})
    spec = {"items": 6, "minutes": 90, "tools": "official docs only, no AI, no notes",
            "types": "code (pytest), predictions (exact), one explanation (rubric)"}
    for part in (args.exam_spec or "").split(";"):
        k, _, v = part.partition("=")
        if k.strip() and v.strip():
            spec[k.strip()] = int(v) if v.strip().isdigit() else v.strip()
    env = check_env()
    for name, ok in env.items():
        if not ok:
            print(f"warning: `{name}` is not importable with {sys.executable}. Install it before the first block "
                  f"(e.g. `{sys.executable} -m pip install {name}`)")
    weights = dict(DEFAULT_WEIGHTS)
    if args.weights:
        weights = {k: int(v) for k, v in (p.split("=") for p in args.weights.split(","))}
    append("term", module=args.module, start=args.start[:10], end=args.end[:10], blocks=args.block,
           quiz=args.quiz or [], hw_per_week=args.hw_per_week, hw_every_days=args.hw_every_days, exam=iso(exam) if exam else None,
           **{"pass": args.pass_mark}, late_penalty=args.late_penalty, retakes=args.retakes,
           notice_hours=args.notice_hours, max_reschedules=args.max_reschedules, weights=weights,
           syllabus=syllabus, exam_spec=spec, env=env, emergency_days=args.emergency_days,
           diagnostic=not args.no_diagnostic, practice_exam=not args.no_practice_exam)
    write_syllabus(State(), args.module)
    print(f"contract for {args.module} created with a fixed syllabus of {len(syllabus)} concepts. "
          f"It is now binding; see syllabus/{args.module}.md")


def write_syllabus(st: "State", code: str) -> None:
    t = terms(st).get(code)
    if not t:
        return
    e = t.ev
    q = e.get("quiz") or []
    q = ", ".join([q] if isinstance(q, str) else q) or "none"
    lines = [f"# {code} syllabus (fixed by contract, {t.start} → {t.end})", "",
             "Generated by `study.py` from the contract. Don't edit: the contract is the source of truth.",
             "Changes are only possible as additions or splits (`study.py amend`), and are listed at the bottom.", "",
             "## Learning outcomes", "",
             "| # | Concept | You can… | Introduce by | Sources | Recommended reading |", "|---|---|---|---|---|---|"]
    for i, c in enumerate(t.syllabus, 1):
        lines.append(f"| {i} | `{c['id']}` {c.get('title', '')} | {c.get('goal') or '-'} | {c.get('intro_by') or '-'} | "
                     f"{', '.join(c.get('src') or []) or '-'} | {c.get('read') or '-'} |")
    lines += ["", "## Schedule", "",
              f"- Study blocks: {', '.join(e.get('blocks', [])) or '-'}",
              f"- Quizzes (cumulative, interleaved, no hints): {q}",
              f"- Homework: {e.get('hw_per_week') or 0} item(s) every {e.get('hw_every_days') or 7} days",
              f"- Diagnostic (ungraded, first block): {'yes' if e.get('diagnostic', True) else 'no'}. It sets your starting point, and passing items count as evidence.",
              f"- Practice exam (ungraded, same format, 3 days before): {'yes' if e.get('practice_exam', True) else 'no'}",
              f"- Exam: {local(parse_ts(e.get('exam')))}. It must cover **every** concept above to count for passing.",
              "", "## Exam specification", ""] + [f"- {k}: {v}" for k, v in (e.get("exam_spec") or {}).items()] + [
              "", "## Grading", "",
              "- Weights: " + ", ".join(f"{k} {v}%" for k, v in t.weights.items()),
              f"- Pass: best full-coverage exam ≥ {t.pass_mark}% **and** weighted grade ≥ {t.pass_mark}%",
              f"- Late work: −{t.penalty}% per day. Missing work scores 0.",
              f"- Retakes: {e.get('retakes', 1)}, capped at {t.pass_mark}%, at least 2 days after the failed attempt",
              f"- Reschedules: up to {e.get('max_reschedules', 3)}, each with {e.get('notice_hours', 48)}h notice",
              "", "## Policies", "",
              f"- Emergency extensions (illness, emergencies, no notice needed): up to {e.get('emergency_days', 3)} days in total, logged with a reason",
              "- Withdrawal: allowed until 60% of the term has passed and before the exam. The transcript shows W and you re-enroll later",
              "- Incomplete: once, before term end, with ≥60% elapsed and a reason. Remaining deadlines shift by up to 14 days. The transcript shows I until it's done",
              f"- Regrades: request within {REGRADE_DAYS} days of a grade. Final grades lock {LOCK_DAYS} days after the term ends",
              "- GPA: A=4, B=3, C=2, D=1, F=0, weighted by syllabus concepts. W doesn't count",
              "", "## Amendments", ""]
    am = [a for a in st.amends if a.get("module") == code]
    lines += [f"- {local(a['_ts'])}: " + (f"split `{a['split']}` into {', '.join(a.get('into', []))}" if a.get("split")
              else f"added {', '.join(a.get('add', []))}") + f" ({a.get('reason')})" for a in am] or ["- none"]
    env = e.get("env") or {}
    if env:
        lines += ["", "## Environment check at contract creation", "",
                  "- " + ", ".join(f"{k}: {'ok' if v else 'MISSING'}" for k, v in env.items())]
    out = ROOT / "syllabus"
    out.mkdir(exist_ok=True)
    (out / f"{code}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def cmd_amend(args):
    """Syllabus ratchet: concepts can be added or split mid-term, never removed or weakened."""
    st = State()
    t = terms(st).get(args.module) or die(f"no contract for {args.module}")
    if t.results(now())["passed"]:
        die("module already passed; change later modules instead")
    if args.split:
        if args.split not in t.ids():
            die(f"`{args.split}` isn't in the {args.module} syllabus")
        into = [x.strip() for x in (args.into or "").split(",") if x.strip()]
        if len(into) < 2:
            die("--into needs at least two new concept ids")
        for n in into:
            if n not in st.concepts:
                die(f"add `{n}` to map.md under {args.module} first")
        append("syllabus_amend", module=args.module, split=args.split, into=into, reason=args.reason)
    elif args.add:
        new = [x.strip() for x in args.add.split(",") if x.strip()]
        for n in new:
            if n not in st.concepts:
                die(f"add `{n}` to map.md first")
            if n in t.ids():
                die(f"`{n}` is already in the syllabus")
        append("syllabus_amend", module=args.module, add=new, reason=args.reason)
    else:
        die("use --split OLD --into A,B  or  --add NEW[,NEW2]. Removing concepts is not allowed mid-term.")
    write_syllabus(State(), args.module)
    print(f"syllabus/{args.module}.md updated")


def syllabus_drift(st: "State") -> list[str]:
    out = []
    for code, t in terms(st).items():
        if t.results(now())["passed"]:
            continue
        in_map = [c for c in st.order if module_code(st.concepts[c]["module"]) == code]
        for c in t.ids():
            if c not in st.concepts:
                out.append(f"{code} syllabus requires `{c}` but it's gone from map.md (restore it: the syllabus is fixed)")
        for c in in_map:
            if c not in t.ids():
                out.append(f"`{c}` is under {code} in map.md but not in its fixed syllabus (use `amend --add` or move it to a later module)")
    return out


def cmd_reschedule(args):
    st = State()
    for code, t in terms(st).items():
        o = t.ob(args.obligation)
        if not o:
            continue
        to = parse_ts(args.to) or die("--to must be ISO datetime")
        notice = timedelta(hours=t.ev.get("notice_hours", 48))
        at = now()
        if at > o["due"] - notice:
            die(f"too late: {o['id']} is due {local(o['due'])}; changes need {t.ev.get('notice_hours', 48)}h notice. "
                "It stands as scheduled (missed/late rules apply).")
        used = len([r for r in st.reschedules if r.get("module") == code])
        if used >= t.ev.get("max_reschedules", 3):
            die(f"reschedule budget for {code} used up ({used})")
        if to > datetime.combine(t.end, datetime.min.time()).astimezone() + timedelta(days=7):
            die("can't move beyond one week after term end")
        append("reschedule", module=code, obligation=o["id"], frm=iso(o["due"]), to=iso(to), reason=args.reason)
        print(f"{o['id']} moved {local(o['due'])} → {local(to)} ({used + 1}/{t.ev.get('max_reschedules', 3)} used)")
        return
    die(f"no obligation {args.obligation}; see `term show`")


def cmd_retake(args):
    st = State()
    t = terms(st).get(args.module) or die(f"no contract for {args.module}")
    at = now()
    res = t.results(at)
    exams = [o for o in t.obs if o["kind"] == "exam"]
    if res["passed"]:
        die("module already passed")
    last = exams[-1] if exams else None
    if not last or last["due"] > at or t.group_result(last["id"], at)["state"] not in ("graded",):
        die("a retake needs a finished, graded exam attempt first")
    if len(exams) >= 1 + t.ev.get("retakes", 1):
        die("no retakes left")
    when = parse_ts(args.at) or die("--at must be ISO datetime")
    if when < at + timedelta(days=2):
        die("schedule the retake at least 2 days out (time to remediate)")
    n = len(exams) + 1
    append("retake", module=args.module, obligation=f"{args.module}-exam-{n}", at=iso(when), attempt=n)
    print(f"retake {args.module}-exam-{n} scheduled {local(when)} (capped at {t.pass_mark}%)")


def gpa(st: "State", at: datetime):
    pts, credits = 0.0, 0
    for t in all_terms(st):
        r = t.results(at)
        if r["withdrawn"] or r["grade"] is None:
            continue
        if not (r["passed"] or r["failed_out"] or r["locked"]):
            continue
        c = len(t.syllabus) or 1
        g = letter(r["grade"]) if r["passed"] else "F"
        pts += GPA_POINTS[g] * c
        credits += c
    return (pts / credits, credits) if credits else (None, 0)


def cmd_transcript(args):
    st = State()
    at = now()
    ts = terms(st)
    for t in all_terms(st):          # earlier attempts (withdrawn/failed) still appear
        if t.code in ts and t.ev["id"] != ts[t.code].ev["id"]:
            r = t.results(at)
            print(f"{t.code}  {t.start} → {t.end}   {'W (withdrawn)' if r['withdrawn'] else 'FAILED'} · earlier attempt")
    if not ts:
        print("no contracts yet: `python study.py term create ...`")
        return
    for code, t in ts.items():
        r = t.results(at)
        g = f"{r['grade']:.1f}% ({letter(r['grade'])})" if r["grade"] is not None else "-"
        status = "W (withdrawn)" if r["withdrawn"] else "PASSED" if r["passed"] else "FAILED" if r["failed_out"] else (
            f"I (incomplete until {t.end})" if t.incomplete and at.date() <= t.end else
            "in progress" if at < t.locked_at else "FAILED (not completed)")
        if r["locked"]:
            status += " · final"
        print(f"{code}  {t.start} → {t.end}   grade {g} · weight coverage {r['coverage']:.0f}% · {status}")
        for k, w in t.weights.items():
            v = r["cats"].get(k)
            print(f"   {k:<10} {w:>3}%   {f'{v:.1f}%' if v is not None else '-'}")
        if r["attendance"] is not None:
            print(f"   attendance {r['attendance']:.0f}% of scheduled blocks")
        if args.detail:
            for o, state, res in r["rows"]:
                if o["kind"] == "block" and state in ("upcoming", "today"):
                    continue
                pct = f"{res[0]:.0f}%" if res and res[0] is not None else ""
                lab = res[1] if res else ""
                if o.get("extended"):
                    lab += f" [emergency +{o['extended']}d]"
                print(f"     {local(o['due'])}  {o['id']:<22} {state:<13} {pct:>5} {lab}")
    g, credits = gpa(st, at)
    print(f"\nCumulative GPA: {g:.2f} over {credits} credit(s)" if g is not None else "\nCumulative GPA: - (no finished modules)")


def contract_lines(st: "State", at: datetime) -> list[str]:
    lines = []
    for code, t in terms(st).items():
        r = t.results(at)
        if r["passed"]:
            lines.append(f"{code}: PASSED ({r['grade']:.0f}%)")
            continue
        g = f"{r['grade']:.0f}% {letter(r['grade'])}" if r["grade"] is not None else "no grades yet"
        att = "-" if r["attendance"] is None else f"{r['attendance']:.0f}%"
        lines.append(f"{code}: grade so far {g} · attendance {att}")
        overdue = [(o, s) for o, s, _ in r["rows"] if s in ("overdue", "missed", "short") and o["kind"] != "block"]
        missed_blocks = [o for o, s, _ in r["rows"] if o["kind"] == "block" and s == "missed" and at - o["due"] < timedelta(days=7)]
        for o, s in overdue[-4:]:
            lines.append(f"  ! {o['id']} {s} (due {local(o['due'])})")
        if missed_blocks:
            lines.append(f"  ! missed {len(missed_blocks)} block(s) this week")
        today = at.astimezone().date()
        prep = [c["id"] for c in t.syllabus if c.get("intro_by") and
                datetime.fromisoformat(c["intro_by"]).date() <= today + timedelta(days=2) and
                st.progress.get(c["id"], {}).get("level", "new") == "new" and
                not (ROOT / "notes" / f"{c['id']}.md").exists()]
        if prep:
            lines.append(f"  ! prepare lesson notes before teaching: {', '.join('notes/' + c + '.md' for c in prep)}")
        for o in t.obs:
            if o["kind"] == "homework" and o["due"] > at:
                start = o["due"] - timedelta(days=getattr(t, "period", 7))
                released = [i for i, sl in st.items.items() if sl.get("group") == o["id"] and i in st.shown]
                if at >= start and len(released) < o["count"]:
                    lines.append(f"  ! release homework set {o['id']}: {len(released)}/{o['count']} items released "
                                 f"(seal with --group {o['id']}, then `release {o['id']}`)")
                break
        if t.withdrawn:
            lines.append("  (withdrawn)")
        behind = [c["id"] for c in t.syllabus if c.get("intro_by") and
                  datetime.fromisoformat(c["intro_by"]).date() < at.astimezone().date() and
                  st.progress.get(c["id"], {}).get("level", "new") == "new"]
        if behind:
            lines.append(f"  ! behind syllabus: {', '.join(behind)} should have been introduced by now")
        soon = [o for o in t.obs if at <= o["due"] <= at + timedelta(days=3)]
        for o in soon[:5]:
            extra = ""
            if o["kind"] == "homework":
                row = next(x for x in r["rows"] if x[0] is o)
                extra = f" ({row[2][1]})" if row[2] else ""
            lines.append(f"  → {local(o['due'])} {o['kind']} {o['id']}{extra}")
    return lines


# --------------------------------------------------------------- reports ---
def due_reviews(st: State, at: datetime) -> list[tuple[str, dict]]:
    out = [(c, p) for c, p in st.progress.items() if p["due"] and p["due"] <= at]
    return sorted(out, key=lambda x: x[1]["due"])


def next_steps(st: State, at: datetime) -> list[str]:
    steps = [f"review `{c}` (due {local(p['due'])})" for c, p in due_reviews(st, at)][:5]
    learning = [(c, p) for c, p in st.progress.items() if p["level"] == "learning"]
    learning.sort(key=lambda x: x[1]["last"]["ratio"] if x[1]["last"] else 0)
    for c, p in learning[:3]:
        if not (p["due"] and p["due"] <= at):
            need = 2 - len(p["passes"])
            steps.append(f"practice `{c}` (needs {need} more unaided pass{'es' if need != 1 else ''} on new items, different days)")
    for c in st.order:
        if st.progress[c]["level"] == "new" and not st.unmet(c):
            steps.append(f"learn `{c}` next: {st.concepts[c]['title']}")
            break
    return steps or ["nothing due: extend map.md or run a cumulative exam"]


def open_items(st: State, at: datetime) -> list[str]:
    out = []
    for item, ev in st.shown.items():
        subs = st.subs.get(item, [])
        if not subs:
            out.append(f"{item}: shown {local(ev['_ts'])}, no submission")
        elif subs[-1]["id"] not in st.grades:
            out.append(f"{item}: submitted {local(subs[-1]['_ts'])}, not graded")
    return out


def plan_status(st: State, at: datetime):
    attended = {a.get("plan") for a in st.attend if a.get("plan")}
    upcoming, missed = [], []
    for pid, p in st.plans.items():
        due = parse_ts(p.get("due"))
        if not due or pid in attended:
            continue
        (missed if due < at else upcoming).append((due, pid, p.get("title")))
    return sorted(upcoming), sorted(missed)


def cmd_status(args):
    st = State()
    at = now()
    if args.json:
        print(json.dumps({c: {"level": p["level"], "due": iso(p["due"]) if p["due"] else None,
                              "passes": len(p["passes"]), "attempts": p["attempts"],
                              "last": round(p["last"]["ratio"], 2) if p["last"] else None}
                          for c, p in st.progress.items()}, indent=1))
        return
    print(f"STATUS  {local(at)}")
    counts = defaultdict(int)
    for p in st.progress.values():
        counts[p["level"]] += 1
    print("  " + " · ".join(f"{lvl} {counts[lvl]}" for lvl in LEVELS))
    module = None
    for c in st.order:
        info, p = st.concepts[c], st.progress[c]
        if info["module"] != module:
            module = info["module"]
            print(f"\n{module}")
        last = p["last"]
        extra = []
        if last:
            extra.append(f"last {last['score']:g}/{last['max']} on {day(last['ts'])}")
        if p["level"] == "learning":
            extra.append(f"clean passes {len(p['passes'])}/2")
        if p["due"]:
            extra.append(f"review {'NOW' if p['due'] <= at else local(p['due'])}")
        if p["level"] == "new" and st.unmet(c):
            extra.append(f"needs {', '.join(st.unmet(c))}")
        print(f"  {p['level']:<9} {c:<24} {' · '.join(extra)}".rstrip())
    cl = contract_lines(st, at)
    if cl:
        print("\nCONTRACT")
        for line in cl:
            print("  " + line)
    rev = due_reviews(st, at)
    print("\nDUE NOW: " + (", ".join(c for c, _ in rev) if rev else "nothing"))
    print("NEXT:")
    for s in next_steps(st, at):
        print(f"  - {s}")
    week = at - timedelta(days=7)
    mins = sum(a.get("minutes") or 0 for a in st.attend if a["_ts"] >= week)
    wk = [a for a in st.attempts if a["ts"] >= week]
    q = [a for a in wk if a["qualifying"]]
    rate = f"{sum(a['ratio'] >= PASS for a in q)}/{len(q)}" if q else "-"
    print(f"\nLAST 7 DAYS: {mins} min logged · {len(wk)} graded · unaided pass {rate}")
    upcoming, missed = plan_status(st, at)
    if missed:
        print("MISSED PLANS: " + "; ".join(f"{t} ({local(d)})" for d, _, t in missed[-5:]))
    if upcoming:
        print("UPCOMING: " + "; ".join(f"{t} ({local(d)})" for d, _, t in upcoming[:3]))
    oi = open_items(st, at)
    if oi:
        print("OPEN: " + "; ".join(oi))
    problems = doctor_checks(st)
    if problems:
        print(f"\n{len(problems)} doctor warning(s): run `python study.py doctor`")


def doctor_checks(st: State) -> list[str]:
    out = list(WARN)
    src_ids = read_source_ids()
    at = now()
    for c, info in st.concepts.items():
        if info["module"] == "(unmapped)":
            out.append(f"concept `{c}` used in the log but missing from map.md")
        for n in info["needs"]:
            if n not in st.concepts:
                out.append(f"`{c}` needs unknown concept `{n}`")
        for s in info["src"]:
            if src_ids and s not in src_ids:
                out.append(f"`{c}` cites source `{s}` not in sources.md")
        if not info["src"] and info["module"] != "(unmapped)":
            out.append(f"`{c}` has no source; generated items only")
    # prerequisite cycles
    visiting, done = set(), set()

    def visit(c, path):
        if c in done or c not in st.concepts:
            return
        if c in visiting:
            out.append("prerequisite cycle: " + " -> ".join(path + [c]))
            return
        visiting.add(c)
        for n in st.concepts[c]["needs"]:
            visit(n, path + [c])
        visiting.discard(c)
        done.add(c)

    for c in list(st.concepts):
        visit(c, [])
    for item, seal in st.items.items():
        path = SEALED / item
        h = dir_hash(path)
        if h is None:
            out.append(f"{item}: sealed folder missing")
        elif h != seal.get("hash"):
            out.append(f"{item}: files changed after sealing (grading will refuse)")
        if seal.get("grader") == "pytest" and path.is_dir() and not (path / "wrong").is_dir():
            out.append(f"{item}: no wrong/ answer, test strength unchecked")
    for item in st.subs:
        if item not in st.items:
            out.append(f"{item}: submission for an unsealed item")
    for g in st.grades.values():
        if g.get("submission") not in st.sub_by_id:
            out.append(f"graded {g['id']} points to unknown submission")
    for item, subs in st.subs.items():
        if subs[-1]["id"] not in st.grades and at - subs[-1]["_ts"] > timedelta(days=2):
            out.append(f"{item}: submitted over 2 days ago, still ungraded")
    for item, ev in st.shown.items():
        if not st.subs.get(item) and at - ev["_ts"] > timedelta(days=7):
            out.append(f"{item}: shown over a week ago, never submitted (submit or log why)")
    out.extend(syllabus_drift(st))
    last = st.changes[-1] if st.changes else {}
    for key, f in (("map", MAP), ("sources", SOURCES), ("rules", RULES)):
        if f.exists() and file_hash(f) != last.get(key):
            out.append(f"{f.name} changed since the last logged `change` (log a reason)")
    return out


def cmd_doctor(args):
    st = State()
    problems = doctor_checks(st)
    print("\n".join(f"- {p}" for p in problems) if problems else "all consistent")


def cmd_retro(args):
    st = State()
    at = now()
    start = at - timedelta(days=args.days)
    wk = [a for a in st.attempts if a["ts"] >= start]
    q = [a for a in wk if a["qualifying"]]
    rev = [a for a in q if a["kind"] == "review"]
    mins = sum(a.get("minutes") or 0 for a in st.attend if a["_ts"] >= start)
    sessions = len([a for a in st.attend if a["_ts"] >= start])
    print(f"RETRO  last {args.days} days")
    print(f"  time: {mins} min over {sessions} session(s)")
    print(f"  graded: {len(wk)}  (unaided & novel: {len(q)}, passed {sum(a['ratio'] >= PASS for a in q)})")
    if rev:
        print(f"  review accuracy: {sum(a['ratio'] >= PASS for a in rev)}/{len(rev)}")
    by_kind = defaultdict(list)
    for a in wk:
        by_kind[a["kind"]].append(a["ratio"])
    for k, v in by_kind.items():
        print(f"  {k:<9} avg {100 * sum(v) / len(v):.0f}% over {len(v)}")
    by_origin = defaultdict(list)
    for a in wk:
        by_origin[st.items.get(a["item"], {}).get("origin", "?")].append(a["ratio"])
    if len(by_origin) > 1:
        print("  by origin: " + ", ".join(f"{k} {100 * sum(v) / len(v):.0f}%" for k, v in by_origin.items()))
    _, missed = plan_status(st, at)
    missed = [m for m in missed if m[0] >= start]
    print(f"  missed plans: {len(missed)}")
    sess = [a for a in st.attend if a["_ts"] >= start]
    logged = [a for a in sess if a.get("phases")]
    full = [a for a in logged if CORE_PHASES <= set(a["phases"])]
    if sess:
        print(f"  session structure: {len(full)}/{len(sess)} sessions had review+teach+independent+wrap"
              + (f" ({len(sess) - len(logged)} without phases logged)" if len(logged) < len(sess) else ""))
    hint_counts = [len(v) for v in st.hints.values() if v]
    overrides = sum(1 for v in st.hints.values() for h in v if h.get("override"))
    if hint_counts:
        print(f"  hints: {sum(hint_counts)} on {len(hint_counts)} item(s), {overrides} struggle override(s)")
    print("SIGNALS")
    sig = []
    for c, p in st.progress.items():
        if p["fails"] >= 2:
            sig.append(f"`{c}` failed {p['fails']}x: split it, add a prerequisite, or change source")
        if p["lapses"]:
            sig.append(f"`{c}` lapsed {p['lapses']}x after mastery: shorten review interval or reteach")
        if p["attempts"] >= 3 and p["level"] == "learning" and all(
                not a["qualifying"] for a in st.attempts if c in a["concepts"]):
            sig.append(f"`{c}` only assisted attempts so far: next item must be unaided")
    if by_origin.get("generated") and by_origin.get("academic"):
        g = sum(by_origin["generated"]) / len(by_origin["generated"])
        ac = sum(by_origin["academic"]) / len(by_origin["academic"])
        if g - ac > 0.2:
            sig.append("generated items score much higher than academic ones: generated items may be too easy")
    if missed:
        sig.append("missed plans: shrink the plan rather than skip prerequisites")
    if sess and len(full) < len(sess) / 2:
        sig.append("most sessions skipped core phases: follow the session template")
    if hint_counts and overrides > len(hint_counts) / 2:
        sig.append("struggle overrides are frequent: items may be too hard; add guided steps (fading ladder)")
    if q and sum(a["ratio"] >= PASS for a in q) / len(q) > 0.95 and len(q) >= 5:
        sig.append("almost everything passes first try: difficulty too low (aim for ~80% success)")
    for code, t in terms(st).items():
        r = t.results(at)
        if r["grade"] is not None and r["grade"] < t.pass_mark and not r["passed"]:
            sig.append(f"{code} grade {r['grade']:.0f}% is below the pass mark {t.pass_mark}%")
    print("\n".join(f"  - {s}" for s in sig) if sig else "  - none")
    print("Adapt map.md / sources.md as needed, then: python study.py change --what ... --reason ...")


def cmd_history(args):
    st = State()
    for ev in st.events:
        if args.item and ev.get("item") != args.item:
            continue
        shown = {k: v for k, v in ev.items() if not k.startswith("_") and k not in ("ts", "id", "type")}
        print(f"{ev['id']} {local(ev['_ts'])} {ev['type']:<10} {json.dumps(shown, ensure_ascii=False)}")


# ------------------------------------------------------------------ cli ---
def main(argv=None):
    p = argparse.ArgumentParser(description="Lean study ledger")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("status", help="derived report: levels, due reviews, next steps")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_status)
    sub.add_parser("doctor", help="list inconsistencies").set_defaults(fn=cmd_doctor)
    s = sub.add_parser("retro", help="weekly retrospective metrics and signals")
    s.add_argument("--days", type=int, default=7)
    s.set_defaults(fn=cmd_retro)
    s = sub.add_parser("history", help="raw events")
    s.add_argument("--item")
    s.set_defaults(fn=cmd_history)

    s = sub.add_parser("seal", help="verify and freeze sealed/ITEM before it is shown")
    s.add_argument("item")
    s.add_argument("--concept", action="append", required=True)
    s.add_argument("--kind", choices=KINDS, default="practice")
    s.add_argument("--grader", choices=GRADERS, required=True)
    s.add_argument("--source", help="id from sources.md (omit for original items)")
    s.add_argument("--origin", choices=("academic", "original", "generated"), default="generated")
    s.add_argument("--minutes", type=int)
    s.add_argument("--by", help="who authored the seal (e.g. claude-tutor, codex-examiner)")
    s.add_argument("--group", help="obligation id for quiz/exam items (e.g. M1-quiz-w2, M1-exam-1)")
    s.add_argument("--due", help="deadline for homework/project items (ISO); default: end of the contract week")
    s.set_defaults(fn=cmd_seal)
    s = sub.add_parser("show", help="print a sealed prompt and log exposure")
    s.add_argument("item")
    s.set_defaults(fn=cmd_show)
    s = sub.add_parser("hint", help="log a hint (withheld until a real attempt exists)")
    s.add_argument("item")
    s.add_argument("--text", required=True)
    s.add_argument("--override", help="reason to bypass the struggle check (logged)")
    s.set_defaults(fn=cmd_hint)
    s = sub.add_parser("expose", help="log outside exposure to an item or source")
    s.add_argument("--item")
    s.add_argument("--source")
    s.add_argument("--reason", required=True)
    s.set_defaults(fn=cmd_expose)
    s = sub.add_parser("submit")
    s.add_argument("item")
    s.add_argument("--path")
    s.add_argument("--assistance", choices=ASSIST, default="none")
    s.add_argument("--minutes", type=int)
    s.add_argument("--commit")
    s.set_defaults(fn=cmd_submit)
    s = sub.add_parser("grade", help="grade the latest submission against the seal")
    s.add_argument("item")
    s.add_argument("--marks", help="rubric marks as JSON")
    s.add_argument("--feedback")
    s.add_argument("--by")
    s.set_defaults(fn=cmd_grade)
    s = sub.add_parser("correct", help="append a grade correction")
    s.add_argument("event")
    s.add_argument("--score", type=float, required=True)
    s.add_argument("--reason", required=True)
    s.set_defaults(fn=cmd_correct)
    s = sub.add_parser("plan", help="schedule a study block")
    s.add_argument("title")
    s.add_argument("--due", required=True)
    s.add_argument("--minutes", type=int)
    s.set_defaults(fn=cmd_plan)
    s = sub.add_parser("attend", help="log actual study time")
    s.add_argument("--minutes", type=int, required=True)
    s.add_argument("--note")
    s.add_argument("--plan")
    s.add_argument("--phases", help="comma list: " + ",".join(PHASES))
    s.set_defaults(fn=cmd_attend)
    s = sub.add_parser("term", help="course contract: create (once) or show")
    s.add_argument("action", choices=("create", "show"))
    s.add_argument("--module")
    s.add_argument("--start")
    s.add_argument("--end")
    s.add_argument("--block", action="append", default=[], help="weekly study block, e.g. 'Mon 19:00 90' (repeatable)")
    s.add_argument("--quiz", action="append", help="quiz slot, repeatable: 'Tue 18:00 30', or 'Daily 18:00 20'")
    s.add_argument("--hw-per-week", type=int, default=2, help="homework items per period")
    s.add_argument("--hw-every-days", type=int, default=7, help="homework period length in days (default 7)")
    s.add_argument("--exam", help="exam datetime ISO")
    s.add_argument("--pass", dest="pass_mark", type=int, default=70)
    s.add_argument("--late-penalty", type=int, default=10, help="percent per day late")
    s.add_argument("--retakes", type=int, default=1)
    s.add_argument("--notice-hours", type=int, default=48)
    s.add_argument("--max-reschedules", type=int, default=3)
    s.add_argument("--weights", help="e.g. homework=30,quiz=20,exam=40,project=10 (add attendance=N to grade it)")
    s.add_argument("--exam-spec", help="e.g. 'items=6;minutes=90;tools=docs only;types=code,predict,explain'")
    s.add_argument("--emergency-days", type=int, default=3)
    s.add_argument("--no-diagnostic", action="store_true")
    s.add_argument("--no-practice-exam", action="store_true")
    s.set_defaults(fn=cmd_term)
    s = sub.add_parser("release", help="release a whole homework set (all items sealed with --group)")
    s.add_argument("group")
    s.set_defaults(fn=cmd_release)
    s = sub.add_parser("regrade", help="request a regrade (within the window)")
    s.add_argument("event")
    s.add_argument("--reason", required=True)
    s.set_defaults(fn=cmd_regrade)
    s = sub.add_parser("extension", help="emergency extension (no notice needed, limited days)")
    s.add_argument("obligation")
    s.add_argument("--days", type=int, required=True)
    s.add_argument("--reason", required=True)
    s.set_defaults(fn=cmd_extension)
    s = sub.add_parser("withdraw", help="withdraw from a module (before 60% of term and the exam)")
    s.add_argument("module")
    s.add_argument("--reason", required=True)
    s.set_defaults(fn=cmd_withdraw)
    s = sub.add_parser("incomplete", help="request an incomplete (once, late in term)")
    s.add_argument("module")
    s.add_argument("--until", required=True)
    s.add_argument("--reason", required=True)
    s.set_defaults(fn=cmd_incomplete)
    s = sub.add_parser("amend", help="mid-term syllabus change: add or split concepts only")
    s.add_argument("module")
    s.add_argument("--add", help="comma list of new concept ids (already in map.md)")
    s.add_argument("--split", help="concept id to split")
    s.add_argument("--into", help="comma list of the replacement concept ids")
    s.add_argument("--reason", required=True)
    s.set_defaults(fn=cmd_amend)
    s = sub.add_parser("reschedule", help="move an obligation (needs notice, limited budget)")
    s.add_argument("obligation")
    s.add_argument("--to", required=True)
    s.add_argument("--reason", required=True)
    s.set_defaults(fn=cmd_reschedule)
    s = sub.add_parser("retake", help="schedule an exam retake after a failed attempt")
    s.add_argument("module")
    s.add_argument("--at", required=True)
    s.set_defaults(fn=cmd_retake)
    s = sub.add_parser("transcript", help="contract grades per module")
    s.add_argument("--detail", action="store_true")
    s.set_defaults(fn=cmd_transcript)
    s = sub.add_parser("change", help="log a curriculum/rules change with a reason")
    s.add_argument("--what", required=True)
    s.add_argument("--reason", required=True)
    s.set_defaults(fn=cmd_change)

    args = p.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
