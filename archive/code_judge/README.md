# Archive: local code judge (2026-12-30)

Taken out of the evaluation: it gave almost only 5s and did not notice text that is typed into the script.
The scripts are now rated by Claude only (`results/claude_code_scores.csv`); the planned hand ratings of the code were dropped.

- `experiments/...`: results of the local code judge (25 scripts), same paths as in `experiments/`.
- `pages/`: rating page (with the code questions) and overview as they were before.
- `src/judge_code.py` stays in place: it holds the rubric and the prompt that Claude uses too, and `analyze.py --judge-code` still works.
