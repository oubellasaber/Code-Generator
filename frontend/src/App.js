import React, { useState, useEffect } from "react";
import axios from "axios";
import { getDocument, GlobalWorkerOptions } from "pdfjs-dist";
import pdfWorker from "pdfjs-dist/build/pdf.worker.entry";
//import FeedbackSystem from './FeedbackSystem';
import FeedbackSystem from "./feedbackSystem.jsx";
import "./App.css";

// Set PDF worker
GlobalWorkerOptions.workerSrc = pdfWorker;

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
  const [prompts, setPrompts] = useState([]);
  const [history, setHistory] = useState([]);
  const [showHistory, setShowHistory] = useState(false);
  const [copied, setCopied] = useState(false);
  const [authError, setAuthError] = useState("");
  const [apiError, setApiError] = useState("");

  // State for Code Analysis
  const [explainLevel, setExplainLevel] = useState("beginner");
  const [intentResult, setIntentResult] = useState(null);
  const [feedbackResult, setFeedbackResult] = useState(null);
  const [testsResult, setTestsResult] = useState(null);
  const [explanationResult, setExplanationResult] = useState(null);
  
  // State for navigation and tabs
  const [activeTab, setActiveTab] = useState("generate"); // "generate", "analyze", "mission1", "mission2"
  const [showMission2, setShowMission2] = useState(false);

  const API_URL = "http://localhost:8000";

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
      alert("Please enter what you want to code!");
      return;
    }

    setLoading(true);
    setResult(null);
    setApiError("");

    try {
      const response = await axios.post(`${API_URL}/generate`, {
        text: inputText,
        language: language
      }, {
        headers: { Authorization: `Bearer ${token}` }
      });

      setResult(response.data);
      
      // Reload history to show new entry
      await loadHistory();

    } catch (error) {
      console.error("Error:", error);
      setApiError(error.response?.data?.detail || "Error generating code");
    } finally {
      setLoading(false);
    }
  };

  // Analyze text intent (from first code)
  const handleTextAnalyze = async () => {
    if (!inputText.trim()) {
      alert("Please enter text to analyze!");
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
      alert("Please enter code to analyze!");
      return;
    }

    setLoading(true);
    setApiError("");

    try {
      // Reset previous results
      setIntentResult(null);
      setFeedbackResult(null);
      setTestsResult(null);
      setExplanationResult(null);

      const authHeaders = { headers: { Authorization: `Bearer ${token}` } };

      // Execute sequentially to avoid API burst rate-limits and show progressive results
      try {
        const intentRes = await axios.post(`${API_URL}/analyze`, { text: inputText }, authHeaders);
        setIntentResult(intentRes.data);
      } catch (e) {
        console.warn("Intent analysis error:", e);
      }

      try {
        const explainRes = await axios.post(`${API_URL}/code/explain`, { code: inputText, level: explainLevel }, authHeaders);
        setExplanationResult(explainRes.data);
      } catch (e) {
        console.warn("Explanation error:", e);
      }

      try {
        const feedbackRes = await axios.post(`${API_URL}/code/feedback`, { code: inputText }, authHeaders);
        setFeedbackResult(feedbackRes.data);
      } catch (e) {
        console.warn("Feedback error:", e);
      }

      try {
        const testsRes = await axios.post(`${API_URL}/code/tests`, { code: inputText }, authHeaders);
        setTestsResult(testsRes.data);
      } catch (e) {
        console.warn("Tests error:", e);
      }

    } catch (error) {
      console.error("Error:", error);
      setApiError(error.response?.data?.detail || "Error analyzing code");
    } finally {
      setLoading(false);
    }
  };

  // PDF Upload
  const handlePDFUpload = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    if (file.type !== "application/pdf") {
      alert("Please upload a PDF file!");
      return;
    }

    const fileReader = new FileReader();
    fileReader.onload = async function () {
      const typedArray = new Uint8Array(this.result);
      const pdf = await getDocument({ data: typedArray }).promise;

      let textContent = "";
      for (let i = 1; i <= pdf.numPages; i++) {
        const page = await pdf.getPage(i);
        const text = await page.getTextContent();
        const pageText = text.items.map((item) => item.str).join(" ");
        textContent += pageText + "\n";
      }

      setInputText(textContent);
    };
    fileReader.readAsArrayBuffer(file);
  };

  // Copy code
  const copyCode = () => {
    if (!result?.generated_code) return;
    
    navigator.clipboard.writeText(result.generated_code)
      .then(() => {
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
      })
      .catch(err => {
        console.error("Copy failed:", err);
      });
  };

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
    setResult(null);
    setIntentResult(null);
    setFeedbackResult(null);
    setTestsResult(null);
    setExplanationResult(null);
    setInputText("");
    setApiError("");
  };

  // Handle tab change
  const handleTabChange = (tab) => {
    setActiveTab(tab);
    if (tab === "mission2") {
      setShowMission2(true);
    } else {
      setShowMission2(false);
    }
    clearResults();
  };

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
                    required
                    disabled={loading}
                  />
                </div>
              )}

              <button type="submit" disabled={loading} className="auth-submit-btn">
                {loading ? "Processing..." : (isLogin ? "Login" : "Register")}
              </button>
            </form>

            <div className="auth-switch">
              <p>
                {isLogin ? "Don't have an account? " : "Already have an account? "}
                <button 
                  type="button" 
                  className="switch-btn"
                  onClick={() => {
                    setIsLogin(!isLogin);
                    setAuthError("");
                  }}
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

  // Show Mission 2 if selected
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
            <button onClick={handleLogout} className="logout-btn">
              Logout
            </button>
          </div>
        </header>
        <FeedbackSystem />
      </div>
    );
  }

  // Main app when logged in
  return (
    <div className="app">
      <header>
        <h1>🤖 AI Code Assistant</h1>
        <p>Generate and analyze code with AI</p>
        <div className="user-info">
          <span>Welcome, <strong>{user?.username || "User"}</strong>!</span>
          <button onClick={handleLogout} className="logout-btn">
            Logout
          </button>
        </div>
      </header>

      {/* Tab Navigation */}
      <div className="tab-navigation">
        <button 
          className={`tab-btn ${activeTab === "generate" ? "active" : ""}`}
          onClick={() => handleTabChange("generate")}
        >
          🚀 Generate Code
        </button>
        <button 
          className={`tab-btn ${activeTab === "analyze" ? "active" : ""}`}
          onClick={() => handleTabChange("analyze")}
        >
          🔍 Analyze Code
        </button>
        <button 
          className={`tab-btn ${activeTab === "mission1" ? "active" : ""}`}
          onClick={() => handleTabChange("mission1")}
        >
          📝 Text Analysis (Mission 1)
        </button>
        <button 
          className={`tab-btn ${activeTab === "mission2" ? "active" : ""}`}
          onClick={() => handleTabChange("mission2")}
        >
          💬 Feedback System (Mission 2)
        </button>
      </div>

      <div className="main-container">
        {/* Input Panel */}
        <div className="input-panel">
          {activeTab === "generate" && (
            <>
              <div className="language-selector">
                <label>Target Language:</label>
                <select value={language} onChange={(e) => setLanguage(e.target.value)}>
                  <option value="python">Python</option>
                  <option value="java">Java</option>
                  <option value="javascript">JavaScript</option>
                  <option value="cpp">C++</option>
                </select>
              </div>

              <div className="pdf-upload">
                <input type="file" accept="application/pdf" onChange={handlePDFUpload} />
                <p>📁 Upload PDF with code requirements</p>
              </div>
            </>
          )}

          {(activeTab === "analyze" || activeTab === "mission1") && (
            <div className="language-selector">
              <label>
                {activeTab === "analyze" ? "Explanation Level:" : "Language:"}
              </label>
              {activeTab === "analyze" ? (
                <select 
                  value={explainLevel} 
                  onChange={(e) => setExplainLevel(e.target.value)}
                >
                  <option value="beginner">Beginner</option>
                  <option value="intermediate">Intermediate</option>
                  <option value="expert">Expert</option>
                </select>
              ) : (
                <select value={language} onChange={(e) => setLanguage(e.target.value)}>
                  <option value="fr">French</option>
                  <option value="en">English</option>
                </select>
              )}
            </div>
          )}

          {/* Common Text Input */}
          <div className="text-input">
            <textarea
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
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
            {activeTab === "generate" ? (
              <button 
                className="generate-btn"
                onClick={generateCode}
                disabled={loading || !inputText.trim()}
              >
                {loading ? "⚡ Generating..." : "🚀 Generate Code"}
              </button>
            ) : activeTab === "analyze" ? (
              <button 
                className="analyze-btn"
                onClick={handleCodeAnalyze}
                disabled={loading || !inputText.trim()}
              >
                {loading ? "🔍 Analyzing..." : "🔍 Analyze Code"}
              </button>
            ) : (
              <button 
                className="analyze-btn"
                onClick={handleTextAnalyze}
                disabled={loading || !inputText.trim()}
              >
                {loading ? "📊 Analyzing..." : "📊 Analyser le Texte"}
              </button>
            )}
            
            <button className="clear-btn" onClick={clearResults}>
              🗑️ Clear
            </button>
          </div>

          {/* Quick Prompts for Generate Tab */}
          {activeTab === "generate" && (
            <div className="quick-prompts">
              <h3>💡 Quick Examples:</h3>
              <div className="prompts-grid">
                {prompts.map((prompt, i) => (
                  <button
                    key={i}
                    className="prompt-btn"
                    onClick={() => handlePromptClick(prompt)}
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* History Button */}
          <button className="history-btn" onClick={loadHistory}>
            📚 View History
          </button>
        </div>

        {/* Output Panel */}
        <div className="output-panel">
          {apiError && <div className="error-banner">{apiError}</div>}
          
          {activeTab === "generate" ? (
            // Generate Code Output
            result ? (
              <>
                <div className="result-header">
                  <h2>
                    <span className="lang-badge">{result.language?.toUpperCase() || "CODE"}</span>
                    Generated Code
                  </h2>
                  <div className="actions">
                    <button className="copy-btn" onClick={copyCode}>
                      {copied ? "✓ Copied!" : "📋 Copy"}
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
                <p>Type a request or upload PDF, then click Generate Code</p>
              </div>
            )
          ) : activeTab === "analyze" ? (
            // Analyze Code Output (comprehensive)
            <div className="analysis-results">
              {intentResult || feedbackResult || testsResult || explanationResult ? (
                <>
                  {intentResult && (
                    <div className="analysis-section">
                      <h3>🎯 Intent Detected</h3>
                      <div className="intent-card">
                        {intentResult.intent && intentResult.intent[0] ? (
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
                  )}

                  {explanationResult && (
                    <div className="analysis-section">
                      <h3>📚 Explanation ({explainLevel})</h3>
                      <div className="explanation-card">
                        <pre>{explanationResult.explanation}</pre>
                      </div>
                    </div>
                  )}

                  {feedbackResult && (
                    <div className="analysis-section">
                      <h3>💡 Feedback</h3>
                      <div className="feedback-card">
                        <pre>{feedbackResult.feedback}</pre>
                      </div>
                    </div>
                  )}

                  {testsResult && (
                    <div className="analysis-section">
                      <h3>🧪 Generated Tests</h3>
                      <div className="tests-card">
                        <pre>{testsResult.tests}</pre>
                      </div>
                    </div>
                  )}
                </>
              ) : (
                <div className="placeholder">
                  <div className="placeholder-icon">🔍</div>
                  <h3>Analysis Results Will Appear Here</h3>
                  <p>Paste your code and click Analyze Code</p>
                </div>
              )}
            </div>
          ) : (
            // Mission 1 Text Analysis Output
            <div className="text-analysis-results">
              {intentResult ? (
                <div className="analysis-section">
                  <h3>📊 Résultat de l'Analyse de Texte</h3>
                  <div className="result-display">
                    <pre>{JSON.stringify(intentResult, null, 2)}</pre>
                    {intentResult.intent && intentResult.intent[0] && (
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
                  <h3>Texte Analysis Results</h3>
                  <p>Écris ton texte et clique sur "Analyser le Texte"</p>
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* History Modal */}
      {showHistory && (
        <div className="history-modal">
          <div className="modal-content">
            <div className="modal-header">
              <h3>📚 Generation History</h3>
              <button className="close-btn" onClick={() => setShowHistory(false)}>✕</button>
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
                  >
                    <div className="item-header">
                      <span className="item-lang">{item.language}</span>
                      <span className="item-time">
                        {new Date(item.timestamp).toLocaleDateString()} {new Date(item.timestamp).toLocaleTimeString()}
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