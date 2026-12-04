# Demo: Indic multilingual QA benchmark (synthetic)

**Every number, dataset record and result in this example is synthetic** and generated
deterministically by `scripts/make_data.py` and `train.py`. It exists only to demonstrate
ResearchVC; it is not a real benchmark.

`python scripts/seed_demo.py` (from the monorepo root) builds a full research history from
these templates: two dataset versions, Bengali/Hindi/Malayalam evaluations, a baseline, an
improved method (language-specific reward normalization), an abandoned direction
(character-level tokenization), seeds, a LaTeX manuscript with a deliberately stale number,
reviewer comments, a rebuttal branch, and two submission releases.
