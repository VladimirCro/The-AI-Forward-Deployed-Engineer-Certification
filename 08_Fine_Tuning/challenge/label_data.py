"""Training data for the one step I fine-tune: labelling each found document (TC8 step 3).

    cd 01_Product_Engineering/challenge
    uv run --no-sync --env-file ../../.env python ../../08_Fine_Tuning/challenge/label_data.py

Each example is one call to the app's own classify_documents, answered by the closed model
(LLM_MODEL in .env), so the prompt is exactly the one the app sends. The documents are a
synthetic row's own documents plus a few from a row about another control, so "neutral" shows up.
Rows that are the answer to an eval case are left out. Writes one {"messages": [...]} per line,
no "why": the model should only ever see the input and the answer.
"""

import json
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "01_Product_Engineering" / "challenge"))
import assess

DATA = ROOT / "use_case" / "data"
TRAIN, TEST = DATA / "tc8_labels_train.jsonl", DATA / "tc8_labels_test.jsonl"
N_TRAIN, N_TEST = 40, 20
SEED = 8


def eval_rows() -> set[int]:
    """Rows whose documents are the expected answer of an eval case."""
    baseline = json.loads((ROOT / "use_case" / "evals" / "baseline.json").read_text(encoding="utf-8"))
    rows = set()
    for result in baseline["results"]:
        for source in json.loads(result["expected"])["expected_sources"]:
            if source.startswith("r"):
                rows.add(int(source.split("-")[0][1:]))
    return rows


def page(doc: dict) -> str:
    """The same page build_clients.py writes: the name as the heading, then the content."""
    return f"# {doc['name']}\n\n{doc['content'].strip()}\n"


def example(rows: list[dict], target: int, noise: int) -> dict | None:
    """One classify_documents call on the target's documents plus the noise row's, with the prompt it sent."""
    control = rows[target]["input"]["control_id"]
    candidates = {f"r{i}-{d['document_id']}": page(d)
                  for i in (target, noise) for d in rows[i]["input"]["evidence_documents"]}
    order = list(candidates)
    random.Random(target).shuffle(order)
    candidates = {key: candidates[key] for key in order}

    sent = {}
    original = assess._ask_model

    def ask(prompt: str) -> str:
        sent["prompt"] = prompt
        sent["reply"] = original(prompt)
        return sent["reply"]

    try:
        assess._ask_model = ask
        labels = assess.classify_documents(control, candidates)
    except Exception as error:
        print(f"r{target}: skipped, {type(error).__name__}", flush=True)
        return None
    finally:
        assess._ask_model = original
    if sorted(d.record_id for d in labels.documents) != sorted(candidates):
        print(f"r{target}: skipped, the labels do not cover the documents", flush=True)
        return None
    # The reply as the app would accept it, without a code fence, so the model learns plain JSON.
    answer = labels.model_dump_json()
    return {"messages": [{"role": "user", "content": sent["prompt"]}, {"role": "assistant", "content": answer}],
            "row": target, "noise_row": noise}


def main() -> None:
    rows = [json.loads(line) for line in (DATA / "synthetic_v1.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    rng = random.Random(SEED)
    held_out = eval_rows()
    usable = [i for i in range(len(rows)) if i not in held_out]
    rng.shuffle(usable)
    picked = usable[: N_TRAIN + N_TEST + 10]  # a few spare for skipped calls
    pairs = []
    for target in picked:
        control = rows[target]["input"]["control_id"]
        noise = rng.choice([i for i in usable if rows[i]["input"]["control_id"] != control and i not in picked])
        pairs.append((target, noise))

    with ThreadPoolExecutor(max_workers=2) as pool:
        made = [e for e in pool.map(lambda p: example(rows, *p), pairs) if e]
    train, test = made[:N_TRAIN], made[N_TRAIN : N_TRAIN + N_TEST]
    for path, part in ((TRAIN, train), (TEST, test)):
        path.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in part), encoding="utf-8")
        print(f"{path.name}: {len(part)} examples")
    print(f"left out {len(held_out)} rows that answer an eval case")


if __name__ == "__main__":
    main()
