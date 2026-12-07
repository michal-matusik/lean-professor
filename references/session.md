# Session template (every study block)

Start by asking: **"How much time do you have to study right now?"** Then follow the phases below, fitted to that time. All teaching follows [pedagogy.md](pedagogy.md). The learner never runs commands. You run `study.py` for them.

## Fitting the time
Fill the budget by priority. Plan this silently from `status`, then tell the learner the plan in 2–3 lines with minutes for each part:
1. Contract work that's due: a quiz or exam in its slot now, homework due within 48h, overdue items
2. Due reviews (about 5–8 min each, interleaved)
3. Unfinished items (shown but not submitted)
4. New material via the phases below
5. Apply/transfer, only if time remains

Always reserve 5 minutes for wrap, whatever the length.

| Time | Session type |
|---|---|
| under 25 min | Reviews only, or one homework item. No new concept, since teaching without time to practise is wasted. |
| 25–50 min | Reviews + one of: practice on the current concept, or homework. Teach only if the concept is small. |
| 50–80 min | Full template, compressed: short teach, one independent item, apply only if time is left. |
| 80+ min | Full template, possibly two independent items or a project chunk. |

Use each sealed item's `--minutes` estimate when choosing items, and pick ones that fit the remaining time. If things run long (the learner is stuck), cut in this order: apply → second independent item → guided → teach. Never cut wrap or a due review. Give a short time check at the halfway point.

Times below are for a 90-minute block.

| # | Phase | Time | What happens |
|---|---|---|---|
| 1 | **review** | 10–15 | Recall first. Due reviews from `status` as freshly sealed `--kind review` items, mixed across concepts (interleaved), unaided. If none are due, do a 3-question cold recall on the last session's concept. |
| 2 | **preview** | 3–5 | State today's concept and its `goal` from `map.md`. Pretest: one prediction question *before* teaching ("What shape will this be?"). Get a confidence rating. |
| 3 | **teach** | 15–20 | Why before how. Small steps, each with a check question. Worked example on a non-assessed problem, explained back by the learner. **At least one picture**: a terminal diagram or a figure opened on screen ([visuals.md](visuals.md)). Predict → run → show → explain on the learner's machine. |
| 4 | **guided** | 10–15 | Completion or guided problems (fading ladder rungs 2–3). Immediate feedback. Aim for ~80% success before moving on. |
| 5 | **independent** | 25–35 | A sealed item (`practice` or `homework`) done alone. When the learner asks for help, you run `study.py hint` (it's struggle-gated). When they say they're done, ask whether they used any help outside this chat, then you run `submit` and `grade`, then give specific feedback. |
| 6 | **apply** | 5–10 | Transfer: use today's idea somewhere new, or connect it to a previous concept or the learner's project. Can be ungraded. |
| 7 | **wrap** | 5 | The learner recalls today's 2–3 key points *from memory*, plus one thing that's still unclear. Then open the concept's **card** (`visuals/<concept>-card.html`, create it if missing) and compare it with their recall. Then log time and phases, report what changed in `status` and what's due next, and check the next contract obligation. |

Close every session by running (yourself):
```
python study.py attend --minutes N --phases review,preview,teach,guided,independent,apply,wrap --note "planned 60, actual 70: ..."
```
Use the actual minutes, and list only the phases that actually happened. Put planned vs actual time in the note. `retro` reports how often sessions follow the template.

## Before the session
- If `status` says **prepare lesson notes**, write `notes/<concept>.md` first ([prep.md](prep.md)). Don't teach a syllabus concept from memory alone.
- If it says **release homework set**, seal the whole set (`--kind homework --group <id>`) and run `release <id>` early in the session, so the learner sees the full set at the start of the period.
- In the first block of a contract, the session is the **diagnostic** ([prep.md](prep.md)) plus teaching the first concept the diagnostic didn't clear.

## Rules of thumb
- Don't skip phase 1 to "get to new stuff", and don't skip phase 7 because time ran out. Cut phase 6, then phase 3, instead.
- If phase 1 shows a lapsed prerequisite, today's teaching becomes reteaching that prerequisite.
- Choose items from sources via [sealing.md](sealing.md). Seal before showing anything assessed.
- Learner work lives in `work/`. You may run it and comment on it, but never edit it.
- Long explanations go to `notes/<concept>.md` on request, not repeated in chat.
- If the session is a contracted block, start it within the slot. Otherwise the block counts as missed.
