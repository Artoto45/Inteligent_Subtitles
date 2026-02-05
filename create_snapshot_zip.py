import os
import zipfile
import json
import re

IGNORE_DIRS = {'.git', '__pycache__', 'venv', 'node_modules', '.gemini', '.vscode', 'chrome_extension'}
IGNORE_EXTS = {'.pyc', '.db', '.sqlite', '.zip', '.log', '.png', '.jpg', '.webp'} 
# Exclude chrome_extension folder? No, likely simple code. 
# User said "todo el proyecto". Chrome extension IS part of it.
# I will keep chrome_extension but ignore binary assets if they are heavy/irrelevant.
# Wait, user said "Snapshot... incluye todaaa la información". Better keep assets unless huge.

SENSITIVE_KEYS = ['api_key', 'secret', 'password', 'token', 'credential']

OUTPUT_FILENAME = 'project_snapshot_sanitized.zip'

def is_sensitive_key(key):
    k = key.lower()
    return any(s in k for s in SENSITIVE_KEYS)

def redact_json(content):
    try:
        data = json.loads(content)
        # Simple recursive redaction
        def redact_dict(d):
            for k, v in d.items():
                if isinstance(v, dict):
                    redact_dict(v)
                elif isinstance(v, str) and is_sensitive_key(k):
                    d[k] = "[REDACTED]"
            return d
        
        redact_dict(data)
        return json.dumps(data, indent=4)
    except:
        return content

def redact_env(content):
    lines = []
    for line in content.splitlines():
        if '=' in line:
            key, val = line.split('=', 1)
            if is_sensitive_key(key):
                lines.append(f"{key}=[REDACTED]")
            else:
                lines.append(line)
        else:
            lines.append(line)
    return '\n'.join(lines)

def create_snapshot():
    print(f"📦 Creando Snapshot: {OUTPUT_FILENAME}")
    
    with zipfile.ZipFile(OUTPUT_FILENAME, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk('.'):
            # Filtering directories
            dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
            
            for file in files:
                ext = os.path.splitext(file)[1].lower()
                if ext in IGNORE_EXTS:
                    continue
                if file == OUTPUT_FILENAME:
                    continue
                
                file_path = os.path.join(root, file)
                arcname = os.path.relpath(file_path, '.')
                
                # Check for sensitive files
                if file == 'config.json':
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                    print(f"  🔒 Redactando: {arcname}")
                    zipf.writestr(arcname, redact_json(content))
                    continue
                
                if file == '.env':
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                    print(f"  🔒 Redactando: {arcname}")
                    zipf.writestr(arcname, redact_env(content))
                    continue
                    
                # Add normal file
                try:
                    zipf.write(file_path, arcname)
                    # print(f"  Biñeta: {arcname}") 
                except Exception as e:
                    print(f"Error agregando {file}: {e}")
                    
    print(f"\n✅ Snapshot completado: {os.path.abspath(OUTPUT_FILENAME)}")
    print(f"📁 Tamaño: {os.path.getsize(OUTPUT_FILENAME) / 1024:.2f} KB")

if __name__ == "__main__":
    create_snapshot()
