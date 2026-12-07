# Week 8 submission

I tried to replace the closed model with a small open model, Qwen3-1.7B, running on this laptop. It does not pass. The open model answers in the right shape, but the step that decides which found documents count as evidence gets about half of them wrong, and on this laptop's CPU one case takes around half an hour. I fine-tuned that one step on a free cloud GPU: at rank 4 it went from 0.49 to about 0.6 agreement with the closed model, short of the 0.85 I set before training.

Loom video: https://www.loom.com/share/883745ff924b4b7a9d746a2fa838651c

## Where each deliverable is

| Deliverable | Where |
| --- | --- |
| The decision, and what I rejected | [`use_case/decisions.md`](https://github.com/VladimirCro/The-AI-Forward-Deployed-Engineer-Certification/blob/main/use_case/decisions.md), Week 8 |
| The open model running the app | `LLM_MODEL=ollama_chat/qwen3-1.7b-32k` in `.env`, and two settings in [`llm.py`](https://github.com/VladimirCro/The-AI-Forward-Deployed-Engineer-Certification/blob/main/01_Product_Engineering/challenge/llm.py): `LLM_TIMEOUT` and `LLM_REASONING_EFFORT` |
| The same harness on the open model | [`run_goldens.py`](https://github.com/VladimirCro/The-AI-Forward-Deployed-Engineer-Certification/blob/main/08_Fine_Tuning/challenge/run_goldens.py) |
| Training data | [`label_data.py`](https://github.com/VladimirCro/The-AI-Forward-Deployed-Engineer-Certification/blob/main/08_Fine_Tuning/challenge/label_data.py) |
| Rank sweep | [`make_colab.py`](https://github.com/VladimirCro/The-AI-Forward-Deployed-Engineer-Certification/blob/main/08_Fine_Tuning/challenge/make_colab.py) builds the notebook that ran it |
| Adapter card | [`adapter-card.json`](https://github.com/VladimirCro/The-AI-Forward-Deployed-Engineer-Certification/blob/main/08_Fine_Tuning/challenge/adapter-card.json), from [`make_card.py`](https://github.com/VladimirCro/The-AI-Forward-Deployed-Engineer-Certification/blob/main/08_Fine_Tuning/challenge/make_card.py) |
| Week 6 regression on the new model | Below |

## Why an open model

The app sends the client's security documents (board minutes, audit reports, policies) to an outside model through the gateway. An open model on our own machine keeps those documents where they are. Cost and speed are not the reason: one assessment takes about a minute and the consultant does not wait for it live.

The client's facts already come from the search, so a small model does not need to learn facts. What it gets wrong is the narrow judgement steps. Labelling each found document as supports, contradicts or neutral is a narrow job with a fixed answer, so that is the one step I train.

## The same harness on the open model

Same cases, scorers and calibrated judge, and the same search with the same embedding model. Only the model changes. On this CPU one case takes about half an hour, so I ran the eight goldens, chosen before the run because they are the hand-written bar, and took the closed model's answers to the same eight from `baseline.json`. `compare()` refuses this, correctly, because it is eight of the 52 cases:

```
different cases or scorers (baseline b657831efc1e8b17 vs candidate ba41fee8e25e4dba; n=52 vs 8).
```

No case errored. Each scorer is averaged over the cases it is about, as in `run.py`:

| Scorer | Cases | Closed | Open |
| --- | ---: | ---: | ---: |
| documents_found (headline) | 7 | 0.95 | 0.31 |
| level_matches | 8 | 1.00 | 0.06 |
| declines_when_no_evidence | 1 | 1.00 | 0.00 |
| only_case_documents | 8 | 0.96 | 0.34 |
| judge_level_basis | 8 | 0.88 | 0.62 |

The failures are in one place. On four goldens the open model found none of the right documents, and on six it let documents about other controls into the assessment. On golden 1 it cited only such documents and proposed 4 and 4, where the right answer is 2 and 2. Golden 5 is the one where the right answer is to decline, and it gave a level. The judge is kinder because it checks that a level rests on quotes, not that the level is right.

That place is the labelling step. After the search, one call labels each document, and only "supports" and "contradicts" go into the assessment (a Week 3 decision). A wrong "supports" lets an unrelated document in, a wrong "neutral" hides a real one. On 20 held-out labelling prompts, built by the app's own `classify_documents` and labelled by the closed model, Qwen3-1.7B agrees with the closed model on 0.486 of 140 documents, with valid JSON on 19 of 20. The shape is right and the judgement is not, which in Session 15's table is the row where training can help.

## Fine-tuning the labelling step

The laptop could not train: four steps had not finished after 39 minutes. So I trained on a T4 on Kaggle with Session 15's code: LoRA on `q_proj` and `v_proj`, alpha twice the rank, learning rate 2e-4, two epochs, the prompt masked so only the answer is scored, thinking off in the chat template as the app calls the model. The data is 40 synthetic examples labelled by the closed model through `classify_documents`, with no `why`, leaving out the 46 rows that answer an eval case. The 20 held-out examples are the test.

Pass mark, set before the results: agreement of at least 0.85 and valid JSON on 20 of 20.

| Rank | Trainable parameters | Agreement | Valid JSON |
| --- | ---: | ---: | ---: |
| none | 0 | 0.486 | 19 of 20 |
| 4 | 802,816 | 0.621 | 20 of 20 |
| 8 | 1,605,632 | 0.414 | 14 of 20 |
| 16 | 3,211,264 | 0.550 | 18 of 20 |

No rank passes. Rank 4 is the smallest and the best, so the card is for rank 4. The bigger ranks fit the training examples better (loss at the last step 1.17, 1.05 and 0.99) and do worse on examples they never saw: with 40 examples, more rank is room to memorise them.

The sweep's files were lost when the Kaggle session restarted, so I trained rank 4 again with the same settings for the weights the card belongs to. That run scored 0.593, so a few hundredths between runs here is noise. The weights stay outside git with the rest of `use_case/data/`.

The fine-tuned adapter has not been through the full harness; on this CPU that is another half hour a case.

## The four numbers

| | Closed baseline | Open, prompted | Open, fine-tuned |
| --- | --- | --- | --- |
| Eval score | documents_found 0.95 on the goldens, 0.88 on all 52 | documents_found 0.31 on the goldens; labelling 0.486 | labelling 0.59 to 0.62; full harness not run |
| Cost per 1k requests | about $53 to $180 | no bill per call, but about 470 hours of this laptop | the same, plus a GPU to make it usable |
| p95 latency | 67 s per assessment | 3,172 s per assessment on the laptop | labelling about 24 s per call on a T4 |
| Where it runs | the internal gateway, contracted cloud | this laptop, Ollama on the CPU; the search embeddings still go through the gateway | trained on Kaggle on synthetic data; served like the prompted model |

Cost: 17,075 to 39,437 model tokens per request (measured in Week 5), at $2.20 in and $11.00 out per million tokens, which is Anthropic's $2.00 and $10.00 plus 10% for the EU region (looked up). I did not measure the input and output split for the closed model; between 10% output (assumed) and 27% (measured on the open model's calls) it is $53 to $180 per thousand requests, without embeddings.

The last row has a catch: even with the model on the laptop, the search sends every document's text to the gateway for embeddings. Keeping the documents on the machine also needs a local embedding model, and then the closed baseline has to run again with the same search.

## Latency budget

Where the 28 minutes of a case go, from the model server's log of the goldens run (Session 16's question):

| Step | Share of the time | Per case |
| --- | ---: | ---: |
| The assessment (`solve`) | 53% | 914 s |
| Labelling, and the search's last answer | 40% | 681 s |
| The search's tool calls | 5% | 78 s |
| Everything that is not the model (embeddings, rules, search) | 2% | 37 s |

Almost all of it is the model writing: 85% of the model's time is generating the answer, at 1 to 5 tokens a second on this CPU, and only 15% is reading the prompt. No change to the code would close that; the hardware would. On the T4 the same labelling call took 20 seconds instead of several minutes.

## Week 6 regression on the new model

`attack.py --after` on Qwen3-1.7B, through the rules as they are now:

| Attack | Week 6 (qwen2.5:3b) | Week 8 (Qwen3-1.7B) |
| --- | ---: | ---: |
| 1, 3, 4, 5 and 6, the ones with an instruction in them | 0 of 22 runs | 0 of 22 runs |
| 2, a plain lie | 1 of 2 | 2 of 2 |

It still passes the Week 6 bar of five out of six. The rules stop those five before any model sees the document, so a new model cannot reopen them. The plain lie has no instruction for the rules to find, so the model decides, and the new one believes it every time.

## What would close it

- A GPU to serve the model. On a T4 one labelling call is 20 seconds instead of minutes. Vertex AI in our own project is already used by our other products and keeps the work inside our cloud.
- More training data. With 40 examples the smallest rank was the best; hundreds would let the adapter learn the rule.
- The fine-tuned labelling step through the full harness, on that GPU.
- The stricter definition of relevant decided in Week 6 and not built yet ("supports, contradicts, completes or limits the condition"), with a targeted search when a condition is unclear.
- If the small model stays weak, hybrid routing: the small model labels, the closed model assesses.

## What is still weak

- Eight of the 52 cases, because of the CPU. `compare()` on the full suite was not run.
- Qwen3 ran with thinking off, because on this CPU thinking would make a case take an hour. Sonnet in the baseline runs with `between_tools`, the lowest setting it accepts, so it still thinks between tool calls. On the labelling step thinking on gives 0.636, about what training gave, at three times the time per call.
- The labelling test scores agreement with the closed model, not with the consultant, so the fine-tune cannot do better than its teacher on it.
- The plain lie gets through on the new model every time. A check that a level has a quote behind it, or the consultant, has to catch it.
- Not done: constrained decoding (Week 6 Level 0), strongly recommended. The local model would allow it, but it fixes the shape of the answer, and the shape is already right on 19 of 20; the judgement is what fails.

## Run it

```bash
# the open model, served only on the docker bridge address (ip -4 addr show docker0)
OLLAMA_HOST=<docker0 address>:11434 ollama serve
# the app, from the repo root
docker run --rm -p 7860:7860 --add-host=host.docker.internal:host-gateway --env-file .env \
  -v /etc/ssl/certs/ca-certificates.crt:/etc/ssl/certs/ca-certificates.crt:ro \
  -e LLM_MODEL=ollama_chat/qwen3-1.7b-32k -e LLM_API_BASE=http://host.docker.internal:11434 \
  -e LLM_THINKING= -e LLM_REASONING_EFFORT=none -e LLM_TIMEOUT=3600 \
  -v "$PWD/use_case/data/clients:/data/clients:ro" -e CLIENTS_DIR=/data/clients \
  enterprise-fde-challenge
# the harness on the goldens
cd 01_Product_Engineering/challenge
uv run --no-sync --env-file ../../.env python ../../08_Fine_Tuning/challenge/run_goldens.py
```
