# Program plan

The degree-level plan: which modules, in what order, roughly when, and the milestone gate that ends each phase. Revise it at each monthly review and log the revision with `python study.py change --what program --reason "..."`. Each module's detailed syllabus is frozen only when its contract is created.

**Goal:** from PyTorch foundations to original research on length generalization in LLMs.

| Phase | Modules | Rough timing | Milestone gate (evidence) |
|---|---|---|---|
| 1. Foundations | M1 Tensors · M2 Autograd · M3 Training loop · M4 First real models | Dec 2026 – Jan 2027 | Bigram/MLP char LM matching a published dev loss (project) |
| 2. Deep learning core | M5 CNNs · M6 Sequence models & attention · M7 Transformer from scratch (CS336 A1) | Feb – Apr 2027 | Own transformer passes CS336 A1 tests and trains to the reference loss |
| 3. Scale & practice | M8 Training at scale (GPU PC, mixed precision, profiling) · M9 Research methods (reproduction, ablations, writing) | May – Jun 2027 | Reproduce one figure from a length-generalization paper, within stated tolerance |
| 4. Research | M10 Length generalization project | Summer 2027 → | Own experiment + write-up, reviewed by a calibrated reviewer agent |

## Rules
- A phase gate is a sealed `--kind project` item graded against an outside number or test suite.
- Modules within a phase can be reordered or split. Phases change only with a logged reason.
- If a phase runs more than 4 weeks over, cut scope (fewer modules), don't skip gates.
