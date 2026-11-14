from transformers import pipeline

_explainer = None

def explain_code(code: str, level: str = "beginner"):
    global _explainer

    if _explainer is None:
        _explainer = pipeline(
            "text2text-generation",
            model="google/flan-t5-small"
        )

    level_prompt = {
        "beginner": "Explain this code very simply for a beginner:",
        "intermediate": "Explain this code with some technical details:",
        "expert": "Explain this code in a detailed and technical way:"
    }

    prompt = f"{level_prompt.get(level, level_prompt['beginner'])}\n{code}"

    result = _explainer(prompt, max_length=256)
    return result[0]["generated_text"]