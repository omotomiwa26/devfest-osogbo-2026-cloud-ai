import hashlib
import os
import time
import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Request, status
from pydantic import BaseModel, Field

from app.tenant import get_verified_tenant_id

APP_REVISION = os.getenv("APP_REVISION", "v1")
SERVICE_REGION = os.getenv("CLOUD_RUN_REGION", "europe-west1")
AI_WORKER_URL = os.getenv("AI_WORKER_URL", "")  # Optional internal/authenticated worker URL

app = FastAPI(title="Multi-Tenant Zero-Downtime API", version=APP_REVISION)

# In-memory demo store keyed by (tenant_id, idempotency_key) for safe demo retries.
# In production, store jobs & NDPR-scoped records in PostgreSQL with Row-Level Security (RLS)
# or tenant-isolated schemas/databases.
JOB_STORE: dict[tuple[str, str], dict] = {}


class InsightRequest(BaseModel):
    subject: str = Field(..., min_length=2, max_length=120)
    summary_context: str = Field(..., min_length=5, max_length=2000)
    idempotency_key: str = Field(..., min_length=4, max_length=128)


class InsightJobResponse(BaseModel):
    job_id: str
    tenant_id: str
    status: Literal["queued", "completed"]
    revision: str
    accepted_at: str


@app.middleware("http")
async def add_revision_headers(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
    response.headers["X-App-Revision"] = APP_REVISION
    response.headers["X-Response-Time-Ms"] = str(elapsed_ms)
    return response


@app.get("/healthz")
def healthz():
    return {"status": "ok", "revision": APP_REVISION, "region": SERVICE_REGION}


@app.get("/api/v1/records")
def list_tenant_records(tenant_id: str = Depends(get_verified_tenant_id)):
    """Demonstrates tenant-scoped data access and zero-downtime v1 -> v2 response evolution."""
    tenant_jobs = [
        job for (tid, _), job in JOB_STORE.items() if tid == tenant_id
    ]
    base_payload = {
        "tenant_id": tenant_id,
        "revision": APP_REVISION,
        "isolation_model": "tenant-scoped-partition",
        "compliance_note": "NDPR tenant boundary enforced",
        "jobs_count": len(tenant_jobs),
        "jobs": tenant_jobs[-10:],
    }
    # v2 adds backward-compatible metadata without breaking v1 consumers
    if APP_REVISION == "v2":
        base_payload["rollout_mode"] = "canary-verified"
    return base_payload


@app.post(
    "/api/v1/insights/generate",
    response_model=InsightJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def enqueue_ai_insight(
    payload: InsightRequest,
    tenant_id: str = Depends(get_verified_tenant_id),
):
    """
    Accepts a request for a tenant, records an idempotent job, and returns 202 Accepted
    immediately so core API latency stays fast even if Vertex AI inference takes seconds.
    """
    # Redact/hash raw PII before logging
    context_fingerprint = hashlib.sha256(payload.summary_context.encode("utf-8")).hexdigest()[:12]
    store_key = (tenant_id, payload.idempotency_key)

    if store_key in JOB_STORE:
        existing = JOB_STORE[store_key]
        return InsightJobResponse(
            job_id=existing["job_id"],
            tenant_id=tenant_id,
            status=existing["status"],
            revision=APP_REVISION,
            accepted_at=existing["accepted_at"],
        )

    job_id = str(uuid.uuid4())
    accepted_at = datetime.now(timezone.utc).isoformat()
    record = {
        "job_id": job_id,
        "tenant_id": tenant_id,
        "subject": payload.subject,
        "context_sha256_prefix": context_fingerprint,
        "status": "queued",
        "revision": APP_REVISION,
        "accepted_at": accepted_at,
    }
    JOB_STORE[store_key] = record

    return InsightJobResponse(
        job_id=job_id,
        tenant_id=tenant_id,
        status="queued",
        revision=APP_REVISION,
        accepted_at=accepted_at,
    )


@app.get("/api/v1/insights/{job_id}")
def get_insight_status(
    job_id: str,
    tenant_id: str = Depends(get_verified_tenant_id),
):
    """Ensures a caller can only inspect jobs belonging to their own verified tenant_id."""
    for (tid, _), job in JOB_STORE.items():
        if job["job_id"] == job_id:
            if tid != tenant_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Cross-tenant access denied.",
                )
            return job
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")