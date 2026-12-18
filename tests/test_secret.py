"""The engine's shared secret: required when deployed, optional on a developer machine."""

import pytest
from fastapi import HTTPException

from sed_report_engine.app import require_secret


def test_a_deployed_engine_without_a_secret_refuses_every_call(monkeypatch):
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.delenv("REPORT_ENGINE_SECRET", raising=False)
    with pytest.raises(HTTPException) as err:
        require_secret(None)
    assert err.value.status_code == 503


def test_a_local_engine_without_a_secret_accepts_calls(monkeypatch):
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.delenv("REPORT_ENGINE_SECRET", raising=False)
    assert require_secret(None) is None


def test_with_a_secret_only_the_right_one_is_accepted(monkeypatch):
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.setenv("REPORT_ENGINE_SECRET", "s3cret")
    assert require_secret("s3cret") is None
    for wrong in (None, "", "wrong"):
        with pytest.raises(HTTPException) as err:
            require_secret(wrong)
        assert err.value.status_code == 401
