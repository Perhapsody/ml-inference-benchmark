from __future__ import annotations

import time
from typing import Annotated

import psutil
from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict, Field

from .model import MODEL_VERSION, FeatureVector, predict_one

app = FastAPI(title="ML Inference Benchmark", version="0.1.0")
_process = psutil.Process()


class RecordInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    record_id: str = Field(min_length=1, max_length=128)
    amount: Annotated[float, Field(ge=0)]
    account_age_days: Annotated[int, Field(ge=0)]
    velocity_1h: Annotated[int, Field(ge=0)]
    device_trust: Annotated[float, Field(ge=0, le=1)]


class PredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    records: list[RecordInput] = Field(min_length=1, max_length=1024)


class PredictionOutput(BaseModel):
    record_id: str
    score: float
    label: str


class PredictionResponse(BaseModel):
    model_version: str
    inference_ms: float
    predictions: list[PredictionOutput]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "model_version": MODEL_VERSION}


@app.get("/metrics")
def metrics() -> dict[str, float | str]:
    rss_mb = _process.memory_info().rss / (1024 * 1024)
    return {"model_version": MODEL_VERSION, "rss_mb": rss_mb}


@app.post("/v1/predict", response_model=PredictionResponse)
def predict(request: PredictionRequest) -> PredictionResponse:
    started = time.perf_counter()
    outputs: list[PredictionOutput] = []
    for record in request.records:
        prediction = predict_one(
            FeatureVector(
                record_id=record.record_id,
                amount=record.amount,
                account_age_days=record.account_age_days,
                velocity_1h=record.velocity_1h,
                device_trust=record.device_trust,
            )
        )
        outputs.append(
            PredictionOutput(
                record_id=prediction.record_id,
                score=prediction.score,
                label=prediction.label,
            )
        )
    elapsed_ms = (time.perf_counter() - started) * 1000
    return PredictionResponse(
        model_version=MODEL_VERSION,
        inference_ms=elapsed_ms,
        predictions=outputs,
    )
