# Deployment handover

Seven answers for the platform team. The manifests are in `01_Product_Engineering/challenge/deploy/`. The app is not on dev yet, so the numbers come from one container on a laptop.

**What does it need to run?** One container, no GPU. At rest it uses about 317 MiB of memory and 12 to 16 percent of a CPU core. During a failed assessment I saw up to 364 MiB and 54 percent, but that run stopped before the chat model, so the real peak is higher. I ask for 250m CPU and 512 MiB, with limits of 1 CPU and 1 GiB, and will adjust once a full assessment has been measured. It takes about 37 seconds from start to the first good `/health`, so the probes wait 30 and 60 seconds. It also needs a 1 GiB disk for the memory file and a read-only volume with the client documents.

**Is it stateless?** No. The memory is a SQLite file, so it sits on a disk that only one pod can mount. That is why there is one copy, releases use `Recreate`, and there is no PodDisruptionBudget. A restart is a short outage. Memory in Postgres is the next step, and only then can there be two copies.

**What is your health endpoint?** `GET /health` on port 7860. It returns `{"status": "ok", "model": ...}`. It shows that the process is up. It does not call the model.

**Where do secrets come from?** The chat model needs no key: the pod calls Vertex AI as a Google service account through Workload Identity. The one key left is for the embedding gateway. It sits in a masked CI variable, and the pipeline writes it into a Kubernetes secret at deploy time. Nothing is in the image.

**How do you roll back?** Deploy the previous image tag. Tags are fixed versions, never `latest`. The memory file stays on its disk, so a rollback does not lose it, but it also does not undo changes a newer version made to that file.

**What is your traffic shape?** The pilot is with our own GRC consultants. The product plan is about 800 assessments a day (6 consultants, 137 controls for one client each). One assessment took 56 to 63 seconds earlier. The latest measurement could not finish one: the embedding call failed three times, first with 503, then with 429. So there is no new duration, no p95 and no peak hour.

**What does it call?** Vertex AI in an EU region for the chat model, and the embedding gateway for the vectors until the code can embed through Vertex. Both over port 443. Users' browsers also load the Gradio client from `cdn.jsdelivr.net`, so they need that host. Nothing else. The network policy allows DNS, the GKE metadata server for Workload Identity, port 443 to public addresses and to the embedding gateway, and traffic in only from the gateway and monitoring namespaces. From a container on my laptop the Vertex hosts did not resolve, so whether the cluster can reach them is the first thing to ask.
