# Backend Engineering Report — v2.0

This document summarises the backend overhaul completed for the second-year
presentation. It focuses on measurable engineering improvements while keeping
the existing frontend and API contracts unchanged.

- **Branch**: `feature/backend-hardening`
- **Scope**: backend only (`backend/`), no frontend changes
- **Runtime**: FastAPI + SQLAlchemy + MySQL, NVIDIA NIM as the LLM provider

> The reviewed frontend work and the fixes it needed are documented in
> [`docs/FRONTEND_FIXES.md`](FRONTEND_FIXES.md). Both sides are verified together
> on `feature/frontend-fixes`.

---

## 1. Before vs. After

| Area | Before | After | How it is verified |
| :--- | :--- | :--- | :--- |
| Automated tests | 0 | **39 tests** | `pytest` → `39 passed in ~11s` |
| Linting | none | **ruff clean** (E, F, W, I, B, UP) | `ruff check .` → `All checks passed!` |
| CI | none | GitHub Actions matrix **3.10 / 3.11 / 3.12** | `.github/workflows/backend-ci.yml` |
| `main.py` | 296-line monolith | **142 lines**, endpoints split by domain | `wc -l` equivalent |
| Feedback storage | in-memory Python list | **`feedbacks` MySQL table** | Test simulates a server restart |
| Validations / analyses | not persisted | **`code_validations` / `analyses` rows** | Tests + direct DB queries |
| Code validation | CodeBERT embedding-variance heuristic | **explainable AST + rubric** (0.13 ms avg) | `tests/test_validation.py` |
| Intent analysis | hardcoded keywords, fixed `score=0.95` | **LLM classifier + keyword fallback** | `tests/test_analysis_api.py` |
| Secrets | hardcoded JWT key in source | **env-driven with production fail-fast** | `Settings()` raises on weak prod key |
| Password limit | silently truncated at 72 bytes | **explicitly rejected (422)** | API + unit tests |
| Abuse protection | none | per-IP sliding-window limits | `tests/test_ratelimit.py` |
| Error responses | raw exceptions could leak | generic 500 + `X-Request-ID` | Global exception handler |
| CORS | `allow_origins=["*"]` with credentials | **configurable allowlist** | `CORS_ORIGINS` |
| History query | unbounded `SELECT` | ordered and capped at 200 rows | `repositories/history.py` |

---

## 2. Security hardening

### 2.1 Centralised, validated configuration

`backend/core/config.py` is now the single source of truth for every setting
(database, JWT, CORS, limits, LLM, runtime flags). It uses `pydantic-settings`,
so invalid values fail at startup instead of surfacing as runtime errors.

- In `APP_ENV=production`, a missing/placeholder `SECRET_KEY` or one shorter
  than 32 characters raises immediately.
- In development, a deterministic fallback is allowed together with a warning,
  so tokens survive server restarts during the demo.
- `DATABASE_URL` or the individual `DB_*` variables are supported; passwords are
  URL-encoded with `quote_plus` to avoid silent connection failures.

### 2.2 Password and token handling

- Passwords are hashed with **bcrypt**; inputs longer than bcrypt's 72-byte
  limit are **rejected** (`422`) instead of silently truncated.
- JWTs include `sub`, `iat`, `exp` and a fixed `iss`, and decoding verifies the
  issuer and algorithm, closing algorithm-confusion and token-replay gaps.

### 2.3 Rate limiting and input caps

`core/ratelimit.py` implements a dependency-free sliding window per client IP:

| Endpoint | Limit |
| :--- | :--- |
| `/register` | 5 / minute |
| `/login` | 10 / minute |
| `/api/feedback/validate` | 30 / minute |
| `/generate`, `/code/*` | 20 / minute |
| `/api/correction/`, feedback submission | 10 / minute |

Input sizes are enforced by Pydantic: `MAX_PROMPT_CHARS=4000`,
`MAX_CODE_CHARS=20000`. Oversized requests return `422` before reaching the LLM.

### 2.4 Safer HTTP surface

- CORS uses an explicit allowlist; wildcard mode disables credentials.
- Every request receives an `X-Request-ID`, echoed in logs and generic 500
  responses, making production debugging possible without leaking tracebacks.
- `/health` reports database reachability, provider and environment.

---

## 3. Persistence

The previous feedback endpoints wrote to a module-level list, so every restart
lost user feedback. Validation and analysis results were not stored at all.

Now a small repository layer isolates SQLAlchemy access:

```
repositories/
├── history.py      # find_existing, save, list_for_user
├── feedback.py     # create, list_for_code, count, serialize
├── validation.py   # save quality score / issue count
└── analysis.py     # save intent, confidence, source
```

Tables used: `users`, `code_history`, `analyses`, `code_validations`,
`feedbacks`.

- Feedback rows optionally reference the authenticated user (`user_id`), while
  anonymous submissions remain supported for frontend compatibility.
- `tests/test_feedback_api.py` writes feedback, creates a **new `TestClient`**
  (simulating a restart) and asserts the rows are still returned.
- Persistence failures degrade gracefully: a database error while saving a
  validation is logged but never breaks the user-facing response.

Schema bootstrap is gated by `AUTO_CREATE_TABLES`. A legacy
`code_validations` table without `user_id` is detected and recreated once.

---

## 4. Analyzer and validation

### 4.1 Intent classification

`POST /analyze` now calls `BaseLLMProvider.classify_intent()`, which asks the
model for strict JSON (`intent`, `confidence`). The provider normalises aliases
and clamps the confidence.

If the provider is down, returns invalid JSON or labels outside the four
supported intents, `services/intent.py` applies deterministic keyword rules.
The response shape is unchanged and the fallback source is stored in
`analyses.entities` (`{"source": "keyword" | "llm"}`) for observability.

### 4.2 Explainable quality scoring

The old signal was derived from the variance of CodeBERT embeddings — it was
neither explainable nor actionable. The default (`VALIDATION_MODE=static`) now
combines:

- **Python**: real `ast.parse` syntax check, mutable default arguments, missing
  docstrings, bare `except`, `eval`/`exec`, long functions, cyclomatic estimate.
- **Java / other**: delimiter balance after stripping strings and comments.
- **Common**: long lines, trailing whitespace, TODO/FIXME, `== None`,
  hardcoded secrets, tabs.

Each finding has `{line, type, severity, message}` and the score is
`10 - Σ severity penalties`, bounded to `[0, 10]`. `valid` is false on syntax
errors. The endpoint keeps its original six response fields.

Measured on the development machine (300 iterations):

```
clean:  avg=0.13 ms  p95=0.16 ms  valid=True   issues=0
broken: avg=0.05 ms  p95=0.06 ms  valid=False  issues=2
```

CodeBERT remains available through `VALIDATION_MODE=codebert`; `transformers`
and `torch` are imported lazily, so the default install stays lean.

---

## 5. Architecture

`main.py` is now an application factory with middleware, the global error
handler, router registration and `/health`. Endpoints live in `routes/`:

| Module | Responsibility |
| :--- | :--- |
| `routes/auth.py` | register, login, profile |
| `routes/generate.py` | prompts, generation + caching |
| `routes/history.py` | paginated-by-limit history |
| `routes/analysis.py` | intent, explanation, review, tests |
| `routes/feedback_routes.py` | validation and feedback persistence |
| `routes/correction_routes.py` | bug fixing |

Shared dependencies (`get_db`, `get_current_user`, optional auth, LLM provider)
are in `api/deps.py`. Dead code was removed: the duplicate `backend/database/`
package, the unused `backend/ai/` model pipeline, `backend/data/likes.json` and
`services/history.py`.

---

## 6. Reliability of LLM calls

`services/llm/nvidia_provider.py` now:

- retries `429` with `Retry-After` or capped exponential backoff + jitter;
- retries transient `5xx` responses and switches model on `404/410`;
- fails fast with an explicit message on `401/403`;
- reuses a `requests.Session`, sets timeouts and supports
  `NVIDIA_FALLBACK_MODELS`;
- raises concise `RuntimeError`s that routes translate into `502` responses.

---

## 7. Testing and CI

```
backend/tests/
├── conftest.py              # temp SQLite DB, fake LLM, auth fixture
├── test_auth_api.py         # register/login/profile/protected routes
├── test_security.py         # bcrypt + JWT edge cases
├── test_validation.py       # syntax, Java delimiters, risky patterns
├── test_intent.py           # keyword fallback
├── test_analysis_api.py     # LLM path, fallback path, persistence
├── test_generation_api.py   # caching and history
├── test_feedback_api.py     # restart persistence, anonymous vs user
├── test_correction_api.py   # corrected-code contract
└── test_ratelimit.py        # limiter unit + 429 dependency
```

The suite runs against a temporary SQLite file (`DATABASE_URL` is set in
`conftest.py` before the app is imported), so no MySQL server or API key is
needed in CI. The fake provider keeps LLM tests offline and deterministic.

CI workflow: `.github/workflows/backend-ci.yml` installs
`requirements-dev.txt`, runs `ruff check .` then `pytest` on Python 3.10–3.12.

---

## 8. Backward compatibility

| Contract | Status |
| :--- | :--- |
| `POST /analyze` → `{intent: [{label, score}], score}` | unchanged |
| `POST /api/feedback/validate` → 6 fields | unchanged |
| `POST /api/correction/` → 4 fields | unchanged |
| `POST /generate` → `generated_code`, `explanation`, `language`, `success` | unchanged; `explanation` is now an honest empty string instead of a fake preview |
| Feedback endpoints callable without a token | unchanged by default (`REQUIRE_AUTH_FOR_TOOLS=False`) |
| Frontend routes | no changes required |
| `POST /generate` input | `force` is a new optional field (default `false`); existing payloads behave exactly as before |

---

## 9. Known limitations and next steps

- The rate limiter is in-process; a multi-worker deployment should move the
  store to Redis (the dependency interface is already isolated).
- `AUTO_CREATE_TABLES=True` is convenient for the demo; production should use
  Alembic migrations and set it to `False`.
- Feedback endpoints are intentionally anonymous by default for the current
  frontend; enable `REQUIRE_AUTH_FOR_TOOLS=True` once the UI sends the JWT.
- The local CodeBERT mode is kept as an optional experiment, not a quality gate.
- The frontend follow-up is complete: `annotations[]` are rendered, the JWT is
  sent to the feedback endpoints, and Java is selectable for validation. See
  [`docs/FRONTEND_FIXES.md`](FRONTEND_FIXES.md).
