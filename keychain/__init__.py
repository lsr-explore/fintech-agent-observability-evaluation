"""Keychain-backed API key access for this repo.

Import the accessors from here::

    from keychain import openai_api_key, langsmith_api_key, enable_langsmith_tracing

See ``keys.py`` and ``README.md`` in this folder for details.
"""

from __future__ import annotations

from .get_secret import get_secret, try_get_secret
from .keys import (
    enable_langsmith_tracing,
    langsmith_api_key,
    openai_api_key,
    openai_key_in_env,
)

__all__ = [
    "get_secret",
    "try_get_secret",
    "openai_api_key",
    "langsmith_api_key",
    "enable_langsmith_tracing",
    "openai_key_in_env",
]
