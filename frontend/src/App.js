import React, { useState, useEffect, useCallback, useRef } from "react";
import axios from "axios";
import {
  Sparkles,
  Terminal,
  Search,
  FileText,
  CheckCircle2,
  History,
  LogOut,
  Copy,
  Check,
  Download,
  RotateCw,
  Square,
  Trash2,
  UploadCloud,
  FileCode,
  Zap,
  BookOpen,
  ShieldCheck,
  TestTube2,
  Target,
  ArrowRight,
  User,
  Lock,
  Mail,
  Eye,
  EyeOff,
  X,
  Clock,
  ArrowLeft,
  Sun,
  Moon
} from "lucide-react";
import FeedbackSystem from "./feedbackSystem.jsx";
import { VSCodeBlock, MarkdownCodeRenderer, LiveCodeEditor } from "./VSCodeBlock.jsx";
import LandingPage from "./LandingPage";
import "./App.css";

// Lazy PDF loader — dynamically imported only when user uploads a PDF
async function extractTextFromPDF(file) {
  const { getDocument, GlobalWorkerOptions } = await import("pdfjs-dist");
  const pdfWorker = await import("pdfjs-dist/build/pdf.worker.entry");
  GlobalWorkerOptions.workerSrc = pdfWorker.default || pdfWorker;
  const arrayBuffer = await file.arrayBuffer();
  const pdf = await getDocument({ data: new Uint8Array(arrayBuffer) }).promise;
  let text = "";
  for (let i = 1; i <= pdf.numPages; i++) {
    const page = await pdf.getPage(i);
    const content = await page.getTextContent();
    text += content.items.map((item) => item.str).join(" ") + "\n";
  }
  return text;
}

// Language mapping
const LANG_EXT = { python: "py", java: "java" };
const LANG_NAMES = { python: "Python", java: "Java" };

function App() {
  // Authentication state
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [isLogin, setIsLogin] = useState(true);
  const [authView, setAuthView] = useState(null); // null = LandingPage, "login" = Sign In, "register" = Create Account
  const [token, setToken] = useState(localStorage.getItem("token") || "");
  const [user, setUser] = useState(null);

  // Global Theme (Dark / Light)
  const [theme, setTheme] = useState(() => {
    return localStorage.getItem("app_theme") || "dark";
  });

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("app_theme", theme);
  }, [theme]);

  const toggleTheme = () => {
    setTheme((prev) => (prev === "dark" ? "light" : "dark"));
  };

  // Email verification state
  const [isVerifying, setIsVerifying] = useState(() => {
    return Boolean(localStorage.getItem("is_verifying") === "true");
  });
  const [verificationCode, setVerificationCode] = useState("");
  const [verifyEmail, setVerifyEmail] = useState(() => {
    return localStorage.getItem("pending_verify_email") || "";
  });
  const [verifyNotice, setVerifyNotice] = useState("");
  const [resendCooldown, setResendCooldown] = useState(0);

  // State for Code Generation
  const [inputText, setInputText] = useState("");
  const [language, setLanguage] = useState("python");
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [pdfLoading, setPdfLoading] = useState(false);
  const [prompts, setPrompts] = useState([]);
  const [history, setHistory] = useState([]);
  const [showHistory, setShowHistory] = useState(false);
  const [copied, setCopied] = useState(false);
  const [authError, setAuthError] = useState("");
  const [apiError, setApiError] = useState("");

  // Per-section loading state for Analyze tab
  const [analyzeLoading, setAnalyzeLoading] = useState({
    intent: false,
    explain: false,
    feedback: false,
    tests: false,
  });

  // State for Code Analysis
  const [explainLevel, setExplainLevel] = useState("beginner");
  const [intentResult, setIntentResult] = useState(null);
  const [feedbackResult, setFeedbackResult] = useState(null);
  const [testsResult, setTestsResult] = useState(null);
  const [explanationResult, setExplanationResult] = useState(null);
  const [sectionErrors, setSectionErrors] = useState({});

  // State for navigation and tabs
  const [activeTab, setActiveTab] = useState("generate"); // "generate", "analyze", "intent", "validation"
  const [showMission2, setShowMission2] = useState(false);

  const API_URL = "http://localhost:8000";


  // Abort controller ref to stop ongoing generation requests
  const abortControllerRef = useRef(null);

  // Load user info
  const loadUserInfo = useCallback(async () => {
    try {
      const response = await axios.get(`${API_URL}/users/me`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      setUser(response.data);
    } catch (err) {
      console.error("Failed to load user info:", err);
    }
  }, [token]);

  // Cooldown countdown for resending verification code
  useEffect(() => {
    if (resendCooldown <= 0) return;
    const timer = setInterval(() => {
      setResendCooldown((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [resendCooldown]);

  // Load prompts on mount if logged in
  useEffect(() => {
    if (token) {
      axios
        .get(`${API_URL}/prompts`)
        .then((res) => setPrompts(res.data))
        .catch((err) => console.error(err));

      loadUserInfo();
    }
  }, [token, loadUserInfo]);

  // Load history
  const loadHistory = async () => {
    try {
      const res = await axios.get(`${API_URL}/history`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      setHistory(res.data || []);
      setShowHistory(true);
    } catch (err) {
      console.error("Failed to load history:", err);
      setApiError("Failed to load history. Please try again.");
    }
  };

  // Authentication functions
  const handleRegister = async (e) => {
    e.preventDefault();
    setAuthError("");

    if (password !== confirmPassword) {
      setAuthError("Passwords don't match");
      return;
    }

    if (password.length < 6) {
      setAuthError("Password must be at least 6 characters");
      return;
    }

    setLoading(true);
    try {
      const regResp = await axios.post(`${API_URL}/register`, {
        username: username.trim(),
        email: email.trim(),
        password,
      });

      if (regResp.data.is_verified) {
        // Auto login if email verification is not required
        await handleLoginSubmit(e);
      } else {
        // Email verification required
        const targetEmail = email.trim();
        setVerifyEmail(targetEmail);
        setIsVerifying(true);
        localStorage.setItem("is_verifying", "true");
        localStorage.setItem("pending_verify_email", targetEmail);
        setVerifyNotice(`We've sent a 6-digit verification code to ${targetEmail}.`);
        setVerificationCode("");
        setResendCooldown(60);
      }
    } catch (error) {
      setAuthError(error.response?.data?.detail || "Registration failed");
    } finally {
      setLoading(false);
    }
  };

  const handleLoginSubmit = async (e) => {
    e.preventDefault();
    setAuthError("");
    setLoading(true);

    try {
      const formData = new FormData();
      formData.append("username", username);
      formData.append("password", password);

      const response = await axios.post(`${API_URL}/login`, formData, {
        headers: {
          "Content-Type": "application/x-www-form-urlencoded",
        },
      });

      const { access_token } = response.data;
      setToken(access_token);
      localStorage.setItem("token", access_token);
      setAuthError("");
    } catch (error) {
      if (
        error.response?.status === 403 &&
        error.response?.data?.detail?.includes("Email not verified")
      ) {
        const userEmail = error.response.headers["x-user-email"] || email.trim();
        setVerifyEmail(userEmail);
        setIsVerifying(true);
        localStorage.setItem("is_verifying", "true");
        if (userEmail) localStorage.setItem("pending_verify_email", userEmail);
        setVerifyNotice("Your email is not verified yet. Please enter the verification code sent to your email.");
        setAuthError("");
        setResendCooldown(30);
      } else {
        setAuthError(error.response?.data?.detail || "Invalid credentials");
      }
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyCode = async (e) => {
    e.preventDefault();
    setAuthError("");

    const targetEmail = (verifyEmail || email).trim();
    if (!targetEmail || targetEmail.length < 5) {
      setAuthError("Please enter your email address.");
      return;
    }

    if (!verificationCode || verificationCode.trim().length < 4) {
      setAuthError("Please enter the 6-digit verification code.");
      return;
    }

    setLoading(true);

    try {
      const response = await axios.post(`${API_URL}/verify-email`, {
        email: targetEmail,
        code: verificationCode.trim(),
      });

      if (response.data.access_token) {
        setToken(response.data.access_token);
        localStorage.setItem("token", response.data.access_token);
        setIsVerifying(false);
        localStorage.removeItem("is_verifying");
        localStorage.removeItem("pending_verify_email");
        setVerificationCode("");
        setVerifyNotice("");
      } else {
        setIsVerifying(false);
        localStorage.removeItem("is_verifying");
        localStorage.removeItem("pending_verify_email");
        setIsLogin(true);
        setAuthError("Email verified successfully! Please sign in.");
      }
    } catch (error) {
      setAuthError(error.response?.data?.detail || "Verification failed");
    } finally {
      setLoading(false);
    }
  };

  const handleResendCode = async () => {
    const targetEmail = (verifyEmail || email).trim();
    if (!targetEmail || targetEmail.length < 5) {
      setAuthError("Please enter your email address to resend the code.");
      return;
    }
    if (resendCooldown > 0) return;
    setAuthError("");
    setLoading(true);

    try {
      await axios.post(`${API_URL}/resend-verification`, {
        email: targetEmail,
      });
      setVerifyNotice(`A fresh 6-digit code has been sent to ${targetEmail}.`);
      setResendCooldown(60);
    } catch (error) {
      setAuthError(error.response?.data?.detail || "Failed to resend code");
    } finally {
      setLoading(false);
    }
  };

  const handleLogout = () => {
    setToken("");
    localStorage.removeItem("token");
    setUser(null);
    setResult(null);
    setHistory([]);
    setActiveTab("generate");
    setAuthView(null);
  };

  // Generate code
  const generateCode = async () => {
    if (!inputText.trim()) {
      setApiError("Please describe the code you want to generate.");
      return;
    }

    setLoading(true);
    setResult(null);
    setApiError("");

    const controller = new AbortController();
    abortControllerRef.current = controller;

    try {
      const response = await axios.post(
        `${API_URL}/generate`,
        {
          text: inputText,
          language: language,
        },
        {
          headers: { Authorization: `Bearer ${token}` },
          signal: controller.signal,
        }
      );

      setResult(response.data);
    } catch (error) {
      if (axios.isCancel(error) || error.name === "CanceledError" || error.name === "AbortError") {
        setApiError("Génération arrêtée.");
      } else {
        console.error("Error:", error);
        setApiError(error.response?.data?.detail || "Error generating code. Please try again.");
      }
    } finally {
      setLoading(false);
      abortControllerRef.current = null;
    }
  };

  // Stop code generation
  const stopGeneration = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    setLoading(false);
  };

  // Analyze text intent
  const handleTextAnalyze = async () => {
    if (!inputText.trim()) {
      setApiError("Please enter text to analyze.");
      return;
    }

    setLoading(true);
    setIntentResult(null);
    setApiError("");

    try {
      const response = await axios.post(
        `${API_URL}/analyze`,
        {
          text: inputText,
          language: language === "java" ? "en" : "fr",
        },
        {
          headers: { Authorization: `Bearer ${token}` },
        }
      );

      setIntentResult(response.data);
    } catch (error) {
      console.error("Erreur analyse:", error);
      setApiError("Error analyzing text. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  // Analyze code sequentially
  const handleCodeAnalyze = async () => {
    if (!inputText.trim()) {
      setApiError("Please paste code to analyze.");
      return;
    }

    setApiError("");
    setSectionErrors({});

    setIntentResult(null);
    setFeedbackResult(null);
    setTestsResult(null);
    setExplanationResult(null);

    const authHeaders = { headers: { Authorization: `Bearer ${token}` } };

    // 1. Intent
    setAnalyzeLoading((p) => ({ ...p, intent: true }));
    try {
      const intentRes = await axios.post(`${API_URL}/analyze`, { text: inputText }, authHeaders);
      setIntentResult(intentRes.data);
    } catch (e) {
      console.warn("Intent analysis error:", e);
      setSectionErrors((p) => ({ ...p, intent: "Intent analysis unavailable" }));
    } finally {
      setAnalyzeLoading((p) => ({ ...p, intent: false }));
    }

    // 2. Explanation
    setAnalyzeLoading((p) => ({ ...p, explain: true }));
    try {
      const explainRes = await axios.post(`${API_URL}/code/explain`, { code: inputText, level: explainLevel }, authHeaders);
      setExplanationResult(explainRes.data);
    } catch (e) {
      console.warn("Explanation error:", e);
      setSectionErrors((p) => ({ ...p, explain: "Explanation unavailable" }));
    } finally {
      setAnalyzeLoading((p) => ({ ...p, explain: false }));
    }

    // 3. Feedback
    setAnalyzeLoading((p) => ({ ...p, feedback: true }));
    try {
      const feedbackRes = await axios.post(`${API_URL}/code/feedback`, { code: inputText }, authHeaders);
      setFeedbackResult(feedbackRes.data);
    } catch (e) {
      console.warn("Feedback error:", e);
      setSectionErrors((p) => ({ ...p, feedback: "Feedback unavailable" }));
    } finally {
      setAnalyzeLoading((p) => ({ ...p, feedback: false }));
    }

    // 4. Tests
    setAnalyzeLoading((p) => ({ ...p, tests: true }));
    try {
      const testsRes = await axios.post(`${API_URL}/code/tests`, { code: inputText }, authHeaders);
      setTestsResult(testsRes.data);
    } catch (e) {
      console.warn("Tests error:", e);
      setSectionErrors((p) => ({ ...p, tests: "Unit test generation unavailable" }));
    } finally {
      setAnalyzeLoading((p) => ({ ...p, tests: false }));
    }
  };

  // PDF Upload — lazy-loads pdfjs-dist
  const handlePDFUpload = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    if (file.type !== "application/pdf") {
      setApiError("Please upload a valid PDF document.");
      return;
    }

    setPdfLoading(true);
    setApiError("");
    try {
      const text = await extractTextFromPDF(file);
      setInputText(text);
    } catch (err) {
      console.error("PDF extraction error:", err);
      setApiError("Failed to parse PDF. Please check the document format.");
    } finally {
      setPdfLoading(false);
      e.target.value = "";
    }
  };

  // Copy code
  const copyCode = useCallback(() => {
    if (!result?.generated_code) return;
    navigator.clipboard
      .writeText(result.generated_code)
      .then(() => {
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
      })
      .catch((err) => console.error("Copy failed:", err));
  }, [result]);

  // Download code
  const downloadCode = useCallback(() => {
    if (!result?.generated_code) return;
    const ext = LANG_EXT[result.language] || "txt";
    const blob = new Blob([result.generated_code], { type: "text/plain" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `solution.${ext}`;
    a.click();
    URL.revokeObjectURL(url);
  }, [result]);

  // Load from history
  const loadFromHistory = (item) => {
    setResult({
      generated_code: item.generated_code,
      explanation: item.explanation,
      language: item.language,
    });
    setLanguage(item.language);
    setInputText(item.query);
    setShowHistory(false);
  };

  // Quick prompt
  const handlePromptClick = (prompt) => {
    setInputText(prompt);
    if (prompt.toLowerCase().includes("java")) {
      setLanguage("java");
    } else {
      setLanguage("python");
    }
  };

  // Clear all results
  const clearResults = () => {
    stopGeneration();
    setResult(null);
    setIntentResult(null);
    setFeedbackResult(null);
    setTestsResult(null);
    setExplanationResult(null);
    setInputText("");
    setApiError("");
    setSectionErrors({});
    setAnalyzeLoading({ intent: false, explain: false, feedback: false, tests: false });
  };

  // Handle tab change
  const handleTabChange = (tab) => {
    setActiveTab(tab);
    if (tab === "validation") {
      setShowMission2(true);
    } else {
      setShowMission2(false);
    }
    clearResults();
  };

  const isAnalyzing = Object.values(analyzeLoading).some(Boolean);

  // ─────────────────────────────────────────────────────────────────────────────
  // ─────────────────────────────────────────────────────────────────────────────
  // 1. AUTH SCREEN & LANDING PAGE
  // ─────────────────────────────────────────────────────────────────────────────
  if (!token) {
    if (!isVerifying && !authView) {
      return (
        <LandingPage
          theme={theme}
          onToggleTheme={toggleTheme}
          onOpenLogin={() => {
            setAuthView("login");
            setIsLogin(true);
            setAuthError("");
          }}
          onOpenRegister={() => {
            setAuthView("register");
            setIsLogin(false);
            setAuthError("");
          }}
        />
      );
    }

    if (isVerifying) {
      return (
        <div className="auth-page">
          <div className="auth-card">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "16px" }}>
              <button
                type="button"
                onClick={() => {
                  setAuthView(null);
                  setIsVerifying(false);
                  setAuthError("");
                  setVerifyNotice("");
                }}
                className="btn-back-to-home"
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: "6px",
                  background: "none",
                  border: "none",
                  color: "var(--text-secondary)",
                  cursor: "pointer",
                  fontSize: "0.85rem",
                  padding: "4px 8px",
                  borderRadius: "6px",
                  transition: "color 0.2s, background 0.2s"
                }}
              >
                <ArrowLeft size={16} />
                <span>Retour à l'accueil</span>
              </button>

              <button
                type="button"
                onClick={toggleTheme}
                className="btn-ghost"
                style={{ width: "32px", height: "32px", padding: 0, display: "inline-flex", alignItems: "center", justifyContent: "center", borderRadius: "50%" }}
                title={theme === "dark" ? "Passer en mode clair" : "Passer en mode sombre"}
              >
                {theme === "dark" ? <Sun size={15} /> : <Moon size={15} />}
              </button>
            </div>

            <div className="auth-brand">
              <div className="brand-badge verification-badge">
                <Mail size={24} className="brand-icon" />
              </div>
              <h2>Verify Your Email</h2>
              <p>
                We sent a 6-digit verification code to<br />
                <strong className="verify-email-highlight">{verifyEmail || email}</strong>
              </p>
            </div>

            {verifyNotice && (
              <div className="auth-notice-banner" role="status">
                <span>{verifyNotice}</span>
              </div>
            )}

            {authError && (
              <div className="auth-error-banner" role="alert">
                <span>{authError}</span>
              </div>
            )}

            <form onSubmit={handleVerifyCode} className="auth-form">
              <div className="input-group">
                <label htmlFor="verify-target-email">Email Address</label>
                <div className="input-wrapper">
                  <Mail className="input-icon" size={18} />
                  <input
                    id="verify-target-email"
                    type="email"
                    value={verifyEmail || email}
                    onChange={(e) => {
                      const val = e.target.value;
                      setVerifyEmail(val);
                      localStorage.setItem("pending_verify_email", val);
                    }}
                    placeholder="name@example.com"
                    required
                    disabled={loading}
                  />
                </div>
              </div>

              <div className="input-group">
                <label htmlFor="verification-code">6-Digit Verification Code</label>
                <div className="input-wrapper">
                  <input
                    id="verification-code"
                    type="text"
                    inputMode="numeric"
                    pattern="[0-9]*"
                    maxLength={6}
                    value={verificationCode}
                    onChange={(e) => setVerificationCode(e.target.value.replace(/\D/g, ""))}
                    placeholder="123456"
                    className="verification-input"
                    autoComplete="one-time-code"
                    autoFocus
                    required
                    disabled={loading}
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={loading || verificationCode.length < 4}
                className="btn-primary auth-submit"
              >
                {loading ? (
                  <>
                    <span className="btn-spinner" /> Verifying...
                  </>
                ) : (
                  <>
                    Verify & Continue <ArrowRight size={16} />
                  </>
                )}
              </button>

              <div className="verification-actions">
                <button
                  type="button"
                  onClick={handleResendCode}
                  disabled={loading || resendCooldown > 0}
                  className="btn-ghost resend-btn"
                >
                  <RotateCw size={14} className={loading ? "spin-icon" : ""} />
                  {resendCooldown > 0 ? `Resend code in ${resendCooldown}s` : "Resend Code"}
                </button>

                <button
                  type="button"
                  onClick={() => {
                    setIsVerifying(false);
                    localStorage.removeItem("is_verifying");
                    setIsLogin(true);
                    setAuthView("login");
                    setAuthError("");
                    setVerifyNotice("");
                  }}
                  className="btn-link back-to-login"
                >
                  Back to Sign In
                </button>
              </div>
            </form>
          </div>
        </div>
      );
    }

    return (
      <div className="auth-page">
        <div className="auth-card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "16px" }}>
            <button
              type="button"
              onClick={() => {
                setAuthView(null);
                setAuthError("");
              }}
              className="btn-back-to-home"
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: "6px",
                background: "none",
                border: "none",
                color: "var(--text-secondary)",
                cursor: "pointer",
                fontSize: "0.85rem",
                padding: "4px 8px",
                borderRadius: "6px",
                transition: "color 0.2s, background 0.2s"
              }}
            >
              <ArrowLeft size={16} />
              <span>Retour à l'accueil</span>
            </button>

            <button
              type="button"
              onClick={toggleTheme}
              className="btn-ghost"
              style={{ width: "32px", height: "32px", padding: 0, display: "inline-flex", alignItems: "center", justifyContent: "center", borderRadius: "50%" }}
              title={theme === "dark" ? "Passer en mode clair" : "Passer en mode sombre"}
            >
              {theme === "dark" ? <Sun size={15} /> : <Moon size={15} />}
            </button>
          </div>

          <div className="auth-brand">
            <div className="brand-badge">
              <img src={`${process.env.PUBLIC_URL || ""}/brain-logo.png`} alt="Code-Generator" className="auth-brand-logo-img" />
            </div>
            <h2>Code-Generator</h2>
            <p>AI-powered code generation, analysis &amp; automated review</p>
          </div>

          <div className="auth-tabs">
            <button
              className={`auth-tab-btn ${isLogin ? "active" : ""}`}
              onClick={() => {
                setIsLogin(true);
                setAuthView("login");
                setAuthError("");
                setUsername("");
                setPassword("");
                setEmail("");
                setConfirmPassword("");
                setShowPassword(false);
              }}
            >
              Sign In
            </button>
            <button
              className={`auth-tab-btn ${!isLogin ? "active" : ""}`}
              onClick={() => {
                setIsLogin(false);
                setAuthView("register");
                setAuthError("");
                setUsername("");
                setPassword("");
                setEmail("");
                setConfirmPassword("");
                setShowPassword(false);
              }}
            >
              Create Account
            </button>
          </div>

          {authError && (
            <div className="auth-error-banner" role="alert">
              <span>{authError}</span>
            </div>
          )}

          <form onSubmit={isLogin ? handleLoginSubmit : handleRegister} className="auth-form">
            <div className="input-group">
              <label htmlFor="auth-username">Username</label>
              <div className="input-wrapper">
                <User size={16} className="input-icon" />
                <input
                  id="auth-username"
                  type="text"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="Enter your username"
                  autoComplete="username"
                  required
                  disabled={loading}
                />
              </div>
            </div>

            {!isLogin && (
              <div className="input-group">
                <label htmlFor="auth-email">Email Address</label>
                <div className="input-wrapper">
                  <Mail size={16} className="input-icon" />
                  <input
                    id="auth-email"
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="name@example.com"
                    autoComplete="email"
                    required
                    disabled={loading}
                  />
                </div>
              </div>
            )}

            <div className="input-group">
              <label htmlFor="auth-password">Password</label>
              <div className="input-wrapper">
                <Lock size={16} className="input-icon" />
                <input
                  id="auth-password"
                  type={showPassword ? "text" : "password"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  autoComplete={isLogin ? "current-password" : "new-password"}
                  required
                  disabled={loading}
                />
                <button
                  type="button"
                  className="password-toggle-btn"
                  onClick={() => setShowPassword(!showPassword)}
                  tabIndex={-1}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                >
                  {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </div>

            {!isLogin && (
              <div className="input-group">
                <label htmlFor="auth-confirm">Confirm Password</label>
                <div className="input-wrapper">
                  <Lock size={16} className="input-icon" />
                  <input
                    id="auth-confirm"
                    type={showPassword ? "text" : "password"}
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder="••••••••"
                    autoComplete="new-password"
                    required
                    disabled={loading}
                  />
                </div>
              </div>
            )}

            <button type="submit" disabled={loading} className="btn-primary auth-submit">
              {loading ? (
                <>
                  <span className="btn-spinner" /> Processing...
                </>
              ) : isLogin ? (
                <>
                  Sign In <ArrowRight size={16} />
                </>
              ) : (
                <>
                  Create Account <ArrowRight size={16} />
                </>
              )}
            </button>
          </form>
        </div>
      </div>
    );
  }

  // ─────────────────────────────────────────────────────────────────────────────
  // 2. VALIDATION VIEW
  // ─────────────────────────────────────────────────────────────────────────────
  if (showMission2) {
    return (
      <div className="app-shell">
        <header className="top-nav">
          <div className="nav-brand">
            <div className="nav-logo">
              <img src={`${process.env.PUBLIC_URL || ""}/brain-logo.png`} alt="Code-Generator" className="nav-logo-img" />
            </div>
            <span className="nav-title">Code-Generator</span>
          </div>

          <div className="nav-center">
            <button onClick={() => handleTabChange("generate")} className="nav-back-btn">
              ← Return to Workspace
            </button>
          </div>

          <div className="nav-actions">
            <button
              type="button"
              onClick={toggleTheme}
              className="btn-icon"
              title={theme === "dark" ? "Passer en mode clair" : "Passer en mode sombre"}
            >
              {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
            </button>

            <div className="user-pill">
              <div className="user-avatar">{user?.username?.[0]?.toUpperCase() || "U"}</div>
              <span className="user-name">{user?.username || "Developer"}</span>
            </div>
            <button onClick={handleLogout} className="btn-icon" title="Log out">
              <LogOut size={16} />
            </button>
          </div>
        </header>

        <main className="app-workspace full-height">
          <FeedbackSystem />
        </main>
      </div>
    );
  }

  // ─────────────────────────────────────────────────────────────────────────────
  // 3. MAIN WORKSPACE (Linear / Cursor Developer IDE)
  // ─────────────────────────────────────────────────────────────────────────────
  return (
    <div className="app-shell">
      {/* Top Header Bar */}
      <header className="top-nav">
        <div className="nav-brand">
          <div className="nav-logo">
            <img src={`${process.env.PUBLIC_URL || ""}/brain-logo.png`} alt="Code-Generator" className="nav-logo-img" />
          </div>
          <span className="nav-title">Code-Generator</span>
        </div>

        {/* Center Segmented Nav */}
        <nav className="segmented-nav" role="tablist">
          <button
            role="tab"
            aria-selected={activeTab === "generate"}
            className={`nav-item ${activeTab === "generate" ? "active" : ""}`}
            onClick={() => handleTabChange("generate")}
          >
            <Sparkles size={15} />
            <span>Generate</span>
          </button>
          <button
            role="tab"
            aria-selected={activeTab === "analyze"}
            className={`nav-item ${activeTab === "analyze" ? "active" : ""}`}
            onClick={() => handleTabChange("analyze")}
          >
            <Search size={15} />
            <span>Analyze</span>
          </button>
          <button
            role="tab"
            aria-selected={activeTab === "intent"}
            className={`nav-item ${activeTab === "intent" ? "active" : ""}`}
            onClick={() => handleTabChange("intent")}
          >
            <FileText size={15} />
            <span>Intent</span>
          </button>
          <button
            role="tab"
            aria-selected={activeTab === "validation"}
            className={`nav-item ${activeTab === "validation" ? "active" : ""}`}
            onClick={() => handleTabChange("validation")}
          >
            <CheckCircle2 size={15} />
            <span>Validation</span>
          </button>
        </nav>

        {/* Right Nav Utilities */}
        <div className="nav-actions">
          <button
            type="button"
            onClick={toggleTheme}
            className="btn-ghost"
            style={{ width: "32px", height: "32px", padding: 0, display: "inline-flex", alignItems: "center", justifyContent: "center" }}
            title={theme === "dark" ? "Passer en mode clair" : "Passer en mode sombre"}
          >
            {theme === "dark" ? <Sun size={15} /> : <Moon size={15} />}
          </button>

          <button
            className="btn-ghost history-toggle-btn"
            onClick={loadHistory}
            title="Open generation history"
          >
            <History size={16} />
            <span>History</span>
          </button>

          <div className="user-pill">
            <div className="user-avatar">{user?.username?.[0]?.toUpperCase() || "D"}</div>
            <span className="user-name">{user?.username || "Developer"}</span>
          </div>

          <button onClick={handleLogout} className="btn-icon" title="Log out">
            <LogOut size={16} />
          </button>
        </div>
      </header>

      {/* Workspace Body */}
      <div className="workspace-body">
        {/* LEFT COLUMN: Input & Controls */}
        <section className="pane pane-editor">
          {/* Editor Header / Tooling bar */}
          <div className="pane-header">
            {activeTab === "generate" && (
              <div className="control-row">
                {/* Language Switcher */}
                <div className="lang-switcher">
                  <button
                    className={`lang-pill ${language === "python" ? "active" : ""}`}
                    onClick={() => setLanguage("python")}
                  >
                    Python
                  </button>
                  <button
                    className={`lang-pill ${language === "java" ? "active" : ""}`}
                    onClick={() => setLanguage("java")}
                  >
                    Java
                  </button>
                </div>

                {/* PDF Upload Button */}
                <label className="pdf-upload-btn" title="Upload assignment PDF">
                  <UploadCloud size={14} />
                  <span>{pdfLoading ? "Reading PDF..." : "Upload PDF"}</span>
                  <input
                    type="file"
                    accept="application/pdf"
                    onChange={handlePDFUpload}
                    disabled={pdfLoading}
                  />
                </label>
              </div>
            )}

            {activeTab === "analyze" && (
              <div className="control-row">
                <span className="control-label">Explanation Level:</span>
                <div className="lang-switcher">
                  {["beginner", "intermediate", "expert"].map((lvl) => (
                    <button
                      key={lvl}
                      className={`lang-pill ${explainLevel === lvl ? "active" : ""}`}
                      onClick={() => setExplainLevel(lvl)}
                    >
                      {lvl.charAt(0).toUpperCase() + lvl.slice(1)}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {activeTab === "intent" && (
              <div className="control-row">
                <span className="control-label">Language:</span>
                <div className="lang-switcher">
                  <button
                    className={`lang-pill ${language === "fr" ? "active" : ""}`}
                    onClick={() => setLanguage("fr")}
                  >
                    French
                  </button>
                  <button
                    className={`lang-pill ${language === "en" ? "active" : ""}`}
                    onClick={() => setLanguage("en")}
                  >
                    English
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* Textarea Area */}
          <div className="editor-container">
            {activeTab === "analyze" ? (
              <LiveCodeEditor
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                placeholder="// Paste your code here to analyze intent, get explanations, code review & unit tests..."
                className="editor-live-wrapper"
              />
            ) : (
              <textarea
                className="code-editor-textarea"
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                placeholder={
                  activeTab === "generate"
                    ? `// Describe what ${LANG_NAMES[language]} code you want to build...\n// E.g.: "Create a function to find the shortest path in a weighted graph using Dijkstra's algorithm"`
                    : `Écris ton texte ici pour analyser l'intention sémantique...`
                }
                spellCheck={false}
              />
            )}
          </div>

          {/* Action Bar */}
          <div className="editor-footer">
            <div className="action-buttons-left">
              {activeTab === "generate" && (
                <>
                  <button
                    className="btn-primary"
                    onClick={generateCode}
                    disabled={loading || !inputText.trim()}
                  >
                    {loading ? (
                      <>
                        <span className="btn-spinner" /> Generating...
                      </>
                    ) : (
                      <>
                        <Sparkles size={16} /> Generate Code
                      </>
                    )}
                  </button>

                  {result && (
                    <button
                      className="btn-secondary"
                      onClick={generateCode}
                      disabled={loading}
                      title="Regenerate with same query"
                    >
                      <RotateCw size={15} /> Regenerate
                    </button>
                  )}
                </>
              )}

              {activeTab === "analyze" && (
                <button
                  className="btn-primary"
                  onClick={handleCodeAnalyze}
                  disabled={isAnalyzing || !inputText.trim()}
                >
                  {isAnalyzing ? (
                    <>
                      <span className="btn-spinner" /> Analyzing...
                    </>
                  ) : (
                    <>
                      <Search size={16} /> Analyze Code
                    </>
                  )}
                </button>
              )}

              {activeTab === "intent" && (
                <button
                  className="btn-primary"
                  onClick={handleTextAnalyze}
                  disabled={loading || !inputText.trim()}
                >
                  {loading ? (
                    <>
                      <span className="btn-spinner" /> Analyzing...
                    </>
                  ) : (
                    <>
                      <Zap size={16} /> Analyser le Texte
                    </>
                  )}
                </button>
              )}

              {(loading || isAnalyzing) && (
                <button
                  className="btn-stop"
                  onClick={stopGeneration}
                  title="Stop generation"
                >
                  <Square size={14} /> Stop
                </button>
              )}

              <button
                className="btn-ghost"
                onClick={clearResults}
                title="Clear input and results"
              >
                <Trash2 size={15} /> Clear
              </button>
            </div>
          </div>

          {/* Quick Examples Pills */}
          {activeTab === "generate" && prompts.length > 0 && (
            <div className="quick-prompts-bar">
              <span className="prompt-label">Quick Examples:</span>
              <div className="prompts-scroll">
                {prompts.map((prompt, i) => (
                  <button
                    key={i}
                    className="prompt-chip"
                    onClick={() => handlePromptClick(prompt)}
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          )}
        </section>

        {/* RIGHT COLUMN: Output & Inspection */}
        <section className="pane pane-output">
          {/* Global API Banner */}
          {apiError && (
            <div className="toast-banner" role="alert">
              <span>{apiError}</span>
              <button
                className="toast-close"
                onClick={() => setApiError("")}
                aria-label="Close"
              >
                <X size={14} />
              </button>
            </div>
          )}

          {/* 1. Generate Output */}
          {activeTab === "generate" && (
            loading ? (
              <div className="output-loading">
                <div className="loading-card">
                  <div className="mac-dots">
                    <span className="dot dot-red" />
                    <span className="dot dot-yellow" />
                    <span className="dot dot-green" />
                  </div>
                  <div className="skeleton-line title" />
                  <div className="skeleton-box" />
                  <div className="skeleton-line" />
                  <div className="skeleton-line short" />
                </div>
              </div>
            ) : result ? (
              <div className="code-viewer">
                {/* Viewer Topbar */}
                <div className="viewer-header">
                  <div className="viewer-title">
                    <FileCode size={16} className="file-icon" />
                    <span className="file-name">solution.{LANG_EXT[result.language] || "py"}</span>
                    <span className="badge-lang">
                      {result.language?.toUpperCase() || "CODE"}
                    </span>
                  </div>

                  <div className="viewer-actions">
                    <button
                      className="btn-icon-labeled"
                      onClick={copyCode}
                      title="Copy code to clipboard"
                    >
                      {copied ? <Check size={14} className="icon-green" /> : <Copy size={14} />}
                      <span>{copied ? "Copied!" : "Copy"}</span>
                    </button>
                    <button
                      className="btn-icon-labeled"
                      onClick={downloadCode}
                      title="Download file"
                    >
                      <Download size={14} />
                      <span>Download</span>
                    </button>
                  </div>
                </div>

                {/* Code Block with VS Code styling */}
                <div className="code-scroll-area">
                  <VSCodeBlock code={result.generated_code} />
                </div>

                {/* Explanation Card */}
                {result.explanation && (
                  <div className="explanation-section">
                    <div className="explanation-header">
                      <BookOpen size={16} className="section-icon" />
                      <span>Code Walkthrough & Explanation</span>
                    </div>
                    <div className="explanation-body">
                      <MarkdownCodeRenderer text={result.explanation} />
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <div className="empty-workspace">
                <div className="empty-icon-box">
                  <Terminal size={36} />
                </div>
                <h3>Ready to generate</h3>
                <p>Describe your logic or upload a requirements PDF, then click Generate Code.</p>
              </div>
            )
          )}

          {/* 2. Analyze Output */}
          {activeTab === "analyze" && (
            <div className="analysis-feed">
              {!isAnalyzing &&
                !intentResult &&
                !explanationResult &&
                !feedbackResult &&
                !testsResult ? (
                <div className="empty-workspace">
                  <div className="empty-icon-box">
                    <Search size={36} />
                  </div>
                  <h3>Comprehensive Code Analysis</h3>
                  <p>Paste your snippet to extract intent, multi-level explanations, code quality review & unit tests.</p>
                </div>
              ) : (
                <div className="analysis-cards">
                  {/* Intent Card */}
                  {analyzeLoading.intent ? (
                    <div className="analysis-item-card loading">
                      <div className="skeleton-line title" />
                      <div className="skeleton-line short" />
                    </div>
                  ) : intentResult ? (
                    <div className="analysis-item-card">
                      <div className="card-top">
                        <Target size={16} className="card-icon intent-icon" />
                        <h4>Intent Detected</h4>
                      </div>
                      <div className="intent-payload">
                        {intentResult.intent?.[0] ? (
                          <>
                            <span className="intent-badge-pill">
                              {intentResult.intent[0].label}
                            </span>
                            <span className="confidence-pill">
                              {(intentResult.intent[0].score * 100).toFixed(1)}% match
                            </span>
                          </>
                        ) : (
                          <>
                            <span className="intent-badge-pill">{intentResult.intent}</span>
                            <span className="confidence-pill">
                              {(intentResult.score * 100).toFixed(1)}% match
                            </span>
                          </>
                        )}
                      </div>
                    </div>
                  ) : sectionErrors.intent ? (
                    <div className="analysis-item-card error">
                      <span>{sectionErrors.intent}</span>
                    </div>
                  ) : null}

                  {/* Explanation Card */}
                  {analyzeLoading.explain ? (
                    <div className="analysis-item-card loading">
                      <div className="skeleton-line title" />
                      <div className="skeleton-box" />
                    </div>
                  ) : explanationResult ? (
                    <div className="analysis-item-card">
                      <div className="card-top">
                        <BookOpen size={16} className="card-icon explain-icon" />
                        <h4>Explanation</h4>
                        <span className="level-badge">{explainLevel}</span>
                      </div>
                      <div className="card-content-block">
                        <MarkdownCodeRenderer text={explanationResult.explanation} />
                      </div>
                    </div>
                  ) : sectionErrors.explain ? (
                    <div className="analysis-item-card error">
                      <span>{sectionErrors.explain}</span>
                    </div>
                  ) : null}

                  {/* Feedback Card */}
                  {analyzeLoading.feedback ? (
                    <div className="analysis-item-card loading">
                      <div className="skeleton-line title" />
                      <div className="skeleton-line" />
                      <div className="skeleton-line short" />
                    </div>
                  ) : feedbackResult ? (
                    <div className="analysis-item-card">
                      <div className="card-top">
                        <ShieldCheck size={16} className="card-icon feedback-icon" />
                        <h4>Code Review & Quality Score</h4>
                      </div>
                      <div className="card-content-block">
                        <MarkdownCodeRenderer text={feedbackResult.feedback} />
                      </div>
                    </div>
                  ) : sectionErrors.feedback ? (
                    <div className="analysis-item-card error">
                      <span>{sectionErrors.feedback}</span>
                    </div>
                  ) : null}

                  {/* Unit Tests Card */}
                  {analyzeLoading.tests ? (
                    <div className="analysis-item-card loading">
                      <div className="skeleton-line title" />
                      <div className="skeleton-box" />
                    </div>
                  ) : testsResult ? (
                    <div className="analysis-item-card">
                      <div className="card-top">
                        <TestTube2 size={16} className="card-icon test-icon" />
                        <h4>Automated Unit Tests</h4>
                      </div>
                      <div className="card-content-block code-mode">
                        <VSCodeBlock code={testsResult.tests} />
                      </div>
                    </div>
                  ) : sectionErrors.tests ? (
                    <div className="analysis-item-card error">
                      <span>{sectionErrors.tests}</span>
                    </div>
                  ) : null}
                </div>
              )}
            </div>
          )}

          {/* 3. Intent Output */}
          {activeTab === "intent" && (
            <div className="analysis-feed">
              {loading ? (
                <div className="output-loading">
                  <div className="loading-card">
                    <div className="skeleton-line title" />
                    <div className="skeleton-box" />
                  </div>
                </div>
              ) : intentResult ? (
                <div className="analysis-item-card">
                  <div className="card-top">
                    <Target size={16} className="card-icon intent-icon" />
                    <h4>Résultat de l&apos;Analyse d&apos;Intention</h4>
                  </div>
                  <div className="card-content-block code-mode">
                    <VSCodeBlock code={JSON.stringify(intentResult, null, 2)} />
                  </div>
                </div>
              ) : (
                <div className="empty-workspace">
                  <div className="empty-icon-box">
                    <FileText size={36} />
                  </div>
                  <h3>Intent Analysis Ready</h3>
                  <p>Écrivez votre texte à gauche et cliquez sur Analyser le Texte.</p>
                </div>
              )}
            </div>
          )}
        </section>
      </div>

      {/* History Drawer Modal */}
      {showHistory && (
        <div
          className="modal-overlay"
          role="dialog"
          aria-modal="true"
          onClick={(e) => {
            if (e.target === e.currentTarget) setShowHistory(false);
          }}
        >
          <div className="drawer-panel">
            <div className="drawer-header">
              <div className="drawer-title">
                <History size={18} />
                <h3>Generation History</h3>
              </div>
              <button
                className="btn-icon"
                onClick={() => setShowHistory(false)}
                aria-label="Close"
              >
                <X size={18} />
              </button>
            </div>

            <div className="drawer-body">
              {history.length === 0 ? (
                <div className="empty-history">
                  <Clock size={28} />
                  <p>No history yet. Generate some code first!</p>
                </div>
              ) : (
                history.map((item, i) => (
                  <div
                    key={i}
                    className="history-entry-card"
                    onClick={() => loadFromHistory(item)}
                    role="button"
                    tabIndex={0}
                    onKeyDown={(e) => e.key === "Enter" && loadFromHistory(item)}
                  >
                    <div className="entry-header">
                      <span className="entry-lang">{item.language}</span>
                      <span className="entry-time">
                        {new Date(item.timestamp).toLocaleDateString()}{" "}
                        {new Date(item.timestamp).toLocaleTimeString([], {
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                      </span>
                    </div>
                    <p className="entry-query">{item.query}</p>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
