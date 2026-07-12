"""verify_keys.py — check that the Keychain-stored API keys are actually VALID.

Retrieves the OpenAI and LangSmith keys via the same accessors the app uses
(so it exercises your .env lookup config), then makes one cheap authenticated
request to each provider and reports whether the key works. Secrets are never
printed — only the last 4 characters, for identification.

Run from the repo root::

    uv run python keychain/verify_keys.py
    # or: python keychain/verify_keys.py

Exit code is 0 only if every key checked is valid, so it is safe to use in a
setup script (``uv run python keychain/verify_keys.py && uv run python ...``).
"""

from __future__ import annotations

import sys
import urllib.error
import urllib.request
from pathlib import Path

# Make `keychain` importable and load .env (the lookup config lives there).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
try:
    from dotenv import load_dotenv

    load_dotenv()
except ModuleNotFoundError:
    pass  # .env may already be exported into the environment

from keychain import langsmith_api_key, openai_api_key  # noqa: E402


def _mask(secret: str) -> str:
    return "…" + secret[-4:] if len(secret) > 4 else "(short)"


def _check(url: str, headers: dict[str, str]) -> tuple[bool, str]:
    """GET *url* and return (ok, detail). ok is True only on HTTP 200."""
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status == 200, f"HTTP {resp.status}"
    except urllib.error.HTTPError as exc:
        return False, f"HTTP {exc.code}"
    except urllib.error.URLError as exc:
        return False, f"unreachable ({exc.reason})"


def check_openai() -> bool:
    try:
        key = openai_api_key()
    except Exception as exc:  # missing keychain item / config
        print(f"  OpenAI    : LOOKUP FAILED — {exc}")
        return False
    ok, detail = _check(
        "https://api.openai.com/v1/models",
        {"Authorization": f"Bearer {key}"},
    )
    print(f"  OpenAI    : {'VALID ✓' if ok else 'INVALID ✗'}  ({detail}, key {_mask(key)})")
    return ok


def check_langsmith() -> bool:
    try:
        key = langsmith_api_key()
    except Exception as exc:
        print(f"  LangSmith : LOOKUP FAILED — {exc}")
        return False
    ok, detail = _check(
        "https://api.smith.langchain.com/api/v1/sessions?limit=1",
        {"x-api-key": key},
    )
    print(f"  LangSmith : {'VALID ✓' if ok else 'INVALID ✗'}  ({detail}, key {_mask(key)})")
    return ok


def main() -> int:
    print("Verifying Keychain API keys against their providers:")
    results = [check_openai(), check_langsmith()]
    ok = all(results)
    print("\nAll keys valid." if ok else "\nOne or more keys are invalid — see above.")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
