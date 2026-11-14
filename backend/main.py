# backend/main.py
import os

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    # Lightweight fallback parser if python-dotenv is not installed
    env_file = os.path.join(os.path.dirname(__file__), ".env")
    if os.path.exists(env_file):
        with open(env_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, val = line.split("=", 1)
                    key = key.strip()
                    val = val.split("#")[0].strip()
                    if key not in os.environ:
                        os.environ[key] = val

from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from typing import Optional
from pydantic import BaseModel
import jwt
from passlib.context import CryptContext

# -------------------------------
# Database and Models
# -------------------------------
from database import SessionLocal, engine
from models import User, CodeHistory, Analysis  # main SQLAlchemy models
from models_extra.feedback import FeedbackRequest, FeedbackResponse  # Pydantic feedback models

# -------------------------------
# Routes
# -------------------------------
from routes.feedback_routes import router as feedback_router  # Feedback routes
from routes.correction_routes import router as correction_router  # Correction routes

# -------------------------------
# AI & Services (Provider Pattern)
# -------------------------------
from schemas.ai_schemas import InputText, CodeResponse
from services.llm import get_llm_provider
from services.history import find_existing, save_history

llm = get_llm_provider()

# -------------------------------
# Security Configuration
# -------------------------------
SECRET_KEY = "your-secret-key-here-change-in-production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")

# -------------------------------
# FastAPI app
# -------------------------------
app = FastAPI(title="AI Code Generator")

# -------------------------------
# CORS
# -------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -------------------------------
# Include Routers
# -------------------------------
app.include_router(feedback_router, prefix="/api")    # /api/feedback/...
app.include_router(correction_router, prefix="/api")  # /api/correction/...

# -------------------------------
# Pydantic Models
# -------------------------------
class UserCreate(BaseModel):
    username: str
    email: str
    password: str

class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    created_at: datetime
    model_config = {'from_attributes': True}

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    username: Optional[str] = None

class AnalyzeRequest(BaseModel):
    text: str

class CodeRequest(BaseModel):
    code: str
    level: str | None = "beginner"

# -------------------------------
# Database Dependency
# -------------------------------
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# -------------------------------
# Authentication Helpers
# -------------------------------
import bcrypt

def verify_password(plain_password, hashed_password):
    try:
        return bcrypt.checkpw(plain_password[:72].encode(), hashed_password.encode())
    except Exception:
        return False

def get_password_hash(password: str):
    return bcrypt.hashpw(password[:72].encode(), bcrypt.gensalt()).decode()

def get_user(db: Session, username: str):
    return db.query(User).filter(User.username == username).first()

def authenticate_user(db: Session, username: str, password: str):
    user = get_user(db, username)
    if not user:
        return False
    if not verify_password(password[:72], user.hashed_password):
        return False
    return user

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
        token_data = TokenData(username=username)
    except jwt.PyJWTError:
        raise credentials_exception
    user = get_user(db, username=token_data.username)
    if user is None:
        raise credentials_exception
    return user

# -------------------------------
# Health Check
# -------------------------------
@app.get("/")
def root():
    return {"status": "API is running 🚀"}

# -------------------------------
# Quick Prompts
# -------------------------------
@app.get("/prompts")
def get_prompts():
    return [
        "Create a calculator in Python",
        "Reverse a string in Python",
        "Find the maximum number in a list",
    ]

# -------------------------------
# Authentication Endpoints
# -------------------------------
@app.post("/register", response_model=UserResponse)
def register(user: UserCreate, db: Session = Depends(get_db)):
    if db.query(User).filter(User.username == user.username).first():
        raise HTTPException(status_code=400, detail="Username already registered")
    if db.query(User).filter(User.email == user.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    hashed_password = get_password_hash(user.password)
    db_user = User(
        username=user.username,
        email=user.email,
        hashed_password=hashed_password
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

@app.post("/login", response_model=Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = authenticate_user(db, form_data.username, form_data.password[:72])
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}

@app.get("/users/me", response_model=UserResponse)
async def read_users_me(current_user: User = Depends(get_current_user)):
    return current_user

# -------------------------------
# Generate Code Endpoint
# -------------------------------
@app.post("/generate", response_model=CodeResponse)
def generate(
    payload: InputText, 
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        existing = db.query(CodeHistory).filter(
            CodeHistory.user_id == current_user.id,
            CodeHistory.query == payload.text,
            CodeHistory.language == payload.language
        ).first()
        
        if existing:
            return CodeResponse(
                generated_code=existing.generated_code,
                explanation=existing.explanation,
                language=payload.language,
            )

        code = llm.generate_code(payload.text, payload.language)
        provider_name = os.getenv("LLM_PROVIDER", "NVIDIA").upper()
        explanation = f"Generated via {provider_name} ({getattr(llm, 'model', 'cloud')}).\n\nCode Preview:\n{code[:300]}..."

        entry = CodeHistory(
            user_id=current_user.id,
            query=payload.text,
            generated_code=code,
            explanation=explanation,
            language=payload.language,
            timestamp=datetime.utcnow(),
        )
        db.add(entry)
        db.commit()
        db.refresh(entry)

        return CodeResponse(
            generated_code=code,
            explanation=explanation,
            language=payload.language,
        )
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

# -------------------------------
# History Endpoint
# -------------------------------
@app.get("/history")
def get_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return db.query(CodeHistory).filter(
        CodeHistory.user_id == current_user.id
    ).order_by(CodeHistory.timestamp.desc()).all()

# -------------------------------
# Analyze, Explain, Feedback, Tests
# -------------------------------
@app.post("/analyze")
def analyze(req: AnalyzeRequest, current_user: User = Depends(get_current_user)):
    t = req.text.lower()
    if any(k in t for k in ["explain", "understand", "what does", "comment"]):
        intent = "explain code"
    elif any(k in t for k in ["test", "unit test", "pytest"]):
        intent = "generate tests"
    elif any(k in t for k in ["feedback", "review", "critique", "improve"]):
        intent = "give feedback"
    else:
        intent = "general question"
    return {
        "intent": [
            {"label": intent, "score": 0.95}
        ],
        "score": 0.95
    }

@app.post("/code/explain")
def explain(req: CodeRequest, current_user: User = Depends(get_current_user)):
    return {"explanation": llm.explain_code(req.code, req.level or "beginner")}

@app.post("/code/feedback")
def feedback(req: CodeRequest, current_user: User = Depends(get_current_user)):
    return {"feedback": llm.review_code(req.code)}

@app.post("/code/tests")
def tests(req: CodeRequest, current_user: User = Depends(get_current_user)):
    return {"tests": llm.generate_tests(req.code)}

# -------------------------------
# Startup: create tables
# -------------------------------
@app.on_event("startup")
def create_tables():
    import models  # import your main SQLAlchemy models from models.py
    models.Base.metadata.create_all(bind=engine)
    print("✅ Database tables created")
