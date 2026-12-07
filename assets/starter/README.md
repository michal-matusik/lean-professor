# Lean study workspace

There are a few fixed rules (`RULES.md`), a living concept map (`map.md`), a source registry (`sources.md`), and one append-only log (`log.jsonl`). Everything else, including levels, due reviews, next steps and retros, is computed from the log by `study.py`. It uses only the Python standard library, plus pytest for code items.

## Files
| Path | What | Who writes it |
| --- | --- | --- |
| `RULES.md` | the fixed rules | you (change logged) |
| `map.md` | concepts, prerequisites, sources, goals | agent/you (change logged) |
| `sources.md` | where exercises come from | agent/you (change logged) |
| `log.jsonl` | every event: seals, shows, hints, submissions, grades, time | `study.py` only |
| `sealed/ITEM/` | prompt + tests/rubric + reference + wrong answer, frozen by hash | agent, before showing |
| `work/ITEM/` | your attempt | **you only** (agent is denied write access) |
| `archive/ITEM/EVENT/` | exact copy of each submission | `study.py` only |
| `notes/` | explanations and experiment logs | anyone |

## Using it with an agent
Open Claude Code (or Codex) here and say "/lean-professor". It asks how much time you have, plans the session to fit, and runs every command itself. You only talk and write your work in `work/`. Use one fresh session per study block, and always a fresh session for exams. The commands below are for reference or debugging.

## The loop by hand
```sh
python3 study.py status                      # handoff: levels, due reviews, next steps
python3 study.py show ITEM                   # (agent sealed it first) prints the task
# ...write work/ITEM/solution.py | answers.json | answer.md
python3 study.py submit ITEM --minutes 25 --assistance none
python3 study.py grade ITEM
python3 study.py attend --minutes 90 --note "M1 broadcasting"
python3 study.py retro                       # weekly
python3 study.py doctor                      # anything inconsistent?
```
Other commands: `hint`, `expose`, `correct`, `plan`, `change`, `history [--item ID]`. Use `--help` on any of them.

## Course contract (per module)
```sh
python3 study.py term create --module M1 --start 2026-12-08 --end 2027-01-03 \
  --block "Mon 19:00 90" --block "Wed 19:00 90" --quiz "Sun 18:00 30" \
  --hw-per-week 2 --exam 2027-01-03T14:00 --pass 70 --late-penalty 10 --retakes 1
python3 study.py term show                    # every obligation with its date
python3 study.py transcript --detail          # grades, lateness, attendance, pass/fail
python3 study.py reschedule ID --to ... --reason ...   # only with 48h notice, limited budget
python3 study.py retake M1 --at ...           # after a failed exam; capped at pass mark
```
Other contract commands (the agent runs them on request): `release GROUP` (homework set), `extension ID --days N`, `withdraw M1`, `incomplete M1 --until DATE`, `regrade EVENT`, `amend M1 --split/--add`.
Each contract also has a diagnostic, a published exam spec, and a practice exam 3 days before the exam. See `syllabus/M?.md`. The long-range plan is in `program.md`.

Under a contract: homework is due weekly (−10%/day late, missing = 0), the quiz is weekly at a fixed time (no hints, 0 if skipped), the exam is fixed, and the next module stays locked until this one passes.

## Levels (computed)
- **new**: no evidence
- **learning**: some evidence, not yet 2 clean passes
- **mastered**: ≥80% on two unaided, first-attempt items (different items, different days); first review due 2 days later
- **retained**: passed a delayed review on a different item; interval doubles each time (max 60 days)
- An unaided failure means back to *learning*, with a review due tomorrow. Assisted attempts are recorded, but they never count toward mastery.

## Robustness
- A malformed log line is skipped with a warning, not a crash. `doctor` lists it.
- A concept used in the log but missing from `map.md` is auto-added as *(unmapped)*.
- A missing prerequisite is a warning, not a lock.
- Sealed files edited after sealing make grading refuse that item (make a `-v2` instead).

## Setup for code items
```sh
python3 -m venv .venv && source .venv/bin/activate
pip install pytest torch numpy matplotlib
```

## Visuals
The tutor draws diagrams in the terminal and opens figures and one-page concept cards on your screen (`visuals/`). Presets: `python viz.py shape|broadcast|broadcast-fig|memory|graph ...`. Concept cards are `visuals/<concept>-card.html`. Open them before reviews.
Optional: `git init` and commit after sessions; `submit --commit SHA` links work to commits.

## Honest limits
This is a personal system on your own machine, so everything is visible to you: integrity is enforced by the log and the agent's rules, and the rest is on your honor. Seal exams just before showing them, ideally with a different model, so there's nothing to peek at in advance.
