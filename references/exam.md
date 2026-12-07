# Exams (independent, cumulative)

When: end of each module, plus a short cumulative check about once a week covering mastered concepts from earlier modules.

1. Run it in a **fresh session** that has no teaching transcript. Use a different model as examiner when available (e.g. Codex examines what Claude taught).
2. Follow the **exam specification** in `syllabus/M?.md` (items, minutes, tools, question types). It was published at contract creation, so don't change it on exam day. The **practice exam** three days earlier uses the same spec with different unseen items. It's ungraded, with feedback afterwards.
   Agree before opening: time limit, allowed tools (docs yes or no, internet, no AI), number of items, and pass threshold. Ask whether the learner has seen any planned source outside the workspace, and log it with `expose --source ... --reason ...`.
3. **Cover every concept in `syllabus/M1.md`** (including amended or split ones). An attempt that misses one doesn't count toward passing. Pick unseen material: sources never shown or exposed (`seal --kind exam` refuses seen sources). Cover each module concept once, with a mix of graders: code (pytest), predictions (exact), and one explanation (rubric).
4. Seal all items *before* showing the first one with `--kind exam --group M1-exam-N` (the contract obligation id; `--group M2-testout-1` for a test-out), then `show` them in shuffled, interleaved order. `show` refuses to open an exam more than 1h before its slot.
5. **No coaching, hints or feedback** until everything is submitted. If help happens anyway, log it and seal a replacement item later.
6. Grade: pytest and exact automatically. Rubric items per [sealing.md](sealing.md), quoting the answer for each criterion.
7. Report each item's score and date, what was missed, and the concepts whose level changed in `status`. Then plan remediation as new practice items on another day.
