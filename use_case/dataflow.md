# Data flow

Two views: how data moves today on a laptop, and how it should move on GKE in the end. Every numbered boundary is a question for someone, listed under each diagram.

## Today: local development

```mermaid
flowchart LR
    U["Consultant browser"]
    CDN["Public CDN (Gradio client script)"]
    subgraph L["Laptop"]
        subgraph C["Docker container"]
            APP["app.py (Gradio + frontend)"]
            DB[("SQLite in /tmp")]
        end
        DOCS[("Client documents, mounted read-only")]
        ENV[".env file (keys, gateway URL)"]
    end
    PX["Corporate proxy"]
    GW["Internal LLM gateway"]

    U -->|"1 http, localhost:7860"| APP
    U -->|"2 https, script load"| CDN
    ENV -->|"3 env-file at docker run"| APP
    DOCS -->|"4 bind mount"| APP
    APP -->|"5 file write"| DB
    APP -->|"6 https, chat and embeddings"| PX
    PX -->|"7 https"| GW
```

| # | Boundary | What crosses | Question for |
| :---: | --- | --- | --- |
| 1 | Browser to container | Client names, control IDs, questions and answers, in plain HTTP on localhost. No login. | Security |
| 2 | Browser to public CDN | The browser loads the Gradio client script from the internet. Is that allowed, and can it be served from our own origin? | Security, platform |
| 3 | `.env` to container | Gateway key and URL. Passed at run time, never baked into the image. | Security |
| 4 | Documents to container | Client documents, read-only. Synthetic today. Which real client data may ever sit on a laptop? | Data owner, security |
| 5 | App to SQLite | Assessment memory. `/tmp` is lost when the container is removed. | Platform |
| 6 | Container to proxy | Prompts with document excerpts, and text sent for embeddings. | Security |
| 7 | Proxy to LLM gateway | Same payload. The gateway sees everything the model sees. Is it logged, and for how long? | Gateway owner |

## Target: GKE

```mermaid
flowchart LR
    U["Consultant"]
    IDP["Entra ID (SSO)"]
    GW["Internal HTTPS gateway"]
    subgraph K["GKE cluster, app namespace"]
        direction TB
        subgraph P["App pod (1 replica)"]
            APP["app (checks Entra JWT and role)"]
        end
        PVC[("PVC with SQLite")]
        DOCS[("Client documents")]
        SEC["Kubernetes secret"]
        NP{{"NetworkPolicy: default deny"}}
    end
    SQL[("Cloud SQL, later")]
    NAT["Cloud NAT"]
    VX["Vertex AI, EU region"]
    subgraph CI["CI/CD"]
        GL["GitLab CI"]
        AR["Artifact Registry"]
    end
    MON["Monitoring"]

    U -->|"1 sign in"| IDP
    U -->|"2 https with token"| GW
    GW -->|"3 http, only from gateway namespace"| APP
    MON -->|"4 metrics scrape"| APP
    APP -->|"5 volume mount"| PVC
    APP -.->|"6 Auth Proxy, later"| SQL
    DOCS -->|"7 mount or object storage"| APP
    SEC -->|"8 env vars"| APP
    APP -->|"9 egress via NAT, Workload Identity"| NAT
    NAT -->|"10 https"| VX
    GL -->|"11 push image"| AR
    GL -->|"12 helm deploy, masked variables"| K
    AR -->|"13 image pull"| K
```

| # | Boundary | What crosses | Question for |
| :---: | --- | --- | --- |
| 1 | User to Entra ID | Login, token issue. Are guest users allowed, and which group gets the consultant role? | Identity team |
| 2 | User to gateway | Token and requests over the internal network or VPN. | Platform |
| 3 | Gateway to pod | Request with the JWT. Does the gateway validate it, or only pass it on? The app checks it either way. | Platform, security |
| 4 | Monitoring to pod | Metrics. Which labels are allowed, since they must not hold client data. | Platform |
| 5 | Pod to PVC | Assessment memory on a persistent disk. Backup and retention? | Platform, data owner |
| 6 | Pod to Cloud SQL | Same data, once SQLite is outgrown. Needs a database request and a service account. | Platform, DBA |
| 7 | Documents to pod | Client documents. Where do they live and who may read them? | Data owner |
| 8 | Secret to pod | Values from masked CI variables. Who can read the namespace secrets? | Security |
| 9 | Pod to NAT | HTTPS to public addresses. Private ranges are blocked. Should it be only Google APIs? | Network, security |
| 10 | NAT to Vertex AI | Prompts and embeddings with client excerpts. Is the EU region enough for the client contracts, and does the model stay inside our project? | Security, DPO |
| 11 | GitLab to registry | Built image. Who signs it, and is it scanned? | Platform |
| 12 | GitLab to cluster | Helm release. Which runner and service account may deploy to the namespace? | Platform |
| 13 | Registry to cluster | Image pull by the node service account. | Platform |

The first deploy is not quite this yet: embeddings still go to the internal LLM gateway with its key, until the code can embed through Vertex.
