"""
Modèle de correction automatique de code avec CodeT5
"""
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
import torch

class CodeCorrectionModel:

    def __init__(self):
        print("Chargement du modèle CodeT5...")
        self.tokenizer = AutoTokenizer.from_pretrained(
            "Salesforce/codet5-base",
            cache_dir="./models_cache"
        )
        self.model = AutoModelForSeq2SeqLM.from_pretrained(
            "Salesforce/codet5-base",
            cache_dir="./models_cache"
        )
        self.model.eval()
        print("Modèle CodeT5 chargé")

    def correct_code(self, code: str, language: str = "python") -> dict:
        """
        Corrige ou améliore le code fourni
        """
        prompt = f"refine {language} code: {code}"

        inputs = self.tokenizer(
            prompt,
            return_tensors="pt",
            truncation=True,
            max_length=512
        )

        with torch.no_grad():
            outputs = self.model.generate(
                **inputs,
                max_length=512,
                num_beams=4
            )

        corrected_code = self.tokenizer.decode(
            outputs[0],
            skip_special_tokens=True
        )

        return {
            "original_code": code,
            "corrected_code": corrected_code,
            "language": language,
            "model": "CodeT5"
        }


# Singleton
_correction_model = None

def get_correction_model() -> CodeCorrectionModel:
    global _correction_model
    if _correction_model is None:
        _correction_model = CodeCorrectionModel()
    return _correction_model