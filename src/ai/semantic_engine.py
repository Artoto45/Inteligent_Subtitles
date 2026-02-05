import os
import json
import math
import urllib.request
import urllib.error
import sys
from src.utils.retry import retry_operation

# Cache simple en memoria para evitar llamadas redundantes
EMBEDDING_CACHE = {}

class SemanticEngine:
    def __init__(self):
        from src.config.settings import settings
        self.api_key = settings.openai_api_key.get_secret_value() if settings.openai_api_key else None
        self.enabled = bool(self.api_key)
        if not self.enabled:
            print("[AI-Semantic] OPENAI_API_KEY no configurada. Capa semántica desactivada.", file=sys.stderr)
        
        # Base de datos vectorial en memoria (Objection ID -> Vector)
        # En prod esto se cargaría pre-computado de un JSON
        self.knowledge_base_vectors = {} 

    @retry_operation(max_retries=3, base_delay=0.5, exceptions=(urllib.error.URLError,))
    def get_embedding(self, text):
        """Obtiene el vector (1536 dim) vía OpenAI API."""
        if not self.enabled or not text:
            return None
        
        # Check Cache
        if text in EMBEDDING_CACHE:
            return EMBEDDING_CACHE[text]

        try:
            url = "https://api.openai.com/v1/embeddings"
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}"
            }
            data = {
                "input": text,
                "model": "text-embedding-3-small"
            }
            
            req = urllib.request.Request(url, data=json.dumps(data).encode('utf-8'), headers=headers)
            with urllib.request.urlopen(req) as response:
                result = json.load(response)
                vector = result['data'][0]['embedding']
                EMBEDDING_CACHE[text] = vector # Store in cache
                return vector
        except (urllib.error.URLError, json.JSONDecodeError) as e:
             raise e # Propagate for retry
        except Exception as e:
            print(f"[AI-Semantic] Error fetching embedding: {e}", file=sys.stderr) # Generic error not retried
            return None

    def cosine_similarity(self, vec_a, vec_b):
        """Calcula similitud coseno entre dos vectores."""
        if not vec_a or not vec_b: 
            return 0.0
        
        dot_product = sum(a*b for a, b in zip(vec_a, vec_b))
        norm_a = math.sqrt(sum(a*a for a in vec_a))
        norm_b = math.sqrt(sum(b*b for b in vec_b))
        
        if norm_a == 0 or norm_b == 0:
            return 0.0
            
        return dot_product / (norm_a * norm_b)

    def find_match(self, text, candidates, threshold=0.60):
        """
        Busca la mejor coincidencia semántica.
        candidates: dict { 'objection_id': 'reference text example' }
        """
        if not self.enabled:
            return None

        input_vec = self.get_embedding(text)
        if not input_vec:
            return None

        best_id = None
        best_score = -1.0

        for obj_id, ref_text in candidates.items():
            # Idealmente, 'ref_text' ya tendría su vector pre-calculado
            # Aquí lo calculamos on-the-fly (lento la primera vez, rápido después por cache)
            ref_vec = self.get_embedding(ref_text)
            
            score = self.cosine_similarity(input_vec, ref_vec)
            if score > best_score:
                best_score = score
                best_id = obj_id

        if best_score >= threshold:
            return {"id": best_id, "score": best_score}
        
        return None
