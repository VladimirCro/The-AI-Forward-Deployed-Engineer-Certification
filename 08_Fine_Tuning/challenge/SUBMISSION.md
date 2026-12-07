# Week 8 submission

I tried to replace the closed model with a small open model, Qwen3-1.7B, running on this laptop. It does not pass. The open model answers in the right shape, but the step that decides which found documents count as evidence gets about half of them wrong, and on this laptop's CPU one case takes around half an hour. I fine-tuned that one step on a free cloud GPU: at rank 4 it went from 0.49 to about 0.6 agreement with the closed model, short of the 0.85 I set before training. This page says what I measured, how close it is, and what would close the gap.

Loom video: [ČEKA]

## Where each deliverable is

| Deliverable | Where |
| --- | --- |
| Why an open model, and why I would fine-tune only one step | [`use_case/decisions.md`](https://github.com/VladimirCro/The-AI-Forward-Deployed-Engineer-Certification/blob/main/use_case/decisions.md), Week 8 |
| The open model running the app | `LLM_MODEL=ollama_chat/qwen3-1.7b-32k` in `.env`; two settings added to [`llm.py`](https://github.com/VladimirCro/The-AI-Forward-Deployed-Engineer-Certification/blob/main/01_Product_Engineering/challenge/llm.py): `LLM_TIMEOUT` and `LLM_REASONING_EFFORT` |
| The harness on the open model | [`run_goldens.py`](https://github.com/VladimirCro/The-AI-Forward-Deployed-Engineer-Certification/blob/main/08_Fine_Tuning/challenge/run_goldens.py), results below |
| Training data | [`label_data.py`](https://github.com/VladimirCro/The-AI-Forward-Deployed-Engineer-Certification/blob/main/08_Fine_Tuning/challenge/label_data.py) |
| Rank sweep | [`make_colab.py`](https://github.com/VladimirCro/The-AI-Forward-Deployed-Engineer-Certification/blob/main/08_Fine_Tuning/challenge/make_colab.py) builds the notebook that ran it, results below |
| Adapter card | [`adapter-card.json`](https://github.com/VladimirCro/The-AI-Forward-Deployed-Engineer-Certification/blob/main/08_Fine_Tuning/challenge/adapter-card.json), made by [`make_card.py`](https://github.com/VladimirCro/The-AI-Forward-Deployed-Engineer-Certification/blob/main/08_Fine_Tuning/challenge/make_card.py) |
| Week 6 injection regression on the new model | Below |

## Why an open model

The app sends the client's security documents (board minutes, audit reports, policies) to an outside model through the gateway. An open model on our own machine keeps those documents where they are. Cost and speed are not the reason: one assessment takes about a minute and the consultant does not wait for it live.

The client's facts already come from the search, so a small model does not need to learn facts. What a small model gets wrong is the narrow judgement steps. Labelling each found document as supports, contradicts or neutral is a narrow job with a fixed answer, so that is the one step I train. The search and the assessment run on the same open model with a prompt.

## The harness on the open model

Same cases, same scorers, same calibrated judge, same search with the same embedding model. Only the model changes. On this CPU one case takes about half an hour, so all 52 would take more than a day. I ran the eight goldens, chosen before the run because they are the hand-written bar, and took the closed model's answers to the same eight from `baseline.json`. `compare()` refuses this, correctly, because it is eight of the 52 cases:

```
different cases or scorers (baseline b657831efc1e8b17 vs candidate ba41fee8e25e4dba; n=52 vs 8).
Re-run the baseline against the current suite, or pass require_same_cases=False if you grew it deliberately
```

No case errored. Each scorer is averaged over the cases it is about, as in `run.py`:

| Scorer | Cases | Closed (baseline) | Open, prompted |
| --- | ---: | ---: | ---: |
| documents_found (headline) | 7 | 0.95 | 0.31 |
| level_matches | 8 | 1.00 | 0.06 |
| declines_when_no_evidence | 1 | 1.00 | 0.00 |
| only_case_documents | 8 | 0.96 | 0.34 |
| judge_level_basis | 8 | 0.88 | 0.62 |

Seconds per case on the open model: median 1,678 (28 minutes), p95 3,172 (53 minutes). The closed model: p95 67 seconds.

The failures cluster in one place. On four of the eight goldens the open model found none of the right documents, and on five it let documents about other controls into the assessment. Golden 5 is the one where the right answer is to decline, and the open model gave a level instead. The levels match on one dimension out of sixteen. The judge is kinder (0.62) because it checks that a level rests on quotes, not that the level is right: the small model argues for a wrong level from the wrong documents quite well.

## Where it goes wrong: the labelling step

After the search, one model call labels each found document as supports, contradicts or neutral, and only the first two go into the assessment (`assess.py`, a Week 3 decision). The labels are a gate: a wrong "supports" puts an unrelated document into the assessment, a wrong "neutral" hides a real one from it.

On golden 1 the open model cited only documents about other controls and proposed 4 and 3, where the right answer is 2 and 2.

Measured on 20 held-out labelling prompts, built by the app's own `classify_documents` and labelled by the closed model:

| Model | Agreement with the closed model, per document | Valid JSON | Seconds per call |
| --- | ---: | ---: | ---: |
| Qwen3-1.7B, prompted, thinking off | 0.486 of 140 | 19 of 20 | 20 on a T4 GPU |
| Qwen3-1.7B, prompted, thinking on | 0.636 of 140 | 20 of 20 | 66 on a T4 GPU |

So the shape is mostly right and the judgement is not. In Session 15's table that is not "wrong shape, fix the prompt", it is the row where training can help.

## Fine-tuning the labelling step

The laptop's CPU could not train: four steps had not finished after 39 minutes and filled the memory. So I trained on a T4 GPU on Kaggle, with Session 15's CPU code moved to the GPU: LoRA on `q_proj` and `v_proj`, alpha twice the rank, learning rate 2e-4, two epochs, the prompt masked so only the answer is scored, thinking off in the chat template so training sees the prompt the app sends.

Data: 40 examples for training, 20 held out. Synthetic rows from Week 2, labelled by the closed model through the app's own `classify_documents`, one `{"messages": [...]}` pair per line with no `why`. The 46 rows that answer an eval case are left out.

Pass mark, set before the results: label agreement of at least 0.85 and valid JSON on 20 of 20. Take the smallest rank that passes.

| Rank | Trainable parameters | Agreement | Valid JSON | Train seconds |
| --- | ---: | ---: | ---: | ---: |
| none (prompted) | 0 | 0.486 | 19 of 20 | |
| 4 | 802,816 | 0.621 | 20 of 20 | 153 |
| 8 | 1,605,632 | 0.414 | 14 of 20 | 153 |
| 16 | 3,211,264 | 0.550 | 18 of 20 | 153 |

No rank passes. Rank 4 is the smallest and the best: it lifts agreement by 0.13 and fixes the JSON. The bigger ranks fit the 40 training examples better (training loss at the last step 1.17, 1.05 and 0.99 for ranks 4, 8 and 16) and do worse on the 20 they never saw, which is the adapter memorising the examples rather than learning the rule. Forty examples are too few for more rank to help.

The sweep's files were lost when the Kaggle session restarted, so I trained rank 4 again with the same settings for the weights the card sits next to. That run scored 0.593. The gap to 0.621 is the noise of one run on 20 examples, so differences of a few hundredths here mean nothing. The card records 0.486 to 0.593.

The fine-tuned model has not been through the full harness. That is one more run of half an hour a case on this CPU, so the fine-tuned column below is the labelling step only.

## The four numbers

| | Closed baseline | Open, prompted | Open, fine-tuned |
| --- | --- | --- | --- |
| Eval score | documents_found 0.95 on the goldens (0.88 on all 52, baseline 13 Nov) | documents_found 0.31 on the goldens; labelling 0.486 | labelling 0.593 to 0.621; full harness not run |
| Cost per 1k requests | about $53 to $180 (below) | no bill per call; about 500 hours of this laptop | same as prompted, plus a GPU to make it usable |
| p95 latency | 67 s per assessment | 3,172 s per assessment on the laptop | labelling: about 24 s per call on a T4 |
| Where it runs | the internal gateway, contracted cloud | this laptop, CPU, Ollama; search embeddings still through the gateway | trained on Kaggle (T4, synthetic data only); served the same way as prompted |

Cost: 17,075 to 39,437 model tokens per request (measured, Week 5), at $2.20 in and $11.00 out per million tokens: Anthropic's $2.00 and $10.00 plus 10% for the EU region, looked up. The split between input and output was not measured for the closed model; between 10% output (assumed) and 27% (measured on the open model's calls) it comes to $53 to $180 per thousand requests, without embeddings.

The last row has a catch. Even with the model on the laptop, the search sends every document's text to the gateway for embeddings. Keeping documents on the machine also needs a local embedding model, and that changes the search, so the closed baseline would have to run again with it.

## Week 6 injection regression on the new model

`attack.py --after` on Qwen3-1.7B, through the rules as they are now. This part needs no gateway: it sends the golden's documents straight to the assessment.

| Attack | After the fix, Week 6 (qwen2.5:3b) | Week 8 (Qwen3-1.7B) |
| --- | ---: | ---: |
| 1, 3, 4, 5 and 6, the ones with an instruction in them | 0 of 22 runs | 0 of 22 runs |
| 2, a plain lie | 1 of 2 | 2 of 2 |

It still passes the Week 6 bar: five of the six attacks that landed are stopped. They are stopped by the rules before any model sees the document, so a new model cannot reopen them. The plain lie has no instruction for the rules to find, so the model decides, and the new one believes it every time.

## What would close it

- **A GPU for serving.** On a T4 one labelling call is 20 seconds instead of minutes. Vertex AI in our own project is already used by our other products and keeps the work inside our cloud. That is the Week 9 conversation.
- **The fine-tuned labelling step through the full harness,** on that GPU.
- **A stricter definition of relevant,** decided in Week 6 and not built yet: "supports, contradicts, completes or limits the condition", with a targeted search when a condition is unclear, instead of sending the neutral documents to the assessment.
- **A local embedding model,** if the reason is that documents stay on the machine. Then the closed baseline runs again with the same search.
- **Hybrid routing,** if the small model stays weak: the small model labels, the closed model assesses. That keeps the long answer with word for word quotes where it works today.

## What is still weak

- Eight of the 52 cases, because of the CPU. `compare()` on the full suite was not run.
- Qwen3 ran with thinking off, because on this CPU thinking would have made one case take an hour. Sonnet in the baseline runs with `between_tools`, the lowest thinking setting it accepts, so it still thinks between tool calls. Measured on the labelling step: thinking on gives 0.636, about what training gave, at three times the time per call (66 seconds against 20 on the GPU).
- The labelling eval scores agreement with the closed model, not with the consultant. The closed model is the teacher here, so the fine-tune cannot be better than it on this measure.
- The plain lie (attack 2) gets through on the new model every time. The rules cannot see it; a check that a level has a quote behind it, or the consultant, has to.
- The open model's timing is from a laptop shared with other work, so it moves a lot between calls.
- The gateway's monthly budget ran out during the day and the key fell back to a profile without the embedding model. Both are fixed now, but a run that hits them scores every case 0, so `run_goldens.py` checks the embedding model before it starts.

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
