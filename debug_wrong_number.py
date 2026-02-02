from src.ai.semantic_engine import SemanticEngine
import sys

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

def check_score():
    print("--- Debug Semantic Score ---")
    engine = SemanticEngine()
    
    # Text that failed
    text = "Oiga, pero este no es el número de esa persona. Nada que ver."
    
    # The anchor being targeted
    anchor = "no soy la persona que buscan estan equivocados se confundieron de numero no conozco a esa persona nada que ver este no es el numero"
    candidates = {"wrong_number": anchor}
    
    print(f"Input: '{text}'")
    print(f"Anchor: '{anchor}'")
    
    match = engine.find_match(text, candidates)
    if match:
        print(f"✅ Match Found! ID: {match['id']} | Score: {match['score']:.4f}")
    else:
        print("❌ No Match Found (Score below threshold).")
        # Let's see the actual score manually if possible, or just trust find_match logic
        # Since find_match hides the score if below threshold, we trust it return None.

if __name__ == "__main__":
    check_score()
