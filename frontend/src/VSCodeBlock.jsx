import React from "react";

// VS Code Dark+ Tokenizer
export function tokenizeCodeLine(line) {
  const pattern = /("""[\s\S]*?"""|'''[\s\S]*?'''|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|(\/\/.*$|#.*$)|(\b(?:if|else|elif|for|while|return|break|continue|try|except|finally|raise|throw|throws|switch|case|default|in|is|not|and|or)\b)|(\b(?:def|class|import|from|as|lambda|pass|yield|with|public|private|protected|static|final|new|package|interface|extends|implements)\b)|(\b(?:int|float|double|boolean|bool|str|char|void|long|short|byte|String|List|Map|Set|Dict|Array|Object|Integer|Double|Boolean)\b)|(\b(?:True|False|None|true|false|null|this|self|super)\b)|(\b\d+(?:\.\d+)?\b)|(\b[a-zA-Z_]\w*(?=\s*\())/g;

  const parts = [];
  let lastIndex = 0;
  let match;

  while ((match = pattern.exec(line)) !== null) {
    if (match.index > lastIndex) {
      parts.push({ text: line.substring(lastIndex, match.index), type: "plain" });
    }
    const [full, str, comment, control, declare, type, constant, number, func] = match;
    let tokenType = "plain";
    if (str) tokenType = "string";
    else if (comment) tokenType = "comment";
    else if (control) tokenType = "control";
    else if (declare) tokenType = "keyword";
    else if (type) tokenType = "type";
    else if (constant) tokenType = "constant";
    else if (number) tokenType = "number";
    else if (func) tokenType = "function";

    parts.push({ text: full, type: tokenType });
    lastIndex = pattern.lastIndex;
  }

  if (lastIndex < line.length) {
    parts.push({ text: line.substring(lastIndex), type: "plain" });
  }

  return parts;
}

/**
 * VSCodeBlock: Displays code with macOS SF Mono font, line numbers, and VS Code Dark+ syntax colors.
 */
export function VSCodeBlock({ code }) {
  if (!code) return null;

  // Clean think tags and strip markdown code fences cleanly
  let clean = code.replace(/<think>[\s\S]*?<\/think>/gi, "").trim();
  const fenceMatch = clean.match(/```(?:[a-zA-Z0-9_-]+)?\r?\n([\s\S]*?)```/);
  if (fenceMatch) {
    clean = fenceMatch[1].trim();
  } else {
    clean = clean
      .replace(/^```(?:\w+)?\r?\n?/, "")
      .replace(/\r?\n?```$/, "")
      .trim();
  }

  const lines = clean.split("\n");

  return (
    <div className="vscode-container">
      <div className="vscode-lines">
        {lines.map((line, idx) => {
          const parts = tokenizeCodeLine(line);
          return (
            <div key={idx} className="vscode-line">
              <span className="vscode-line-num">{idx + 1}</span>
              <span className="vscode-line-code">
                {parts.length === 0 ? (
                  "\u00A0"
                ) : (
                  parts.map((p, pIdx) => (
                    <span key={pIdx} className={`tok-${p.type}`}>
                      {p.text}
                    </span>
                  ))
                )}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

/**
 * MarkdownCodeRenderer: Parses structured text (explanations, feedbacks)
 * and renders embedded code blocks with full VS Code syntax highlighting.
 */
export function MarkdownCodeRenderer({ text }) {
  if (!text) return null;

  // Split text by markdown code fences
  const parts = text.split(/(```(?:\w+)?\n[\s\S]*?```)/g);

  return (
    <div className="markdown-code-flow">
      {parts.map((part, idx) => {
        if (part.startsWith("```")) {
          return (
            <div key={idx} className="embedded-code-card">
              <VSCodeBlock code={part} />
            </div>
          );
        }
        return (
          <p key={idx} className="prose-paragraph">
            {part.trim()}
          </p>
        );
      })}
    </div>
  );
}

export default VSCodeBlock;
