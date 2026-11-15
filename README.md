# 🤖 AI Code Assistant (CodeGen Project)

[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-19-61DAFB.svg?logo=react&logoColor=black)](https://react.dev)
[![MySQL](https://img.shields.io/badge/MySQL-8.0+-4479A1.svg?logo=mysql&logoColor=white)](https://www.mysql.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

A full-stack, AI-powered coding platform for developers and students. It features automated code generation, smart caching, multi-level code explanation, automated unit test writing, code quality validation, and real-time bug fixing.

---

## 📑 Table of Contents
1. [Architecture & LLM Strategy Pattern](#-architecture--llm-strategy-pattern)
2. [Prerequisites](#-prerequisites)
3. [Quick Start (Local Setup)](#-quick-start-local-setup)
   - [1. Database Configuration (MySQL)](#1-database-configuration-mysql)
   - [2. Backend Setup (FastAPI)](#2-backend-setup-fastapi)
   - [3. Frontend Setup (React)](#3-frontend-setup-react)
4. [Environment Variables Reference](#-environment-variables-reference)
5. [API Endpoints & Swagger Docs](#-api-endpoints--swagger-docs)
6. [Team Contribution & Git Workflow](#-team-contribution--git-workflow)
7. [Troubleshooting & FAQ](#-troubleshooting--faq)
8. [Engineering Improvements](#-engineering-improvements)

---

## 🏛 Architecture & LLM Strategy Pattern

The application decouples business logic from AI inference using the **Provider (Strategy) Pattern** (`backend/services/llm/`):

```
backend/
├── core/
│   ├── config.py              # pydantic-settings (single source of truth for env vars)
│   ├── security.py            # bcrypt password hashing + JWT creation/validation
│   ├── ratelimit.py           # in-process sliding-window limiter (429 responses)
│   └── logging.py             # structured logs + X-Request-ID correlation
├── api/
│   └── deps.py                # get_db, current user (required/optional), LLM provider
├── routes/
│   ├── auth.py                # /register, /login, /users/me
│   ├── generate.py            # /generate, /prompts
│   ├── history.py             # /history
│   ├── analysis.py            # /analyze, /code/explain, /code/feedback, /code/tests
│   ├── feedback_routes.py     # /api/feedback/*
│   └── correction_routes.py   # /api/correction/
├── repositories/              # SQLAlchemy persistence (history, feedback, validation, analysis)
├── services/
│   ├── auth.py                # user lookup/creation
│   ├── intent.py              # deterministic keyword fallback for /analyze
│   ├── validation.py          # explainable static analysis (AST + rubric)
│   ├── codebert.py            # optional ML signal (VALIDATION_MODE=codebert)
│   └── llm/
│       ├── base.py            # Abstract Base Class (BaseLLMProvider)
│       ├── nvidia_provider.py # Cloud NIM provider + retry/backoff
│       └── factory.py         # Instantiates provider based on .env
├── tests/                     # 38 pytest tests (API, security, validation, persistence)
├── pyproject.toml             # pytest + ruff configuration
└── main.py                    # app factory, middleware, /health (142 lines)
```

* **Zero 10GB Model Bloat**: Replaces heavy local CPU model pipelines with high-speed, accurate cloud inference.
* **Instant Switching**: Change `LLM_PROVIDER=nvidia` in `.env` without modifying any endpoint code.
* **Offline-safe analysis**: `/analyze` falls back to deterministic keyword rules if the provider is unavailable.

---

## 📋 Prerequisites

Make sure you have the following installed on your machine:
* **Python**: `3.10` or higher (`3.11`+ recommended)
* **Node.js**: `v18` or higher (`v20`+ recommended) with `npm`
* **MySQL Server**: `8.0` or `8.4` (or MariaDB) running on `localhost:3306`
* *(Optional, Recommended)*: [`uv`](https://docs.astral.sh/uv/) for 10x faster Python virtual environments.

---

## 🚀 Quick Start (Local Setup)

### 1. Database Configuration (MySQL)
1. Ensure your local MySQL service is running on port `3306`.
2. Connect to MySQL and create the application database:
   ```sql
   CREATE DATABASE IF NOT EXISTS codehistory;
   ```

---

### 2. Backend Setup (FastAPI)

1. Open a terminal and navigate to `backend/`:
   ```bash
   cd backend
   ```

2. Create your `.env` configuration file from the template:
   ```bash
   # On Windows PowerShell:
   Copy-Item .env.example .env

   # On Linux/macOS:
   cp .env.example .env
   ```

3. Open `.env` and verify your credentials:
   ```env
   DB_HOST=localhost
   DB_PORT=3306
   DB_NAME=codehistory
   DB_USER=root
   DB_PASSWORD=your_mysql_password_here

   LLM_PROVIDER=nvidia
   NVIDIA_API_KEY=your_nvidia_api_key_here
   NVIDIA_MODEL=poolside/laguna-xs-2.1
   ```

4. Create and activate a virtual environment:
   ```bash
   # Using standard venv:
   python -m venv .venv

   # Activate on Windows (PowerShell):
   .\.venv\Scripts\Activate.ps1
   # Activate on Linux/macOS:
   source .venv/bin/activate

   # Install dependencies:
   pip install -r requirements.txt
   ```
   *(Alternative using `uv` for 2-second install)*:
   ```bash
   uv venv .venv
   uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt
   ```

5. Initialize the database tables (optional — the API also creates them on startup when `AUTO_CREATE_TABLES=True`):
   ```bash
   python create_tables.py
   ```
   *You should see checkmarks for `users`, `code_history`, `analyses`, `code_validations` and `feedbacks`.*

6. Start the FastAPI backend server:
   ```bash
   uvicorn main:app --host 0.0.0.0 --port 8000 --reload
   ```
   *Backend is now live at **http://localhost:8000**.*

---

### 3. Frontend Setup (React)

1. Open a new terminal and navigate to `frontend/`:
   ```bash
   cd frontend
   ```

2. Install dependencies:
   ```bash
   npm install --legacy-peer-deps
   ```

3. Launch the development server:
   ```bash
   npm start
   ```
   *Frontend is now live at **http://localhost:3000**.*

---

## ⚙️ Environment Variables Reference

| Variable | Default Value | Description |
| :--- | :--- | :--- |
| `APP_ENV` | `development` | `development` \| `testing` \| `production` (production rejects weak secrets) |
| `APP_VERSION` | `2.0.0` | Version reported by `/health` and OpenAPI |
| `DB_HOST` | `localhost` | MySQL server host |
| `DB_PORT` | `3306` | MySQL server port |
| `DB_NAME` | `codehistory` | Target database name |
| `DB_USER` | `root` | Database username |
| `DB_PASSWORD` | *(empty)* | Database password |
| `DATABASE_URL` | *(empty)* | Optional full SQLAlchemy URL (overrides `DB_*`) |
| `DB_ECHO` | `False` | Log every SQL statement (keep `False` in production) |
| `SECRET_KEY` | *(required)* | JWT signing key — generate with `python -c "import secrets; print(secrets.token_urlsafe(32))"` |
| `ALGORITHM` | `HS256` | JWT algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | Token lifetime |
| `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated allowed frontend origins |
| `RATE_LIMIT_ENABLED` | `True` | Enable the in-process rate limiter |
| `REQUIRE_AUTH_FOR_TOOLS` | `False` | Require JWT on feedback/correction endpoints |
| `MAX_PROMPT_CHARS` | `4000` | Maximum prompt length accepted |
| `MAX_CODE_CHARS` | `20000` | Maximum code snippet length accepted |
| `VALIDATION_MODE` | `static` | `static` (fast AST rubric) \| `codebert` (optional ML signal) |
| `AUTO_CREATE_TABLES` | `True` | Create missing tables on startup (set `False` when migrations are managed) |
| `LLM_PROVIDER`| `nvidia` | Active AI provider (`nvidia` \| `ollama`) |
| `NVIDIA_API_KEY`| `nvapi-...` | Free API key from [NVIDIA Build / NIM](https://build.nvidia.com) |
| `NVIDIA_MODEL` | `poolside/laguna-xs-2.1`| Fast code model enabled for the demo account |
| `NVIDIA_FALLBACK_MODELS` | `poolside/laguna-xs-2.1` | Comma-separated fallback models (must be enabled for your API key) |
| `NVIDIA_TIMEOUT_SECONDS` | `25` | Per-request timeout |

---

## 📡 API Endpoints & Swagger Docs

Once the backend is running, open the interactive Swagger UI at:
👉 **[http://localhost:8000/docs](http://localhost:8000/docs)**

| Method | Endpoint | Description | Auth Required? |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | Service and database health probe | ❌ No |
| `POST` | `/register` | Register a new user | ❌ No |
| `POST` | `/login` | Authenticate & retrieve JWT Bearer token | ❌ No |
| `GET` | `/users/me` | Retrieve profile of authenticated user | ✅ Yes |
| `GET` | `/prompts` | Example prompts for the UI | ❌ No |
| `POST` | `/generate` | Generate code from natural language prompt | ✅ Yes |
| `GET` | `/history` | Fetch previous generation history | ✅ Yes |
| `POST` | `/analyze` | Classify intent (LLM + keyword fallback) | ✅ Yes |
| `POST` | `/code/explain` | Explain code snippet (beginner/expert) | ✅ Yes |
| `POST` | `/code/feedback`| Detailed code review & best practice tips | ✅ Yes |
| `POST` | `/code/tests` | Generate unit test cases for code snippet | ✅ Yes |
| `POST` | `/api/feedback/validate` | Explainable static quality audit | ⚠️ Optional |
| `POST` | `/api/feedback/feedback` | Submit user feedback (persisted in MySQL) | ⚠️ Optional |
| `GET` | `/api/feedback/feedbacks/{code_id}` | List persisted feedback for a snippet | ❌ No |
| `POST` | `/api/correction/` | Automated bug detection & code repair | ⚠️ Optional |

*⚠️ Optional* means the endpoint works anonymously for frontend compatibility, but accepts a JWT and records `user_id` when present. Set `REQUIRE_AUTH_FOR_TOOLS=True` to require a token everywhere.

`POST /generate` accepts `{"text": "...", "language": "python" | "java", "force": false}`. Identical prompts are served from history by default; the UI's **Regenerate** button sends `"force": true` to call the LLM again.

---

## 🧪 Testing & Code Quality

```bash
cd backend

# Install developer tools (pytest + ruff)
pip install -r requirements-dev.txt

# Run the test suite (SQLite in a temp file, no MySQL required)
pytest

# Lint
ruff check .
```

The suite covers authentication, JWT handling, rate limiting, input validation, intent fallback, static code analysis, generation caching and database persistence (including a simulated restart). CI runs both commands on Python 3.10, 3.11 and 3.12 via [`.github/workflows/backend-ci.yml`](.github/workflows/backend-ci.yml).

See [`docs/IMPROVEMENTS.md`](docs/IMPROVEMENTS.md) for the before/after backend report, [`docs/FRONTEND_FIXES.md`](docs/FRONTEND_FIXES.md) for the frontend review fixes and [`docs/DEMO.md`](docs/DEMO.md) for the live presentation script.

---

## 👥 Team Contribution & Git Workflow

To maintain a clean codebase and avoid merge conflicts, this repository enforces **Branch Protection on `main`**:

> ⚠️ **Direct pushes and force-pushes (`--force`) to `main` are blocked.**

### Standard Workflow for Contributors:
1. **Pull latest `main`**:
   ```bash
   git checkout main
   git pull origin main
   ```
2. **Create a dedicated feature branch**:
   ```bash
   git checkout -b feature/your-feature-name
   ```
3. **Commit your changes**:
   ```bash
   git add .
   git commit -m "feat(module): descriptive message"
   ```
4. **Push your branch to GitHub**:
   ```bash
   git push origin feature/your-feature-name
   ```
5. **Open a Pull Request (PR)**:
   - Navigate to the repository on GitHub.
   - Open a PR against `main`.
   - Request review from your teammates before merging.

---

## ❓ Troubleshooting & FAQ

### 1. `Can't connect to MySQL server on 'localhost'`
* Ensure your MySQL service is running:
  - On Windows: Check `services.msc` and start **MySQL** (or **MySQL84**).
  - On Linux: `sudo systemctl start mysql`
* Ensure `DB_PASSWORD` in `backend/.env` matches your root password.

### 2. Frontend says `Network Error` or fails to authenticate
* Make sure the FastAPI backend is running on port `8000`.
* Check `frontend/src/App.js` to confirm `API_URL` points to `http://localhost:8000`.

### 3. Rate Limit / 429 Error from NVIDIA
* The backend includes built-in exponential backoff.
* Use a model that is enabled for your NVIDIA account. The demo default is `poolside/laguna-xs-2.1`; other catalog models may return `404 Function ... not found for account` or hang if they are not provisioned for your key.
* If a model feels slow, raise `NVIDIA_TIMEOUT_SECONDS` (default `25`) or add a working model to `NVIDIA_FALLBACK_MODELS`.

---

## 📈 Engineering Improvements

The backend was hardened for the second-year presentation. Highlights:

| Area | Improvement |
| :--- | :--- |
| **Security** | Validated settings, production fail-fast on weak `SECRET_KEY`, bcrypt 72-byte guard, JWT issuer/expiry checks, CORS allowlist, per-IP rate limits, capped inputs |
| **Persistence** | Feedback, validations and analyses are stored in MySQL instead of process memory (they survive restarts) |
| **Analyzer** | `/analyze` uses the LLM classifier with a deterministic keyword fallback; replacement quality score is now explainable static analysis instead of embedding-variance |
| **Architecture** | `main.py` reduced to an app factory; endpoints split by domain; repository layer isolates SQL |
| **Reliability** | Retry/backoff and model fallback for NVIDIA, generic 500 responses with request IDs, `/health` probe |
| **Quality gates** | 39 pytest tests, ruff lint clean, GitHub Actions matrix (Python 3.10–3.12) |

Full report: [`docs/IMPROVEMENTS.md`](docs/IMPROVEMENTS.md) · Frontend fixes: [`docs/FRONTEND_FIXES.md`](docs/FRONTEND_FIXES.md) · Demo script: [`docs/DEMO.md`](docs/DEMO.md)
