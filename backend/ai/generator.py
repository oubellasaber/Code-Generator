# backend/ai/generator.py
from ai.model import code_generator

def generate_with_ai(prompt: str, language: str) -> str:
    """
    Generate ONE clean and correct solution.
    No duplicates. No explanations. No extra functions.
    """

    strict_prompt = f"""
You are a professional programmer.

Task:
{prompt}

Rules:
- Write ONE correct {language} function only
- Do NOT write multiple solutions
- Do NOT write explanations
- Do NOT use input() or print()
- Return ONLY the code

Code:
"""

    result = code_generator(
        strict_prompt,
        max_new_tokens=120,       # VERY IMPORTANT
        do_sample=False,          # disables randomness
        temperature=0.0,          # deterministic
        eos_token_id=code_generator.tokenizer.eos_token_id
    )

    text = result[0]["generated_text"]

    # Remove prompt from output
    text = text.replace(strict_prompt, "").strip()

    # Safety cleanup (last line protection)
    lines = []
    for line in text.splitlines():
        if line.strip().startswith(("def ", "class ", "import ", "from ")):
            lines.append(line)
        elif lines:
            lines.append(line)

    return "\n".join(lines).strip()
