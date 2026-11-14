from transformers import pipeline

_test_generator = None

def generate_tests(code: str):
    global _test_generator

    if _test_generator is None:
        _test_generator = pipeline(
            "text-generation",
            model="Salesforce/codegen-350M-mono"
        )

    prompt = f"# Write unit tests for this code\n{code}"

    result = _test_generator(prompt, max_length=256)
    return result[0]["generated_text"]