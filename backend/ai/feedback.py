from transformers import pipeline

_feedback_model = None

def give_feedback(code: str):
    global _feedback_model

    if _feedback_model is None:
        _feedback_model = pipeline(
            "text2text-generation",
            model="google/flan-t5-small"
        )

    prompt = f"Give constructive feedback about this code:\n{code}"

    result = _feedback_model(prompt, max_length=256)
    return result[0]["generated_text"]




