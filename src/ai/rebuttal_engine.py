import json
import re
import os
import sys

from .implicit_classifier import ImplicitClassifier
# v7 Semantic Layer
from .semantic_engine import SemanticEngine
# v6 Stats Layer
from . import stats_db
from src.utils.logging_config import setup_logging

import unicodedata

def normalize_text(text):
    return ''.join(c for c in unicodedata.normalize('NFD', text) if unicodedata.category(c) != 'Mn')

class RebuttalEngine:
    def __init__(self, rules_path=None):
        self.logger = setup_logging("RebuttalEngine")
        if not rules_path:
            base_dir = os.path.dirname(os.path.abspath(__file__))
            rules_path = os.path.join(base_dir, "live_rebuttal_rules.json")
        
        self.rules_path = rules_path
        try:
            self.last_rules_mtime = os.path.getmtime(self.rules_path)
        except Exception:
            self.last_rules_mtime = 0
            
        self.rules = self._load_rules(rules_path)
        self.implicit_clf = ImplicitClassifier()
        self.semantic = SemanticEngine()
        
        # Phase 18: Contextual Memory
        self.context_buffer = []  # List of {role, text, timestamp}
        self.triggered_rules = set()  # Set of rule_ids used in this session
        
        # Build Semantic Knowledge Base (v7)
        self.semantic_candidates = {}
        for rule in self.rules:
            if "semantic_anchor" in rule:
                self.semantic_candidates[rule["id"]] = rule["semantic_anchor"]

    def _load_rules(self, path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            self.logger.error(f"Error cargando reglas de rebuttal: {e}")
            return []

    def reset_context(self):
        """Phase 18: Clears memory for a new call."""
        self.context_buffer = []
        self.triggered_rules = set()
        self.logger.info("Contexto reiniciado (Nueva Llamada)")

    def add_context(self, role: str, text: str):
        """Phase 18: Feeds conversation history."""
        # Simple buffer limit (keep last 20 turns)
        if len(self.context_buffer) > 20:
            self.context_buffer.pop(0)
        self.context_buffer.append({"role": role, "text": text})

    def get_suggestion_from_rule_id(self, rule_id, pattern_matched="semantic", source="semantic"):
        """Helper to get result dict from a rule ID using logic v6 (stats)"""
        
        # Phase 18: Deduplication (Suppress if already used)
        if rule_id in self.triggered_rules:
            self.logger.info(f"Supressed duplicate rule: {rule_id}")
            return None

        # Find rule mapping
        rule = next((r for r in self.rules if r["id"] == rule_id), None)
        if not rule: return None
        
        # Preparar candidatos v6
        variations = rule.get("variations", [])
        if not variations and "rebuttal" in rule:
            variations = [{"id": rule["id"], "text": rule["rebuttal"]}]
        
        selected = stats_db.get_top_rebuttal(variations)
        
        if selected:
            # Mark as used
            self.triggered_rules.add(rule_id)
            
            from src.utils.metrics import REBUTTALS_TRIGGERED
            REBUTTALS_TRIGGERED.labels(category=rule["category"], source=source).inc()

            return {
                "id": selected["id"],
                "suggestion": selected["text"],
                "category": rule["category"],
                "matched_pattern": pattern_matched,
                "source": source
            }
        return None

    def process(self, text: str, sentiment: str = None) -> dict:
        """
        Prioridad: 
        1. Regex (Explicit) - Rápido y exacto.
        2. Semantic (Embeddings) - Lento pero entiende contexto (v7).
        3. Implicit (Heuristic) - Fallback cuando no se dice nada concreto (v5).
        """
        # Phase 20: Hot-Reload Check
        self._check_hot_reload()

        if not text:
            return None

        # Normalization for Regex (strip accents)
        text_lower = text.lower()
        text_norm = normalize_text(text_lower)

        # 1. EXPLICIT REGEX MATCH
        for rule in self.rules:
            for pattern in rule.get("patterns", []):
                if re.search(pattern, text_norm):
                     return self.get_suggestion_from_rule_id(rule["id"], pattern, "explicit")
        
        # 2. SEMANTIC LAYER (v7)
        if self.semantic.enabled:
            match = self.semantic.find_match(text, self.semantic_candidates)
            if match:
                return self.get_suggestion_from_rule_id(match["id"], "vector_sim", "semantic")

        # 3. IMPLICIT HEURISTIC MATCH (v5)
        if sentiment:
            implicit_id = self.implicit_clf.classify(text, sentiment)
            if implicit_id:
                # Deduplication logic for implicit too
                if implicit_id in self.triggered_rules:
                    return None

                suggestion_data = self.implicit_clf.get_suggestion(implicit_id)
                if suggestion_data:
                    self.triggered_rules.add(suggestion_data["id"]) # Mark implicit as used
                    return {
                        "id": suggestion_data["id"],
                        "suggestion": suggestion_data["suggestion"],
                        "category": suggestion_data["category"],
                        "source": "implicit"
                    }
        
        return None

    def _check_hot_reload(self):
        """Phase 20: Reload rules if JSON file changed."""
        try:
            if not getattr(self, "rules_path", None):
                return
                
            current_mtime = os.path.getmtime(self.rules_path)
            if current_mtime > self.last_rules_mtime:
                self.logger.info("Hot-Reload: Detectado cambio en reglas. Recargando...")
                self.rules = self._load_rules(self.rules_path)
                
                # Rebuild Semantic Candidates
                self.semantic_candidates = {}
                for rule in self.rules:
                    if "semantic_anchor" in rule:
                        self.semantic_candidates[rule["id"]] = rule["semantic_anchor"]
                
                self.last_rules_mtime = current_mtime
                self.logger.info(f"Hot-Reload: Reglas actualizadas ({len(self.rules)} reglas).")
        except Exception as e:
            self.logger.error(f"Hot-Reload Error: {e}")
