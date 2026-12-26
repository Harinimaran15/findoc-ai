import pytest

import config
from llm.client import LLMError
from llm.extractor import extract_invoice
from tests.helpers import good


class Fake:
    def __init__(self, out):
        self.out = out

    def invoke(self, msgs):
        self.msgs = msgs
        return self.out


def test_returns_model_and_sends_text():
    f = Fake(good())
    assert extract_invoice("hello invoice", f) == good()
    assert "hello invoice" in f.msgs[1][1]


def test_dict_output_is_validated():
    assert extract_invoice("x", Fake(good().model_dump())) == good()


def test_none_output_is_llm_error():
    with pytest.raises(LLMError):
        extract_invoice("x", Fake(None))


def test_missing_api_key(monkeypatch):
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")
    with pytest.raises(LLMError, match="GEMINI_API_KEY"):
        extract_invoice("x")
