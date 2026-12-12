# Agentic EDA – Project Checklist

Ground rule for every step: build → run ≥5× → measure → read traces → log (gain, cost, next step).

## Step 0: Setup, first look, research question
- [x] Docker, Ollama (qwen3:4b), venv, repo
- [x] Smoke test runs (`exit: 0`)
- [x] Every group member has run the smoke test successfully
- [x] Set `OLLAMA_CONTEXT_LENGTH` (e.g. 16384) and note it in the README
- [x] Decide: qwen3 with or without thinking mode (`/no_think`)? Note it in the README
- [x] Create `docs/logbook.md`: date, what changed, result, decision
- [x] Profile with pandas: dtypes, missing values, min/max, 10 sample rows
- [x] Check known traps: time formats, `att_in` values, GOES classes as text, empty Earth coordinates, count distribution, spacecraft distance
- [ ] Briefly describe the 16 columns missing from the data dictionary
- [x] Compute 10–20 ground-truth facts in code and save to `ground_truth.json`
- [x] Choose a research question (one of the 4 in the handout) and make it measurable
- [x] Check that the facts cover the research question; add more if needed

## Step 1: Zero-shot baseline
- [x] Write the EDA task prompt (incl. "save plots to `/outputs/`")                       (mischa)
- [x] `step1_baseline.py`: one LLM call → execute code → reports                          (mischa)
- [x] Run 5×                                                                              (mischa)
- [x] Read all traces and outputs; collect errors in a list (category, frequency)         (jan)
- [x] Build an objective checker: compare report claims/numbers with `ground_truth.json`  (jan)
- [x] First metrics: code runs (yes/no), share of correct facts, tokens, time             (vanessa)
- [x] `analyze_runs.py`: read all traces, compute mean and spread per configuration       (vanessa)
- [x] Log: what can the bare model do, and where does it fail?                            (vanessa)

## Evaluation framework (build alongside Steps 1–2)
- [x] Define the 2×2 matrix with at least one metric per cell (see docs/logbook.md):
  - [x] objective per step (e.g. exit code)
  - [x] objective end-to-end (e.g. fact hit rate)
  - [ ] subjective per step (e.g. plot quality)
  - [ ] subjective end-to-end (e.g. report usefulness)
- [x] Write the judge prompt: criteria, scale, meaning of each score (src/judge.py, not yet validated)
- [ ] Score 5–10 reports yourselves
- [ ] Run the judge on the same reports, measure agreement, adjust the prompt until it matches

## Step 2: Reflection (3 levels)
- [x] 2a: LLM critiques its own report and improves it → 5 runs, measure, compare with baseline
- [x] 2b: critique + artifacts (stdout, errors, plots) → 5 runs, measure, compare with 2a
- [x] 2c: critique + external feedback (checker script recomputes claimed numbers) → 5 runs, measure, compare with 2b
- [x] Table: quality vs. cost per level → log

## Step 3: Tool use
Plan and commands: `docs/changes.md`, section "Step 3" (T1-T5 on the B4 setup). Code: `step3_tools.py`, `src/tools.py`.
- [x] Define and justify the tool set: `run_python` (stateless), `submit_results`, `check_results` (2c as a tool, limited), 8 distractors (`src/tools.py`)
- [x] Pass tools to Ollama as function descriptions (tool schema) (`src/llm.py: chat_tools`)
- [ ] Probe: `python tools/smoke_tools.py` reports a native tool call (every group member)
- [x] 3a: tool calls without feedback → measure how often tools are called correctly (T1)
- [x] 3b: loop with feedback: error goes back to the LLM, it fixes the code itself, max N attempts (T2)
- [x] Test multiple tools in one turn (T3-T5; metric `multi_call_turns`)
- [x] Measure: reliability per tool, recovery rate after errors, number of iterations (`src/tool_metrics.py`, PERFORMANCE_LOG section 1c)
- [x] Experiment: increase the number of tools – when does it get worse? (T4: 8 extra tools do not hurt)
- [x] Combination with the best of Step 2: 2c check as a tool (T5, compare with R3)
- [ ] T6: note on a repeated error (`--repeat-hint`) on top of T3, compare with T3 (paired up to the first note)
- [ ] Log

## Step 4: Planning
- [ ] LLM writes a plan (list of steps), first as free text
- [ ] Variant with structured output (JSON) → compare
- [ ] Execute the steps as a sequence of calls (using the tool loop from Step 3)
- [ ] Check: does the plan cover the Step 0 traps? Is the plan followed?
- [ ] 5 runs, measure, compare with the best system so far → log

## Step 5: Multi-agent
- [ ] Design roles before coding (e.g. data cleaner, analyst, visualizer, critic, domain expert using the papers)
- [ ] Define tasks and tools per role
- [ ] 5a: fixed linear hand-off → 5 runs, measure
- [ ] 5b: manager agent decides who works next → 5 runs, measure
- [ ] Compare with the best single-agent system (quality and cost)
- [ ] Collect coordination failures from the traces → log

## Step 6: Combine and conclude
- [ ] Choose the best combination based on measurements and justify it
- [ ] Run the final configuration several times and measure
- [ ] Walk through one complete trace step by step and annotate it (exam practice)
- [ ] Show remaining failures and how to spot them in the trace
- [ ] Write report and presentation from the logbook
- [ ] Submit: code, traces, generated code, report
