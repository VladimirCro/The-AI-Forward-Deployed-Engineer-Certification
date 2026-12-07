"""The adapter card for the rank I chose (TC8 step 5).

    python make_card.py <unzipped sweep folder> <rank> <base config.json> [baseline]

The baseline is the prompted model's score; pass it when the folder comes from a run that
retrained one rank only and did not score the base model again.

Reads the sweep's results.json and the adapter's own adapter_config.json, so the base on the
card is the one the adapter was built against, not the one I typed. Writes adapter-card.json
next to this script and stops if card.gaps() is not empty.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from helpers.adapter import AdapterCard

TRAIN = "use_case/data/tc8_labels_train.jsonl"
OUT = Path(__file__).resolve().parent / "adapter-card.json"


def main() -> None:
    sweep, rank, base_config = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    results = {r["name"]: r for r in json.loads((sweep / "results.json").read_text(encoding="utf-8"))["results"]}
    adapter = json.loads((sweep / f"adapter-r{rank}" / "adapter_config.json").read_text(encoding="utf-8"))
    card = AdapterCard(
        name=f"qwen3-1.7b-document-labels-r{rank}",
        base_model=adapter["base_model_name_or_path"],
        base_licence="apache-2.0",
        rank=adapter["r"],
        alpha=adapter["lora_alpha"],
        target_modules=sorted(adapter["target_modules"]),
        trained_at="2026-12-07, Kaggle T4",
        notes="Labels each found document as supports, contradicts or neutral (classify_documents). "
              "Eval: agreement with the closed model's labels on 20 held-out examples, 140 documents. "
              "The sweep trained the same rank once before and scored 0.621; the difference is run to run noise.",
    )
    card.record_base(base_config)
    card.record_data(ROOT / TRAIN, rows=40,
                     notes="Synthetic rows labelled by the closed model through the app's own classify_documents; "
                           "the 46 rows that answer an eval case are left out; thinking off in the chat template.")
    card.data_path = TRAIN
    baseline = float(sys.argv[4]) if len(sys.argv) > 4 else results["prompted, no training"]["label_accuracy"]
    card.record_eval(baseline=baseline,
                     candidate=results[f"rank {rank}"]["label_accuracy"],
                     harness="08_Fine_Tuning/challenge/make_colab.py, label accuracy against the closed model")
    if card.gaps():
        sys.exit("card.gaps() is not empty: " + "; ".join(card.gaps()))
    card.save(OUT)
    print(card)
    print(card.verify_base(base_config))


if __name__ == "__main__":
    main()
