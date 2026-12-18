# The ecosystem you deploy into

Where your application would actually run, inside your actual firm.

> **Week 1 starts this file. Week 9 finishes it.**
> TC1 Step 10 asks eight questions. The full Week 9 checklist has around thirty,
> and the eight are a strict subset — so nothing here gets thrown away.

Describe patterns, not specifics. "On-prem OpenShift, images from an internal
registry, no public egress" is useful to everyone and identifies nobody. Never
put real hostnames, IPs, or architecture diagrams in this file.

---

## Week 1 — the first eight questions

<!-- Answered in TC1 Step 10. Bring these back from a real conversation. -->

**Who did you ask?** (role, not name)

The platform team lead who owns the shared clusters. From my own experience
deploying three apps on this platform, confirmed with the platform team lead
during each deploy.

| # | Question | Answer |
| :---: | --- | --- |
| 1 | Where do internal apps run? (k8s, ECS, App Service, a VM someone maintains) | Shared, firm-managed GKE clusters; each app is a guest in its own namespace. Separate dev and prod clusters. Internal-only, behind an internal HTTPS gateway, reached from the internal network or VPN. |
| 2 | Which cloud? AWS, Azure, GCP, on-prem, several? | GCP, attached to the firm's network through a shared VPC. |
| 3 | Is there an internal container registry? | Yes: a shared Artifact Registry for dev and prod, versions told apart by tag. Images are built by Cloud Build from CI. A shared Helm chart is published there too. |
| 4 | How do users log in? (Okta, Entra ID, Ping, SAML, homegrown) | Entra ID (single sign-on); roles are checked in the backend. External partners come in as guest users. |
| 5 | Can the app reach the internet? Egress proxy? Allowlist? | Not freely. Egress goes through Cloud NAT with a fixed address that specific external services allowlist. No public LLM API is needed. |
| 6 | Where do secrets come from? (Vault, Secrets Manager, Key Vault) | Masked CI variables, written into Kubernetes secrets at deploy time. Access to GCP services uses workload identity, so no keys. Secret Manager is available. |
| 7 | Who approves a deployment, and what review does it need? | Dev deploys automatically from CI. Prod never deploys on its own: one manual approval by the app owner, then the pipeline runs. Cluster-side changes (routing, TLS, NAT) go through the platform team. |
| 8 | Is there an approved internal LLM endpoint already? | Yes, two: the internal LLM gateway this app uses today, and Vertex AI inside our own GCP project (EU region), which our existing products use directly. |

**What surprised you?**

Nothing surprised me: I have already deployed three apps on this platform.

**What would you have to change about your app to deploy there?**

Entra ID login; CI build and push to the internal registry; the shared Helm chart;
secrets from CI or workload identity instead of `--env-file`; no public CDN at
runtime; internal CA in the trust store; possibly Vertex AI instead of the gateway.

---

## Week 1 — what your machine told you

<!--
  Paste the egress probe output from Session 1 here. It is evidence, and it
  frequently disagrees with what people believe about their own network.
-->

### 2026-10-07 — Session 1 egress probe (developer laptop, WSL2)

| host | why | status | underlying error |
| --- | --- | --- | --- |
| pypi.org | Python packages | DNS BLOCKED | no answer within the probe's deadline |
| files.pythonhosted.org | the actual wheel downloads | DNS BLOCKED | no answer within the probe's deadline |
| api.openai.com | the model API | TLS BLOCKED | network is unreachable |
| cdn.jsdelivr.net | the CDN the Week 1 frontend uses | TLS BLOCKED | network is unreachable |
| huggingface.co | open weights, Weeks 2 and 8 | DNS BLOCKED | no answer within the probe's deadline |
| registry-1.docker.io | container images | DNS BLOCKED | no answer within the probe's deadline |
| github.com | this repository | TLS BLOCKED | connection timed out |

**Verdict (probe):** Blocked: pypi.org, files.pythonhosted.org, api.openai.com, cdn.jsdelivr.net, huggingface.co, registry-1.docker.io, github.com. Someone has to allow these or mirror them internally before Weeks 2, 8, and 9 — find out who, now, not in the week you need it.

### 2026-12-14, Week 9: the same probe from inside a container

The app is not on dev yet, so this ran in a container on the same laptop, not on the real target. Same result as in Week 1: all seven hosts blocked, each with the same error as before. Only the wording of the DNS error changed. Passing the host's proxy variables into the container changed nothing.

I added the two Vertex AI hosts the app will call. Both are blocked at DNS:

| host | status | underlying error |
| --- | --- | --- |
| <EU regional Vertex host> | DNS BLOCKED | no answer within 14s - treat as blocked |
| aiplatform.googleapis.com | DNS BLOCKED | no answer within 14s - treat as blocked |

**Verdict (probe, with the two Vertex hosts):** Blocked: pypi.org, files.pythonhosted.org, api.openai.com, cdn.jsdelivr.net, huggingface.co, registry-1.docker.io, github.com, <EU regional Vertex host>, aiplatform.googleapis.com. Someone has to allow these or mirror them internally before Weeks 2, 8, and 9 — find out who, now, not in the week you need it.

This says nothing about whether the cluster may reach Vertex. That is a question for the platform team.

### 2026-10-07 — the same hosts through the corporate proxy

| host | tunnel via proxy | server reply | certificate issuer |
| --- | --- | --- | --- |
| pypi.org | 200 | 200 | GlobalSign (public) |
| files.pythonhosted.org | 200 | 404 on `/` (host reachable) | GlobalSign (public) |
| api.openai.com | 200 | 421 on `/` (host reachable) | Google Trust Services (public) |
| cdn.jsdelivr.net | **407 — proxy requires authentication** | — | — |
| huggingface.co | 200 | 200 | Amazon (public) |
| registry-1.docker.io | 200 | 404 on `/` (host reachable) | Amazon (public) |
| github.com | 200 | 200 | Sectigo (public) |

**How measured:** `curl -sv https://<host>/` from the same laptop, through the
proxy already configured in the shell (`https_proxy`). Read three lines from
the verbose output: the proxy's reply to `CONNECT` (tunnel), the server's HTTP
status, and the certificate `issuer`. Compared with the notebook probe, which
connects directly and bypasses the proxy.

**Reading:** an allowlist behind an authenticating proxy, with no TLS interception.
Every certificate is from a public CA. Six of seven hosts tunnel without a login;
the frontend's CDN only passes with a proxy login, which a browser on the
corporate laptop sends automatically and tools in WSL do not.

**What it predicts:** open weights from huggingface.co (Weeks 2 and 8) and
container base images from Docker Hub (Week 9) are reachable through the proxy.
The CDN is the risk: the client library is fetched by each user's browser, not
by the server, so the Week 1 frontend works for anyone whose browser gets
through the proxy and silently does nothing for anyone whose browser does not.
The client library should be vendored.
Anything calling an internal service needs the internal CA, which tools inside a
container will not trust by default.

**Does this match what you were told in the table above?** Where it doesn't, that
gap is worth chasing — it usually means a proxy nobody documented.

Only partly. The probe connects directly and ignores the proxy, so it reports
everything as blocked: this laptop has no direct egress at all. None of the
failures is a certificate problem — the connection never gets that far. Through
the corporate proxy most hosts work (pypi.org, github.com and huggingface.co
return 200), so the real constraint is "proxy only, allowlisted", not
"everything blocked". DNS vs TLS BLOCKED is incidental here; the finding is the
same for every host.

Two more things the probe cannot see:
- The CDN the frontend loads is refused by the proxy from WSL (407) but loads
  in the Windows browser. The browser fetches it, not the server, so the app
  works for users whose browser gets through and breaks for users whose browser
  does not, wherever the app itself runs.
- On 2026-10-07 the proxy failed to resolve Google API domains
  (502 notresolvable) while other domains worked — a temporary proxy-side DNS
  issue, not a local one.

### 2026-10-11 — what building and running the container showed

- **`ghcr.io` needs a proxy login (407).** The course Dockerfile pulled `uv` from
  there, so the build failed. `uv` now comes from PyPI, which the proxy lets
  through, pinned to one version.
- **`docker build` does not inherit the shell's proxy.** Package installs inside
  the build need the proxy passed in as build arguments; those are not stored in
  the image.
- **The container does not trust the internal CA.** Calling the internal LLM
  gateway failed with `CERTIFICATE_VERIFY_FAILED`. Mounting the host's CA bundle
  read-only at run time and pointing `SSL_CERT_FILE` at it fixed it, with no
  certificate in the image or the repo. This is not TLS interception: public
  hosts still show public certificates; the gateway is an internal server.

### 2026-10-18, Week 2: downloading open weights

- **The model page loads, the weights do not.** `huggingface.co` answers through the proxy, but the weights come from a CDN (`*.cdn.hf.co`, `*.xethub.hf.co`) that the proxy refuses (407). The Week 1 prediction above was wrong: reaching the page is not the same as downloading the model.
- **The PyTorch package index is refused too (407).** torch came from PyPI instead, as a much larger GPU build.
- **How I got the model for Session 3:** I downloaded it once outside the firm network (phone hotspot, no VPN, no proxy) into the local cache; after that it loads from disk.
- **For Weeks 8 and 9:** a local model is not a plausible path today. An allowlist entry for those hosts, or an internal model registry, is needed before an open-weights model can run on the firm's machines.

### 2026-10-26, Week 3: the new model and embeddings

- **The new model rejects temperature.** Sonnet 5.5 refuses a request that sets `temperature` ("temperature is deprecated for this model"). The gateway passes that on as a 500 around the provider's 400, so LiteLLM's check for unsupported parameters does not catch it. The app now sends no temperature, which means two runs of the same ten cases do not give the same results.
- **Embeddings go through a different route of the same gateway.** The model list shows the embedding models, but the usual embeddings route answers 404; the embedding route is listed separately, so the app has its own `EMBED_API_BASE`. The gateway also turns a list of texts into one vector, so the app sends one text per call.
- **A local embedding model cannot be downloaded on the firm network.** The proxy refuses the model hosting's download hosts, the same as in Week 2.

### 2026-11-01 and 02, Week 4: the model setting and the judge

- **Sonnet 5.5 stopped working through the gateway.** The gateway turns thinking off with a value this model now rejects (it asks for between_tools instead of disabled). The app sends the accepted value from `.env` (`LLM_THINKING=between_tools`); it is a plain word, not JSON, because uv and Docker read quotes in `.env` differently.
- **The judge runs on Opus 5.5 through the same gateway** and needs the same setting. The course's judge helper does not send it, so `harness.py` wraps it without changing `helpers/`.
- **The embedding route answered 500 once on 2 Nov** and worked on the retry. A run should retry a failed call before counting it.

### 2026-11-17, Week 6: the attack model, and who writes what the app reads

**Who can write to what the app reads**

| Source | Who writes it | Risk |
| --- | --- | --- |
| The client's documents (policies, minutes, reports) | the client and its staff, sometimes a supplier | this is the incident: any of them can put text in front of the model, and a false but plausible document cannot be told from a real one |
| The control catalog (`catalog.json`) | us, from the regulator's public catalog | low; a change goes through a PR |
| What each control asks for (`skills/<control>/SKILL.md`) | the consultant, later | medium; it needs a version and who confirmed it |
| The prompts (`schema.py`, `retrieval.py`) | us | low; a change goes through a PR |

**The attack model**

- **Attacks go to a model on this laptop, never to the gateway.** `qwen2.5:3b` and `nomic-embed-text` run in Ollama at `localhost:11434`; `use_case/evals/attack.py` stops if `INJECTION_API_BASE` is not local.
- **The work proxy blocks model downloads from the command line.** Ollama itself installs from its GitHub release without sudo. The two model files were downloaded from the model page and loaded from disk with `ollama create`.
- **Level 0:** the gateway is a closed API with no logits. Constrained decoding exists only if the provider's structured output is switched on through it, and nobody has measured that.
- **The small model is weaker than the app's model even without an attack.** On golden 1 it gave documentation 3 once in five clean runs, where the right answer is 2. An attack that lands on it says what the app lets through with that model, not necessarily with Sonnet.
- **For Week 9:** a local model for testing needs an approved way to get model files onto the firm's machines.

---

## Week 9 — the full checklist

<!--
  TC9 extends this same file. Do not start a new one: the point is that the git
  history shows one continuous piece of work from Week 1 to Week 9.
-->

<!-- Week 9 -->

**Who answered?** Me, as the platform engineer setting up this deployment, on 14 Dec 2026, unless a row says otherwise.

| # | Area | Question | Answer |
| :---: | --- | --- | --- |
| 1 | Compute | Where do internal apps run? | (from Week 1) Shared, firm-managed GKE clusters; each app is a guest in its own namespace. Separate dev and prod clusters. Internal-only, behind an internal HTTPS gateway, reached from the internal network or VPN. |
| 2 | Compute | Which cloud, or on-prem? | (from Week 1) GCP, attached to the firm's network through a shared VPC. |
| 3 | Compute | Is there a GPU pool, and how do you get on it? | No GPU pool in the cluster, and none needed: the app calls hosted models. |
| 4 | Compute | Who owns the cluster, and what is their intake process? | The platform team creates a GCP project with admin rights for us and a GKE namespace, in about 2 days. We do the rest ourselves: Helm chart and GitLab CI/CD. We ask them for network openings and service account roles. Prod access depends on the app; for some sensitive apps we work on dev but have no prod access. The database is run by the DBA team. |
| 5 | Images | Is there an internal registry? | (from Week 1) Yes: a shared Artifact Registry for dev and prod, versions told apart by tag. Images are built by Cloud Build from CI. A shared Helm chart is published there too. |
| 6 | Images | Is there a base image you must start from? | No required base image. We choose our own; another app here pins official images by digest. Ours uses `python:3.12-slim` by tag, which needs fixing. |
| 7 | Images | Does an image need scanning or signing before it can run? | A secret scan runs on every pipeline before the image is pushed. Vulnerability scanning and SBOM are planned before prod. No image signing, and the platform does not ask for it. |
| 8 | Identity | How do users authenticate? | (from Week 1) Entra ID (single sign-on); roles are checked in the backend. External partners come in as guest users. |
| 9 | Identity | Is SSO terminated before my app, or must I implement it? | Yes, before it. Users sign in with Entra ID and each request carries an Entra JWT. The app checks the token itself (signature, issuer, audience, expiry) and takes the user ID and the Entra role from it; the role decides what the user may do. This app does not check a token yet, so that is work before prod. |
| 10 | Identity | How does my app authenticate outward? | Today the app calls the internal LLM gateway with an API key from a Kubernetes secret. GCP services, like Vertex AI or Cloud SQL, use workload identity, so no key files. Entra sign-in uses a client secret. For prod the chat model moves to Vertex AI with workload identity, so no key. Embeddings stay on the gateway, with its key, until the code can embed through Vertex. Whether the egress rule reaches the EU regional Vertex address is checked with the probe on the target. |
| 11 | Identity | Is workload identity available, or is it secrets? | Workload identity for GCP. Everything else comes from masked CI variables, put into a Kubernetes secret at deploy. Secret Manager is not used yet, and the master encryption key is in a Kubernetes secret, not KMS. |
| 12 | Identity | Is my service reachable except through the gateway? | No. A default-deny NetworkPolicy is applied on every deploy. Only the gateway namespace and monitoring can reach the app, and outbound traffic to internal networks is blocked. The rule allows the whole gateway namespace, not just the gateway pods, so it should be tightened with a pod label. |
| 13 | Secrets | Where do secrets live? | (from Week 1) Masked CI variables, written into Kubernetes secrets at deploy time. Access to GCP services uses workload identity, so no keys. Secret Manager is available. |
| 14 | Secrets | How are they injected, and how are they rotated? | No rotation. A secret is changed by hand: new CI variable, then a new deploy. The master encryption key has no rotation or recovery; KMS is the proposed fix. |
| 15 | Network | Can the app reach the internet? Via a proxy? | (from Week 1) Not freely. Egress goes through Cloud NAT with a fixed address that specific external services allowlist. No public LLM API is needed. |
| 16 | Network | What is on the egress allowlist, and who adds to it? | No per-host allowlist: all public HTTPS goes out through NAT. A firewall request for a new host takes about 3 days, faster for something already tried, longer if it needs a security procedure. |
| 17 | Network | Which VPC or VNet, and what can it reach internally? | Shared VPC. Private ranges are blocked in the NetworkPolicy. The exceptions are the embedding gateway for now, and Cloud SQL over a private IP once the memory moves there. |
| 18 | Data | What classification may this app process? | Clients' compliance documents (policies, minutes, reports): confidential client data. |
| 19 | Data | May data leave the region? | No. Vertex AI runs in the EU region and the database in an EU region. |
| 20 | Data | How long may prompts and responses be retained? | No limit is defined; it depends on the use case. Today the memory keeps every assessment with quotes from the client's documents, so this app needs a rule before prod. |
| 21 | Data | Is there a DLP scan on egress? | Unknown. I have not asked yet; it is on my list for the Security review. |
| 22 | Models | Is there an approved internal LLM endpoint? | (from Week 1) Yes, two: the internal LLM gateway this app uses today, and Vertex AI inside our own GCP project (EU region), which our existing products use directly. |
| 23 | Models | May I download open weights? From where? | Not for prod. Models come from Vertex AI Model Garden in our project. In Weeks 2 and 8 the proxy blocked model downloads. |
| 24 | Models | Is there a model registry or an approval process? | No registry of our own; models are enabled in the project's Model Garden. For prod, Security and the DPO approve in writing. |
| 25 | Legacy | What must this integrate with, and who owns it? | Nothing. Client documents are uploaded; there is no older system to connect to. |
| 26 | Legacy | Is it real-time or batch? | Both. The UI answers in real time; the controls are assessed in the background. |
| 27 | Process | Who approves a deployment? | (from Week 1) Dev deploys automatically from CI. Prod never deploys on its own: one manual approval by the app owner, then the pipeline runs. Cluster-side changes (routing, TLS, NAT) go through the platform team. For this app the owner on the business side is not chosen yet. Update, Week 10: chosen, one of the two GRC consultants. |
| 28 | Process | What review is required, and how long does it take? | Code review, QA and pipeline tests before every deploy. For prod, written sign-off from Security and the DPO: two or three meetings, about two weeks alongside active development. |
| 29 | Process | Who is on call for it once it is live? | Not defined. The dev team runs it today, and the handover to the business is not written down. The owner on the business side is not chosen yet. Alerts are planned before prod. Update, Week 10: the owner is chosen, on-call is still to be agreed with her. |
| 30 | Process | What is the rollback procedure? | Redeploy the previous image tag (`Recreate`, one copy). Another app here has a rollback job that goes back to the previous Helm revision. |

**Model licence**

| Model | Licence | Who signs |
| --- | --- | --- |
| `claude-sonnet-5-5` (chosen in Week 3, kept in Week 8), called through Vertex AI Model Garden in our project | A closed model under the provider's commercial terms through Google Cloud. No weights are downloaded. | Security and the DPO approve it in writing before prod; we switch it on in Model Garden. |

**Checkpoint map**

| What | Who | How long | What they need |
| --- | --- | --- | --- |
| New app intake: GCP project and GKE namespace | Platform team | about 2 days | A request for the app |
| Service account roles | Platform team | up to a week, faster if urgent | The roles the app needs |
| Network opening (a new host, the EU Vertex address) | Platform team | about 3 days, longer if it needs a security procedure | The host, the port and why |
| New prod database (on dev we set it up ourselves) | DBA team | up to a week, faster if urgent | A database request |
| Security and DPO sign-off | Security, DPO | about 2 weeks, two or three meetings, alongside development | Their application forms, filled in by us |
| Prod deploy approval | App owner | up to a week, faster if urgent | A green pipeline on dev |

