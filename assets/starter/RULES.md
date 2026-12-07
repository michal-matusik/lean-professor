# Rules

These are the only fixed rules. Everything else (syllabus, sources, pace, difficulty) adapts.
Changing a rule needs `python study.py change --what rules --reason "..."`.

1. **Seal before show.** No question reaches the learner until its test, rubric or expected answers and a reference solution exist in `sealed/ITEM/`, the reference is verified, and `study.py seal` has logged its hash. A sealed item never changes; a different question gets a new item id.
2. **The learner does the assessed work.** The agent never writes, completes or silently fixes code or answers in `work/`. Explanations, worked examples on *different* problems, and logged hints are fine.
3. **Help and exposure are always logged.** Every hint (`hint`), outside help or seen solution (`submit --assistance`), and prior exposure (`expose`). Assisted work is evidence of learning, but not of independent mastery.
4. **Mastery is computed, never declared.** Only `study.py status` decides levels:
   - *mastered*: ≥80% on two unaided, first-attempt items, different items, different days
   - *retained*: a later unaided pass on a different item once the review is due
   - an unaided failure sends the concept back to *learning*, with a review due the next day
5. **Delayed reviews use a different item** than the ones that established mastery.
6. **Exams are unseen and uncoached.** Exams use a fresh session, an item sealed just before (ideally by a different model), unseen sources, and agreed time and tools. There's no feedback until it's graded.
7. **The log is append-only.** Write it only through `study.py`. Mistakes are fixed with `correct` or a new event, never by editing.
8. **Changes to the map, sources or rules are logged with a reason** (`change`). `doctor` flags unlogged edits.
9. **The term contract, including its syllabus, is binding.** `term create` freezes the module's concepts into `syllabus/M?.md`. Mid-term they can be added or split (`amend`), never removed. The exam must cover all of them to count toward passing. Each module's timetable, weekly quiz, homework quota, exam date, pass mark, late penalty and retake limit are fixed at `term create`. Obligations move only with `reschedule`: given at least the notice period in advance, within the budget, and logged. Late work loses the penalty per day, and missing work scores 0. Retakes are capped at the pass mark.
10. **Modules are gated.** No new material from a later module until the contracted earlier one is passed (exam ≥ pass mark and grade ≥ pass mark), or a test-out exam is passed.
11. **Struggle first.** No hints until there's a written attempt and some minimum time on the task, and each further hint needs a revised attempt. No hints in quizzes or exams.
12. **Every session follows the template** (review → preview → teach → guided → independent → apply → wrap) and logs its phases with `attend --phases`.
13. **Courses are prepared, not improvised.** Each module has a diagnostic, a published exam specification, a practice exam, homework released in sets, and cited lesson notes written before a concept is taught.
14. **Exceptions follow written policy:** emergency extensions (capped), withdrawal (W, before 60% of the term), incomplete (I, once, late in the term), regrades (within 7 days). Grades lock 7 days after the term ends, and the GPA accumulates across modules.
