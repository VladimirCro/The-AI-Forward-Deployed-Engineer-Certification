"""TC8: the Week 4 harness on the eight goldens only, against the app as it runs now.

    cd 01_Product_Engineering/challenge
    uv run --no-sync --env-file ../../.env python ../../08_Fine_Tuning/challenge/run_goldens.py

The same cases, scorers and calibrated judge as run.py, cut to the goldens, because on this
laptop's CPU the open model needs too long per case for all 52 in a day. The closed model's
answers to the same eight come from baseline.json, so it does not run again. The full
compare() against the 52 is not possible from eight cases, and the output says so.
"""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "use_case" / "evals"))
import run
from harness import harness_cases, subset_means
from helpers import harness as course

OUT = ROOT / "use_case" / "data" / "tc8" / "open_prompted_goldens.json"


def preflight() -> None:
    """One embedding call before the cases: a refused key otherwise shows up 20 minutes in, as scores of 0.
    The judge needs no check of its own, because its calibration is the first thing the run does."""
    from litellm import embedding
    embedding(model=os.environ["EMBED_MODEL"], input=["test"], api_base=os.environ["EMBED_API_BASE"], timeout=60)


def main() -> None:
    preflight()
    cases = [case for case in harness_cases() if case["trace_id"].startswith("golden-")]
    scorers = run.scorers_with_judge(cases)
    report = course.run(cases, run.endpoint(), scorers, name="week8-open-prompted-goldens",
                        progress=lambda done, total: print(f"{done}/{total}", flush=True))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    course.save(report, OUT)
    print(report)
    print(run.summary(report, cases))
    if report.errors:
        print(f"\n{report.errors} of {len(cases)} cases errored. Their 0 is the error, not the model: do not report these means.")

    # The closed model on the same eight, from the saved baseline, matched by input.
    baseline = course.load(run.BASELINE)
    by_input = {result.input: result for result in baseline.results}
    closed = [by_input[case["input"]] for case in cases]
    open_by_input = {result.input: result for result in report.results}
    print("\n| Case | Scorer | Closed | Open |\n| --- | --- | ---: | ---: |")
    for case, before in zip(cases, closed):
        after = open_by_input[case["input"]]
        for label in report.means:
            print(f"| {case['trace_id']} | {label} | {before.scores.get(label, 0):.2f} | {after.scores.get(label, 0):.2f} |")
    # subset_means averages the labels in .means, so the closed side needs them set too.
    closed_report = course.RunReport(name="week4-baseline, goldens", fingerprint=report.fingerprint, n=len(closed),
                                     means=dict.fromkeys(report.means, 0.0), results=closed)
    print("\nMeans over the cases each scorer is about:")
    print("closed", json.dumps(subset_means(closed_report, cases).means))
    print("open  ", json.dumps(subset_means(report, cases).means))
    print(f"\nNot compared with compare(): eight of the 52 cases. {course.compare(course.load(run.BASELINE), report).reason}")


if __name__ == "__main__":
    main()
