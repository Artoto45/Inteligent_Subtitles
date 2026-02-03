import sys
import os

# Simulate same path manipulation as overlay
sys.path.append(os.path.abspath(os.curdir))

try:
    from src.ai.transfer_outcome import TransferOutcomeModule
    print("[OK] TransferOutcomeModule imported")
    
    tom = TransferOutcomeModule()
    
    # Test a single transfer
    cid = tom.register_transfer("SPXFER", metadata={"test": True, "disposition_call_id": "123456789"})
    print(f"[OK] Transfer registered with call_id: {cid}")
    
except Exception as e:
    print(f"[ERROR] {type(e).__name__}: {e}")
    import traceback
    traceback.print_exc()
