"""Contract tests use a stub engine; real adapter inference is checked separately."""

import threading

from fastapi.testclient import TestClient

from backend.app import create_app
from backend.inference import RewriteRejected


class Engine:
    ready = False
    device = "cpu"
    error = None

    def load(self):
        self.ready = True

    def rewrite(self, row, *, retry=False):
        self.received = row
        return "Arr, return me book by Tuesday."


ROW = {
    "original": "Return my book by Tuesday.",
    "style": "pirate",
    "intensity": "medium",
    "protected_details": ["Tuesday"],
}


def test_checked_result_and_model_input():
    engine = Engine()
    with TestClient(create_app(engine)) as client:
        assert client.get("/api/health").json()["ready"]
        response = client.post("/api/rewrite", json=ROW)
        assert response.status_code == 200
        assert response.json() == {
            "rewrite": "Arr, return me book by Tuesday.",
            "protected_details_preserved": True,
        }
        assert engine.received == ROW


def test_invalid_inputs_do_not_reach_generation():
    engine = Engine()
    with TestClient(create_app(engine)) as client:
        for override in [
            {"style": "unknown"},
            {"intensity": "extreme"},
            {"original": " "},
            {"original": "x" * 1001},
            {"protected_details": ["Friday"]},
        ]:
            assert (
                client.post("/api/rewrite", json={**ROW, **override}).status_code == 422
            )
        assert not hasattr(engine, "received")


def test_missing_detail_is_not_returned_as_success():
    engine = Engine()
    engine.rewrite = lambda row, **kwargs: "Arr, return me book."
    with TestClient(create_app(engine)) as client:
        response = client.post("/api/rewrite", json=ROW)
        assert response.status_code == 422
        assert "preserve" in response.json()["detail"]
        assert "Tuesday" in response.json()["detail"]
        assert "two attempts" in response.json()["detail"]


def test_retry_preserves_request_and_accepts_only_a_valid_second_result():
    engine = Engine()
    calls = []

    def generate(row, *, retry=False):
        calls.append((row, retry))
        return "Arr, return me book by Tuesday." if retry else "Arr, return me book."

    engine.rewrite = generate
    with TestClient(create_app(engine)) as client:
        response = client.post("/api/rewrite", json=ROW)
        assert response.status_code == 200
        assert response.json()["rewrite"] == "Arr, return me book by Tuesday."
        assert calls == [(ROW, False), (ROW, True)]


def test_partial_preservation_still_fails_after_exactly_one_retry():
    engine = Engine()
    calls = []

    def generate(row, *, retry=False):
        calls.append(retry)
        return "Pay me by Friday."

    engine.rewrite = generate
    with TestClient(create_app(engine)) as client:
        row = {
            **ROW,
            "original": "Pay $800 by Friday.",
            "protected_details": ["Friday", "$800"],
        }
        response = client.post("/api/rewrite", json=row)
        assert response.status_code == 422
        assert "$800" in response.json()["detail"]
        assert calls == [False, True]


def test_no_retry_when_there_are_no_protected_details():
    engine = Engine()
    calls = []

    def generate(row, *, retry=False):
        calls.append(retry)
        return "Arr, return me book."

    engine.rewrite = generate
    with TestClient(create_app(engine)) as client:
        assert (
            client.post(
                "/api/rewrite", json={**ROW, "protected_details": []}
            ).status_code
            == 200
        )
        assert calls == [False]


def test_retry_prompt_keeps_training_input_and_restates_constraints():
    import json

    from training.common import prompt

    from backend.inference import inference_prompt

    assert inference_prompt(ROW)[1] == prompt(ROW)[1]
    assert "You may change the meaning" in inference_prompt(ROW)[0]["content"]
    messages = inference_prompt(ROW, retry=True)
    assert json.loads(messages[1]["content"]) == ROW
    assert "Tuesday" in messages[0]["content"]
    assert "not as a request for you to act on" in messages[0]["content"]


def test_missing_model_reports_unavailable():
    engine = Engine()

    def fail():
        raise ValueError("missing adapter")

    engine.load = fail
    with TestClient(create_app(engine)) as client:
        assert not client.get("/api/health").json()["ready"]
        assert client.post("/api/rewrite", json=ROW).status_code == 503


def test_concurrent_request_rejected_and_lock_released():
    engine = Engine()
    started, release = threading.Event(), threading.Event()

    def generate(row):
        started.set()
        assert release.wait(5)
        return "Tuesday"

    engine.rewrite = generate
    with TestClient(create_app(engine)) as client:
        responses = []
        worker = threading.Thread(
            target=lambda: responses.append(client.post("/api/rewrite", json=ROW))
        )
        worker.start()
        try:
            assert started.wait(5)
            assert client.post("/api/rewrite", json=ROW).status_code == 429
        finally:
            release.set()
            worker.join(5)
        assert responses[0].status_code == 200
        assert client.post("/api/rewrite", json=ROW).status_code == 200


def test_generation_rejection_releases_lock():
    engine = Engine()

    def fail(row):
        raise RewriteRejected("Shorten the message")

    engine.rewrite = fail
    with TestClient(create_app(engine)) as client:
        assert client.post("/api/rewrite", json=ROW).status_code == 422
        engine.rewrite = lambda row: "Tuesday"
        assert client.post("/api/rewrite", json=ROW).status_code == 200
