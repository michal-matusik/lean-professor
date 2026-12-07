# Lesson preparation (before teaching a concept)

University lectures are prepared in advance and checked against the textbook. Here the equivalent is a short, **cited lesson note**, written *before* the concept is taught. `status` warns "prepare lesson notes" two days before a syllabus concept's "introduce by" date.

## Write `notes/<concept>.md`
1. Open the concept's `src:` sources (exact sections) and its `read:` resource, if it has one. Check what's in them, not what you remember.
2. Write the note (aim for one screen, ~300–500 words):
   - **Why it exists:** the problem the idea solves.
   - **Core idea:** the mechanism, in plain words.
   - **Diagram:** an ASCII diagram in the note, plus a figure in `visuals/<concept>-*.png` made with `viz.py` or matplotlib ([visuals.md](visuals.md)). Prepare the concept card from `visuals/card-template.html` at the same time.
   - **One worked example:** *not* an exercise you'll assess. Run it on the learner's machine and paste the real output.
   - **Common mistakes:** 2–4 misconceptions you'll probe with questions.
   - **Check questions:** 3 questions for the teach/guided phases. The answers stay in your head, not in the note.
   - **Sources:** exact locators (section, URL) for every non-obvious claim.
3. Verify each claim about library behaviour by running it on the installed version, and record the version at the top of the note.
4. Teach *from* the note in the session, then share it with the learner afterwards as their reference. The worked example's answer is fine to show, since the examples aren't assessed.

## Recommended reading (`read:` in map.md)
- Add `| read: <title + link, ~N min>` to a concept only if an outside resource is at the learner's level *and* explains the *why* well. A short tutorial section or one lecture segment, never "read chapter 3".
- No good one? Leave it empty. The lesson note is the reading.
- Readings are optional preparation, never assessed directly.

## Diagnostic (first block of a contract)
Before teaching anything in a new module, run the ungraded diagnostic: about one short unaided item per syllabus concept (`--kind diagnostic --group M1-diagnostic`), no hints, about 20–30 minutes. Passing items count as normal evidence. A concept with a diagnostic pass needs only **one** more unaided pass on another day to be mastered, so known material is skipped quickly but never assumed.
