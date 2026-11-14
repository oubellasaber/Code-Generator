# Live Demo Script (≈8 minutes)

This script walks through the backend improvements in an order that minimises
waiting and avoids locking yourself out with rate limits before the end.

## 0. Preparation (before the presentation)

```powershell
# 1. MySQL running, backend/.env filled with DB_* and NVIDIA_API_KEY
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn main:app --host 0.0.0.0 --port 8000
```

Open a second terminal for the demo commands. Keep Swagger UI open:

- API docs: <http://localhost:8000/docs>
- Health: <http://localhost:8000/health>

**Fallback plan**: if the NVIDIA API is unavailable or slow, all validation and
persistence demos still work; `/analyze` automatically uses its keyword
fallback, and `/generate` returns a clean `502` instead of hanging. Mention the
safe-error handling and continue with the rest of the script.

---

## 1. Health and configuration (30 s)

```powershell
Invoke-RestMethod http://localhost:8000/health | ConvertTo-Json
```

Expected: `status=ok`, `database=true`, `provider=nvidia`, `environment=development`.

> Talking point: settings come from one validated `Settings` object. In
> production, a missing or short `SECRET_KEY` stops the process at startup.

---

## 2. Explainable code validation (90 s)

Bad code:

```powershell
$bad = @{
  code = "def login(password):`n    password = 'supersecret'`n    return eval(password)"
  language = "python"
} | ConvertTo-Json

Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/feedback/validate `
  -ContentType "application/json" -Body $bad | ConvertTo-Json -Depth 6
```

Show:
- `annotations[]` with line numbers and severities (hardcoded secret, `eval`);
- `quality_score` derived from documented penalties;
- `model = "static-analysis"`.

Broken code (syntax error):

```powershell
$broken = @{ code = "def add(a, b)`n    return a + b"; language = "python" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/feedback/validate `
  -ContentType "application/json" -Body $broken | ConvertTo-Json -Depth 5
```

Expected: `valid=false`, `quality_score=0`, a `critical` syntax annotation.

> Talking point: the old score came from CodeBERT embedding variance — not
> explainable. The new static analysis takes **~0.13 ms** per request.

---

## 3. Persistence survives a restart (2 min)

Submit feedback:

```powershell
$fb = @{
  code_id = "demo-001"
  type = "positive"
  comment = "submitted during the live demo"
  rating = 5
} | ConvertTo-Json

Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/feedback/feedback `
  -ContentType "application/json" -Body $fb | ConvertTo-Json
```

Read it back:

```powershell
Invoke-RestMethod http://localhost:8000/api/feedback/feedbacks/demo-001 | ConvertTo-Json -Depth 4
```

Now **stop the server** (`Ctrl+C`), start it again with the same command, and
re-run the read request.

Expected: the feedback is still returned — it is stored in the MySQL
`feedbacks` table, not in a Python list.

> Optional proof in MySQL:
> `SELECT id, code_id, type, rating, user_id FROM codehistory.feedbacks;`
> (replace with your database name, `codehistory` by default).

---

## 4. Authentication and generation (2–3 min)

Register and log in (username must be unique):

```powershell
$user = "demo_" + (Get-Random -Maximum 9999)
$pass = "SecurePass123"

Invoke-RestMethod -Method Post -Uri http://localhost:8000/register `
  -ContentType "application/json" `
  -Body (@{ username = $user; email = "$user@example.com"; password = $pass } | ConvertTo-Json) |
  ConvertTo-Json

$login = Invoke-RestMethod -Method Post -Uri http://localhost:8000/login `
  -Body @{ username = $user; password = $pass }
$headers = @{ Authorization = "Bearer $($login.access_token)" }
```

Show that generation is protected:

```powershell
try {
  Invoke-RestMethod -Method Post -Uri http://localhost:8000/generate `
    -ContentType "application/json" `
    -Body (@{ text = "reverse a string"; language = "python" } | ConvertTo-Json)
} catch { [int]$_.Exception.Response.StatusCode }   # 401
```

Generate with the token (NVIDIA call, ~5 s):

```powershell
$gen = @{ text = "Write a Python function that reverses a string"; language = "python" } | ConvertTo-Json
$first = Measure-Command {
  $r1 = Invoke-RestMethod -Method Post -Uri http://localhost:8000/generate `
    -Headers $headers -ContentType "application/json" -Body $gen
}
$r1 | ConvertTo-Json
"first call: $([math]::Round($first.TotalSeconds, 2)) s"
```

Call it again with the same prompt:

```powershell
$second = Measure-Command {
  $r2 = Invoke-RestMethod -Method Post -Uri http://localhost:8000/generate `
    -Headers $headers -ContentType "application/json" -Body $gen
}
"second call (cached): $([math]::Round($second.TotalSeconds, 3)) s"
```

Show history:

```powershell
Invoke-RestMethod http://localhost:8000/history -Headers $headers | ConvertTo-Json -Depth 3
```

---

## 5. Intent analysis with fallback (45 s)

```powershell
$body = @{ text = "Please explain this function to a beginner"; language = "en" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://localhost:8000/analyze `
  -Headers $headers -ContentType "application/json" -Body $body | ConvertTo-Json
```

Expected: `intent=[{label: "explain code", score: ~0.9}]`.

> Talking point: the response shape is identical to the old hardcoded version,
> but the score is now a real model confidence. If the provider fails, the same
> endpoint returns the keyword result (`score=0.65`) instead of a 5xx.

---

## 6. Quality gates (1 min)

```powershell
# From backend/
pytest
ruff check .
```

Expected: `38 passed`, then `All checks passed!`.

Show `.github/workflows/backend-ci.yml`: the same two commands run on Python
3.10, 3.11 and 3.12 for every push and pull request.

---

## 7. Rate limiting (last, 30 s)

Do this **after** you no longer need to log in, because the client IP is blocked
for one minute:

```powershell
1..11 | ForEach-Object {
  try {
    Invoke-RestMethod -Method Post -Uri http://localhost:8000/login `
      -Body @{ username = "nobody"; password = "wrong" }
  } catch {
    [int]$_.Exception.Response.StatusCode
  }
}
```

Expected: repeated `401` responses, then `429` once the 10-per-minute budget
is exhausted. Earlier logins in the demo count towards this budget, so the
limit may trigger before the eleventh request.

---

## 8. Closing summary

| Improvement | Number |
| :--- | :--- |
| Automated tests | 0 → 38 |
| Lint | none → ruff clean |
| `main.py` | 296 → 142 lines |
| Validation latency | ~0.13 ms (static mode) |
| Feedback durability | memory → MySQL (survives restart) |
| CI | none → 3 Python versions |

Full details: [`docs/IMPROVEMENTS.md`](IMPROVEMENTS.md).

---

## Anticipated questions

**Why not keep CodeBERT?**
It was an unexplained proxy metric and pulled in torch/transformers. It remains
available with `VALIDATION_MODE=codebert` for comparison, but static analysis is
explainable, deterministic and ~1000× faster to run.

**Why are some endpoints still callable without a token?**
The current frontend calls them anonymously. `REQUIRE_AUTH_FOR_TOOLS=True` turns
on strict auth without any code change; the endpoints already accept and record
the JWT when present.

**Is the rate limiter production-ready?**
It is correct for a single process. For multiple workers, swap the in-memory
store for Redis; the dependency interface does not change.

**Did you change the API contract?**
No. All frontend-facing response shapes are preserved; tests assert them.

**How is SQL injection prevented?**
All access goes through SQLAlchemy queries and bound parameters; there is no
string-built SQL except fixed `SELECT 1` health probes.
