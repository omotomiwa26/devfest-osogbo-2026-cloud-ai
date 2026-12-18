# Zero-Downtime AI & Cloud Architecture: Scaling Multi-Tenant Systems for Local Impact

Reference implementation for **DevFest Osogbo 2026** (UNIOSUN Auditorium — December 19, 2026), demonstrating **GitOps-driven zero-downtime rollouts**, **multi-tenant data boundaries (NDPR-aligned)**, and **decoupled asynchronous AI processing** on Google Cloud.

- **Speaker:** Omotomiwa Afonja
- **Live Core API:** `https://schoolbase-api-c2drrgiuta-ew.a.run.app/`
- **Companion Setup Gist:** https://gist.github.com/omotomiwa26/11ddcbff05c63078c

---

## Architecture & Trade-offs

```text
                        ┌─────────────────────────────────────────┐
                        │        GitHub Actions (GitOps)          │
                        │  OIDC / Workload Identity Federation    │
                        │  terraform plan (PR) ─▶ apply (main)    │
                        └────────────────────┬────────────────────┘
                                             │
                                             ▼
┌──────────────┐   X-Tenant-ID    ┌──────────────────────────┐
│ Client / App ├─────────────────▶│  Cloud Run: core-api     │
└──────────────┘                  │  ┌────────┐  ┌────────┐  │
       ▲                          │  │ rev-v1 │  │ rev-v2 │  │
       │  202 Accepted (job_id)   │  │ (90%)  │  │ (10%)  │  │
       └──────────────────────────┤  └────────┘  └────────┘  │
                                  └────────────┬─────────────┘
                                               │ Async OIDC Dispatch
                                               │ (Explicit SA ID Token)
                                               ▼
                                  ┌──────────────────────────┐
                                  │  ai-worker (Private)     │
                                  │  • --no-allow-unauth     │
                                  │  • roles/aiplatform.user │
                                  │  • gemini-3.5-flash-lite │
                                  │  • location = global     │
                                  └──────────────────────────┘
```
## Repository Structure 

```text
devfest-osogbo-2026-cloud-ai/
├── .github/workflows/
│   └── terraform-gitops.yml       # Keyless WIF auth, terraform fmt/validate/plan/apply + canary dispatch
├── infra/terraform/
│   ├── backend.tf                 # Versioned GCS remote state
│   ├── providers.tf               # Google provider configuration
│   ├── variables.tf               # Active revision & traffic split inputs
│   ├── iam.tf                     # Dedicated least-privilege Cloud Run service account
│   ├── cloud_run_api.tf           # Cloud Run v2 service with dynamic revision traffic blocks
│   └── outputs.tf                 # Live service URI output
├── services/
│   ├── core-api/                  # FastAPI multi-tenant service (v1/v2 revision headers, idempotency)
│   └── ai-worker/                 # Decoupled Vertex AI (google-genai) worker with prompt isolation
└── scripts/
    └── traffic_probe.py           # Continuous HTTP probe verifying zero dropped requests during rollouts
```

---
## Key Architectural Decisions & Trade-offs

### 1. Synchronous `core-api` vs. Asynchronous `ai-worker`
- **Why split them:** LLM inference via Vertex AI can take several seconds and experience burst latency. Keeping `core-api` strictly synchronous for fast reads/validation and returning `202 Accepted` with an idempotent `job_id` prevents thread starvation, client timeouts, and noisy-neighbor slowdowns across tenants.
- **Trade-off:** Async execution introduces eventual consistency (clients poll `GET /api/v1/insights/{job_id}` rather than blocking on the HTTP call), which delivers predictable low latency and resilience on mobile or intermittent networks.

### 2. Revision-Based Canary Traffic Splitting (`v1` → `v2`)
- **Why it matters:** Managing `google_cloud_run_v2_service` revisions declaratively via Terraform enables gradual canary shifts (`100/0` → `90/10` → `50/50` → `0/100`) and instant rollback with zero dropped requests.
- **Verified live result:** `60` live probes via `scripts/traffic_probe.py` — **`0` failures**, shifting cleanly across `v1` (`39`) and `v2` (`21`).
- **Trade-off:** Concurrent `v1` and `v2` revisions require backward-compatible API payloads and expand-and-contract schema discipline during rollouts.

### 3. Multi-Tenant Isolation & NDPR Guardrails
- Every request enforces a validated `X-Tenant-ID` boundary (`tenant.py`), returning **`403 Forbidden`** on cross-tenant access attempts.
- Raw context payloads are hashed (`context_sha256_prefix`) instead of logged in plaintext, reducing PII exposure in observability pipelines.
- Untrusted user input is wrapped inside delimited `<notes>` blocks in `ai-worker` to help mitigate prompt injection and cross-tenant leakage.

### 4. Keyless GitOps & Least-Privilege AI Auth
- **CI/CD:** GitHub Actions authenticates to GCP via **Workload Identity Federation (OIDC)** bound strictly to this repository—**0 static JSON service account keys**.
- **Service-to-service:** `core-api` fetches an explicit OIDC identity token from the GCP metadata server for `schoolbase-api-sa` to invoke the private `schoolbase-ai-worker` (`--no-allow-unauthenticated`).
- **Least privilege:** Only `ai-worker-sa` holds `roles/aiplatform.user`; `core-api` never holds direct Vertex AI permissions.
---

## Live Verification Commands (Copy & Paste)

### 1. Zero-Downtime Traffic Probe (`200 OK`)
```bash
python scripts/traffic_probe.py [https://schoolbase-api-c2drrgiuta-ew.a.run.app/](https://schoolbase-api-c2drrgiuta-ew.a.run.app/)
```

### 2. Async Insight Intake (`202 Accepted` → `completed`)
Use a fresh `idempotency_key` for each new live run so `core-api` triggers a new Vertex AI inference:

```bash
API_URL="[https://schoolbase-api-c2drrgiuta-ew.a.run.app](https://schoolbase-api-c2drrgiuta-ew.a.run.app)"

JOB_ID=$(curl -s -X POST \
  -H "Content-Type: application/json" \
  -H "X-Tenant-ID: st-pauls-osogbo" \
  -d '{"subject":"Term 1 Math","summary_context":"Class average rose 12% after extra labs. Attendance reached 94%.","idempotency_key":"demo-run-001"}' \
  "${API_URL}/api/v1/insights/generate" \
  | python -c "import sys,json; print(json.load(sys.stdin)['job_id'])")

echo "JOB_ID=${JOB_ID}"
sleep 3

curl -s -H "X-Tenant-ID: st-pauls-osogbo" \
  "${API_URL}/api/v1/insights/${JOB_ID}" | python -m json.tool
```

### 3. Cross-Tenant Isolation Check (`403 Forbidden`)
```bash
curl -i -H "X-Tenant-ID: other-school" \
  "${API_URL}/api/v1/insights/${JOB_ID}"
```

### 4. View Live Worker Execution Logs
```bash
gcloud run services logs read schoolbase-ai-worker \
  --project="devfest-osogbo-2026-cloud-ai" \
  --region="europe-west1" \
  --limit=15
```

---

## Setup & Deployment Guide

For the full step-by-step setup (Artifact Registry, service accounts, deploying `ai-worker` with `gemini-3.5-flash-lite` on `GOOGLE_CLOUD_LOCATION=global`, building `core-api`, and Terraform GitOps):

- Follow the companion Gist: https://gist.github.com/omotomiwa26/11ddcbff05c63078c5e9c7569f505d3d

---

## Production Hardening Roadmap

This repository is intentionally lightweight for live conference demonstration. For full production workloads:
- Replace the in-memory `JOB_STORE` (currently pinned with `max_instance_count = 1`) with **PostgreSQL (Row-Level Security)** or **Redis**.
- Replace FastAPI `BackgroundTasks` + direct HTTP dispatch with **Cloud Tasks** or **Pub/Sub** plus dead-letter queues.
- Add structured JSON logging, OpenTelemetry tracing, and alert policies on `5xx` rates and Vertex AI latency/quotas.