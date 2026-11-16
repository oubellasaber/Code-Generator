# Frontend Review Fixes — Integration Report

This document records the fixes applied after reviewing the frontend redesign
branch (`feature/frontend-redesign`, commit `b17ddc0`), together with the small
backend addition they required. The frontend commit was cherry-picked onto the
backend hardening work, so both sides are tested together on one branch.

- **Branch**: `feature/frontend-fixes`
- **Base**: `feature/backend-hardening` + frontend commit `b17ddc0` (`39dfc43`)
- **Scope**: `frontend/src`, `frontend/public`, one optional `/generate` field
- **API compatibility**: response shapes unchanged; new input field is opt-in

---

## 1. Before vs. After

| Area | Before | After |
| :--- | :--- | :--- |
| Register validation | 6-character password, no username check | 8-character minimum, username `3-50` chars (`[A-Za-z0-9_.-]`) matching the backend |
| API errors | FastAPI `422` rendered as `[object Object]` / blank | `detail[]` messages flattened into a readable sentence |
| Language selectors | Intent tab reused the generation language state | Generation (`python`/`java`) and intent (`fr`/`en`) are independent states |
| Stop button | Only aborted generation; errors shown on tab switch | Shared abort controller for Generate, Intent and Analyze; silent cancel on tab change |
| Tab switching | Cleared the user's prompt and left requests running | Keeps the prompt, aborts stale requests silently, resets only results |
| Clear / Logout | Partial reset, `showMission2` survived logout | Input, results, history, language and mission state fully reset |
| Regenerate | Returned the cached response | Sends `force: true`, calls the LLM again |
| History | Legacy languages broke the selector and download | Languages normalized, non-supported values fall back to Python, extensions mapped |
| PDF upload | Worker fell back to the UI thread, document never released | Worker served from `public/pdf.worker.min.js`, `pdf.destroy()` in `finally`, 4 000-char cap |
| Validation page | Python-only, anonymous requests, fake `temp-code-id` | Python/Java selector, JWT when available, real `code_id`, real annotations |
| Validation results | Raw JSON errors, stale correction kept after re-validation | Readable errors, corrections cleared on each new validation, model name shown |
| Downloads | `revokeObjectURL` raced the click | Revoked after a short delay |
| Accessibility | Animations ignored reduced-motion preference | `prefers-reduced-motion` disables pulses/skeletons; annotation hover highlight |

---

## 2. State and request handling (`frontend/src/App.js`)

### 2.1 Language split

`language` drives code generation (`python`, `java`) while `intentLanguage`
drives `/analyze` (`fr`, `en`). Before, the intent picker wrote into the
generation state, so choosing “English” in the intent tab sent
`language="en"` to the generator.

### 2.2 Shared cancellation

A single `AbortController` ref is used by generation and analysis:

- `abortActiveRequest(true)` → silent abort, used by tab changes and Clear.
- `abortActiveRequest(false)` → user abort, shows “Generation/Analysis stopped.”
- `runSection` in Analyze checks the signal between sections, so stopping ends
  the remaining queued requests instead of firing them.

### 2.3 Reset behaviour

- **Tab switch**: prompt preserved, results cleared, stale request aborted.
- **Clear**: aborts silently, clears results **and** input.
- **Logout**: aborts, clears token, input, results, history, `showMission2`,
  languages, and returns to the Generate tab.

### 2.4 Errors and limits

`getErrorMessage` flattens Pydantic/FastAPI `detail` arrays and strings.
Client-side limits match the backend (`4000` prompt chars, `20000` code chars)
so oversized input fails fast with an actionable message instead of a `422`.

### 2.5 Regeneration

`generateCode(force)` posts `{text, language, force}`. The Generate button sends
`false`; Regenerate sends `true`, which the backend uses to skip the history
cache. See section 4.

### 2.6 PDF upload

`pdfjs-dist` is still lazy-loaded, but the worker is now a static asset in
`frontend/public/`, avoiding the slow main-thread fallback. The document is
destroyed in `finally`, and extracted text is rejected above the backend limit
with a message that states the actual size.

### 2.7 History and downloads

History entries are lowercased and validated before touching the selector;
legacy languages still download with a sensible extension (`js`, `cpp`, `cs`, …).
Object URLs are revoked after the download starts.

---

## 3. Validation page (`frontend/src/feedbackSystem.jsx`)

- Accepts a `token` prop and adds `Authorization: Bearer …` to validate,
  correct and feedback requests.
- Language selector for **Python** and **Java**; changing it clears annotations,
  results, corrections and status messages.
- Successful validation fills the annotation list with type icon, severity
  border, line number and message; hovering an annotation highlights the
  corresponding code line and vice versa.
- Corrections are cleared on every new validation, so old fixes can no longer
  be applied to new code.
- Feedback uses a real `code_id` generated with the validation, no longer a
  hardcoded `temp-code-id`.
- Errors are parsed from `detail` (array or string) with a status-code fallback.
- “Corrections appliquées” now reports the model that actually produced the fix
  instead of a stale CodeT5 label.

---

## 4. Backend addition: `force` on `/generate`

`POST /generate` now accepts an optional boolean:

```json
{ "text": "add two numbers", "language": "python", "force": true }
```

- `force` defaults to `false`, so existing clients and tests are unaffected.
- When `true`, the route skips `history_repo.find_existing` and calls the
  provider again.
- Regression test: `test_generate_force_bypasses_cache` asserts the provider is
  called twice while the response contract stays the same.

---

## 5. Verification

| Check | Result |
| :--- | :--- |
| `pytest` | **39 passed** |
| `ruff check .` | clean |
| `npm run build` | compiled successfully, **0 warnings** |
| `GET /health` | 200, database reachable |
| `POST /generate` (new prompt) | 200 in ~4.9 s |
| `POST /generate` (same prompt) | 200 in ~16 ms, identical payload (cache hit) |
| `POST /generate` (`force: true`) | 200 in ~1.1 s, provider called again |
| `POST /api/feedback/validate` (Java, JWT) | 200, language `java` |
| `POST /api/feedback/validate` (broken Python) | `valid: false`, line-accurate annotations |

The end-to-end checks were run against a live backend on `:8000` and the CRA
dev server on `:3000` using the demo account.

---

## 6. Known limitations

- `npm test` fails before rendering because Jest cannot transform axios's ESM
  entry. This is pre-existing and unrelated to these changes; the production
  build is clean.
- Java validation performs delimiter and style checks (documented in
  `services/validation.py`), not a full `javac` parse, so a missing semicolon is
  not reported. Python uses the real AST.
- The rate limiter remains in-process; see `docs/IMPROVEMENTS.md` §9.

---

## 7. Merging the frontend redesign

The teammate's redesign (`c61e31e`, "frontend: complete modern UI/UX redesign")
was merged after the fixes above. It introduces the lucide icon set, a two-pane
workspace, the `VSCodeBlock` syntax-highlighted viewer and a history drawer.

Because the redesign was built on the pre-fix frontend, every fix was re-applied
on top of it rather than resolved hunk by hunk:

- all request, state, cancellation and validation logic from §2–§4;
- the PDF worker, size cap and download changes;
- the validation language selector, JWT headers, annotation list and `code_id`;
- the annotation styles appended to the redesign's stylesheet, plus a
  `prefers-reduced-motion` block covering its animations.

The merged tree builds with **zero ESLint warnings** and the live checks from §5
were re-run successfully (cache hit in ~9 ms, forced regeneration, Java
validation and feedback submission with a JWT).
