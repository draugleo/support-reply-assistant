from __future__ import annotations

import hmac
import os
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID

import anthropic
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
load_dotenv(ROOT / ".env")

import draft as D  # noqa: E402
import runlog  # noqa: E402
from index import connect  # noqa: E402


@asynccontextmanager
async def lifespan(_app: FastAPI):
    with connect() as conn:
        runlog.ensure_schema(conn)
    yield


app = FastAPI(title="Support Reply Assistant", docs_url=None, redoc_url=None, openapi_url=None,
              lifespan=lifespan)


class AnswerRequest(BaseModel):
    subject: str = Field(default="", max_length=300)
    body: str = Field(min_length=1, max_length=8000)
    message_id: str = Field(default="", max_length=200)
    thread_id: str = Field(default="", max_length=200)
    sender: str = Field(default="", max_length=320)


class ReviewRequest(BaseModel):
    action: str = Field(max_length=20)
    final_text: str = Field(default="", max_length=8000)
    reviewer: str = Field(default="", max_length=200)
    note: str = Field(default="", max_length=2000)


class SentRequest(BaseModel):
    sent_message_id: str = Field(min_length=1, max_length=200)


def check_key(x_api_key: str = Header(default="")) -> None:
    expected = os.environ.get("ANSWER_API_KEY", "")
    if not expected:
        raise HTTPException(503, "ANSWER_API_KEY is not set on the server")
    if not hmac.compare_digest(x_api_key.encode(), expected.encode()):
        raise HTTPException(401, "missing or wrong X-API-Key")


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.post("/answer", dependencies=[Depends(check_key)])
def answer(req: AnswerRequest) -> dict:
    email = f"Subject: {req.subject}\n\n{req.body}" if req.subject else req.body
    try:
        with connect() as conn:
            if req.message_id:
                existing = runlog.find_by_message(conn, req.message_id)
                if existing:
                    run_id, result = existing
                    return {**result, "run_id": run_id, "repeat": True,
                            "review_text": runlog.review_text(req.sender, req.subject, req.body, result)}
            started = time.perf_counter()
            result = D.answer(conn, email).to_dict()
            latency = int((time.perf_counter() - started) * 1000)
            run_id = runlog.insert(conn, message_id=req.message_id, thread_id=req.thread_id,
                                   sender=req.sender, subject=req.subject, body=req.body,
                                   result=result, latency_ms=latency)
    except SystemExit as e:
        raise HTTPException(502, f"upstream error: {e}") from None
    except anthropic.APIStatusError as e:
        message = e.body.get("error", {}).get("message", str(e)) if isinstance(e.body, dict) else str(e)
        raise HTTPException(502, f"Claude API error {e.status_code}: {message}") from None
    except anthropic.APIConnectionError as e:
        raise HTTPException(502, f"Claude API unreachable: {e}") from None
    return {**result, "run_id": run_id, "repeat": False, "latency_ms": latency,
            "review_text": runlog.review_text(req.sender, req.subject, req.body, result)}


@app.post("/runs/{run_id}/review", dependencies=[Depends(check_key)])
def review(run_id: UUID, req: ReviewRequest) -> dict:
    try:
        with connect() as conn:
            return runlog.review(conn, str(run_id), req.action, req.final_text, req.reviewer, req.note)
    except runlog.ReviewError as e:
        raise HTTPException(e.status, str(e)) from None


@app.post("/runs/{run_id}/sent", dependencies=[Depends(check_key)])
def sent(run_id: UUID, req: SentRequest) -> dict:
    try:
        with connect() as conn:
            return runlog.mark_sent(conn, str(run_id), req.sent_message_id)
    except runlog.ReviewError as e:
        raise HTTPException(e.status, str(e)) from None
