from __future__ import annotations

import pytest

from efficiency_kit.llm import get_llm
from efficiency_kit.llm.anthropic import AnthropicClient
from efficiency_kit.llm.mock import MockLLMClient
from efficiency_kit.llm.openai_compat import OpenAICompatClient


def test_default_provider_is_mock(settings):
    client = get_llm(settings)
    assert isinstance(client, MockLLMClient)
    assert client.provider == "mock"


def test_openai_and_anthropic_require_keys():
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
        OpenAICompatClient(api_key=None, base_url="https://api.openai.com/v1", model="gpt-4o-mini")
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        AnthropicClient(api_key=None, model="claude-3-5-sonnet-latest")
