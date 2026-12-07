# Adapting the course (the lean loop)

The plan is a hypothesis, and the log is the measurement. Adapt from data, not mood, and always log why.

## Weekly retro (about 15 minutes, once a week)
1. Run `python study.py retro` and `python study.py doctor`.
2. Read the signals and decide on **at most 3 changes**. Typical moves:
   - concept failed twice → **split** it (e.g. `autograd.accum` → `autograd.accum` + `autograd.detach`) or add a missing `needs:`
   - lapsed after mastery → reteach and add a transfer review sooner
   - generated items score much higher than academic ones → generated items are too easy; switch to academic sources
   - clearly already known → **test out**: seal one hard unaided item, and two passes on different days mark it mastered. Never skip without evidence.
   - missed plans → make the plan smaller (fewer, fixed blocks); never skip prerequisites to "catch up"
   - a source isn't working (unclear, too hard or too easy) → swap it in `src:`
3. Edit `map.md` / `sources.md`, then `python study.py change --what "..." --reason "..."`.
4. Plan the coming week's blocks: `python study.py plan "M2 autograd" --due 2026-12-09T19:00-05:00 --minutes 90`.

## Bounds (what stays fixed while everything else moves)
- **Between terms the map is fully adaptable. Within a term the module's syllabus is frozen** by its contract. You can only add or split concepts (`study.py amend`). Edit later modules' sections freely.
- Concepts can be renamed only by adding a new one and moving `needs:`. Old ids stay in the log.
- Never delete a concept that has evidence; move it to a `## Retired` section instead.
- Pass threshold, mastery rule and review intervals change only via a logged `change --what rules`.
- Extend the map one module ahead. Sketch later modules in the HTML comment at the bottom of `map.md`.

## Monthly
Check the map against the goal. For the research track: is each module getting closer to reproducing a paper and running your own experiment? Add or cut modules, and log it.
