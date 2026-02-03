import sys
import os
sys.path.append(os.path.abspath(os.curdir))

from src.ai.transfer_outcome import TransferOutcomeModule

data = """02/02/2026
8633359799 #1SPA
5713610625 #2SPA
2692430483 #1ENG
6096639113 #3SPA
7864446932 #4SPA
3173503736 #5SPA
9285130740 #2ENG
3526042091 #6SPA
4704176113 #7SPA
8326896927 #8SPA
7043963231 #9SPA
8328766774 #10SPA
8326898542 #3ENG
9139721172 #11SPA"""

lines = data.strip().split('\n')
date_str = lines[0].strip()

tom = TransferOutcomeModule()
count_spa = 0
count_eng = 0

import re
for line in lines[1:]:
    line = line.strip()
    if not line: continue
    
    match = re.search(r'(\d+)\s*#?\d*(SPA|ENG)', line, re.IGNORECASE)
    if match:
        dispo_id = match.group(1)
        type_code = match.group(2).upper()
        category = "SPXFER" if "SPA" in type_code else "XFER"
        
        meta = {
            "disposition_call_id": dispo_id,
            "source": "manual_import",
            "log_date": date_str
        }
        cid = tom.register_transfer(category, metadata=meta)
        
        if category == "SPXFER":
            count_spa += 1
        else:
            count_eng += 1
        
        print(f"[OK] {category}: {dispo_id} -> {cid}")

print(f"\n=== RESUMEN ===")
print(f"SPXFER (Español): {count_spa}")
print(f"XFER (Inglés): {count_eng}")
print(f"TOTAL: {count_spa + count_eng}")
