# Zero-Downtime AI & Cloud Architecture: Scaling Multi-Tenant Systems for Local Impact

Reference implementation for **DevFest Osogbo 2026** (UNIOSUN Auditorium — December 19, 2026), demonstrating **GitOps-driven zero-downtime rollouts**, **multi-tenant data boundaries (NDPR-aligned)**, and **decoupled asynchronous AI processing** on Google Cloud.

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
                                               │ Async Job Boundary
                                               │ (Decoupled Path)
                                               ▼
                                  ┌──────────────────────────┐
                                  │  ai-worker (Vertex AI)   │
                                  │  • Delimited Prompts     │
                                  │  • Bounded Retries       │
                                  │  • Tenant-Scoped Context │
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

## Key Architectural Decisions & Trade-offs

- Synchronous `core-api` vs. Asynchronous `ai-worker`:

    - Why split them: LLM inference via Vertex AI can take several seconds and experience burst latency. Keeping `core-api` strictly synchronous for fast CRUD/validation and returning `202 Accepted` with an idempotent `job_id` prevents thread starvation, client timeouts, and noisy-neighbor slowdowns across tenants.

    - Trade-off: Async execution introduces eventual consistency (clients poll `/api/v1/insights/{job_id}` or subscribe to completion events rather than getting an immediate response), which is the right trade-off for reliability and predictable p95 latency on mobile/intermittent networks.

- Revision-Based Canary Traffic Splitting (`v1 → v2`):

    - Why it matters: Managing `google_cloud_run_v2_service` revisions declaratively via Terraform allows gradual canary shifts (`100/0` → `90/10` → `50/50` → `0/100`) and instant rollback with zero dropped requests.

    - Trade-off: Concurrent `v1` and `v2` revisions require backward-compatible API payloads and expand-and-contract schema discipline during rollouts.

- Multi-Tenant Isolation & NDPR Guardrails:

    - Every request enforces a validated `X-Tenant-ID` boundary `(tenant.py)`, hashes raw context fingerprints in logs rather than logging PII, and wraps untrusted user input inside delimited `<notes>` blocks in `ai-worker` to mitigate prompt injection and cross-tenant leakage.

- Keyless GitOps Security (WIF):

    - GitHub Actions authenticates to GCP via Workload Identity Federation (OIDC) bound strictly to this repository eliminating static JSON service account keys.