"""
Modèle de validation de code avec CodeBERT (avec fallback léger)
"""
try:
    from transformers import AutoTokenizer, AutoModel
    import torch
    HAS_TRANSFORMERS = True
except ImportError:
    HAS_TRANSFORMERS = False

from typing import Dict, List
import os

class CodeValidationModel:
    """Modèle pour valider la qualité du code"""
    
    def __init__(self):
        """Initialise le modèle CodeBERT ou bascule en mode analyse statique"""
        self.tokenizer = None
        self.model = None

        if HAS_TRANSFORMERS:
            try:
                print("Chargement du modèle de validation CodeBERT...")
                self.tokenizer = AutoTokenizer.from_pretrained(
                    "microsoft/codebert-base",
                    cache_dir="./models_cache"
                )
                self.model = AutoModel.from_pretrained(
                    "microsoft/codebert-base",
                    cache_dir="./models_cache"
                )
                self.model.eval()
                print("Modèle de validation chargé avec succès!")
            except Exception as e:
                print(f"⚠️ CodeBERT non disponible, mode statique activé: {e}")
        else:
            print("ℹ️ Mode statique activé pour la validation (sans transformers)")
    
    def validate_code(self, code: str, language: str = "python") -> Dict:
        """
        Valide le code et retourne un rapport
        
        Args:
            code (str): Code source à valider
            language (str): Langage de programmation
            
        Returns:
            Dict: Rapport de validation avec score et annotations
        """
        print(f"\n Validation du code {language}...")
        
        try:
            # 1. Analyser avec le modèle
            quality_score = self._analyze_with_model(code)
            
            # 2. Détecter les problèmes basiques
            annotations = self._detect_basic_issues(code)
            
            # 3. Construire le rapport
            report = {
                "valid": True,
                "quality_score": round(quality_score, 2),
                "annotations": annotations,
                "total_issues": len(annotations),
                "language": language,
                "model": "CodeBERT"
            }
            
            print(f"Validation terminée - Score: {report['quality_score']}/10")
            return report
            
        except Exception as e:
            print(f"Erreur de validation: {e}")
            return {
                "valid": False,
                "quality_score": 0,
                "annotations": [{
                    "line": 0,
                    "type": "error",
                    "severity": "high",
                    "message": f"Erreur d'analyse: {str(e)}"
                }],
                "total_issues": 1,
                "language": language,
                "model": "CodeBERT"
            }
    
    def _analyze_with_model(self, code: str) -> float:
        """
        Analyse le code avec CodeBERT et retourne un score
        
        Returns:
            float: Score de qualité entre 0 et 10
        """
        if not HAS_TRANSFORMERS or self.model is None or self.tokenizer is None:
            # Fallback when transformers is not loaded
            issues = self._detect_basic_issues(code)
            deduction = min(len(issues) * 1.5, 6.0)
            return round(max(10.0 - deduction, 4.0), 2)

        try:
            # Tokenizer le code
            inputs = self.tokenizer(
                code,
                return_tensors="pt",
                truncation=True,
                max_length=512,
                padding=True
            )
            
            # Obtenir les embeddings
            with torch.no_grad():
                outputs = self.model(**inputs)
                embeddings = outputs.last_hidden_state
            
            # Calculer le score basé sur la cohérence des embeddings
            variance = embeddings.var(dim=1).mean().item()
            
            # Normaliser entre 0 et 10
            # Plus la variance est faible, meilleur est le code
            score = 10.0 / (1.0 + variance)
            
            return min(max(score, 0), 10)
            
        except Exception as e:
            print(f" Erreur d'analyse: {e}")
            return 5.0  # Score neutre en cas d'erreur
    
    def _detect_basic_issues(self, code: str) -> List[Dict]:
        """
        Détecte les problèmes basiques sans IA
        
        Returns:
            List[Dict]: Liste d'annotations
        """
        issues = []
        lines = code.split('\n')
        
        for i, line in enumerate(lines, 1):
            # Ignorer les lignes vides ou commentaires
            stripped = line.strip()
            if not stripped or stripped.startswith('#'):
                continue
            
            # Vérification 1: Ligne trop longue
            if len(line) > 120:
                issues.append({
                    "line": i,
                    "type": "warning",
                    "severity": "low",
                    "message": f"Ligne trop longue ({len(line)} caractères, max recommandé: 120)"
                })
            
            # Vérification 2: Espaces autour des opérateurs
            if '=' in line and '==' not in line and '!=' not in line:
                if not ' = ' in line:
                    issues.append({
                        "line": i,
                        "type": "warning",
                        "severity": "low",
                        "message": "Manque d'espaces autour de l'opérateur '='"
                    })
            
            # Vérification 3: TODO/FIXME
            if 'TODO' in line.upper() or 'FIXME' in line.upper():
                issues.append({
                    "line": i,
                    "type": "info",
                    "severity": "low",
                    "message": "Code incomplet (TODO/FIXME détecté)"
                })
        
        # Vérification globale: Docstrings
        if 'def ' in code and '"""' not in code and "'''" not in code:
            issues.append({
                "line": 0,
                "type": "suggestion",
                "severity": "medium",
                "message": "Aucune docstring détectée. Ajouter de la documentation."
            })
        
        # Vérification globale: Gestion d'erreurs
        if 'def ' in code and 'try:' not in code and 'except' not in code:
            issues.append({
                "line": 0,
                "type": "suggestion",
                "severity": "medium",
                "message": "Aucune gestion d'erreurs détectée (try/except)"
            })
        
        return issues


# Instance globale (singleton pattern)
_validation_model = None

def get_validation_model() -> CodeValidationModel:
    """
    Obtient l'instance du modèle de validation (singleton)
    
    Returns:
        CodeValidationModel: Instance du modèle
    """
    global _validation_model
    if _validation_model is None:
        _validation_model = CodeValidationModel()
    return _validation_model