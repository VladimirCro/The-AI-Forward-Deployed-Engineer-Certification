# Week 9 submission

I finished the ecosystem checklist: all 30 questions are answered except one, and that one is marked unknown. I put the checkpoints the app has to pass on one map with realistic times, wrote the deployment manifests for GKE, and drew the data flow, today and as it should end up. The app is not on dev yet, so the egress probe ran from a container on my laptop, not from the real target. Authorisation in retrieval, one of the recommended items, is decided but not built. It is listed at the end with the rest of what is open.

Loom video: https://www.loom.com/share/38674ba32cc0456cbe6694761f87349c

Pull request: https://github.com/VladimirCro/The-AI-Forward-Deployed-Engineer-Certification/pull/44

## Already in use at work

This course is already in use at work. From it I wrote a guide for building an AI agent and taking it to prod, with the steps week by week as the course goes. I showed it to my manager, and my team now uses it for new AI agents: each use case changes the details, but the steps stay the base.

## Where each deliverable is

| Deliverable | Where |
| --- | --- |
| The checklist, answered | [`use_case/ecosystem.md`](https://github.com/VladimirCro/The-AI-Forward-Deployed-Engineer-Certification/blob/main/use_case/ecosystem.md), "Week 9, the full checklist" |
| The checkpoint map, with elapsed times | Same file, "Checkpoint map", under the checklist |
| The contacts | [`use_case/stakeholders.md`](https://github.com/VladimirCro/The-AI-Forward-Deployed-Engineer-Certification/blob/main/use_case/stakeholders.md), six rows for Week 9 |
| Manifests adapted for my app | [`deploy/`](https://github.com/VladimirCro/The-AI-Forward-Deployed-Engineer-Certification/tree/main/01_Product_Engineering/challenge/deploy): `k8s.yaml`, `.gitlab-ci.yml`, `main.tf` |
| The egress probe, re-run | `ecosystem.md`, "2026-12-14, Week 9: the same probe from inside a container", next to the Week 1 runs |
| The seven answers, under a page | [`use_case/deployment.md`](https://github.com/VladimirCro/The-AI-Forward-Deployed-Engineer-Certification/blob/main/use_case/deployment.md) |
| The rollout answer | [`use_case/decisions.md`](https://github.com/VladimirCro/The-AI-Forward-Deployed-Engineer-Certification/blob/main/use_case/decisions.md), Week 9, first row |
| Data-flow diagram with the boundaries marked | [`use_case/dataflow.md`](https://github.com/VladimirCro/The-AI-Forward-Deployed-Engineer-Certification/blob/main/use_case/dataflow.md) |
| Authorisation in retrieval | `decisions.md`, Week 9, second row (the decision); the code is not written |

## The checklist and the map

Eight answers came from Week 1. The other 22 are filled in. Question 21, whether anything scans outgoing data for leaks (DLP), is "unknown, I have not asked yet": I did not ask anyone, so it has no date and no name.

The map has six checkpoints:

| Checkpoint | Who | How long |
| --- | --- | --- |
| GCP project and GKE namespace | Platform team | about 2 days |
| Service account roles | Platform team | up to a week, faster if urgent |
| Network opening, for example the EU Vertex address | Platform team | about 3 days, longer with a security procedure |
| New prod database (on dev we set it up ourselves) | DBA team | up to a week, faster if urgent |
| Security and DPO sign-off | Security, DPO | about 2 weeks, 2 or 3 meetings |
| Prod deploy approval | App owner | up to a week, faster if urgent |

The times are what I know from working here, not from the wiki. The DBA team is in the map but was not in my Week 1 answers. The app owner on the business side is not chosen yet, so the prod approval has nobody to give it today.

## The contacts

`stakeholders.md` has six rows for Week 9: the platform team, Security and the DPO, the DBA team, the GRC consultant, the app owner on the business side, and my manager. There were no new conversations for this app. What I know about the platform team, Security and the DPO, and the DBA team comes from three earlier deploys on the same platform. The GRC consultant and I had no time this week, and the app owner is not chosen yet.

## The manifests

`k8s.yaml` runs one copy with a persistent disk for the SQLite memory, so releases use `Recreate` and there is no PodDisruptionBudget. A default-deny network policy lets traffic in only from the gateway and monitoring namespaces. Traffic out is DNS, the GKE metadata server (needed for Workload Identity), and port 443 to public addresses. Private ranges are blocked, with one exception for the embedding gateway. There are no secrets in the image or the manifest.

The chat model goes to Vertex AI in an EU region with Workload Identity, so it needs no key. Embeddings still go through the gateway with its key, because the code cannot embed through Vertex yet. The call is still LiteLLM.

`.gitlab-ci.yml` compiles the code, builds the image with Cloud Build, writes the secrets from masked CI variables and applies the manifest. The eval gate is in the file as a comment: it is the plan, and today I run `run.py` and `compare()` by hand before a release.

None of this has run on a cluster. I only checked that the YAML parses and that the check in `scripts/check_manifests.py`, run on `k8s.yaml`, finds nothing wrong.

## The egress probe

From a container on my laptop all seven Week 1 hosts are still blocked, with the same errors as before, and so are the two Vertex AI hosts the app will call. This says nothing about what the cluster can reach. Whether the cluster can reach Vertex is the first question for the platform team, and the probe has to be run again once the app is on dev.

## The rollout answer

No canary and no live shadow. A release replaces the one running copy. A change to the prompt, the model or the search is checked before release: `run.py` runs the new version in its own container with an empty memory and is compared with the baseline. At 5% of about 800 assessments a day, a canary needs five working days to reach 200 samples, and weeks in the pilot with one consultant, and it needs two copies side by side. Memory in Postgres changes this.

## What is still open

- The app owner on the business side is not chosen yet. They approve prod deploys (question 27) and get the on-call question (question 29).
- Two questions for the GRC consultant: should every consultant see every client, and how long may assessments be kept (question 20).
- Question 21 is unknown, as said above.
- Authorisation in retrieval is not built. The search already reads only the chosen client's documents, but the app does not check who is asking. I decided that every consultant sees every client, and the app has to check the Entra token and role before prod. That is written in `decisions.md`, with no code and no eval, and I still have to ask the consultant.
- Embedding through Vertex needs a change in `retrieval.py`, which always sends an `api_base`.
- The persistent disk with the client documents and the CA bundle are used by the manifest but not defined in it, because they are filled outside the pod.
- `<kubectl-image>`, how the CI runner logs in to GCP, and `<embedding-gateway-cidr>` are placeholders. The secret scan from question 7 has no job in the pipeline yet.
- The base image is pinned by tag, not by digest (question 6).
- The diagrams in `dataflow.md` were not rendered by me. GitHub's preview is the check.
