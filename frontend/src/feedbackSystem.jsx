import React, { useState, useEffect } from "react";
import {
  CheckCircle,
  XCircle,
  AlertTriangle,
  Info,
  Zap,
  Eye,
  Edit3,
  MessageSquare,
  FileCheck,
  Code,
} from "lucide-react";
import { VSCodeBlock, tokenizeCodeLine } from "./VSCodeBlock.jsx";
import "./App.css";

async function readError(response) {
  try {
    const data = await response.json();
    if (Array.isArray(data.detail)) {
      return data.detail
        .map((item) => item?.msg || item?.message || String(item))
        .join("; ");
    }
    if (typeof data.detail === "string") {
      return data.detail;
    }
  } catch {
    // Fall through to the status code.
  }
  return `HTTP ${response.status}`;
}

const FeedbackSystem = ({ token = "" }) => {
  const [code, setCode] = useState("");
  const [isEditing, setIsEditing] = useState(false);
  const [annotations, setAnnotations] = useState([]);
  const [validationResults, setValidationResults] = useState(null);
  const [isValidating, setIsValidating] = useState(false);
  const [isCorrecting, setIsCorrecting] = useState(false);
  const [correctedCode, setCorrectedCode] = useState("");
  const [feedbackType, setFeedbackType] = useState("positive");
  const [feedbackComment, setFeedbackComment] = useState("");
  const [rating, setRating] = useState(5);
  const [appliedFixes, setAppliedFixes] = useState([]);
  const [highlightedLine, setHighlightedLine] = useState(null);
  const [statusMessage, setStatusMessage] = useState(null); // { type: 'error' | 'success', text: string }
  const [validationLanguage, setValidationLanguage] = useState("python");
  const [codeId, setCodeId] = useState("");

  useEffect(() => {
    const exampleCode = `def calculate_fibonacci(n):
    if n <= 0:
        return 0
    if n == 1:
        return 1
    a,b=0,1
    for i in range(2,n+1):
        a,b=b,a+b
    return b

def main():
    result=calculate_fibonacci(10)
    print(result)

main()`;
    setCode(exampleCode);
  }, []);

  // ✅ Mets l’URL correcte selon ton backend:
  // - Si tu as main.py avec prefix "/api" + feedback_routes prefix "/feedback" => /api/feedback/validate
  const API_BASE = "http://localhost:8000";
  const VALIDATE_URL = `${API_BASE}/api/feedback/validate`;
  const CORRECTION_URL = `${API_BASE}/api/correction/`;
  const SUBMIT_FEEDBACK_URL = `${API_BASE}/api/feedback/feedback`;
  const requestHeaders = {
    "Content-Type": "application/json",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };

  const validateCode = async () => {
    setIsValidating(true);
    setAnnotations([]);
    setStatusMessage(null);

    try {
      const response = await fetch(VALIDATE_URL, {
        method: "POST",
        headers: requestHeaders,
        body: JSON.stringify({ code, language: validationLanguage }),
      });

      if (!response.ok) {
        throw new Error(await readError(response));
      }

      const data = await response.json();
      setAnnotations(data.annotations || []);
      setValidationResults({
        valid: data.valid,
        syntax_valid: data.valid,
        quality_score: data.quality_score,
        total_issues: data.total_issues,
        model: data.model,
      });
      setCodeId(`code-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`);
      // A new validation invalidates any previous correction.
      setCorrectedCode("");
      setAppliedFixes([]);
    } catch (err) {
      console.error(err);
      setStatusMessage({
        type: "error",
        text:
          err.message ||
          "Erreur de validation backend. Vérifiez que le serveur est démarré.",
      });
    }

    setIsValidating(false);
  };

  const autoCorrect = async () => {
    setIsCorrecting(true);
    setStatusMessage(null);

    try {
      const response = await fetch(CORRECTION_URL, {
        method: "POST",
        headers: requestHeaders,
        body: JSON.stringify({ code, language: validationLanguage }),
      });

      if (!response.ok) {
        throw new Error(await readError(response));
      }

      const data = await response.json();
      setCorrectedCode(data.corrected_code || "");
      setAppliedFixes(
        data.model ? [`Correction générée par ${data.model}`] : []
      );
    } catch (err) {
      console.error(err);
      setStatusMessage({
        type: "error",
        text:
          err.message ||
          "Erreur de correction backend. Vérifiez le service de correction.",
      });
    }

    setIsCorrecting(false);
  };

  const applyCorrection = () => {
    setCode(correctedCode);
    setCorrectedCode("");
    setAppliedFixes([]);
    setAnnotations([]);
    setValidationResults(null);
  };

  const submitFeedback = async () => {
    setStatusMessage(null);
    try {
      const response = await fetch(SUBMIT_FEEDBACK_URL, {
        method: "POST",
        headers: requestHeaders,
        body: JSON.stringify({
          code_id: codeId || "manual",
          type: feedbackType,
          comment: feedbackComment,
          rating,
        }),
      });

      if (!response.ok) {
        throw new Error(await readError(response));
      }

      setStatusMessage({ type: "success", text: "✅ Feedback enregistré avec succès !" });
      setFeedbackComment("");
      setRating(5);
    } catch (err) {
      console.error(err);
      setStatusMessage({
        type: "error",
        text:
          err.message ||
          "Erreur lors de l'envoi du feedback au backend.",
      });
    }
  };

  const getAnnotationIcon = (type) => {
    switch (type) {
      case "error":
        return <XCircle className="icon icon-red" size={16} />;
      case "warning":
        return <AlertTriangle className="icon icon-yellow" size={16} />;
      case "info":
        return <Info className="icon icon-blue" size={16} />;
      case "suggestion":
        return <MessageSquare className="icon icon-purple" size={16} />;
      default:
        return <Info className="icon icon-gray" size={16} />;
    }
  };

  const getLineAnnotations = (lineNumber) =>
    annotations.filter((ann) => ann.line === lineNumber);

  const score = validationResults?.quality_score ?? 0;
  const scorePct = Math.max(0, Math.min(100, score * 10));
  const scoreClass =
    score >= 8 ? "bar-green" : score >= 6 ? "bar-yellow" : "bar-red";

  return (
    <div className="fs-page">
      <div className="fs-container">
        <div className="fs-header">
          <div className="fs-headerRow">
            <FileCheck className="fs-logoIcon" size={32} />
            <h1 className="fs-title">Feedback & Validation</h1>
          </div>
          <p className="fs-subtitle">
            Validation automatique, corrections et système d&apos;annotations
          </p>
          <div className="fs-language">
            <label htmlFor="validation-language">Langage :</label>
            <select
              id="validation-language"
              value={validationLanguage}
              onChange={(e) => {
                setValidationLanguage(e.target.value);
                setAnnotations([]);
                setValidationResults(null);
                setCorrectedCode("");
                setAppliedFixes([]);
                setCodeId("");
                setStatusMessage(null);
              }}
            >
              <option value="python">Python</option>
              <option value="java">Java</option>
            </select>
          </div>
        </div>

        {statusMessage && (
          <div
            className={`fs-status-banner ${statusMessage.type === "success" ? "fs-status-success" : "fs-status-error"}`}
            role="alert"
          >
            <span>{statusMessage.text}</span>
            <button
              className="fs-status-dismiss"
              onClick={() => setStatusMessage(null)}
              aria-label="Fermer"
            >
              ✕
            </button>
          </div>
        )}

        <div className="fs-grid">
          <div className="fs-left">
            <div className="fs-card">
              <div className="fs-cardTop">
                <h2 className="fs-cardTitle">
                  <Code size={20} className="fs-cardTitleIcon" /> Code à valider
                </h2>

                <div className="fs-actions">
                  <button
                    type="button"
                    onClick={() => setIsEditing(!isEditing)}
                    className="btn btn-secondary"
                    title={isEditing ? "Afficher la coloration syntaxique VS Code" : "Modifier le code source"}
                  >
                    {isEditing ? (
                      <>
                        <Eye size={16} /> Coloration VS Code
                      </>
                    ) : (
                      <>
                        <Edit3 size={16} /> Modifier
                      </>
                    )}
                  </button>

                  <button
                    onClick={() => {
                      setIsEditing(false);
                      validateCode();
                    }}
                    disabled={isValidating || !code.trim()}
                    className="btn btn-blue"
                  >
                    {isValidating ? (
                      <>
                        <span className="spinner" /> Validation...
                      </>
                    ) : (
                      <>
                        <Eye size={16} /> Valider
                      </>
                    )}
                  </button>

                  <button
                    onClick={() => {
                      setIsEditing(false);
                      autoCorrect();
                    }}
                    disabled={isCorrecting || !annotations.length}
                    className="btn btn-purple"
                  >
                    {isCorrecting ? (
                      <>
                        <span className="spinner" /> Correction...
                      </>
                    ) : (
                      <>
                        <Zap size={16} /> Corriger
                      </>
                    )}
                  </button>
                </div>
              </div>

              <div className="codeBox">
                <div className="codeBoxInner">
                  <div className="lineNums">
                    {code.split("\n").map((_, idx) => {
                      const lineAnns = getLineAnnotations(idx + 1);
                      const hasAnn = lineAnns.length > 0;
                      return (
                        <div
                          key={idx}
                          className={`lineNumRow ${highlightedLine === idx + 1 ? "active" : ""}`}
                          onMouseEnter={() => setHighlightedLine(idx + 1)}
                          onMouseLeave={() => setHighlightedLine(null)}
                        >
                          <span className={hasAnn ? "lineNum hot" : "lineNum"}>
                            {idx + 1}
                          </span>
                          {hasAnn ? <span className="pulseDot" /> : null}
                        </div>
                      );
                    })}
                  </div>

                  {!isEditing ? (
                    <div
                      className="codeAreaHighlight"
                      onClick={() => setIsEditing(true)}
                      title="Cliquez pour modifier le code"
                    >
                      {code.split("\n").map((line, idx) => {
                        const parts = tokenizeCodeLine(line);
                        const isHl = highlightedLine === idx + 1;
                        return (
                          <div
                            key={idx}
                            className={`codeHighlightLine ${isHl ? "highlighted" : ""}`}
                          >
                            {parts.length === 0 ? (
                              "\u00A0"
                            ) : (
                              parts.map((p, pIdx) => (
                                <span key={pIdx} className={`tok-${p.type}`}>
                                  {p.text}
                                </span>
                              ))
                            )}
                          </div>
                        );
                      })}
                    </div>
                  ) : (
                    <textarea
                      value={code}
                      onChange={(e) => setCode(e.target.value)}
                      onBlur={() => setIsEditing(false)}
                      className="codeArea"
                      autoFocus
                      spellCheck={false}
                    />
                  )}
                </div>
              </div>

              {annotations.length > 0 && (
                <div className="fs-annotations">
                  <h3 className="fs-annotationsTitle">
                    Annotations ({annotations.length})
                  </h3>
                  {annotations.map((ann, index) => (
                    <div
                      key={`${ann.line}-${ann.type}-${index}`}
                      className={`fs-annotation severity-${ann.severity || "info"} ${
                        highlightedLine === ann.line ? "is-active" : ""
                      }`}
                      onMouseEnter={() => setHighlightedLine(ann.line)}
                      onMouseLeave={() => setHighlightedLine(null)}
                    >
                      {getAnnotationIcon(ann.type)}
                      <span className="fs-annotation-line">
                        {ann.line > 0 ? `Ligne ${ann.line}` : "Global"}
                      </span>
                      <span className="fs-annotation-message">{ann.message}</span>
                    </div>
                  ))}
                </div>
              )}

              {validationResults && (
                <div className="resultCard">
                  <div className="resultRow">
                    <div className="resultLeft">
                      <div className="resultStatus">
                        {validationResults.syntax_valid ? (
                          <CheckCircle className="icon icon-green" size={20} />
                        ) : (
                          <XCircle className="icon icon-red" size={20} />
                        )}
                        <span className="resultText">
                          {validationResults.syntax_valid
                            ? "Syntaxe valide"
                            : "Erreur de syntaxe"}
                        </span>
                      </div>

                      <div className="resultMeta">
                        {annotations.length} annotation(s)
                      </div>
                    </div>

                    <div className="resultRight">
                      <span className="resultLabel">Qualité:</span>
                      <div className="pill">
                        <span className="pillScore">{score}/10</span>
                        <div className="barBg">
                          <div
                            className={`barFill ${scoreClass}`}
                            style={{ width: `${scorePct}%` }}
                          />
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </div>

            {correctedCode && (
              <div className="fs-card fs-card-green">
                <div className="fs-cardTop">
                  <h2 className="fs-cardTitle">
                    <Zap size={20} className="fs-cardTitleIcon" /> Code corrigé
                  </h2>

                  <button onClick={applyCorrection} className="btn btn-green">
                    <CheckCircle size={16} /> Appliquer
                  </button>
                </div>

                <div className="codePreview">
                  <VSCodeBlock code={correctedCode} />
                </div>

                <div className="fixes">
                  <h3 className="fixesTitle">Détails de la correction :</h3>
                  {appliedFixes.map((fix, idx) => (
                    <div key={idx} className="fixRow">
                      <CheckCircle size={16} className="icon icon-green" />
                      <span>{fix}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          <div className="fs-right">
            {/* Feedback form (affiché après validation) */}
            {validationResults && (
              <div className="fs-card">
                <h2 className="fs-cardTitle">💬 Donner un feedback</h2>

                <label className="fs-label">Type</label>
                <select
                  className="fs-input"
                  value={feedbackType}
                  onChange={(e) => setFeedbackType(e.target.value)}
                >
                  <option value="">-- Choisir --</option>
                  <option value="positive">👍 Positif</option>
                  <option value="negative">👎 Négatif</option>
                  <option value="suggestion">💡 Suggestion</option>
                </select>

                <label className="fs-label">Commentaire</label>
                <textarea
                  className="fs-input"
                  rows={4}
                  value={feedbackComment}
                  onChange={(e) => setFeedbackComment(e.target.value)}
                  placeholder="Écris ton commentaire..."
                />

                <label className="fs-label">Note (1 à 5)</label>
                <input
                  className="fs-input"
                  type="number"
                  min="1"
                  max="5"
                  value={rating}
                  onChange={(e) => setRating(Number(e.target.value))}
                />

                <button
                  className="btn btn-blue"
                  onClick={submitFeedback}
                  disabled={!feedbackType}
                  style={{ marginTop: "12px", width: "100%" }}
                >
                  Envoyer le feedback
                </button>
              </div>
            )}
          </div>

        </div>
      </div>
    </div>
  );
};

export default FeedbackSystem;