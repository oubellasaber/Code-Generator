# CodeGen Project (AI Code Assistant) - Technical Architecture & Analysis Report

## 1. Executive Summary

The **CodeGen Project** (also referred to as **AI Code Assistant**) is a full-stack, AI-powered web application designed to assist software developers and students with code generation, code analysis, quality validation, automated code correction, and unit test generation.

The project appears to have been developed collaboratively (divided into modules or "Missions" / "Parties", with collaborative team notes separating different responsibilities).

---

## 2. Tech Stack Overview

### 2.1 Backend
- **Core Framework**: [FastAPI](https://fastapi.tiangolo.com/) `0.104.1` with [Uvicorn](https://www.uvicorn.org/) `0.24.0` (ASGI server).
- **ORM & Database**: [SQLAlchemy](https://www.sqlalchemy.org/) `2.0.23` with [PyMySQL](https://github.com/PyMySQL/PyMySQL) `1.1.0` connecting to MySQL (`codehistory` database).
- **Authentication & Security**: JWT (`python-jose` `3.3.0` & `PyJWT`), Passlib `1.7.4` with Bcrypt, OAuth2 Password Bearer flow.
- **Deep Learning & Inference**:
  - `torch` `2.1.0` (configured for CPU execution).
  - `transformers` `4.36.0` (Hugging Face pipelines and pre-trained models).
  - `accelerate` `0.25.0` (disk offloading for model weights).
  - `sentencepiece` `0.1.99` and `protobuf` `3.20.3`.

### 2.2 Local AI Models Implemented
The application loads **6 distinct AI/NLP models**:
1. **`deepseek-ai/deepseek-coder-1.3b-base`**: Causal language model for code generation, using CPU execution and disk offloading in `./model_offload`.
2. **`Salesforce/codet5-base`**: Seq2Seq model used in `correction_model.py` for automated code refinement and bug fixing.
3. **`microsoft/codebert-base`**: Evaluates code representation consistency and computes an embedding variance score to assess code quality.
4. **`typeform/distilbert-base-uncased-mnli`**: Zero-shot classifier that categorizes input intent (*explain code, generate tests, give feedback, general question*).
5. **`google/flan-t5-small`**: Text2text generation for code explanations tailored to three expertise levels (*Beginner, Intermediate, Expert*) and constructive feedback.
6. **`Salesforce/codegen-350M-mono`**: Causal model for generating unit test cases and template scaffolding.

### 2.3 Frontend
- **Framework**: [React](https://react.dev/) `19.2.1` bootstrapped with `react-scripts` (`5.0.1`).
- **HTTP Client**: Axios `1.13.2` and native Fetch API.
- **PDF Extraction**: `pdfjs-dist` `2.16.105` (runs client-side via Web Worker to extract requirements from uploaded PDF documents).
- **UI Components & Icons**: `lucide-react` `0.562.0`.
- **Styling**: Custom modern CSS (`App.css`).

---

## 3. System Architecture & Directory Structure

```
projetpythongirls/
│
├── README.md                      # Project title: "# CodeGen Project (no Docker)"
├── backend/
│   ├── main.py                    # Primary FastAPI application entry point
│   ├── database.py                # Database connection engine & session maker
│   ├── models.py                  # SQLAlchemy entities (User, CodeHistory, Analysis, CodeValidation)
│   ├── requirements.txt           # Python backend dependencies
│   ├── .env                       # Environment configuration
│   ├── create_tables.py           # Table initialization script
│   │
│   ├── ai/                        # AI Model interfaces & pipelines
│   │   ├── model.py               # DeepSeek Coder 1.3B loader with disk offload
│   │   ├── generator.py           # Prompt engineering & post-processing for generation
│   │   ├── validation_model.py    # CodeBERT quality scorer + static linter
│   │   ├── correction_model.py    # CodeT5 auto-correction pipeline
│   │   ├── analyze.py             # DistilBERT zero-shot intent classifier
│   │   ├── explain.py             # Flan-T5 multi-level code explainer
│   │   ├── feedback.py            # Flan-T5 constructive feedback engine
│   │   ├── tests.py               # Salesforce CodeGen unit test generator
│   │   └── pdf_import.py          # PDF document helper
│   │
│   ├── routes/                    # Modular FastAPI routers
│   │   ├── feedback_routes.py     # /api/feedback/validate, /api/feedback/feedback
│   │   └── correction_routes.py   # /api/correction/
│   │
│   ├── schemas/                   # Pydantic validation schemas
│   │   └── ai_schemas.py
│   ├── models_extra/              # Feedback-specific Pydantic schemas
│   │   └── feedback.py
│   ├── services/                  # Business logic & query caching
│   │   └── history.py
│   ├── model_offload/             # Offloaded weight cache for 1.3B model
│   │
│   └── app/                       # [ORPHANED MODULE]
│       ├── endpoint.py            # Redundant alternative endpoints (unimported in main.py)
│       ├── npl_processor.py       # Regex + template generator (typo in name: npl vs nlp)
│       ├── schemas.py / crud.py / auth.py
│
└── frontend/
    ├── package.json               # Frontend dependencies
    ├── public/                    # Static assets & index.html
    └── src/
        ├── App.js                 # Primary monolithic UI component
        ├── feedbackSystem.jsx     # Mission 2 validation and correction interface
        ├── App.css                # Monolithic application stylesheet
        └── index.js               # React mounting entry point
```

---

## 4. Key Workflows & Features

```mermaid
flowchart TD
    User([User / Browser])
    
    subgraph Frontend ["Frontend (React 19)"]
        UI_Auth[Auth Modal]
        UI_Gen[Code Generator Tab]
        UI_Analyze[Code Analyzer Tab]
        UI_Mission2[Feedback & Correction Tab]
        PDF_Worker[PDF.js Worker]
    end

    subgraph Backend ["Backend (FastAPI)"]
        Router_Main[main.py: Auth & Gen Endpoints]
        Router_Feed[routes/feedback_routes.py]
        Router_Corr[routes/correction_routes.py]
        
        subgraph AI_Engines ["AI Models"]
            M_DeepSeek[DeepSeek Coder 1.3B]
            M_CodeBERT[CodeBERT Embedding Scorer]
            M_CodeT5[CodeT5 Auto-Repair]
            M_FlanT5[Flan-T5 Explainer & Feedback]
            M_DistilBERT[DistilBERT Intent Classifier]
            M_CodeGen[Salesforce CodeGen Tests]
        end
        
        DB[(MySQL Database)]
    end

    User --> UI_Auth
    User --> UI_Gen
    User --> UI_Analyze
    User --> UI_Mission2
    
    UI_Gen --> PDF_Worker
    
    UI_Auth -->|JWT Auth| Router_Main
    UI_Gen -->|/generate| Router_Main
    UI_Analyze -->|/analyze, /code/*| Router_Main
    UI_Mission2 -->|/api/feedback/*| Router_Feed
    UI_Mission2 -->|/api/correction/*| Router_Corr
    
    Router_Main --> M_DeepSeek
    Router_Main --> M_FlanT5
    Router_Main --> M_DistilBERT
    Router_Main --> M_CodeGen
    Router_Feed --> M_CodeBERT
    Router_Corr --> M_CodeT5
    
    Router_Main --> DB
```

1. **Authentication Flow**:
   - `/register` hashes passwords with Bcrypt and creates records in `users`.
   - `/login` issues a signed JWT Bearer token valid for 30 minutes.
   - Protected endpoints utilize FastAPI dependency injection with `OAuth2PasswordBearer`.

2. **Code Generation & Caching Flow**:
   - `/generate` verifies the user's JWT.
   - Queries `code_history` table: if an identical prompt and target language have already been generated by that user, the cached output is returned immediately.
   - If not cached, runs `deepseek-coder-1.3b-base` with temperature `0.0` (deterministic), strips markdown artifacts, saves to `code_history`, and returns code and preview.

3. **Multi-Perspective Analysis Flow**:
   - When the user triggers analysis, the frontend triggers parallel calls (`Promise.all`):
     - `/analyze`: Classifies prompt intent via DistilBERT.
     - `/code/feedback`: Evaluates style and bugs via Flan-T5.
     - `/code/tests`: Generates unit tests via Salesforce CodeGen.
     - `/code/explain`: Generates explanations according to the chosen difficulty level.

4. **Code Quality Validation & Correction Flow**:
   - Code validation executes in `feedback_routes.py` with `CodeValidationModel`.
   - Heuristics check for line length (>120), operator spacing, TODO/FIXME markers, docstrings, and `try/except` blocks.
   - Deep model checks embedding variance with `CodeBERT` to calculate a quality score (0–10).
   - `/api/correction/` sends the code to `CodeT5-base` using the prompt `refine python code: {code}`.

---

## 5. Critical Issues & Technical Debt

### 5.1 Architecture & Dead Code
- **Disconnected Module (`backend/app/`)**: `backend/app/` contains an entire alternate API implementation (`endpoint.py`, `crud.py`, `auth.py`, `npl_processor.py`) that is completely unreferenced by `main.py`.
- **Filename Typo**: `backend/app/npl_processor.py` was intended to be `nlp_processor.py`.
- **Duplicate Declarations**: Two different database connections and models exist (`backend/models.py` vs `backend/database/models.py`).

### 5.2 Heavy Hardware Footprint (High Latency)
- Attempting to host **6 separate deep learning models** in memory on a single machine using CPU execution requires **8–12 GB+ of RAM**.
- Loading DeepSeek 1.3B at import time causes server startup to take upwards of 30–60 seconds.
- CPU inference for 120–256 tokens per model causes noticeable response delays.

### 5.3 Data Persistence Vulnerabilities
- **Volatile Storage**: In `feedback_routes.py`, user feedback is stored in a Python list (`feedbacks_storage = []`). All submitted feedback is lost when the server restarts.
- **Unused Table**: Although `CodeValidation` is mapped in SQLAlchemy, validation results are never stored in the database.
- **Hardcoded Configuration**: Database connection string `mysql+pymysql://root:@localhost/codehistory` is hardcoded in `database.py` rather than read from `.env`.

### 5.4 Security Weaknesses
- **Hardcoded JWT Secret**: `SECRET_KEY = "your-secret-key-here-change-in-production"` is hardcoded in `main.py` rather than pulled from `.env`.
- **Wildcard CORS**: `allow_origins=["*"]` combined with `allow_credentials=True` is an insecure configuration in production environments.
- **Bcrypt Password Truncation**: Passwords are truncated to 72 bytes silently (`password[:72]`).

### 5.5 Frontend Flaws
- **Hardcoded URLs**: `App.js` targets `http://localhost:8000`, while `feedbackSystem.jsx` targets `http://127.0.0.1:8000`.
- **Missing Auth in Feedback**: `feedbackSystem.jsx` does not transmit the JWT Bearer token in requests.
- **Monolithic Component**: `App.js` contains 784 lines handling authentication, generation, history, PDF extraction, and tab state in a single file.
- **Textarea Editor**: The UI uses standard `<textarea>` elements without syntax highlighting, line numbering, or linting markers.

---

## 6. Recommended Improvements & Action Plan

### Phase 1: Architectural Cleanup & Bug Fixes
1. **Consolidate Backend Structure**:
   - Remove the unused `backend/app/` folder and `backend/database/models.py`.
   - Organize all routes under `backend/routes/` (`auth.py`, `generate.py`, `analysis.py`, `feedback.py`).
   - Centralize configuration using `pydantic-settings` to safely read `DATABASE_URL`, `SECRET_KEY`, and AI model paths from `.env`.
2. **Persist All Data**:
   - Link `CodeValidation` and create a `Feedback` model in SQLAlchemy so validations and user reviews are stored in MySQL with foreign keys to `users`.

### Phase 2: AI Engine Optimization
1. **Model Consolidation (Recommended)**:
   - Instead of 6 separate models, use a **single modern instruction/chat code model** (e.g., `Qwen2.5-Coder-1.5B-Instruct` or `DeepSeek-Coder-1.3B-Instruct` in 4-bit GGUF via `llama-cpp-python` / Ollama).
   - A single unified LLM can perform code generation, explanation, test writing, feedback, and correction via system prompting, cutting RAM usage from **~10 GB down to <1.5 GB** with 5x faster inference.
   - Alternatively, add support for Cloud APIs (OpenAI, Gemini, or DeepSeek API) for fast, zero-hardware overhead execution.
2. **Lazy Loading**:
   - Refactor `ai/model.py` so models are loaded on the first request rather than at server startup.

### Phase 3: Frontend Modernization
1. **Code Editor Upgrade**:
   - Integrate **Monaco Editor** (`@monaco-editor/react`) or **CodeMirror** for code highlighting, syntax validation, and theme support (Dark/Light).
2. **Component Decomposition**:
   - Split `App.js` into focused components:
     - `components/Navbar.jsx`
     - `components/AuthModal.jsx`
     - `components/CodeGenerator.jsx`
     - `components/CodeAnalyzer.jsx`
     - `components/FeedbackSystem.jsx`
     - `components/HistoryDrawer.jsx`
3. **API Client & Routing**:
   - Implement an Axios instance with base URL and authorization interceptors to handle JWT tokens automatically.
   - Use `react-router-dom` for URL routing (`/generate`, `/analyze`, `/feedback`) instead of state-based tab switching.

### Phase 4: DevOps & Deployment
1. **Dockerization**:
   - Create a `Dockerfile` for the FastAPI backend and a `Dockerfile` for the React frontend (multi-stage build with Nginx).
   - Add a `docker-compose.yml` defining `backend`, `frontend`, and `mysql` services for simple one-command deployment (`docker-compose up`).
2. **Database Migrations**:
   - Initialize **Alembic** to manage database schema migrations cleanly.
