# Study workspace (lean-professor)

Use the `lean-professor` skill for all course work.
`RULES.md` is binding. `log.jsonl` is the only source of truth, and it is written only through `python study.py`.
Never write or fix the learner's assessed work in `work/`. Never edit `log.jsonl` or `archive/`.
Seal every question before showing it. Never reveal reference/, wrong/, tests or expected answers before grading.
The learner never runs commands. You run every `study.py` command for them.
Start each session by asking "How much time do you have to study right now?", then run `python study.py status` and plan to fit that time. End by running `attend` (plus `change` if the map moved).
