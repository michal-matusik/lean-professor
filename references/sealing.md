# Creating and sealing questions (just in time)

There is no pre-built bank. Questions are picked or written **right before use**, then sealed.

## 1. Pick
- Take the concept's `src:` ids and look them up in `sources.md`. Open the exact page and choose an exercise that `python study.py history` shows was never shown or exposed.
- Prefer, in order: an academic exercise (textbook or course) → an original exercise you adapt from it → a fully generated one. Set `--origin` honestly.
- Match difficulty to state: first contact means moderate; mastery evidence means full difficulty; a review means a *transfer* variant (same idea, new setting).
- One item tests one main concept (more is allowed with repeated `--concept`, but evidence is clearer with one).
- If the source isn't `checked:` yet, verify the page and the numbering now, update `sources.md`, and log a `change`.

## 2. Write `sealed/ITEM/` (the learner must not see this before grading)
Item ids: `<concept>-<source-or-gen>-<n>`, e.g. `autograd.accum-d2l-3`. Never reuse an id. A revision gets `-v2`.

- `prompt.md`: the task, the exact source locator (section and exercise number, URL), and the exact deliverable and interface (function names and signatures, file names, JSON keys).
- Pick one grader:
  - **pytest** (code): `test_*.py` importing from `solution` (the learner writes `work/ITEM/solution.py`), plus `reference/solution.py` (correct) and `wrong/solution.py` (a *plausible* mistake, like the off-by-one, forgotten `zero_grad`, or wrong axis). Test behaviour, edge cases and shapes, not implementation details. Use `torch.manual_seed` where randomness matters. Each test should check one thing.
  - **exact** (numbers or short answers): `expected.json` with the keys the learner must return in `answers.json`. `"_tol": 1e-4` sets numeric tolerance. Derive values by running code, not by mental arithmetic.
  - **rubric** (explanations, proofs, research writing): `rubric.md` with lines `- criterion_id (points): what earns full points`, plus `reference.md` as a model answer. Criteria must be checkable from the text alone.

## 3. Seal
```
python study.py seal ITEM --concept CONCEPT --grader pytest|exact|rubric \
    --kind practice|homework|review|exam|project --source SOURCE_ID --origin academic|original|generated \
    --minutes 20 --by claude-tutor
```
Contract items: homework gets `--kind homework` (due at the end of the contract week, or `--due ISO`). Quiz and exam items get `--kind quiz|exam --group <obligation id from term show>`. Projects get `--kind project --due ISO`.

`seal` refuses unless the reference passes every test, and fails if the wrong answer also passes everything. Fix the tests until it seals. After sealing, files in the item folder are frozen by hash. Never edit them. A flawed item gets a `-v2` and a `correct` on any grade it affected, with a reason.

## Grading a rubric item
Grade only the archived submission (`archive/ITEM/<submission>/`). For each criterion, quote the learner's words that earn or miss the points, then:
```
python study.py grade ITEM --marks '{"mechanism":2,"prediction":3}' --feedback "mechanism: ... | prediction: ..." --by claude-grader
```
For important rubric grades (exams, projects), grade in a fresh session or with a different model, and don't use the session that taught the concept.
