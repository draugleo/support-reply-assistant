from __future__ import annotations

import hmac
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
load_dotenv(ROOT / ".env")

import draft as D  # noqa: E402
from index import connect  # noqa: E402

app = FastAPI(title="Support Reply Assistant", docs_url=None, redoc_url=None, openapi_url=None)


class AnswerRequest(BaseModel):
    subject: str = Field(default="", max_length=300)
    body: str = Field(min_length=1, max_length=8000)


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
            result = D.answer(conn, email)
    except SystemExit as e:
        raise HTTPException(502, f"upstream error: {e}") from None
    return result.to_dict()
