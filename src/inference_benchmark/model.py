from __future__ import annotations

import math
from dataclasses import dataclass

MODEL_VERSION = "toy-risk-v1"


@dataclass(frozen=True, slots=True)
class FeatureVector:
    record_id: str
    amount: float
    account_age_days: int
    velocity_1h: int
    device_trust: float

    def validate(self) -> None:
        if not self.record_id:
            raise ValueError("record_id must not be empty")
        if not math.isfinite(self.amount) or self.amount < 0:
            raise ValueError("amount must be finite and non-negative")
        if self.account_age_days < 0:
            raise ValueError("account_age_days must be non-negative")
        if self.velocity_1h < 0:
            raise ValueError("velocity_1h must be non-negative")
        if not math.isfinite(self.device_trust) or not 0 <= self.device_trust <= 1:
            raise ValueError("device_trust must be finite and between 0 and 1")


@dataclass(frozen=True, slots=True)
class Prediction:
    record_id: str
    score: float
    label: str


def predict_one(features: FeatureVector) -> Prediction:
    """Return a deterministic score so the harness can enforce output parity."""
    features.validate()
    log_amount = math.log1p(features.amount)
    linear = (
        -3.2
        + 0.42 * log_amount
        - 0.002 * min(features.account_age_days, 3650)
        + 0.31 * min(features.velocity_1h, 30)
        + 2.1 * (1.0 - features.device_trust)
    )
    bounded = max(-40.0, min(40.0, linear))
    score = 1.0 / (1.0 + math.exp(-bounded))
    return Prediction(
        record_id=features.record_id,
        score=score,
        label="review" if score >= 0.65 else "allow",
    )
