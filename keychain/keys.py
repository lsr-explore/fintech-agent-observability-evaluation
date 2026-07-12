"""Project accessors for API keys stored in the macOS Keychain.

The *lookup config* — which Keychain service and account name to read — comes
from environment variables (loaded from a git-ignored ``.env``), never hardcoded
here. The secret *values* live only in the macOS Keychain; they are never written
to disk, ``.env``, or (for OpenAI) the process environment. See ``README.md`` in
this folder for the guarantees this preserves.

Environment contract (documented in the repo's ``.env.example``)::

    KEYCHAIN_SERVICE             # default Keychain service / keyring, e.g. "veloce"
    OPENAI_KEYCHAIN_ACCOUNT      # account name for the OpenAI key
    LANGSMITH_KEYCHAIN_ACCOUNT   # account name for the LangSmith key
    LANGSMITH_KEYCHAIN_SERVICE   # optional: overrides KEYCHAIN_SERVICE for the
                                 #   LangSmith key (it may live in its own keyring)
"""

from __future__ import annotations

import os
from contextlib import contextmanager

from .get_secret import get_secret


def _default_service() -> str:
    """The default Keychain service (keyring). Required — fail loud if unset."""
    try:
        return os.environ["KEYCHAIN_SERVICE"]
    except KeyError as exc:
        raise KeyError(
            "KEYCHAIN_SERVICE is not set. Copy .env.example to .env and set the "
            "Keychain lookup config (service + account names)."
        ) from exc


def openai_api_key() -> str:
    """Return the OpenAI API key from the Keychain.

    Pass this straight to the client (``ChatOpenAI(api_key=...)`` /
    ``OpenAI(api_key=...)``) — do not assign it into ``os.environ``.
    """
    service = os.environ.get("OPENAI_KEYCHAIN_SERVICE") or _default_service()
    return get_secret(os.environ["OPENAI_KEYCHAIN_ACCOUNT"], service)


def langsmith_api_key() -> str:
    """Return the LangSmith API key from the Keychain.

    The LangSmith key may live in its own keyring — set
    ``LANGSMITH_KEYCHAIN_SERVICE`` to override the default ``KEYCHAIN_SERVICE``.
    """
    service = os.environ.get("LANGSMITH_KEYCHAIN_SERVICE") or _default_service()
    return get_secret(os.environ["LANGSMITH_KEYCHAIN_ACCOUNT"], service)


def enable_langsmith_tracing() -> None:
    """Turn on LangSmith tracing for this process.

    LangSmith's background tracer (activated by ``LANGCHAIN_TRACING_V2=true``)
    can only read its key from ``os.environ`` — there is no client object to hand
    it to. So this is the *one* narrow, deliberate exception to the "no keys in
    the environment" rule: the key is fetched from the Keychain and placed in the
    process environment at runtime only. It is never written to ``.env`` or disk,
    and the OpenAI key never touches the environment at all.

    Call this once at startup, after ``load_dotenv()``. It is a no-op (leaves
    tracing disabled) if ``LANGCHAIN_TRACING_V2`` is explicitly set to a falsey
    value in the environment.
    """
    if os.environ.get("LANGCHAIN_TRACING_V2", "true").lower() in ("false", "0", ""):
        return
    os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ["LANGCHAIN_API_KEY"] = langsmith_api_key()


@contextmanager
def openai_key_in_env():
    """Temporarily place the OpenAI key in ``os.environ`` for the duration of the
    ``with`` block, then remove it.

    This is an escape hatch for SDKs that read ``OPENAI_API_KEY`` *only* from the
    environment and offer no ``api_key=`` argument — DeepEval's metrics are the
    one case in this repo. The key is set immediately before the block and
    restored/removed in a ``finally``, so it is never present in the environment
    outside this narrow scope. Everywhere a client accepts ``api_key=``, pass
    ``openai_api_key()`` directly instead of using this.

    Usage::

        with openai_key_in_env():
            metric.measure(test_case)   # DeepEval calls OpenAI here
    """
    had_key = "OPENAI_API_KEY" in os.environ
    previous = os.environ.get("OPENAI_API_KEY")
    os.environ["OPENAI_API_KEY"] = openai_api_key()
    try:
        yield
    finally:
        if had_key:
            os.environ["OPENAI_API_KEY"] = previous
        else:
            os.environ.pop("OPENAI_API_KEY", None)
