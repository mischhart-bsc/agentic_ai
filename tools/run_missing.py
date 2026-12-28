"""Run everything that is still missing for YOU, one after the other.

    python tools/run_missing.py --dry-run       show the plan: what is done, what is missing (starts nothing)
    python tools/run_missing.py                 run all of it (same command again after a stop = continue)
    python tools/run_missing.py --only main     only the main versions (or: small)
    python tools/run_missing.py --max 2         only the next two

MAIN versions  one per step, run by all three: shows whether a result holds on another machine and in another run.
SMALL changes  one part changed. Measured once, by the person responsible for the step. Done as soon as anybody has a
               complete run of it, so nothing is repeated.
The plan is made from experiments/, so pull before you start. Afterwards commit only your own run folders (the
commands are printed); one person runs analyze.py for all, because its output files would conflict in git.
"""
import argparse
import ctypes
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import config  # noqa: E402
from src.experiment import current_person, model_digest, runs_of  # noqa: E402

BASE = "B4_strong"
QUIET_S = config.LLM_MAX_SECONDS + 300      # a run that wrote its trace more recently than this is still active

MAIN = [                                    # (condition, command, --change if the condition is new: only its owner starts it)
    ("M4_team_v2", ["step5_team.py"], "M4_team, report() no longer adds a misleading median and rates small differences correctly"),
    ("S1_single_v2", ["step5_single.py"], "M4_team_v2 with one agent: one identity, one shared memory, checks its own work"),
    ("B4_strong", ["step1_baseline.py"], ""),
    ("R3_2c", ["step2_reflection.py"], ""),
    ("T2_3b", ["step3_tools.py"], ""),
    ("P3_steps", ["step4_planning.py", "--stepwise"], ""),
    ("M2_manager", ["step5_multiagent.py", "--wiring", "manager"], ""),
]
OWNER = {"B": "mischa", "R": "mischa", "T": "jan", "P": "vanessa", "M": "jan", "S": "jan"}      # first letter of the condition


def without(part, change):
    return (f"M4_no_{part}", ["step5_team.py", "--without", part], change)


SMALL = [                                   # (condition, command, --change if the condition is new)
    ("B1_original_prompt", ["step1_baseline.py"], ""),
    ("B2_schema", ["step1_baseline.py"], ""),
    ("B3_shims", ["step1_baseline.py"], ""),
    ("R1_2a", ["step2_reflection.py"], ""),
    ("R2_2b", ["step2_reflection.py"], ""),
    ("T1_3a", ["step3_tools.py"], ""),
    ("T3_submit", ["step3_tools.py"], ""),
    ("T4_d8", ["step3_tools.py"], ""),
    ("T5_check", ["step3_tools.py"], ""),
    ("T6_submit_hint", ["step3_tools.py"], ""),
    ("P1_plan_text", ["step4_planning.py"], ""),
    ("P2_plan_json", ["step4_planning.py", "--plan", "json"], ""),
    ("M1_linear", ["step5_multiagent.py"], ""),
    ("M3_eda_v3", ["step5_robust.py", "--eda"], "M3_eda_v2, missing values from code, stricter number check, corrected report()"),
    without("critic", "M4_team_v2 without the critic"),
    without("followup", "M4_team_v2 without the follow-up analyses"),
    without("verify", "M4_team_v2 without the checks in code"),
    without("typed", "M4_team_v2 without typed loading (dates stay text)"),
    without("state", "M4_team_v2 without the state of the variables after a crash"),
    without("reseed", "M4_team_v2 with the same model seed for every call of a case"),
]


def runs(cond, root=None):
    """All runs of a condition: [(run name, run.json)], oldest first."""
    root = Path(root or config.EXPERIMENTS_DIR)
    return [(r, json.loads((root / cond / r / "run.json").read_text(encoding="utf-8"))) for r in runs_of(cond, root)]


def complete(run):
    return run["status"] == "complete"


def minutes(cond, root=None):
    """How long earlier runs took, e.g. '69-93 min' ('' if unknown)."""
    done = [r for _, r in runs(cond, root) if complete(r) and r.get("finished")]
    took = sorted(round((_time(r["finished"]) - _time(r["started"])) / 60) for r in done)
    return "" if not took else f"{took[0]} min" if took[0] == took[-1] else f"{took[0]}-{took[-1]} min"


def _time(text):
    return time.mktime(time.strptime(text, "%Y-%m-%dT%H:%M:%S"))


def command(cond, cmd, change, person, root=None):
    """The full command of a condition for this person (starts or resumes)."""
    root = Path(root or config.EXPERIMENTS_DIR)
    full = [cmd[0], "--exp", cond, *cmd[1:]]
    if cmd[0] == "step2_reflection.py":         # reflects on the frozen code of YOUR baseline
        started = [r["base_run"] for n, r in runs(cond, root) if n.split("_")[0] == person and not complete(r)]
        own = [f"{BASE}/{n}" for n, r in runs(BASE, root) if n.split("_")[0] == person and complete(r)]
        full += ["--base", (started or own or [f"{BASE}/{person}_1"])[-1]]
    return full + (["--repeat"] if (root / cond / "condition.json").exists() else ["--change", change])


def plan(person, root=None):
    """[{cond, kind, state, info, cmd}]; state: done | todo | wait (its owner has to push the condition first)."""
    root = Path(root or config.EXPERIMENTS_DIR)
    out = []
    for kind, items in (("main", MAIN), ("small", SMALL)):
        for cond, cmd, change in items:
            owner, all_runs = OWNER[cond[0]], runs(cond, root)
            finished = [n for n, r in all_runs if complete(r)]
            mine = [n for n in finished if n.split("_")[0] == person]
            if kind == "small" and owner != person:
                continue
            open_runs = [n for n, r in all_runs if not complete(r) and n.split("_")[0] == person]
            state, info = "todo", f"continues {open_runs[-1]}" if open_runs else ""
            if kind == "main" and mine or kind == "small" and finished:
                state, info = "done", ", ".join(mine or finished)
            elif not (root / cond / "condition.json").exists() and (not change or owner != person):
                state, info = "wait", f"{owner} has to push {cond} first"
            out.append({"cond": cond, "kind": kind, "state": state, "info": info,
                        "cmd": command(cond, cmd, change, person, root)})
    return out


def active(person, root=None):
    """Runs of this person that seem to be running right now in another terminal."""
    root = Path(root or config.EXPERIMENTS_DIR)
    out = []
    for cond in sorted(d.name for d in root.iterdir() if (d / "condition.json").exists()):
        for n, r in runs(cond, root):
            if n.split("_")[0] == person and not complete(r):
                files = [f.stat().st_mtime for f in (root / cond / n).glob("s*/trace.jsonl")]
                if files and time.time() - max(files) < QUIET_S:
                    out.append(f"{cond}/{n}")
    return out


def problems(todo):
    """What would stop the runs: checked once, before a long night."""
    import pandas
    out = []
    if int(pandas.__version__.split(".")[0]) < 3:
        out.append(f"pandas {pandas.__version__} on this machine: the data schema in the prompts then differs from the existing runs "
                   "and they are refused. Use Python 3.11+ and: pip install -U \"pandas>=3\"")
    robust = ("step5_robust.py", "step5_team.py", "step5_single.py")
    images = {config.DOCKER_IMAGE_ROBUST if t["cmd"][0] in robust else config.DOCKER_IMAGE for t in todo}
    for image in sorted(images):
        try:
            missing = subprocess.run(["docker", "image", "inspect", image], capture_output=True).returncode
        except FileNotFoundError:
            missing = True
        if missing:
            build = "-f sandbox/Dockerfile.py312 " if image == config.DOCKER_IMAGE_ROBUST else ""
            out.append(f"Docker is not running or the image is missing: docker build -t {image} {build}sandbox")
    if model_digest() is None:
        out.append(f"Ollama is not running or the model {config.MODEL} is missing (README, steps 1 and 2)")
    return out


def stay_awake():
    """The computer must not fall asleep between two seeds (a closed lid still stops it)."""
    if sys.platform == "darwin" and shutil.which("caffeinate"):
        return subprocess.Popen(["caffeinate", "-i"])
    if sys.platform == "win32":
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    return None


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="only show the plan")
    ap.add_argument("--only", choices=("main", "small"), help="only the main versions or only the small changes")
    ap.add_argument("--max", type=int, help="run at most this many conditions")
    args = ap.parse_args()

    person = current_person()
    rows = [r for r in plan(person) if args.only in (None, r["kind"])]
    print(f"Plan for {person} (pull first, so that finished runs of the others are known)\n")
    for r in rows:
        earlier = f"earlier runs: {minutes(r['cond'])}" if r["state"] == "todo" and minutes(r["cond"]) else ""
        print(f"  {r['state']:5} {r['kind']:6} {r['cond']:20} {'  '.join(x for x in (r['info'], earlier) if x)}")
    todo = [r for r in rows if r["state"] == "todo"][:args.max]
    print(f"\n{len(todo)} to run")
    if args.dry_run:
        for r in todo:
            print("  python " + subprocess.list2cmdline(r["cmd"]))
    if args.dry_run or not todo:
        raise SystemExit
    if busy := active(person):
        raise SystemExit(f"\n{', '.join(busy)} was active in the last {QUIET_S // 60} minutes. Is it running in another terminal? Let it "
                         "finish first: two processes in one run would mix their results.")
    if stop := problems(todo):
        raise SystemExit("\nNot started:\n- " + "\n- ".join(stop))

    awake, ok, failed = stay_awake(), [], []
    try:
        for i, r in enumerate(todo, 1):
            print(f"\n===== {i}/{len(todo)}  {r['cond']}  ({time.strftime('%H:%M')}) =====", flush=True)
            cmd = next(p["cmd"] for p in plan(person) if p["cond"] == r["cond"])        # again: the baseline may be new
            subprocess.run([sys.executable, str(ROOT / cmd[0]), *cmd[1:]], cwd=ROOT)
            mine = [n for n, x in runs(r["cond"]) if n.split("_")[0] == person and complete(x)]
            (ok if mine else failed).append(f"{r['cond']}/{mine[-1]}" if mine else r["cond"])
    except KeyboardInterrupt:
        print("\nStopped. The same command continues where it was.")
    finally:
        if awake:
            awake.terminate()
    print(f"\nComplete: {', '.join(ok) or 'nothing'}")
    if failed:
        print(f"Not complete (see the messages above; the same command tries again): {', '.join(failed)}")
    if ok:
        conds = " ".join(f"experiments/{x.split('/')[0]}/condition.json experiments/{x.split('/')[0]}/prompts experiments/{x}" for x in ok)
        print(f"\nShare your runs:\n  git add {conds}\n  git commit -m \"Runs of {person}\"\n  git pull --rebase\n  git push")
