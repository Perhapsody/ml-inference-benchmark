import math

import pytest

from inference_benchmark.model import FeatureVector, predict_one


def test_prediction_is_deterministic_and_bounded() -> None:
    features = FeatureVector("example", 125.50, 720, 3, 0.8)
    first = predict_one(features)
    second = predict_one(features)
    assert first == second
    assert math.isfinite(first.score)
    assert 0 <= first.score <= 1


def test_invalid_feature_is_rejected() -> None:
    with pytest.raises(ValueError, match="amount"):
        predict_one(FeatureVector("bad", -1.0, 10, 0, 1.0))
