# The course contract (rigour you can't renegotiate in the moment)

Each module runs under a **term contract** fixed at the start. It exists because present-you always prefers "tomorrow". So the rules are set in advance and can be changed only with notice and from a limited budget, as college deadlines are.

## Setting up a module (once, at the start)
Agree on these with the learner in conversation, then you run the command. It can't be edited afterwards.
```
python study.py term create --module M1 --start 2026-12-08 --end 2027-01-03 \
  --block "Mon 19:00 90" --block "Wed 19:00 90" --block "Sat 10:00 120" \
  --quiz "Sun 18:00 30" --hw-per-week 2 --hw-every-days 7 --exam 2027-01-03T14:00 \
  --pass 70 --late-penalty 10 --retakes 1 --notice-hours 48 --max-reschedules 3 \
  --weights homework=30,quiz=20,exam=40,project=10
python study.py term show
```
**Scale the cadence to the intensity.** Quizzes and homework should follow how much the learner studies, not the calendar week:

| Study load | Blocks | Quizzes (cumulative, interleaved) | Homework |
|---|---|---|---|
| 2–3 sessions/week | 2–3 fixed weekly slots | 1/week (`--quiz "Sun 18:00 30"`) | 2 per week (`--hw-per-week 2`) |
| 4–5 sessions/week | weekday slots | 2/week | 1 every 3 days (`--hw-per-week 1 --hw-every-days 3`) |
| daily, 2–3h+ | `--block "Daily 09:00 180"` | 3/week (repeat `--quiz`) | 1 every 2 days (`--hw-every-days 2`) |

A daily quiz is usually too much, because the session's own review phase already does daily retrieval. Quizzes about every 2 days match the first spacing interval. Spacing also sets a floor on how short a module can be: mastery needs passes on two different days, plus a review 2 days later, so even at full intensity a module of about 5 concepts needs roughly 8–12 days.

Size it honestly: count the concepts, allow about 1–2 blocks per concept plus reviews, and fit it around the learner's real schedule. A contract that's too ambitious gets broken, so leave slack.

## The syllabus is part of the contract
`term create` freezes the module's concepts from `map.md` (ids, goals, prerequisites, sources) into the contract. It writes `syllabus/M1.md` with learning outcomes, a pacing plan ("introduce by" dates spread over the first ~70% of the term), the schedule, and the grading policy. Before creating, make sure the module's section in `map.md` is what you want to commit to. Show it to the learner and agree on it.

During the term:
- **Ratchet only.** `study.py amend M1 --split OLD --into A,B --reason ...` (when a concept is too big) or `amend M1 --add NEW --reason ...` (when a missing prerequisite turns up). Removing or weakening concepts isn't possible mid-term. Changes take effect at the next module's contract.
- `doctor` flags drift: a syllabus concept missing from `map.md`, or a new concept under M1 in the map that isn't in the syllabus.
- `status` flags **behind syllabus** when a concept's "introduce by" date passes and it's still *new*.
- **The exam must cover every syllabus concept.** An exam attempt that misses any concept is graded but doesn't count toward passing.

## Prepared up front (created with the contract)
- **Diagnostic** (`M1-diagnostic`, first block, ungraded): about one unaided item per concept. Passes count as evidence, so known material is skipped quickly.
- **Exam specification** (`--exam-spec "items=6;minutes=75;tools=docs only;types=..."`): written into the syllabus, so the format is known from day one.
- **Practice exam** (`M1-practice-exam`, 3 days before the exam, same time of day, ungraded): same spec, unseen items, graded for feedback only. Seal with `--kind practice-exam --group M1-practice-exam`.
- **Homework released as sets**: at the start of each homework period, seal all its items with `--group M1-hw-pN` and run `release M1-hw-pN`. The learner gets the whole set at once and can plan the period.
- **Lesson notes** prepared before each concept ([prep.md](prep.md)). `status` reminds you two days ahead.
- **Environment check**: `term create` checks pytest, numpy and torch and warns if any is missing. Fix it before the first block.

## Policies (exceptions are documented, logged and capped)
| Situation | Command | Rule |
|---|---|---|
| Illness or emergency | `extension ID --days N --reason ...` | No notice needed. Up to `--emergency-days` (default 3) in total per module. Shown on the transcript. |
| Planned conflict | `reschedule ID --to ... --reason ...` | Needs 48h notice, from the reschedule budget. |
| Module going badly early | `withdraw M1 --reason ...` | Until 60% of the term and before the exam. Transcript shows W. Re-enroll with a new `term create`. The gate stays closed. |
| Serious disruption late | `incomplete M1 --until DATE --reason ...` | Once, after 60% of the term and before it ends. Remaining deadlines shift by up to 14 days. Transcript shows I. |
| Disputed grade | `regrade EVENT --reason ...` | Within 7 days of the grade. Re-grade in a fresh session or with another model, then `correct`. The grader can self-correct only within 48h. |
| End of term | (automatic) | Grades lock 7 days after the term ends. After that, no corrections. GPA (A4…F0, weighted by concepts) is in `transcript`. |

Be firm: an extension is for real emergencies, not for being behind. For being behind, use the recovery plan inside the rules.

## What the contract enforces (in `study.py`)
| Rule | Mechanism |
|---|---|
| Fixed timetable | Blocks repeat weekly. A block counts as attended if ≥50% of its minutes are logged that day, and missed blocks are shown in `status` and the transcript. |
| Weekly cumulative quiz | Fixed slot. Items are sealed with `--kind quiz --group M1-quiz-wN`, can't be opened more than 1h early, and get no hints. Starting more than 24h late costs the late penalty per day, and not taking it within 7 days scores 0. |
| Graded homework | `--hw-per-week N` items per contract week (`--kind homework`), due at the end of the week. Late costs −penalty% per day, and missing items count as 0. |
| Exam | Fixed date (`--kind exam --group M1-exam-1`), opens no earlier than 1h before. |
| Retakes | `study.py retake M1 --at ...` only after a graded failed attempt, at least 2 days later, within the retake limit, and **capped at the pass mark**. |
| Pass rule | Best exam ≥ pass mark **and** weighted grade ≥ pass mark. |
| Hard gate | No new practice or homework for later modules until this one is passed. A test-out is possible: seal an exam for the later module with `--group M2-testout-1`. |
| Changes need notice | `study.py reschedule ID --to ... --reason ...` works only ≥ notice-hours before the original time, within the reschedule budget, and no more than a week past the term end. Everything is logged. |
| Permanent record | `study.py transcript --detail` shows every obligation with its date, score, lateness and state. Nothing can be deleted. Corrections are appended with reasons. |

## Your duties as tutor under a contract
- At the start of each session, read `CONTRACT` in `status`. Raise anything overdue or due within 3 days first.
- **Assign homework** early in the week: seal `--kind homework` items (from sources) so the learner has the full week. Two smaller items beat one huge one.
- **Weekly quiz:** in the quiz session (fresh context), seal 4–6 **interleaved** items across all concepts taught so far in the module, plus 1–2 from earlier modules. Use mixed graders, show them in shuffled order, give no hints, and grade them before giving feedback.
- **Exam:** follow [exam.md](exam.md).
- Never move a deadline for the learner without the `reschedule` command, and never backdate.
- If the learner is falling behind, say so plainly, with the numbers from `transcript`, and propose a recovery plan within the rules: extra blocks or narrower scope next module. Never a quiet extension.
