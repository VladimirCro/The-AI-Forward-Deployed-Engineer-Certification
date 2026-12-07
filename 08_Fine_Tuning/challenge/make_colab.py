"""Build the Colab notebook for the rank sweep, with the training and test data inside it (TC8 step 4).

    python make_colab.py <out.ipynb>

The laptop's CPU needs hours per rank, so training runs on a Colab GPU. The notebook is
Session 15's CPU code moved to the GPU: LoraConfig on q_proj and v_proj, alpha = 2 x rank,
learning rate 2e-4, the prompt masked with -100. It scores the base model and each rank on
the 20 held-out examples against the closed model's labels, then downloads one zip.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "use_case" / "data"

SETUP = """# One GPU: with two, the Trainer copies the whole model onto each and runs out of memory.
import os
os.environ["CUDA_VISIBLE_DEVICES"] = "0"
# Only what is missing: upgrading everything breaks the packages the platform ships with.
!pip -q install peft
# Kaggle ships torchao 0.10, and the current peft refuses to build LoRA layers while an older one is installed.
!pip -q uninstall -y torchao
import transformers
if tuple(int(x) for x in transformers.__version__.split(".")[:2]) < (4, 51):
    !pip -q install "transformers>=4.51,<5"
    raise SystemExit("transformers upgraded: Restart the session, then Run all again")
import torch
assert torch.cuda.is_available(), "Runtime > Change runtime type > T4 GPU"
print(torch.cuda.get_device_name(0))"""

DATA_CELL = "TRAIN = {train}\nTEST = {test}\nprint(len(TRAIN), 'train,', len(TEST), 'test')"

CODE = r'''import gc, json, time, shutil
from datasets import Dataset
from peft import LoraConfig, PeftModel, get_peft_model
from transformers import AutoModelForCausalLM, AutoTokenizer, DataCollatorForSeq2Seq, Trainer, TrainingArguments

BASE = "Qwen/Qwen3-1.7B"
RANKS = [4, 8, 16]
tokenizer = AutoTokenizer.from_pretrained(BASE)

def to_training_example(pair):
    """Session 15's function, with thinking off as the app calls the model. Only the answer is scored."""
    prompt = tokenizer.apply_chat_template(pair[:1], add_generation_prompt=True, tokenize=False, enable_thinking=False)
    prompt_ids = tokenizer(prompt, add_special_tokens=False).input_ids
    full_ids = tokenizer(prompt + pair[1]["content"] + tokenizer.eos_token, add_special_tokens=False).input_ids
    return {"input_ids": full_ids, "labels": [-100] * len(prompt_ids) + full_ids[len(prompt_ids):]}

def labels_of(text):
    """record_id -> label, or None when the reply is not JSON the app would accept."""
    text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```")
    try:
        return {d["record_id"]: d["label"] for d in json.loads(text)["documents"]}
    except Exception:
        return None

def score(model, name):
    """Per document: does the label match the closed model's? Plus valid JSON and seconds per call."""
    model.eval()
    right = total = valid = 0
    seconds = []
    for example in TEST:
        prompt = tokenizer.apply_chat_template(example["messages"][:1], add_generation_prompt=True, tokenize=False, enable_thinking=False)
        ids = tokenizer(prompt, return_tensors="pt").to(model.device)
        started = time.time()
        with torch.no_grad():
            out = model.generate(**ids, max_new_tokens=900, do_sample=False)
        seconds.append(time.time() - started)
        got = labels_of(tokenizer.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True))
        want = labels_of(example["messages"][1]["content"])
        total += len(want)
        if got is not None:
            valid += 1
            right += sum(got.get(record) == label for record, label in want.items())
    result = {"name": name, "label_accuracy": round(right / total, 3), "documents": total,
              "valid_json": f"{valid} of {len(TEST)}", "seconds_median": round(sorted(seconds)[len(seconds) // 2], 1)}
    print(result)
    return result

results = []
base = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float16).to("cuda")
results.append(score(base, "prompted, no training"))
del base
gc.collect()
torch.cuda.empty_cache()

train_set = Dataset.from_list([to_training_example(e["messages"]) for e in TRAIN])
for rank in RANKS:
    model = get_peft_model(AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float16).to("cuda"),
                           LoraConfig(r=rank, lora_alpha=2 * rank, target_modules=["q_proj", "v_proj"], task_type="CAUSAL_LM"))
    model.print_trainable_parameters()
    model.gradient_checkpointing_enable()
    model.enable_input_require_grads()
    started = time.time()
    run = Trainer(model=model,
                  args=TrainingArguments(output_dir=f"work-r{rank}", max_steps=2 * len(TRAIN) // 4, per_device_train_batch_size=1,
                                         gradient_accumulation_steps=4, learning_rate=2e-4, fp16=True, save_strategy="no",
                                         logging_steps=1, report_to=[]),
                  train_dataset=train_set, data_collator=DataCollatorForSeq2Seq(tokenizer, padding=True)).train()
    result = score(model, f"rank {rank}")
    result.update(train_seconds=round(time.time() - started), final_loss=round(run.training_loss, 3),
                  trainable_parameters=sum(p.numel() for p in model.parameters() if p.requires_grad))
    results.append(result)
    model.save_pretrained(f"out/adapter-r{rank}")
    del model, run
    gc.collect()
    torch.cuda.empty_cache()

def score_thinking(model, name):
    """The base model with thinking on: the app runs Qwen3 with it off, and this shows what that costs."""
    model.eval()
    right = total = valid = 0
    seconds = []
    for example in TEST:
        prompt = tokenizer.apply_chat_template(example["messages"][:1], add_generation_prompt=True, tokenize=False, enable_thinking=True)
        ids = tokenizer(prompt, return_tensors="pt").to(model.device)
        started = time.time()
        with torch.no_grad():
            out = model.generate(**ids, max_new_tokens=3000, do_sample=False)
        seconds.append(time.time() - started)
        text = tokenizer.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True).split("</think>")[-1]
        got, want = labels_of(text), labels_of(example["messages"][1]["content"])
        total += len(want)
        if got is not None:
            valid += 1
            right += sum(got.get(record) == label for record, label in want.items())
    result = {"name": name, "label_accuracy": round(right / total, 3), "documents": total,
              "valid_json": f"{valid} of {len(TEST)}", "seconds_median": round(sorted(seconds)[len(seconds) // 2], 1)}
    print(result)
    return result

base = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float16).to("cuda")
results.append(score_thinking(base, "prompted, thinking on"))
del base
gc.collect()
torch.cuda.empty_cache()

json.dump({"base": BASE, "gpu": torch.cuda.get_device_name(0), "results": results}, open("out/results.json", "w"), indent=2)
shutil.make_archive("tc8_rank_sweep", "zip", "out")
try:
    from google.colab import files
    files.download("tc8_rank_sweep.zip")
except ImportError:
    print("Not on Colab: download tc8_rank_sweep.zip from the Output panel on the right.")'''


def rank4_only(code: str) -> str:
    """The same code for rank 4 alone, skipping the two base-model scores the sweep already has, with a link at the end."""
    code = code.replace("RANKS = [4, 8, 16]", "RANKS = [4]")
    code = code.replace('results.append(score(base, "prompted, no training"))', "pass  # scored in the full sweep: 0.486")
    code = code.replace('results.append(score_thinking(base, "prompted, thinking on"))', "pass  # scored in the full sweep: 0.636")
    code = code.replace('base = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float16).to("cuda")\n', "base = None\n")
    start, end = code.index("try:\n    from google.colab"), len(code)
    return code[:start] + 'from IPython.display import FileLink\nFileLink("tc8_rank_sweep.zip")'


def main() -> None:
    read = lambda path: [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    train = [{"messages": e["messages"]} for e in read(DATA / "tc8_labels_train.jsonl")]
    test = [{"messages": e["messages"]} for e in read(DATA / "tc8_labels_test.jsonl")]
    cells = [SETUP, DATA_CELL.format(train=json.dumps(train, ensure_ascii=False), test=json.dumps(test, ensure_ascii=False)),
             "import os; os.makedirs('out', exist_ok=True)\n" + (rank4_only(CODE) if "--rank4" in sys.argv else CODE)]
    notebook = {"nbformat": 4, "nbformat_minor": 5,
                "metadata": {"accelerator": "GPU", "colab": {"gpuType": "T4"}, "kernelspec": {"name": "python3", "display_name": "Python 3"}},
                "cells": [{"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": source} for source in cells]}
    Path(sys.argv[1]).write_text(json.dumps(notebook, ensure_ascii=False), encoding="utf-8")
    print(f"{sys.argv[1]}: {len(train)} train, {len(test)} test")


if __name__ == "__main__":
    main()
