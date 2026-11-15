import React, { useState, useEffect, useCallback, useRef } from "react";
import axios from "axios";
import FeedbackSystem from "./feedbackSystem.jsx";
import "./App.css";

// Lazy PDF loader — only imported when user uploads a PDF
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

  // Ref to track if analyze was triggered (for progressive results)
  const analyzeStarted = useRef(false);

  const API_URL = "http://localhost:8000";

  // Language → file extension map for download (Python and Java supported)
  const LANG_EXT = { python: "py", java: "java" };

  // Abort controller ref to stop ongoing generation requests
  const abortControllerRef = useRef(null);

  // Load prompts on mount if logged in
  useEffect(() => {
    if (token) {
      axios.get(`${API_URL}/prompts`)
        .then(res => setPrompts(res.data))
        .catch(err => console.error(err));
      
      // Load user info
      loadUserInfo();
    }
  }, [token]);

  // Load user info
  const loadUserInfo = async () => {
    try {
      const response = await axios.get(`${API_URL}/users/me`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setUser(response.data);
    } catch (err) {
      console.error("Failed to load user info:", err);
    }
  };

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
      const response = await axios.post(`${API_URL}/register`, {
        username,
        email,
        password
      });
      
      // Auto login after registration
      await handleLoginSubmit(e);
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
      setAuthError(error.response?.data?.detail || "Login failed");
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
  };

  // Generate code
  const generateCode = async () => {
    if (!inputText.trim()) {
      setApiError("Please describe what you want to generate.");
      return;
    }

    setLoading(true);
    setResult(null);
    setApiError("");

    // Setup AbortController for cancel/stop support
    const controller = new AbortController();
    abortControllerRef.current = controller;

    try {
      const response = await axios.post(`${API_URL}/generate`, {
        text: inputText,
        language: language
      }, {
        headers: { Authorization: `Bearer ${token}` },
        signal: controller.signal
      });

      setResult(response.data);
      // Do NOT auto-reload history — let user open it manually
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

  // Analyze text intent (from first code)
  const handleTextAnalyze = async () => {
    if (!inputText.trim()) {
      setApiError("Please enter text to analyze.");
      return;
    }

    setLoading(true);
    setIntentResult(null);
    setApiError("");

    try {
      const response = await axios.post(`${API_URL}/analyze`, {
        text: inputText,
        language: "fr",
      }, {
        headers: { Authorization: `Bearer ${token}` }
      });
      
      setIntentResult(response.data);
      
    } catch (error) {
      console.error("Erreur analyse:", error);
      setApiError("Error analyzing text");
    } finally {
      setLoading(false);
    }
  };

  // Analyze code (comprehensive analysis from second code)
  const handleCodeAnalyze = async () => {
    if (!inputText.trim()) {
      setApiError("Please paste code to analyze.");
      return;
    }

    setApiError("");
    setSectionErrors({});

    // Reset previous results
    setIntentResult(null);
    setFeedbackResult(null);
    setTestsResult(null);
    setExplanationResult(null);

    const authHeaders = { headers: { Authorization: `Bearer ${token}` } };

    // Execute sequentially to avoid API burst rate-limits and show progressive results
    setAnalyzeLoading((p) => ({ ...p, intent: true }));
    try {
      const intentRes = await axios.post(`${API_URL}/analyze`, { text: inputText }, authHeaders);
      setIntentResult(intentRes.data);
    } catch (e) {
      console.warn("Intent analysis error:", e);
      setSectionErrors((p) => ({ ...p, intent: "Intent analysis unavailable — API error." }));
    } finally {
      setAnalyzeLoading((p) => ({ ...p, intent: false }));
    }

    setAnalyzeLoading((p) => ({ ...p, explain: true }));
    try {
      const explainRes = await axios.post(`${API_URL}/code/explain`, { code: inputText, level: explainLevel }, authHeaders);
      setExplanationResult(explainRes.data);
    } catch (e) {
      console.warn("Explanation error:", e);
      setSectionErrors((p) => ({ ...p, explain: "Explanation unavailable — API error." }));
    } finally {
      setAnalyzeLoading((p) => ({ ...p, explain: false }));
    }

    setAnalyzeLoading((p) => ({ ...p, feedback: true }));
    try {
      const feedbackRes = await axios.post(`${API_URL}/code/feedback`, { code: inputText }, authHeaders);
      setFeedbackResult(feedbackRes.data);
    } catch (e) {
      console.warn("Feedback error:", e);
      setSectionErrors((p) => ({ ...p, feedback: "Feedback unavailable — API error." }));
    } finally {
      setAnalyzeLoading((p) => ({ ...p, feedback: false }));
    }

    setAnalyzeLoading((p) => ({ ...p, tests: true }));
    try {
      const testsRes = await axios.post(`${API_URL}/code/tests`, { code: inputText }, authHeaders);
      setTestsResult(testsRes.data);
    } catch (e) {
      console.warn("Tests error:", e);
      setSectionErrors((p) => ({ ...p, tests: "Test generation unavailable — API error." }));
    } finally {
      setAnalyzeLoading((p) => ({ ...p, tests: false }));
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
      setApiError("Failed to read PDF. Please try another file.");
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
    URL.revokeObjectURL(url);
  }, [result]);

  // Load from history
  const loadFromHistory = (item) => {
    setResult({
      generated_code: item.generated_code,
      explanation: item.explanation,
      language: item.language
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
        <FeedbackSystem />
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
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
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
                  onClick={generateCode}
                  disabled={loading || !inputText.trim()}
                  aria-busy={loading}
                >
                  {loading ? "⚡ Generating..." : "🚀 Generate Code"}
                </button>
                {result && (
                  <button
                    className="regenerate-btn"
                    onClick={generateCode}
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

            {loading && (
              <button
                className="stop-btn"
                onClick={stopGeneration}
                aria-label="Arrêter la génération"
              >
                ⏹ Stop
              </button>
            )}

            <button className="clear-btn" onClick={clearResults}>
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