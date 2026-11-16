import React, { useState, useEffect, useCallback, useRef } from "react";
import axios from "axios";
import FeedbackSystem from "./feedbackSystem.jsx";
import "./App.css";

const API_URL = "http://localhost:8000";
const MAX_PROMPT_CHARS = 4000;
const MAX_CODE_CHARS = 20000;
const SUPPORTED_LANGUAGES = ["python", "java"];
const LANG_EXT = {
  python: "py",
  java: "java",
  javascript: "js",
  js: "js",
  cpp: "cpp",
  "c++": "cpp",
  c: "c",
  csharp: "cs",
  "c#": "cs",
};
const EMPTY_ANALYZE_LOADING = {
  intent: false,
  explain: false,
  feedback: false,
  tests: false,
};
const SILENT_ABORT = "silent";
const USER_ABORT = "user";

function isCancelError(error) {
  return (
    axios.isCancel(error) ||
    error?.name === "CanceledError" ||
    error?.name === "AbortError"
  );
}

function getErrorMessage(error, fallback) {
  const detail = error?.response?.data?.detail;
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => item?.msg || item?.message || String(item))
      .filter(Boolean);
    return messages.length > 0 ? messages.join("; ") : fallback;
  }
  if (typeof detail === "string" && detail.trim()) {
    return detail;
  }
  return fallback;
}

// Lazy PDF loader — only imported when user uploads a PDF.
// The worker is served from public/ so parsing does not block the UI thread.
async function extractTextFromPDF(file) {
  const pdfjs = await import("pdfjs-dist");
  pdfjs.GlobalWorkerOptions.workerSrc = `${process.env.PUBLIC_URL || ""}/pdf.worker.min.js`;
  const arrayBuffer = await file.arrayBuffer();
  const pdf = await pdfjs.getDocument({ data: new Uint8Array(arrayBuffer) }).promise;
  let text = "";
  try {
    for (let i = 1; i <= pdf.numPages; i++) {
      const page = await pdf.getPage(i);
      const content = await page.getTextContent();
      text += content.items.map((item) => item.str).join(" ") + "\n";
    }
  } finally {
    await pdf.destroy();
  }

  if (text.length > MAX_PROMPT_CHARS) {
    throw new Error(
      `This PDF contains ${text.length.toLocaleString()} characters, but the backend accepts at most ${MAX_PROMPT_CHARS.toLocaleString()}. Please shorten the document or paste the relevant part.`
    );
  }
  return text;
}

function App() {
  // Authentication state
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [isLogin, setIsLogin] = useState(true);
  const [token, setToken] = useState(localStorage.getItem("token") || "");
  const [user, setUser] = useState(null);

  // State for Code Generation
  const [inputText, setInputText] = useState("");
  const [language, setLanguage] = useState("python");
  const [intentLanguage, setIntentLanguage] = useState("fr");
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
  const [analyzeLoading, setAnalyzeLoading] = useState(EMPTY_ANALYZE_LOADING);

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

  // Abort controller shared by generation and analysis requests
  const abortControllerRef = useRef(null);

  const resetResults = useCallback(() => {
    setResult(null);
    setIntentResult(null);
    setFeedbackResult(null);
    setTestsResult(null);
    setExplanationResult(null);
    setSectionErrors({});
    setAnalyzeLoading(EMPTY_ANALYZE_LOADING);
    setApiError("");
  }, []);

  const abortActiveRequest = useCallback((silent = true) => {
    const controller = abortControllerRef.current;
    abortControllerRef.current = null;
    if (controller) {
      controller.abort(silent ? SILENT_ABORT : USER_ABORT);
    }
    setLoading(false);
    setAnalyzeLoading(EMPTY_ANALYZE_LOADING);
  }, []);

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

  // Load prompts and user info on login
  useEffect(() => {
    if (!token) return;
    axios.get(`${API_URL}/prompts`)
      .then((res) => setPrompts(res.data))
      .catch((err) => console.error(err));
    loadUserInfo();
  }, [token, loadUserInfo]);

  // Load history
  const loadHistory = async () => {
    try {
      const res = await axios.get(`${API_URL}/history`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setHistory(res.data);
      setShowHistory(true);
    } catch (err) {
      console.error("Failed to load history:", err);
      setApiError(getErrorMessage(err, "Failed to load history. Please try again."));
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
    
    if (!/^[A-Za-z0-9_.-]{3,50}$/.test(username.trim())) {
      setAuthError(
        "Username must be 3-50 characters and use only letters, digits, dots, dashes or underscores."
      );
      return;
    }

    if (password.length < 8) {
      setAuthError("Password must be at least 8 characters");
      return;
    }

    setLoading(true);
    try {
      await axios.post(`${API_URL}/register`, {
        username: username.trim(),
        email: email.trim(),
        password
      });
      
      // Auto login after registration
      await handleLoginSubmit(e);
    } catch (error) {
      setAuthError(getErrorMessage(error, "Registration failed"));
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
      formData.append('username', username);
      formData.append('password', password);
      
      const response = await axios.post(`${API_URL}/login`, formData, {
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded'
        }
      });
      
      const { access_token } = response.data;
      setToken(access_token);
      localStorage.setItem("token", access_token);
      setAuthError("");
    } catch (error) {
      setAuthError(getErrorMessage(error, "Login failed"));
    } finally {
      setLoading(false);
    }
  };

  const handleLogout = () => {
    abortActiveRequest(true);
    setToken("");
    localStorage.removeItem("token");
    setUser(null);
    setInputText("");
    setHistory([]);
    setShowHistory(false);
    setShowMission2(false);
    setLanguage("python");
    setIntentLanguage("fr");
    setActiveTab("generate");
    resetResults();
  };

  // Generate code. Pass force=true to bypass the backend cache.
  const generateCode = async (force = false) => {
    const prompt = inputText.trim();
    if (!prompt) {
      setApiError("Please describe what you want to generate.");
      return;
    }
    if (prompt.length > MAX_PROMPT_CHARS) {
      setApiError(
        `Your request is ${prompt.length.toLocaleString()} characters. The backend accepts at most ${MAX_PROMPT_CHARS.toLocaleString()}.`
      );
      return;
    }

    setLoading(true);
    setResult(null);
    setApiError("");

    const controller = new AbortController();
    abortControllerRef.current = controller;

    try {
      const response = await axios.post(`${API_URL}/generate`, {
        text: inputText,
        language: language,
        force,
      }, {
        headers: { Authorization: `Bearer ${token}` },
        signal: controller.signal
      });

      setResult(response.data);
      // Do NOT auto-reload history — let user open it manually
    } catch (error) {
      if (isCancelError(error)) {
        if (controller.signal.reason !== SILENT_ABORT) {
          setApiError("Generation stopped.");
        }
      } else {
        console.error("Error:", error);
        setApiError(getErrorMessage(error, "Error generating code. Please try again."));
      }
    } finally {
      if (abortControllerRef.current === controller) {
        abortControllerRef.current = null;
      }
      setLoading(false);
    }
  };

  const handleRegenerate = () => generateCode(true);

  const stopActiveRequest = () => {
    if (!abortControllerRef.current) return;
    abortActiveRequest(false);
  };

  // Analyze text intent (from first code)
  const handleTextAnalyze = async () => {
    const text = inputText.trim();
    if (!text) {
      setApiError("Please enter text to analyze.");
      return;
    }
    if (text.length > MAX_PROMPT_CHARS) {
      setApiError(
        `Your text is ${text.length.toLocaleString()} characters. The backend accepts at most ${MAX_PROMPT_CHARS.toLocaleString()}.`
      );
      return;
    }

    setLoading(true);
    setIntentResult(null);
    setApiError("");

    const controller = new AbortController();
    abortControllerRef.current = controller;

    try {
      const response = await axios.post(`${API_URL}/analyze`, {
        text: inputText,
        language: intentLanguage,
      }, {
        headers: { Authorization: `Bearer ${token}` },
        signal: controller.signal,
      });
      
      setIntentResult(response.data);
      
    } catch (error) {
      if (isCancelError(error)) {
        if (controller.signal.reason !== SILENT_ABORT) {
          setApiError("Analysis stopped.");
        }
      } else {
        console.error("Analysis error:", error);
        setApiError(getErrorMessage(error, "Error analyzing text."));
      }
    } finally {
      if (abortControllerRef.current === controller) {
        abortControllerRef.current = null;
      }
      setLoading(false);
    }
  };

  // Analyze code (comprehensive analysis from second code)
  const handleCodeAnalyze = async () => {
    const code = inputText.trim();
    if (!code) {
      setApiError("Please paste code to analyze.");
      return;
    }
    if (code.length > MAX_CODE_CHARS) {
      setApiError(
        `Your code is ${code.length.toLocaleString()} characters. The backend accepts at most ${MAX_CODE_CHARS.toLocaleString()}.`
      );
      return;
    }

    setApiError("");
    setSectionErrors({});

    // Reset previous results
    setIntentResult(null);
    setFeedbackResult(null);
    setTestsResult(null);
    setExplanationResult(null);

    const controller = new AbortController();
    abortControllerRef.current = controller;
    const authHeaders = {
      headers: { Authorization: `Bearer ${token}` },
      signal: controller.signal,
    };

    const runSection = async (key, request, onSuccess, fallbackMessage) => {
      if (controller.signal.aborted) return;
      setAnalyzeLoading((p) => ({ ...p, [key]: true }));
      try {
        const response = await request();
        onSuccess(response.data);
      } catch (error) {
        if (isCancelError(error)) {
          if (controller.signal.reason !== SILENT_ABORT) {
            setSectionErrors((p) => ({ ...p, [key]: "Request stopped." }));
          }
        } else {
          console.warn(`${key} analysis error:`, error);
          setSectionErrors((p) => ({
            ...p,
            [key]: getErrorMessage(error, fallbackMessage),
          }));
        }
      } finally {
        setAnalyzeLoading((p) => ({ ...p, [key]: false }));
      }
    };

    // Execute sequentially to avoid API burst rate-limits and show progressive results.
    await runSection(
      "intent",
      () => axios.post(`${API_URL}/analyze`, { text: inputText }, authHeaders),
      setIntentResult,
      "Intent analysis unavailable."
    );
    await runSection(
      "explain",
      () => axios.post(`${API_URL}/code/explain`, { code: inputText, level: explainLevel }, authHeaders),
      setExplanationResult,
      "Explanation unavailable."
    );
    await runSection(
      "feedback",
      () => axios.post(`${API_URL}/code/feedback`, { code: inputText }, authHeaders),
      setFeedbackResult,
      "Feedback unavailable."
    );
    await runSection(
      "tests",
      () => axios.post(`${API_URL}/code/tests`, { code: inputText }, authHeaders),
      setTestsResult,
      "Test generation unavailable."
    );

    if (abortControllerRef.current === controller) {
      abortControllerRef.current = null;
    }
  };

  // PDF Upload — lazy-loads pdfjs-dist only when needed
  const handlePDFUpload = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    if (file.type !== "application/pdf") {
      setApiError("Please upload a PDF file.");
      return;
    }

    setPdfLoading(true);
    setApiError("");
    try {
      const text = await extractTextFromPDF(file);
      setInputText(text);
    } catch (err) {
      console.error("PDF extraction error:", err);
      setApiError(err.message || "Failed to read PDF. Please try another file.");
    } finally {
      setPdfLoading(false);
      // Reset input so same file can be re-uploaded
      e.target.value = "";
    }
  };

  // Copy code
  const copyCode = useCallback(() => {
    if (!result?.generated_code) return;
    navigator.clipboard.writeText(result.generated_code)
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
    a.download = `generated_code.${ext}`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }, [result]);

  // Load from history
  const loadFromHistory = (item) => {
    const historyLanguage = (item.language || "").toLowerCase();
    setResult({
      generated_code: item.generated_code,
      explanation: item.explanation,
      language: historyLanguage
    });
    setLanguage(
      SUPPORTED_LANGUAGES.includes(historyLanguage) ? historyLanguage : "python"
    );
    setInputText(item.query);
    setShowHistory(false);
    setActiveTab("generate");
    setShowMission2(false);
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

  // Clear all results and the input (Clear button)
  const clearAll = () => {
    abortActiveRequest(true);
    resetResults();
    setInputText("");
  };

  // Handle tab change: stop in-flight work but keep the user's input.
  const handleTabChange = (tab) => {
    abortActiveRequest(true);
    resetResults();
    setActiveTab(tab);
    setShowMission2(tab === "validation");
    if (tab === "generate" && !SUPPORTED_LANGUAGES.includes(language)) {
      setLanguage("python");
    }
    if (tab === "intent" && !["fr", "en"].includes(intentLanguage)) {
      setIntentLanguage("fr");
    }
  };

  // Helper: is any analyze section still loading?
  const isAnalyzing = Object.values(analyzeLoading).some(Boolean);

  // Show authentication screen if not logged in
  if (!token) {
    return (
      <div className="app">
        <header>
          <h1>🤖 AI Code Assistant</h1>
          <p>Generate and analyze code with AI</p>
        </header>

        <div className="auth-container">
          <div className="auth-box">
            <h2>{isLogin ? "Login" : "Register"}</h2>

            {authError && <div className="error-message">{authError}</div>}

            <form onSubmit={isLogin ? handleLoginSubmit : handleRegister}>
              <div className="form-group">
                <input
                  type="text"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="Username"
                  autoComplete="username"
                  required
                  disabled={loading}
                />
              </div>

              {!isLogin && (
                <div className="form-group">
                  <input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="Email"
                    autoComplete="email"
                    required
                    disabled={loading}
                  />
                </div>
              )}

              <div className="form-group">
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Password"
                  autoComplete={isLogin ? "current-password" : "new-password"}
                  required
                  disabled={loading}
                />
              </div>

              {!isLogin && (
                <div className="form-group">
                  <input
                    type="password"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder="Confirm Password"
                    autoComplete="new-password"
                    required
                    disabled={loading}
                  />
                </div>
              )}

              <button type="submit" disabled={loading} className="auth-submit-btn">
                {loading ? "Processing..." : isLogin ? "Login" : "Register"}
              </button>
            </form>

            <div className="auth-switch">
              <p>
                {isLogin ? "Don't have an account? " : "Already have an account? "}
                <button
                  type="button"
                  className="switch-btn"
                  onClick={() => { setIsLogin(!isLogin); setAuthError(""); }}
                >
                  {isLogin ? "Register" : "Login"}
                </button>
              </p>
            </div>
          </div>
        </div>
      </div>
    );
  }

  // Show Validation (Mission 2) tab as full page
  if (showMission2) {
    return (
      <div className="app">
        <header>
          <h1>🤖 AI Code Assistant</h1>
          <div className="user-info">
            <span>Welcome, <strong>{user?.username || "User"}</strong>!</span>
            <button onClick={() => handleTabChange("generate")} className="back-btn">
              ← Back to Main
            </button>
            <button onClick={handleLogout} className="logout-btn">Logout</button>
          </div>
        </header>
        <FeedbackSystem token={token} />
      </div>
    );
  }

  // ── Main workspace ──────────────────────────────────────────────────────────
  return (
    <div className="app">
      <header>
        <h1>🤖 AI Code Assistant</h1>
        <p>Generate and analyze code with AI</p>
        <div className="user-info">
          <span>Welcome, <strong>{user?.username || "User"}</strong>!</span>
          <button onClick={handleLogout} className="logout-btn">Logout</button>
        </div>
      </header>

      {/* Tab Navigation */}
      <div className="tab-navigation" role="tablist">
        {[
          { id: "generate",  label: "🚀 Generate Code" },
          { id: "analyze",   label: "🔍 Analyze Code" },
          { id: "intent",    label: "📝 Intent Analysis" },
          { id: "validation",label: "💬 Validation" },
        ].map(({ id, label }) => (
          <button
            key={id}
            role="tab"
            aria-selected={activeTab === id}
            className={`tab-btn ${activeTab === id ? "active" : ""}`}
            onClick={() => handleTabChange(id)}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="main-container">
        {/* ── Input Panel ── */}
        <div className="input-panel">

          {/* Generate: language + PDF */}
          {activeTab === "generate" && (
            <>
              <div className="language-selector">
                <label htmlFor="lang-select">Target Language:</label>
                <select
                  id="lang-select"
                  value={language}
                  onChange={(e) => setLanguage(e.target.value)}
                >
                  <option value="python">Python</option>
                  <option value="java">Java</option>
                </select>
              </div>

              <div className="pdf-upload">
                <label htmlFor="pdf-input" className="pdf-label">
                  {pdfLoading ? "⏳ Reading PDF..." : "📁 Upload PDF with requirements"}
                </label>
                <input
                  id="pdf-input"
                  type="file"
                  accept="application/pdf"
                  onChange={handlePDFUpload}
                  disabled={pdfLoading}
                  aria-label="Upload PDF assignment file"
                />
              </div>
            </>
          )}

          {/* Analyze: explanation level */}
          {activeTab === "analyze" && (
            <div className="language-selector">
              <label htmlFor="level-select">Explanation Level:</label>
              <select
                id="level-select"
                value={explainLevel}
                onChange={(e) => setExplainLevel(e.target.value)}
              >
                <option value="beginner">Beginner</option>
                <option value="intermediate">Intermediate</option>
                <option value="expert">Expert</option>
              </select>
            </div>
          )}

          {/* Intent: language picker */}
          {activeTab === "intent" && (
            <div className="language-selector">
              <label htmlFor="intent-lang">Language:</label>
              <select
                id="intent-lang"
                value={intentLanguage}
                onChange={(e) => setIntentLanguage(e.target.value)}
              >
                <option value="fr">French</option>
                <option value="en">English</option>
              </select>
            </div>
          )}

          {/* Common Textarea */}
          <div className="text-input">
            <textarea
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              aria-label="Code or text input"
              placeholder={
                activeTab === "generate"
                  ? `Describe the ${language} code you want...\n\nOr upload PDF above`
                  : activeTab === "analyze"
                  ? "Paste your code here for analysis..."
                  : "Écris ton texte ici pour analyse d'intention..."
              }
              rows={8}
            />
          </div>

          {/* Action Buttons */}
          <div className="action-buttons">
            {activeTab === "generate" && (
              <>
                <button
                  className="generate-btn"
                  onClick={() => generateCode(false)}
                  disabled={loading || !inputText.trim()}
                  aria-busy={loading}
                >
                  {loading ? "⚡ Generating..." : "🚀 Generate Code"}
                </button>
                {result && (
                  <button
                    className="regenerate-btn"
                    onClick={handleRegenerate}
                    disabled={loading}
                  >
                    🔄 Regenerate
                  </button>
                )}
              </>
            )}

            {activeTab === "analyze" && (
              <button
                className="analyze-btn"
                onClick={handleCodeAnalyze}
                disabled={isAnalyzing || !inputText.trim()}
                aria-busy={isAnalyzing}
              >
                {isAnalyzing ? "🔍 Analyzing..." : "🔍 Analyze Code"}
              </button>
            )}

            {activeTab === "intent" && (
              <button
                className="analyze-btn"
                onClick={handleTextAnalyze}
                disabled={loading || !inputText.trim()}
                aria-busy={loading}
              >
                {loading ? "📊 Analyzing..." : "📊 Analyser le Texte"}
              </button>
            )}

            {(((activeTab === "generate" || activeTab === "intent") && loading) ||
              (activeTab === "analyze" && isAnalyzing)) && (
              <button
                className="stop-btn"
                onClick={stopActiveRequest}
                aria-label="Stop the current request"
              >
                ⏹ Stop
              </button>
            )}

            <button className="clear-btn" onClick={clearAll}>
              🗑️ Clear
            </button>
          </div>

          {/* Quick Prompts */}
          {activeTab === "generate" && prompts.length > 0 && (
            <div className="quick-prompts">
              <h3>💡 Quick Examples:</h3>
              <div className="prompts-grid">
                {prompts.map((prompt, i) => (
                  <button key={i} className="prompt-btn" onClick={() => handlePromptClick(prompt)}>
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* History Button */}
          <button className="history-btn" onClick={loadHistory} aria-label="View generation history">
            📚 View History
          </button>
        </div>

        {/* ── Output Panel ── */}
        <div className="output-panel" role="region" aria-label="Results">

          {/* Global error banner with dismiss */}
          {apiError && (
            <div className="error-banner" role="alert">
              <span>{apiError}</span>
              <button className="error-dismiss" onClick={() => setApiError("")} aria-label="Dismiss error">✕</button>
            </div>
          )}

          {/* ── Generate Output ── */}
          {activeTab === "generate" && (
            loading ? (
              <div className="skeleton-wrapper" aria-label="Generating code…">
                <div className="skeleton-header" />
                <div className="skeleton-block tall" />
                <div className="skeleton-block" />
                <div className="skeleton-block short" />
              </div>
            ) : result ? (
              <>
                <div className="result-header">
                  <h2>
                    <span className="lang-badge">{result.language?.toUpperCase() || "CODE"}</span>
                    Generated Code
                  </h2>
                  <div className="actions">
                    <button className="copy-btn" onClick={copyCode} aria-label="Copy code">
                      {copied ? "✓ Copied!" : "📋 Copy"}
                    </button>
                    <button className="download-btn" onClick={downloadCode} aria-label="Download code">
                      ⬇ Download
                    </button>
                  </div>
                </div>

                <div className="code-display">
                  <pre>{result.generated_code}</pre>
                </div>

                {result.explanation && (
                  <div className="explanation">
                    <h3>📖 Explanation</h3>
                    <p>{result.explanation}</p>
                  </div>
                )}
              </>
            ) : (
              <div className="placeholder">
                <div className="placeholder-icon">👨‍💻</div>
                <h3>Your Code Will Appear Here</h3>
                <p>Type a request or upload a PDF, then click Generate Code</p>
              </div>
            )
          )}

          {/* ── Analyze Output (progressive / per-section skeleton) ── */}
          {activeTab === "analyze" && (
            <div className="analysis-results">
              {/* Show placeholder only if nothing has started yet */}
              {!isAnalyzing && !intentResult && !explanationResult && !feedbackResult && !testsResult ? (
                <div className="placeholder">
                  <div className="placeholder-icon">🔍</div>
                  <h3>Analysis Results Will Appear Here</h3>
                  <p>Paste your code and click Analyze Code</p>
                </div>
              ) : (
                <>
                  {/* Intent section */}
                  {analyzeLoading.intent ? (
                    <div className="analysis-section skeleton-wrapper" aria-label="Loading intent…">
                      <div className="skeleton-header" />
                      <div className="skeleton-block short" />
                    </div>
                  ) : intentResult ? (
                    <div className="analysis-section">
                      <h3>🎯 Intent Detected</h3>
                      <div className="intent-card">
                        {intentResult.intent?.[0] ? (
                          <>
                            <span className="intent-badge">{intentResult.intent[0].label}</span>
                            <span className="confidence">
                              {(intentResult.intent[0].score * 100).toFixed(2)}% confidence
                            </span>
                          </>
                        ) : (
                          <>
                            <span className="intent-badge">{intentResult.intent}</span>
                            <span className="confidence">
                              {(intentResult.score * 100).toFixed(2)}% confidence
                            </span>
                          </>
                        )}
                      </div>
                    </div>
                  ) : sectionErrors.intent ? (
                    <div className="analysis-section result-error">⚠ {sectionErrors.intent}</div>
                  ) : null}

                  {/* Explanation section */}
                  {analyzeLoading.explain ? (
                    <div className="analysis-section skeleton-wrapper" aria-label="Loading explanation…">
                      <div className="skeleton-header" />
                      <div className="skeleton-block tall" />
                    </div>
                  ) : explanationResult ? (
                    <div className="analysis-section">
                      <h3>📚 Explanation <span className="level-tag">{explainLevel}</span></h3>
                      <div className="explanation-card">
                        <pre>{explanationResult.explanation}</pre>
                      </div>
                    </div>
                  ) : sectionErrors.explain ? (
                    <div className="analysis-section result-error">⚠ {sectionErrors.explain}</div>
                  ) : null}

                  {/* Feedback section */}
                  {analyzeLoading.feedback ? (
                    <div className="analysis-section skeleton-wrapper" aria-label="Loading feedback…">
                      <div className="skeleton-header" />
                      <div className="skeleton-block" />
                      <div className="skeleton-block short" />
                    </div>
                  ) : feedbackResult ? (
                    <div className="analysis-section">
                      <h3>💡 Code Review</h3>
                      <div className="feedback-card">
                        <pre>{feedbackResult.feedback}</pre>
                      </div>
                    </div>
                  ) : sectionErrors.feedback ? (
                    <div className="analysis-section result-error">⚠ {sectionErrors.feedback}</div>
                  ) : null}

                  {/* Tests section */}
                  {analyzeLoading.tests ? (
                    <div className="analysis-section skeleton-wrapper" aria-label="Loading tests…">
                      <div className="skeleton-header" />
                      <div className="skeleton-block tall" />
                    </div>
                  ) : testsResult ? (
                    <div className="analysis-section">
                      <h3>🧪 Generated Tests</h3>
                      <div className="tests-card">
                        <pre>{testsResult.tests}</pre>
                      </div>
                    </div>
                  ) : sectionErrors.tests ? (
                    <div className="analysis-section result-error">⚠ {sectionErrors.tests}</div>
                  ) : null}
                </>
              )}
            </div>
          )}

          {/* ── Intent Analysis Output ── */}
          {activeTab === "intent" && (
            <div className="text-analysis-results">
              {loading ? (
                <div className="skeleton-wrapper" aria-label="Analyzing…">
                  <div className="skeleton-header" />
                  <div className="skeleton-block" />
                  <div className="skeleton-block short" />
                </div>
              ) : intentResult ? (
                <div className="analysis-section">
                  <h3>📊 Résultat de l'Analyse de Texte</h3>
                  <div className="result-display">
                    <pre>{JSON.stringify(intentResult, null, 2)}</pre>
                    {intentResult.intent?.[0] && (
                      <div className="intent-details">
                        <p><strong>🎯 Intention :</strong> {intentResult.intent[0].label}</p>
                        <p><strong>📈 Score :</strong> {(intentResult.intent[0].score * 100).toFixed(2)}%</p>
                      </div>
                    )}
                  </div>
                </div>
              ) : (
                <div className="placeholder">
                  <div className="placeholder-icon">📝</div>
                  <h3>Intent Analysis Results</h3>
                  <p>Écris ton texte et clique sur "Analyser le Texte"</p>
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* History Modal — closes on backdrop click */}
      {showHistory && (
        <div
          className="history-modal"
          role="dialog"
          aria-modal="true"
          aria-label="Generation History"
          onClick={(e) => { if (e.target === e.currentTarget) setShowHistory(false); }}
        >
          <div className="modal-content">
            <div className="modal-header">
              <h3>📚 Generation History</h3>
              <button className="close-btn" onClick={() => setShowHistory(false)} aria-label="Close history">✕</button>
            </div>
            <div className="history-list">
              {history.length === 0 ? (
                <p className="no-history">No history yet. Generate some code first!</p>
              ) : (
                history.map((item, i) => (
                  <div
                    key={i}
                    className="history-item"
                    onClick={() => loadFromHistory(item)}
                    role="button"
                    tabIndex={0}
                    onKeyDown={(e) => e.key === "Enter" && loadFromHistory(item)}
                  >
                    <div className="item-header">
                      <span className="item-lang">{item.language}</span>
                      <span className="item-time">
                        {new Date(item.timestamp).toLocaleDateString()}{" "}
                        {new Date(item.timestamp).toLocaleTimeString()}
                      </span>
                    </div>
                    <p className="item-query">{item.query}</p>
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