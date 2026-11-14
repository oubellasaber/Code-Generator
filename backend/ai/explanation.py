# backend/ai/explanation.py
import re

def generate_detailed_explanation(code: str) -> str:
    """
    Generates numbered explanation for each line of code.
    Includes HTML-style spans for frontend CSS styling.
    """
    explanation = []
    for idx, line in enumerate(code.splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue

        if stripped.startswith("def "):
            func_name = re.findall(r"def (\w+)\(", stripped)
            params = re.findall(r"\((.*?)\)", stripped)
            explanation.append(
                f"{idx}. <strong>def</strong> <span class='param'>{func_name[0]}</span> "
                f"(<span class='param'>{params[0]}</span>) — <span class='role'>Defines a function</span>"
            )
        elif stripped.startswith("return"):
            explanation.append(
                f"{idx}. <strong>return</strong> — <span class='role'>Returns a value from the function</span>"
            )
        elif "=" in stripped and not stripped.startswith("#"):
            explanation.append(
                f"{idx}. <span class='param'>{stripped.split('=')[0].strip()}</span> "
                f"= ... — <span class='role'>Assigns a value to a variable</span>"
            )
        elif stripped.startswith("for ") or stripped.startswith("while "):
            explanation.append(
                f"{idx}. {stripped} — <span class='role'>Loop structure</span>"
            )
        elif stripped.startswith("if "):
            explanation.append(
                f"{idx}. {stripped} — <span class='role'>Conditional statement</span>"
            )
        elif stripped.startswith("#"):
            explanation.append(
                f"{idx}. Comment — <span class='role'>{stripped[1:].strip()}</span>"
            )
        else:
            explanation.append(
                f"{idx}. {stripped} — <span class='role'>Executes an instruction</span>"
            )

    return "\n".join(explanation)
