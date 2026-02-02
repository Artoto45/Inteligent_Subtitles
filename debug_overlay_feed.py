import time
import sys

def run():
    print("[DEBUG] Feeding Overlay...", file=sys.stderr)
    
    time.sleep(2)
    print("TRANSCRIPT: Hello, can you hear me?")
    sys.stdout.flush()
    
    time.sleep(2)
    print("SUGGESTION: (Waiting for objection...)")
    sys.stdout.flush()
    
    time.sleep(2)
    print("TRANSCRIPT: I am not interested, stop calling.")
    sys.stdout.flush()
    
    time.sleep(1)
    print("SUGGESTION: I understand, but this is about your benefits.")
    sys.stdout.flush()
    
    time.sleep(3)
    print("TRANSCRIPT: Oh okay, what benefits?")
    sys.stdout.flush()
    
    time.sleep(1)
    print("SUGGESTION: (Listen mode)")
    sys.stdout.flush()
    
    time.sleep(5)

if __name__ == "__main__":
    run()
