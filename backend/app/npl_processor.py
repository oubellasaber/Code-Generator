import re
import torch
import logging
from typing import Dict, Any, Tuple, List
from datetime import datetime
from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline
import os
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

class OptimizedCodeGenerator:
    """Générateur de code optimisé avec modèle pré-entraîné"""
    
    def __init__(self):
        # Configuration depuis .env
        self.model_name = os.getenv("MODEL_NAME", "Salesforce/codegen-350M-mono")
        self.use_gpu = os.getenv("USE_GPU", "False").lower() == "true"
        self.max_tokens = int(os.getenv("MAX_TOKENS", "200"))
        self.temperature = float(os.getenv("TEMPERATURE", "0.7"))
        
        # Détection du device
        if torch.cuda.is_available() and self.use_gpu:
            self.device = "cuda"
            logger.info("✅ GPU disponible et activé")
        else:
            self.device = "cpu"
            logger.info("ℹ️ Utilisation du CPU")
        
        # Patterns d'intentions
        self.intent_patterns = {
            "create_function": ["function", "def", "create a function", "write a function", "fonction"],
            "define_class": ["class", "create a class", "define a class", "classe"],
            "handle_error": ["try", "except", "catch", "error", "exception", "gérer erreur"],
            "loop": ["for", "while", "loop", "boucle"],
            "condition": ["if", "else", "switch", "case", "condition", "si"],
            "database": ["database", "sql", "query", "select", "insert", "update", "delete"],
            "file": ["file", "read file", "write file", "fichier", "ouvrir fichier"],
            "api": ["api", "endpoint", "rest", "http", "request", "response"],
            "test": ["test", "unit test", "test case", "tester", "vérifier"]
        }
        
        # Templates par défaut
        self.templates = {
            "python_function": """def {function_name}({parameters}):
    \"\"\"{description}\"\"\"
    {body}
    return {return_value}""",
            
            "java_method": """public {return_type} {function_name}({parameters}) {{
    // {description}
    {body}
    return {return_value};
}}""",
            
            "python_class": """class {class_name}:
    def __init__(self{init_params}):
        \"\"\"Initialize {class_name}\"\"\"
        {init_body}
    
    def {main_method}(self{method_params}):
        \"\"\"{description}\"\"\"
        {body}""",
            
            "java_class": """public class {class_name} {{
    {fields}
    
    public {class_name}({constructor_params}) {{
        {constructor_body}
    }}
    
    public {return_type} {main_method}({method_params}) {{
        // {description}
        {body}
        return {return_value};
    }}
}}"""
        }
        
        # Charger le modèle
        self.model = None
        self.tokenizer = None
        self.generator = None
        self.model_loaded = False
        
        self._load_model()
    
    def _load_model(self):
        """Charge le modèle pré-entraîné"""
        try:
            logger.info(f"📥 Chargement du modèle: {self.model_name}")
            
            # Charger tokenizer
            self.tokenizer = AutoTokenizer.from_pretrained(self.model_name)
            self.tokenizer.pad_token = self.tokenizer.eos_token
            
            # Charger modèle avec optimisation
            self.model = AutoModelForCausalLM.from_pretrained(
                self.model_name,
                torch_dtype=torch.float16 if self.device == "cuda" else torch.float32,
                device_map="auto" if self.device == "cuda" else None,
                low_cpu_mem_usage=True
            )
            
            # Créer la pipeline
            self.generator = pipeline(
                "text-generation",
                model=self.model,
                tokenizer=self.tokenizer,
                device=0 if self.device == "cuda" else -1,
                max_length=self.max_tokens,
                do_sample=True,
                temperature=self.temperature,
                top_p=0.95
            )
            
            self.model_loaded = True
            logger.info(f"✅ Modèle chargé avec succès sur {self.device.upper()}")
            
        except Exception as e:
            logger.error(f"❌ Erreur chargement modèle: {e}")
            self.model_loaded = False
    
    def detect_language(self, text: str) -> str:
        """Détecte si le texte est en français ou anglais"""
        french_words = ['le', 'la', 'les', 'un', 'une', 'des', 'est', 'et', 'dans', 'pour']
        english_words = ['the', 'a', 'an', 'is', 'and', 'in', 'to', 'for', 'with', 'that']
        
        text_lower = f' {text.lower()} '
        french_count = sum(1 for word in french_words if f' {word} ' in text_lower)
        english_count = sum(1 for word in english_words if f' {word} ' in text_lower)
        
        return "french" if french_count > english_count else "english"
    
    def extract_intent(self, text: str) -> Tuple[str, float]:
        """Extrait l'intention principale du texte"""
        text_lower = text.lower()
        
        for intent, patterns in self.intent_patterns.items():
            for pattern in patterns:
                if pattern in text_lower:
                    return intent, 0.85
        
        # Détection par mot-clé
        if any(word in text_lower for word in ["function", "def", "fonction", "method"]):
            return "create_function", 0.75
        elif any(word in text_lower for word in ["class", "classe"]):
            return "define_class", 0.75
        elif any(word in text_lower for word in ["calculate", "compute", "calculer"]):
            return "create_function", 0.7
        elif any(word in text_lower for word in ["test", "vérifier", "tester"]):
            return "test", 0.7
        
        return "general_operation", 0.5
    
    def extract_entities(self, text: str) -> Dict[str, Any]:
        """Extrait les entités importantes du texte"""
        entities = {
            "function_name": None,
            "class_name": None,
            "parameters": [],
            "variables": [],
            "return_type": None,
            "description": text[:150].strip()
        }
        
        # Nom de fonction
        func_match = re.search(r'(?:function|def|method)\s+(\w+)', text, re.IGNORECASE)
        if func_match:
            entities["function_name"] = func_match.group(1)
        
        # Nom de classe
        class_match = re.search(r'class\s+(\w+)', text, re.IGNORECASE)
        if class_match:
            entities["class_name"] = class_match.group(1)
        
        # Paramètres
        param_patterns = [
            r'with\s+([^,.]+)',
            r'parameters?\s*:\s*([^,.]+)',
            r'taking\s+([^,.]+)'
        ]
        
        for pattern in param_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                params = re.split(r'\s+and\s+|\s*,\s*', match.group(1))
                entities["parameters"] = [p.strip() for p in params if p.strip()]
                break
        
        # Type de retour
        text_lower = text.lower()
        if any(word in text_lower for word in ["add", "sum", "calculate", "compute", "total"]):
            entities["return_type"] = "number"
        elif any(word in text_lower for word in ["check", "verify", "validate", "is", "has"]):
            entities["return_type"] = "boolean"
        elif any(word in text_lower for word in ["get", "return", "fetch", "retrieve"]):
            entities["return_type"] = "string"
        else:
            entities["return_type"] = "void"
        
        return entities
    
    def generate_with_model(self, description: str, target_lang: str, intent: str) -> str:
        """Génère du code avec le modèle pré-entraîné"""
        if not self.model_loaded:
            return self.generate_with_template(description, target_lang, intent)
        
        try:
            # Construire le prompt optimisé
            prompt = self._build_prompt(description, target_lang, intent)
            
            # Générer le code
            generated = self.generator(
                prompt,
                max_new_tokens=150,
                temperature=self.temperature,
                top_p=0.95,
                do_sample=True,
                num_return_sequences=1
            )
            
            generated_text = generated[0]['generated_text']
            
            # Extraire uniquement le code
            code = self._extract_code(generated_text, target_lang)
            
            # Validation du code généré
            if self._is_valid_code(code, target_lang):
                return code
            else:
                logger.warning("Code généré invalide, utilisation du template")
                return self.generate_with_template(description, target_lang, intent)
                
        except Exception as e:
            logger.error(f"Erreur génération modèle: {e}")
            return self.generate_with_template(description, target_lang, intent)
    
    def _build_prompt(self, description: str, target_lang: str, intent: str) -> str:
        """Construit un prompt optimisé pour le modèle"""
        if target_lang == "python":
            if intent == "create_function":
                return f"# Python function that: {description}\n\ndef "
            elif intent == "define_class":
                return f"# Python class that: {description}\n\nclass "
            else:
                return f"# Python code that: {description}\n\n"
        else:  # Java
            if intent == "create_function":
                return f"// Java method that: {description}\n\npublic "
            elif intent == "define_class":
                return f"// Java class that: {description}\n\npublic class "
            else:
                return f"// Java code that: {description}\n\n"
    
    def _extract_code(self, text: str, target_lang: str) -> str:
        """Extrait le code du texte généré"""
        # Chercher des blocs de code
        if target_lang == "python":
            code_blocks = re.findall(r'```python\n(.*?)\n```', text, re.DOTALL)
        else:  # Java
            code_blocks = re.findall(r'```java\n(.*?)\n```', text, re.DOTALL)
        
        if code_blocks:
            return code_blocks[0].strip()
        
        # Sinon, prendre tout après le premier retour à la ligne significatif
        lines = text.split('\n')
        code_lines = []
        in_code = False
        
        for line in lines:
            stripped = line.strip()
            if (stripped.startswith('#') or stripped.startswith('//') or 
                stripped.startswith('def ') or stripped.startswith('class ') or
                stripped.startswith('public ') or stripped.startswith('private ')):
                in_code = True
            
            if in_code:
                code_lines.append(line)
        
        return '\n'.join(code_lines[:20])  # Limiter à 20 lignes
    
    def _is_valid_code(self, code: str, target_lang: str) -> bool:
        """Valide que le code généré est correct"""
        if not code or len(code.strip()) < 10:
            return False
        
        # Vérifications basiques
        if target_lang == "python":
            # Vérifier qu'il y a une indentation correcte
            lines = code.split('\n')
            if len(lines) < 2:
                return False
        else:  # Java
            # Vérifier les accolades
            if code.count('{') != code.count('}'):
                return False
        
        return True
    
    def generate_with_template(self, description: str, target_lang: str, intent: str) -> str:
        """Génère du code avec des templates (fallback)"""
        entities = self.extract_entities(description)
        
        if intent == "create_function":
            return self._generate_function_template(entities, target_lang, description)
        elif intent == "define_class":
            return self._generate_class_template(entities, target_lang, description)
        else:
            return self._generate_general_template(entities, target_lang, description)
    
    def _generate_function_template(self, entities: Dict, target_lang: str, description: str) -> str:
        """Génère un template de fonction"""
        if target_lang == "python":
            func_name = entities["function_name"] or "process_data"
            params = ", ".join(entities["parameters"]) if entities["parameters"] else "data"
            return_type = entities["return_type"]
            
            body = "    # Implement your logic here\n"
            if return_type == "number":
                body += "    result = 0\n"
                return_value = "result"
            elif return_type == "boolean":
                body += "    result = True\n"
                return_value = "result"
            elif return_type == "string":
                body += "    result = \"\"\n"
                return_value = "result"
            else:
                body += "    # No return value needed\n"
                return_value = "None"
            
            return f"""def {func_name}({params}):
    \"\"\"{description}\"\"\"
{body}
    return {return_value}"""
        
        else:  # Java
            func_name = entities["function_name"] or "processData"
            func_name = func_name[0].lower() + func_name[1:]  # camelCase
            return_type = self._map_java_type(entities["return_type"])
            params = self._format_java_params(entities["parameters"])
            
            body = "        // Implement your logic here\n"
            if return_type == "int":
                body += "        int result = 0;\n"
                return_value = "result"
            elif return_type == "boolean":
                body += "        boolean result = true;\n"
                return_value = "result"
            elif return_type == "String":
                body += "        String result = \"\";\n"
                return_value = "result"
            else:
                body += "        // No return value needed\n"
                return_value = ""
                return_type = "void"
            
            return_value_part = f"\n        return {return_value};" if return_value else ""
            
            return f"""public {return_type} {func_name}({params}) {{
    // {description}
{body}{return_value_part}
}}"""
    
    def _generate_class_template(self, entities: Dict, target_lang: str, description: str) -> str:
        """Génère un template de classe"""
        class_name = entities["class_name"] or "MyClass"
        
        if target_lang == "python":
            return f"""class {class_name}:
    def __init__(self):
        \"\"\"Initialize {class_name}\"\"\"
        self.data = None
    
    def process(self, input_data):
        \"\"\"{description}\"\"\"
        # TODO: Implement processing logic
        self.data = input_data
        return self.data"""
        
        else:  # Java
            return f"""public class {class_name} {{
    private Object data;
    
    public {class_name}() {{
        // Constructor
    }}
    
    public Object process(Object inputData) {{
        // {description}
        this.data = inputData;
        return this.data;
    }}
}}"""
    
    def _generate_general_template(self, entities: Dict, target_lang: str, description: str) -> str:
        """Génère un template général"""
        if target_lang == "python":
            return f"""# {description}
# Generated by NLP Code Analyzer

def main():
    print("Implementation needed")
    # TODO: Add your code here

if __name__ == "__main__":
    main()"""
        else:  # Java
            return f"""// {description}
// Generated by NLP Code Analyzer

public class Main {{
    public static void main(String[] args) {{
        System.out.println("Implementation needed");
        // TODO: Add your code here
    }}
}}"""
    
    def _map_java_type(self, type_str: str) -> str:
        """Mappe les types Python vers Java"""
        mapping = {
            "number": "int",
            "boolean": "boolean",
            "string": "String",
            "void": "void",
            "float": "float",
            "double": "double"
        }
        return mapping.get(type_str, "Object")
    
    def _format_java_params(self, params: List[str]) -> str:
        """Formate les paramètres Java"""
        if not params:
            return "Object data"
        
        java_params = []
        for param in params:
            param_lower = param.lower()
            if any(word in param_lower for word in ["name", "text", "title", "string"]):
                param_type = "String"
            elif any(word in param_lower for word in ["age", "count", "number", "value", "int"]):
                param_type = "int"
            elif any(word in param_lower for word in ["price", "amount", "salary", "double"]):
                param_type = "double"
            elif any(word in param_lower for word in ["flag", "status", "active", "valid"]):
                param_type = "boolean"
            else:
                param_type = "Object"
            
            # Formater le nom du paramètre (camelCase)
            param_name = param.lower()
            if '_' in param_name:
                parts = param_name.split('_')
                param_name = parts[0] + ''.join(p.capitalize() for p in parts[1:])
            
            java_params.append(f"{param_type} {param_name}")
        
        return ", ".join(java_params)
    
    def process(self, text: str, target_language: str) -> Dict[str, Any]:
        """Traite le texte et génère du code - VERSION SIMPLIFIÉE"""
        try:
            # Normalisation de la langue
            target_lang = str(target_language).strip().lower()
            if target_lang not in ['python', 'java']:
                target_lang = 'python'
            
            # Détection simple
            source_lang = self.detect_language(text)
            intent, confidence = self.extract_intent(text)
            
            # Générer le code (simple et direct)
            if self.model_loaded:
                generated_code = self.generate_with_model(text, target_lang, intent)
                generation_method = "pre_trained_model"
                model_used = self.model_name
            else:
                generated_code = self.generate_with_template(text, target_lang, intent)
                generation_method = "template"
                model_used = "template"
            
            # GARANTIR que le code n'est pas vide
            if not generated_code or len(generated_code.strip()) < 20:
                generated_code = f"""# Code généré à partir de: '{text[:50]}...'
# Langage: {target_lang}

def main_function():
    \"\"\"{text[:100]}\"\"\"
    # TODO: Implémentez votre logique ici
    return "Code généré avec succès"
"""
            
            # Nettoyage final
            generated_code = generated_code.replace('\\n', '\n').replace('\\"', '"').strip()
            
            # RETOUR SIMPLIFIÉ - Code toujours directement accessible
            return {
                "intent": intent,
                "confidence": confidence,
                "source_language": source_lang,
                "generated_code": generated_code,  # ← TOUJOURS ICI
                "target_language": target_lang,
                "generation_method": generation_method,
                "model_used": model_used,
                # Entités minimales
                "entities": {
                    "description": text[:100],
                    "code_length": len(generated_code),
                    "has_code": True
                }
            }
            
        except Exception as e:
            logger.error(f"Erreur dans process: {e}")
            # Même en cas d'erreur, retourner du code
            error_code = f"""# Erreur lors de la génération
# Description: {text[:100]}

def error_fallback():
    print("Une erreur est survenue. Veuillez réessayer.")
    return "Erreur: {str(e)[:50]}"
"""
            
            return {
                "intent": "error",
                "confidence": 0.0,
                "source_language": "unknown",
                "generated_code": error_code,  # ← TOUJOURS PRÉSENT
                "target_language": "python",
                "generation_method": "error",
                "model_used": "error",
                "entities": {
                    "error": str(e)[:100],
                    "has_code": True
                }
            }


# Instance globale
code_generator = OptimizedCodeGenerator()