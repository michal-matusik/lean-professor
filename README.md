# lean-professor

A Claude Code / Codex skill that runs a **personal, university-style course** on your own machine. It keeps the rigour of a real course (a fixed syllabus, a timetable, graded homework, quizzes, exams, deadlines and a transcript) and adds what only an AI tutor can do: one-to-one teaching, live experiments on your machine, and practice that adapts to you.

You never run commands yourself. You open the agent in your study folder, it asks how much time you have, plans the session, teaches, assesses, and keeps the records.

## How it works
- **Fixed rules, adaptive plan.** `RULES.md` is binding (seal-before-show, help is logged, mastery is computed and never declared, an append-only log). Everything else (concepts, sources, pace) adapts through logged changes.
- **Sealed, just-in-time assessments.** Before you see any question, the agent writes its tests or rubric plus a verified reference solution and a *plausible wrong answer*, and `study.py seal` freezes them by hash. Grading can't be bent to fit your answer.
- **Evidence-based mastery.** Two unaided passes on different items on different days count as mastered. Delayed reviews on *different* items count as retained (intervals roughly double). An unaided failure sends the concept back to learning.
- **A course contract per module.** Frozen syllabus with pacing dates, daily or weekly blocks, cumulative quizzes, homework released as sets, a diagnostic, a practice exam, an exam that must cover every concept, a pass mark, late penalties, a capped number of retakes, reschedules with notice, emergency extensions, withdraw/incomplete, a regrade window, locked final grades, and a GPA.
- **Learning science built in.** A 7-phase session (review → preview → teach → guided → independent → apply → wrap), retrieval first, spacing, interleaving, worked examples → fading, why-before-how, struggle-gated hints (none until you've written an attempt), specific feedback, calibration, and no leaked answers.
- **Visual.** Terminal diagrams, figures that open on your screen (`viz.py`: broadcasting, views vs copies, computation graphs, curves), and a one-page HTML concept card per concept.
- **Lean and robust.** One append-only `log.jsonl`, plain Markdown files, Python standard library only (pytest for grading code). Broken log lines produce warnings, not crashes.

## Install
```sh
git clone https://github.com/michal-matusik/lean-professor ~/lean-professor
cd ~/lean-professor
python3 scripts/bootstrap.py ~/ai-university --agent both   # creates the study workspace + installs the skill
cd ~/ai-university
python3 -m venv .venv && .venv/bin/pip install pytest numpy torch matplotlib
```
Then start `claude` (Claude Code) and run `/lean-professor`, or start `codex` and run `$lean-professor`. Ask it to "help me create the contract for M1". Use a fresh session for each study block, and Codex as a separate examiner for quizzes and exams if you like.

Turn off Claude Code's **prompt suggestions** (`/config` → Prompt suggestions → false). They can autocomplete your answers. New workspaces disable them in `.claude/settings.json`.

## Layout
```
SKILL.md                  agent entry point and routing
references/               pedagogy, session template, sealing, review, exam, contract, prep, visuals, adapt, research
scripts/bootstrap.py      creates a study workspace
assets/starter/           workspace template: RULES.md, map.md (concept map), sources.md, program.md,
                          study.py (ledger CLI), viz.py (visual toolkit), visuals/card-template.html
```
The starter map covers **PyTorch Foundations** (tensors → autograd → training loop → first models). `program.md` sketches a path from there to original LLM research. Edit both for your own goals.

## Honest limits
It's a personal system on your own machine, so integrity relies on the log, the agent's rules and your honesty. Teaching content is the agent's own explanation, checked against cited sources and by running code. Research taste and human feedback aren't replaced.
