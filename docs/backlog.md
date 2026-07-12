# Backlog

Deferred cleanup and follow-up items. Add newest on top.

## Keychain: prune duplicate / stale OpenAI keys

There are 4 OpenAI keys in the login Keychain under **mixed conventions** — two
have the service/account **inverted** relative to the repo's convention
(`service = veloce`, `account = <KEY_NAME>`). Only one is currently valid.

| service            | account            | created    | status (2026-07-12)     |
|--------------------|--------------------|------------|-------------------------|
| `IK_OPENAI_API_KEY`| `veloce`           | 2026-06-08 | untested (inverted)     |
| `MY_OPENAI_API_KEY`| `veloce`           | 2026-06-08 | untested (inverted)     |
| `veloce`           | `MY_OPENAI_API_KEY`| 2026-06-26 | **INVALID (401)**       |
| `veloce`           | `OPENAI_API_KEY`   | 2026-07-01 | **VALID ✓** — in use    |

`.env` currently points `OPENAI_KEYCHAIN_ACCOUNT=OPENAI_API_KEY` (the valid one).

**To do later:**
- Decide which key(s) to keep; delete the rest so a stale key can't be picked up.
- Standardize on the repo convention (`service = veloce`, `account = <NAME>`);
  re-store the inverted ones that way if still needed.
- Re-run `uv run python keychain/verify_keys.py` after cleanup.

Delete a stale item with:
```bash
security delete-generic-password -s <service> -a <account>
```
Verify what's left:
```bash
uv run python keychain/verify_keys.py
```
