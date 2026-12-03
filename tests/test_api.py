from fastapi.testclient import TestClient

from inference_benchmark.app import app
from inference_benchmark.model import MODEL_VERSION

client = TestClient(app)


def test_predict_preserves_record_identity() -> None:
    response = client.post(
        "/v1/predict",
        json={
            "records": [
                {
                    "record_id": "r-1",
                    "amount": 99.5,
                    "account_age_days": 400,
                    "velocity_1h": 2,
                    "device_trust": 0.75,
                }
            ]
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["model_version"] == MODEL_VERSION
    assert body["predictions"][0]["record_id"] == "r-1"


def test_invalid_input_returns_422() -> None:
    response = client.post(
        "/v1/predict",
        json={
            "records": [
                {
                    "record_id": "r-1",
                    "amount": -1,
                    "account_age_days": 0,
                    "velocity_1h": 0,
                    "device_trust": 1,
                }
            ]
        },
    )
    assert response.status_code == 422
