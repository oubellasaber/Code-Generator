from transformers import pipeline

_classifier = None

def analyze_text(text: str):
    global _classifier

    if _classifier is None:
        _classifier = pipeline(
            "zero-shot-classification",
            model="typeform/distilbert-base-uncased-mnli"
        )

    labels = [
        "explain code",
        "generate tests",
        "give feedback",
        "general question"
    ]

    result = _classifier(text, labels)

    return {
        "intent": result["labels"][0],
        "score": float(result["scores"][0])
    }