import sys
import os
import asyncio

# Ensure project root is in path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))

from src.ai.rebuttal_engine import RebuttalEngine

class CognitiveSimulator:
    def __init__(self):
        print("🤖 [OAM] Initializing Cognitive Simulator...")
        self.engine = RebuttalEngine()
        print(f"   - Rules loaded: {len(self.engine.rules)}")
        print(f"   - Semantic Layer: {'ENABLED' if self.engine.semantic.enabled else 'DISABLED (Check API Key)'}")
        print(f"   - Implicit Layer: ENABLED")
        print("---------------------------------------------------")

    def run_suite(self):
        print("🚀 [OAM] Starting Phase 7 Validation Suite...\n")
        
        test_cases = [
            # 1. EXPLICIT REGEX (High Priority)
            {
                "input": "No me interesa nada",
                "sentiment": "negative",
                "expected_source": ["explicit", "explicit_optimized"],
                "desc": "Explicit Objection: Not Interested"
            },
            {
                "input": "Estoy muy ocupado ahorita",
                "sentiment": "neutral",
                "expected_source": ["explicit", "explicit_optimized"],
                "desc": "Explicit Objection: Busy"
            },
            
            # 2. IMPLICIT HEURISTIC (Fallback)
            {
                "input": "voy a pensarlo",
                "sentiment": "negative",
                "expected_source": ["implicit"],
                "desc": "Implicit: 'Lo voy a pensar' (Negative)"
            },
            {
                "input": "ahora no puedo hablar, mandame un correo",
                "sentiment": "neutral",
                "expected_source": ["implicit"], 
                "desc": "Implicit: 'Mandame correo' (Evasive)"
            },

            # 3. SEMANTIC (If enabled)
            {
                "input": "la verdad no estoy buscando comprar nada",
                "sentiment": "neutral",
                "expected_source": ["semantic", "explicit_optimized"], # Could match semantic or explicit if regex covers it accidentally
                "desc": "Semantic: 'No busco comprar' (Close to 'No me interesa')"
            },
            
            # 4. NEGATIVE CONTROL (No match)
            {
                "input": "Hola buenas tardes, ¿con quién hablo?",
                "sentiment": "positive",
                "expected_source": [None],
                "desc": "Control: Greeting (Should match Nothing)"
            }
        ]

        passed = 0
        failed = 0

        for i, case in enumerate(test_cases):
            text = case["input"]
            sent = case["sentiment"]
            
            # Run Engine
            result = self.engine.process(text, sentiment=sent)
            
            # Validation Logic
            actual_source = result["source"] if result else None
            
            # Special handling for Semantic if disabled
            if "semantic" in case["expected_source"] and not self.engine.semantic.enabled:
                print(f"⚠️  Test #{i+1} SKIPPED (Semantic Disabled): '{text}'")
                continue

            # Check match
            is_pass = actual_source in case["expected_source"]
            
            status_icon = "✅" if is_pass else "❌"
            print(f"{status_icon} Test #{i+1}: {case['desc']}")
            print(f"   Input: '{text}' ({sent})")
            print(f"   Expected Source: {case['expected_source']}")
            print(f"   Actual Source:   {actual_source}")
            if result:
                print(f"   -> Result ID: {result['id']}")
            
            if not is_pass:
                print(f"   !!! FAILURE !!!")
                failed += 1
            else:
                passed += 1
            print("")

        print("---------------------------------------------------")
        print(f"📊 SUMMARY: Passed: {passed} | Bio-Hazards (Failed): {failed}")
        
        if failed == 0:
            print("🏆 SYSTEM STATUS: PRODUCTION READY")
            return True
        else:
            print("⚠️ SYSTEM STATUS: UNSTABLE")
            return False

if __name__ == "__main__":
    sim = CognitiveSimulator()
    sim.run_suite()
