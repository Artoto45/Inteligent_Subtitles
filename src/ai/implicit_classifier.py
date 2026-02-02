class ImplicitClassifier:
    def __init__(self):
        # Palabras clave para detección heurística
        self.evasive_keywords = [
            "pensar", "pensarlo", "revisar", "veremos", 
            "luego te digo", "mandame info", "enviar correo", 
            "mandame", "correo", "email", "enviame"
        ]
        self.doubt_keywords = [
            "no se", "tal vez", "quizas", "puede ser", 
            "raro", "extraño", "duda"
        ]

    def classify(self, text: str, sentiment: str = None) -> str:
        """
        Retorna un objection_id si detecta patrones implícitos.
        Retorna None si no detecta nada.
        """
        if not text:
            return None
            
        text_lower = text.lower()
        
        # 1. Check Sentiment (Solo si es negativo o neutro importa para objeciones)
        is_negative = sentiment and "negative" in sentiment
        
        # 2. Heurística: Evasive / Soft No
        # "Lo voy a pensar", "Mándame un correo" -> A veces no dicen "No me interesa", pero lo es.
        if any(w in text_lower for w in self.evasive_keywords):
            # Si es evasivo y el sentimiento es negativo, es casi seguro un Soft No
            if is_negative:
                return "implicit_soft_no_negative"
            else:
                return "implicit_soft_no_neutral"

        # 3. Heurística: Doubt / Trust Issues
        if any(w in text_lower for w in self.doubt_keywords):
            if is_negative:
                return "implicit_trust_issue"

        return None

    def get_suggestion(self, objection_id):
        """
        Mapeo de ID implícito a Rebuttal Text. 
        (En el futuro esto vendría de la DB o archivo JSON también)
        """
        mapping = {
            "implicit_soft_no_negative": {
                "id": "soft_no_neg",
                "suggestion": "Entiendo su duda. ¿Qué es exactamente lo que le preocupa? ¿Es el precio o el tiempo?",
                "category": "probing"
            },
            "implicit_soft_no_neutral": {
                "id": "soft_no_neu",
                "suggestion": "Claro, puedo enviarle información. Pero para enviarle justo lo que necesita, ¿podría decirme si...",
                "category": "pivot"
            },
            "implicit_trust_issue": {
                "id": "trust_issue",
                "suggestion": "Le noto con dudas. Déjeme asegurarle que esta llamada es 100% segura y...",
                "category": "trust"
            }
        }
        return mapping.get(objection_id)
