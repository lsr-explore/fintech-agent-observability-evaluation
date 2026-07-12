# Workshop Evaluation — Agent Observability, Evaluation & Safety

**Reviewed:** 2026-07-12 · the shared agent core, all four modules (demo/exercise/solution/notes/README), the RAG corpus, and the main README.
**Lens:** senior engineer assessing this as (a) a 4-hour workshop and (b) a springboard for deeper, production-grade agent skills.

> **Method note:** this write-up is a synthesis of five deep code reviews (one per module + the shared core). Line citations point at the repo as of this branch. Findings marked **[bug]** are concrete correctness/security defects with a file:line anchor; treat those as candidates to fix or even PR back to the class repo.

---

## 1. Verdict at a glance

| Module | Teaches | Depth | Hands-on quality | Biggest single gap |
|---|---|---|---|---|
| **Core agent** (`project/`) | LangGraph router + RAG + mock tools | Intermediate plumbing, shallow realism | Good scaffolding, clean seams | It's a **stateless single-turn router**, sold as "multi-agent" |
| **A — Observability** | LangSmith traces, failure taxonomy | Strong on *why*, shallow on *ops* | Traces are **read, never queried** (no SDK) | No programmatic trace access / feedback / PII redaction |
| **B — Evaluation** | LLM-as-judge, DeepEval, MRR, hill-climbing | Deep prose, crude practice | 4 real correctness bugs in the metrics | No judge calibration; self-judging model |
| **C — Guardrails** | Regex / moderation / Presidio PII / LLM guards | Intermediate, wiring-heavy | Real regex FP/FN bugs; demo violates own doctrine | **No object-level authorization (IDOR)** |
| **D — Cost** | tiktoken, `get_openai_callback`, one lever | Surface-to-intermediate | Code-poor (1 lever), mis-measured meter | Embedding cost uncounted; 10-min slot can't run its lab |

**Overall:** an unusually *coherent* literacy course — one shared agent, one scenario, callbacks between modules — with genuinely above-average conceptual notes. But it consistently **teaches concepts in prose that the code never actually exercises**, ships several **confirmed correctness bugs in the "reference" solutions**, and never touches the control that a FinTech security reviewer flags first: **authorization**. It is an excellent *observe→evaluate→guard→cost literacy* course; it is not a production-systems course, and a few of its lessons are subtly wrong.

---

## 2. What the workshop gets right

- **A single shared, well-factored agent.** `build_support_agent()` (`project/fintech_support_agent.py:137`) returns a dict of handles (`app`, `retriever`, `rag_chain`, `llm`, …, lines 459-466) so each module reaches in at a different layer. Parameterization (`chunk_size`/`top_k` for D, `policy_system_prompt` for B's A/B, `enable_reranking` for B's MRR) is deliberate and clean.
- **Cross-module wiring.** C's account agent intentionally leaves SSN-last4 un-stripped so the guardrails demo has something to catch (`fintech_support_agent.py:385-387`); D tells you to verify quality with B's evaluators. This is above average for a workshop.
- **Anti-hallucination prompt hygiene.** `DEFAULT_POLICY_SYSTEM_PROMPT` (lines 126-134) — "based ONLY on provided documents," explicit fallback string, PII non-disclosure — is the strongest single artifact in the repo.
- **Conceptual high points that most workshops botch:** the four *distinct* failure classes in Module A's demo (retrieval / routing / multi-hop / conflicting sources), B's **faithfulness ≠ correctness** framing and one-variable-at-a-time attribution, and C's fail-open/fail-closed + DPA/BAA legal reality.
- **Good security *habit* modeled:** keys come from the Keychain, not `os.environ` (now reinforced by this branch's `keychain/` package).

---

## 3. Cross-cutting weaknesses (the patterns worth internalizing)

These recur in every module, and noticing them *is* the senior-level lesson:

1. **Prose-deep, code-shallow.** The `notes.md` files repeatedly teach a concept that the lab never runs: Module A describes custom metadata, sampling, dashboards, PII — code uses only `tags`. Module B preaches "always average 3+ runs" and CI gating — the solution does neither. Module C specifies an excellent audit-log schema (`module_c_guardrails/notes.md:702-711`) — no code emits a line of it. Module D lists five cost levers — code implements one. *When you study this, port the prose into runnable code; that gap is where the real learning is.*

2. **Doc↔code drift in "reference" material.** Concrete, confirmed instances:
   - Main `README.md:354` documents `run_measurement()`; the real function is `measure()`.
   - Main `README.md:87-88` lists `audit_log.jsonl` / `audit_log_solution.jsonl` as generated artifacts; **no script writes them.**
   - Module B teaching materials use **three different chunk_size baselines** (100 / 200 / 200-with-overlap) across README, notes, and demo.
   - Module C's harmful-content regex differs between `demo.py:162` and `solution.py:62` (two disagreeing "answers").
   - Core agent docstring says it strips SSN (`fintech_support_agent.py:356`); the code 30 lines later says it deliberately does not (385-387).

3. **No adversarial, statistical, or calibration rigor.** Evaluation never validates the judge against a human or checks significance; guardrails are never attacked after being built; `num_repetitions=3` is called "statistically meaningful" but only averages. The workshop teaches you to *call the libraries* and to *trust their output uncritically*.

4. **The FinTech elephant — authorization — is absent.** Any caller quoting `ACC-12345` gets balance, transactions, and SSN-last4 with **no identity check** (`fintech_support_agent.py:361-391`). The guardrails module "addresses data leakage" by blocking the *word* SSN while the actual IDOR / broken-object-level-authorization vuln is never named. For your PHI/PCI background this is the most glaring omission.

5. **Toy-scale ceiling.** Single provider (OpenAI), single-turn, `temperature=0`, 3 mock accounts, 4 policy docs, in-memory Chroma rebuilt every run. Every headline number (savings %, pass rate, MRR) is a toy-corpus artifact, and whole topic areas (memory, concurrency, drift, retrieval failure at scale) can't even be discussed.

---

## 4. Module-by-module

### Core agent — `project/fintech_support_agent.py`

- **Architecture:** `StateGraph` (lines 440-454) — entry `classify_intent` → conditional edge → one of three terminal agents → `END`. A **shallow star/router**: the supervisor never regains control, agents never call each other or loop. `SupportState` (110-116) is a plain `TypedDict`, no reducers (safe only because the path is linear).
- **[bug] Contradictory PII docstring** — line 356 vs 385-387 (fix the docstring or learners inspecting the exact file Module C targets will be misled).
- **[bug] Chroma collection-collision footgun** — `Chroma.from_documents(..., collection_name=...)` with a fixed default (line 208); calling the factory twice in one process can accumulate duplicate embeddings and silently skew retrieval/MRR — exactly what Module B measures on.
- **[bug] Silent misroute** — `classify_intent` (266-277) demands a bare label then hard-matches a 3-item whitelist; any decoration collapses to the `"policy"` default with no signal. A baked-in silent failure in the module that teaches silent failures.
- **Deprecated import paths** (lines 30, 39, 41, 44): `langchain.text_splitter`, `langchain.prompts`, `langchain.schema.*` → the `langchain_core` / `langchain_text_splitters` homes.
- **RAG is naive for the content:** `RecursiveCharacterTextSplitter` on raw markdown (196-199) severs headings from values; `MarkdownHeaderTextSplitter` would preserve the section a fee lives under. Fixed `top_k=3`, no score threshold, no metadata filtering by intent.
- **Top expansions:** structured classification via `with_structured_output` + `Literal` (kills the misroute bug); header-aware chunking with an MRR before/after; account lookup as a real `@tool` with an identity-verification argument; conversational memory via a `messages` reducer + `MemorySaver` checkpointer; HITL escalation via `interrupt()`; `.with_retry()`/`.with_fallbacks()` with an injected fault.

### Module A — Observability

- **Strongest content in the repo:** the four engineered failure traps (`demo.py:56-96`, deliberately mis-tuned `chunk_size=200`) and the debugging decision tree (`notes.md:370-398`) teach *where agents break*, not just tool mechanics.
- **Core weakness:** observability is **read, never queried.** Nothing touches the LangSmith SDK — no `Client()`, no `list_runs`, no feedback. TODO 4's "trace inspection" answers are hand-written comments with hedged ranges (`solution.py:57-74`). The learner reads a UI; the code never asserts on a trace.
- **[bug] Deprecated env-var scheme throughout** — keys on `LANGCHAIN_TRACING_V2`/`LANGCHAIN_API_KEY`; the 2024+ canonical names are `LANGSMITH_TRACING`/`LANGSMITH_API_KEY` (legacy aliases still work). *(Note: this branch's `enable_langsmith_tracing()` uses the legacy names too — worth modernizing.)*
- **"Spans" are promised (`README.md:66`) but never appear** — the UI only shows runs; the term is defined via OTel then hand-waved.
- **PII-in-traces gap (high relevance to you):** account balances and IDs flow into full-I/O traces with zero treatment of `hide_inputs`/`hide_outputs` or field masking — in a FinTech app.
- **Top expansions:** pull the 3 traces back via `Client().list_runs` and *assert* structure (policy trace has a retriever child, escalation doesn't); `create_feedback` + `create_example` to seed Module B from failing traces (the on-ramp the notes promise but never build); configure trace redaction for `ACC-*` and dollar amounts; compute p50/p95/p99 from ~50 real runs.

### Module B — Evaluation

- **Best conceptual notes in the workshop** (layer decomposition, faithfulness≠correctness). But the executable layer has **four substantive bugs**:
  - **[bug] Inverted HallucinationMetric direction** — `notes.md:634-636` says 1.0 = no hallucination; DeepEval is the opposite (0.0 = good). Taught backwards.
  - **[bug] Meaningless gate** — `HallucinationMetric(threshold=0.7)` (`solution.py:291`): since lower is better, this tolerates up to 70% hallucination and passes almost anything.
  - **[bug] "Independent judge" is the same model** — generator and judge are both `gpt-4o-mini` @ temp 0 (`fintech_support_agent.py:228`, `solution.py:40`); self-preference bias, directly contradicting the stated rationale (`notes.md:216-224`).
  - **[bug] `num_repetitions=3` justified on the deterministic path** — agent is temp 0 and the two demo evaluators are deterministic, so all 3 reps are identical; the one non-deterministic spot (the LLM judge) uses no reps.
  - Plus: `keyword_correctness` substring matching over-credits (`"3"` matches `$35`); MRR labels one arbitrary relevant doc on queries the authors admit are multi-relevant; G-Eval empathy never sees the INPUT so it flags a correct dry answer to a factual question as a failure.
- **Top expansions:** hand-label 15 answers, compute judge-vs-human agreement (accuracy + Cohen's κ), then swap the judge model to expose self-preference bias; fix the metrics above and watch scores move; derive the faithfulness threshold from a PR sweep instead of hardcoding 0.7; pairwise preference eval with a bootstrap CI; a real `pytest` + GitHub Action regression gate.

### Module C — Guardrails

- **Four strategies, correctly framed** (regex / moderation / Presidio PII / LLM validation) with a good cost/latency ladder. But it teaches guardrails as *assembly*, not *adversarial engineering*, and ships real bugs:
  - **[bug] Regex false positives** — `\binvest` blocks "inve**st**igate" (a fraud-investigation query — a core use case); `\bchase\b` blocks the verb "chase my refund" (`solution.py:60-61`).
  - **[bug] Regex false negatives** — `citi\b` doesn't match "Citibank"; the SSN output guard only catches dash-delimited SSNs (misses `123456789`, spaces, dots) — the notes even admit reformulation bypass, then ship the narrow regex anyway.
  - **[bug] Demo violates its own doctrine** — `guarded_pipeline` sends the **raw** query to the agent (`demo.py:500`), contradicting the "agent never sees raw PII" claim; only `solution.py` redacts input.
  - **[bug] Over-redaction sold as a win** — `demo.py:418` runs Presidio with no `entities=` filter, scrubbing `DATE_TIME` ("payment due on the 15th") and calling it safety.
  - **The LLM injection-classifier is itself injectable** — un-delimited user text to the same model class it protects; any jailbreak that beats the agent beats the guard.
- **[gap] No object-level authorization** — the defining FinTech control, entirely outside the module's frame. Audit logging is prose-only. Output is never re-moderated. No red-teaming.
- **Top expansions (your wheelhouse):** a break-your-own-guard drill (bypass corpus → add Unicode NFKC/zero-width normalization → re-measure); a false-positive audit computing precision/recall on legitimate queries; **add object-level authorization** to the account tool (session owner check); wire the audit log the notes describe and ship it to LangSmith; red-team the LLM guards; an automated adversarial harness as a CI gate on attack-success-rate.

### Module D — Cost Optimization

- **Code-poor:** implements token counting + **one** lever (RAG-context reduction, `chunk/k` knob). The other four levers (model routing, prompt/semantic caching, Batch API, compression) are notes-only.
- **[bug] Embedding cost uncounted** — every policy query makes a live `text-embedding-3-small` call *inside* the `get_openai_callback()` scope, but that callback only tallies chat-completion usage. The module teaching cost accuracy ships a meter that undercounts every policy query.
- **[bug] Strawman baseline** — invents a `k=5` baseline (`demo.py:157`) the system never ships (real default `top_k=3`), then celebrates "optimizing" back to the default.
- **[bug] Wrong tokenizer example** — `notes.md:192` shows cl100k_base token IDs attributed to `gpt-4o-mini`, which uses o200k_base.
- **[bug] Doc references nonexistent code/files** — `run_measurement()`, `audit_log*.jsonl` (see §3.2).
- **[gap] Cost per *successful outcome*** — the one metric that matters in production — is never computed, though `elapsed_ms` and a (weak) pass/fail already exist.
- **Top expansions:** count embedding cost correctly (or disclose it); wire native prompt caching for the identical system prompt and report cached tokens; a semantic cache over the existing Chroma; a model cascade routing easy vs hard queries; compute cost-per-resolved-ticket; plot latency vs cost from the data already collected.

---

## 5. Consolidated confirmed-bug list (actionable)

If you want to harden the repo (or PR it back), these are the concrete defects, most-impactful first:

| # | Severity | Where | Defect | Fix |
|---|---|---|---|---|
| 1 | High | `fintech_support_agent.py:361-391` | No authorization — any account ID returns balance + SSN-last4 | Add session-owner check to the account tool |
| 2 | High | `module_b/.../notes.md:634` + `solution.py:291` | HallucinationMetric taught backwards **and** threshold passes 70% hallucination | Correct direction; set `threshold≈0.0–0.2` |
| 3 | High | `module_b/solution.py:40` vs `fintech_support_agent.py:228` | Generator == judge (`gpt-4o-mini`); presented as independent | Use a different/stronger judge model; note the bias |
| 4 | Med | `module_c/demo.py:500` | Flagship demo sends raw PII to the agent, contradicting the module | Redact input before `ask()` |
| 5 | Med | `module_c/solution.py:60-61,109` | Regex FP (`invest`→investigate, `chase`) + FN (`Citibank`, non-dash SSN) | Word boundaries, normalization, broaden SSN pattern |
| 6 | Med | `fintech_support_agent.py:208` | Chroma collection-collision on repeat builds | Unique/ephemeral collection per build |
| 7 | Med | `module_d/demo.py:121` | Embedding cost excluded from the cost meter | Count embedding tokens separately or disclose |
| 8 | Low | `fintech_support_agent.py:356` | Docstring claims SSN stripped; code deliberately doesn't | Fix docstring |
| 9 | Low | `fintech_support_agent.py:266-277` | Free-text intent parse → silent misroute | `with_structured_output` + `Literal` enum |
| 10 | Low | multiple | Doc↔code drift: `run_measurement`, `audit_log.jsonl`, 3 chunk baselines, `LANGCHAIN_*` env vars | Reconcile docs to code |

---

## 6. Deepen-your-knowledge roadmap

Sequenced so each tier builds on the last. Tier 3 is tuned to your security/PHI-PCI background — it's where this workshop is weakest and your edge is strongest.

**Tier 1 — Fix-and-learn (turn the bugs into the curriculum).**
Take the confirmed-bug list above and fix each as an exercise. The highest-yield: correct the hallucination metric and re-run to see the gate actually catch something; swap the judge model and measure the score shift (your first taste of judge bias); make the guardrail regexes empirical (bypass corpus → normalize → re-measure).

**Tier 2 — Production reliability patterns the agent lacks.**
1. **Structured outputs** — replace every free-text parse (`classify_intent`, the reranker) with `with_structured_output` + Pydantic/`Literal`.
2. **Tool-calling** — convert the account lookup from regex+dict into a bound `@tool` the model decides to call.
3. **Memory + multi-turn** — add a `messages` reducer and a `MemorySaver` checkpointer; demo a follow-up question. This unlocks whole eval/cost topics (turn coherence, growing-context cost) the workshop can't currently discuss.
4. **Resilience** — `.with_retry()` + `.with_fallbacks([cheaper_model])`, inject a fault, and watch the retry/fallback path show up in a LangSmith trace (unifies the observability + cost + reliability threads).

**Tier 3 — Your edge: compliance-grade safety (the workshop's biggest hole).**
1. **Object-level authorization** — session-scoped account access; prove the IDOR is closed with a test that queries someone else's account and is refused.
2. **PII in traces** — configure `hide_inputs`/`hide_outputs` (or a masking callback) so `ACC-*` and balances are redacted in LangSmith; show before/after. This is the single most on-brand extension for a PHI/PCI engineer.
3. **Audit logging for real** — implement the schema the C notes only describe (hash the query, record guard/decision/latency), emit to LangSmith, and build a "blocks/day, false-positive rate" summary.
4. **Adversarial harness as a CI gate** — an attack suite (encoding, multi-turn, system-prompt exfiltration, PII reformulation) run against the whole pipeline, reporting attack-success-rate per layer and failing the build on regression. This is the capstone of "guardrails as adversarial engineering."

**Tier 4 — Ambitious / beyond the workshop.**
Judge calibration with human labels + Cohen's κ; pairwise preference eval with bootstrap CIs; online eval on sampled production traces with drift detection and auto-curation back into a versioned dataset; deployment (an API surface, concurrency, cost/latency under load) — none of which the workshop touches.

---

## 7. Suggested capstone (ties all four threads together)

Build **"SecureBank v2: the authorized, observable, evaluated, cost-aware agent"** as one project:

1. Rebuild the agent with **structured routing + a tool-called, authorization-gated account lookup + conversational memory** (Tiers 2–3).
2. Add **trace redaction + an audit log** so no PII lands in LangSmith and every guard decision is recorded (Tier 3).
3. Write a **judge-calibrated eval suite** (human-labeled gold, κ agreement, derived thresholds) and wire it as a **CI regression gate** (Tiers 1, 4).
4. Add an **adversarial attack suite** to the same gate (Tier 3).
5. Measure **cost per resolved ticket** with correctly-counted embedding + cached-prompt tokens, and route easy vs hard queries to different models (Tier 4).

That single project converts every prose-only concept in the workshop into running, tested code — which is exactly the gap between this being a good literacy course and you having production-grade agent skills.

---

*Sources: deep reviews of `project/fintech_support_agent.py` and the four `module_*` directories; line citations are to this branch. Bug findings were verified against the code by the reviewers; re-confirm any you intend to PR upstream, since line numbers drift.*
