import os
import zipfile
import json

# Configuration
OUTPUT_FILENAME = 'campaign_kings_source_code.zip'

# 1. ALLOW LIST (Sólo queremos código)
ALLOWED_EXTENSIONS = {
    '.py', '.js', '.html', '.css', '.json', '.md', '.txt', 
    '.bat', '.sh', '.gitignore', '.yaml', '.yml'
}

# 2. BLOCK LIST (Entidades no gratas)
IGNORE_DIRS = {
    '.git', '__pycache__', 'venv', '.venv', 'env', '.env', 'node_modules', 
    '.gemini', '.vscode', '.idea', 'dist', 'build', 
    '__MACOSX', 'coverage', 'site-packages', 'Lib', 'Scripts'
}

# Archivos específicos a ignorar (Binarios grandes, DBs, Zips anteriores)
IGNORE_FILES = {
    'intel_subs.db', 
    'project_snapshot_sanitized.zip', 
    'project_snapshot.zip',
    'poetry.lock', 
    'package-lock.json' # A veces pesan y no aportan lógica
}

SENSITIVE_KEYS = ['api_key', 'secret', 'password', 'token', 'credential', 'deepgram', 'vicidial']

def is_sensitive_key(key):
    k = key.lower()
    return any(s in k for s in SENSITIVE_KEYS)

def redact_json(content):
    try:
        data = json.loads(content)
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

def create_light_snapshot():
    print(f"📦 Creando Snapshot Ligero (Solo Código): {OUTPUT_FILENAME}")
    
    file_count = 0
    
    with zipfile.ZipFile(OUTPUT_FILENAME, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk('.'):
            # Filtrar directorios in-place
            dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
            
            for file in files:
                ext = os.path.splitext(file)[1].lower()
                
                # Regla 1: Debe ser extensión permitida
                if ext not in ALLOWED_EXTENSIONS:
                    continue
                    
                # Regla 2: No debe estar en lista negra explícita
                if file in IGNORE_FILES or file == OUTPUT_FILENAME:
                    continue
                
                file_path = os.path.join(root, file)
                arcname = os.path.relpath(file_path, '.')
                
                # Logic de Redacción
                if file == 'config.json':
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                    print(f"  🔒 Redactando: {arcname}")
                    zipf.writestr(arcname, redact_json(content))
                    file_count += 1
                    continue
                
                if file == '.env':
                    print(f"  🔒 Redactando: {arcname}")
                    # Simple placeholder for .env
                    zipf.writestr(arcname, "# [SENSITIVE CONTENT REDACTED]\n")
                    file_count += 1
                    continue
                    
                # Agregar archivo normal
                try:
                    zipf.write(file_path, arcname)
                    file_count += 1
                except Exception as e:
                    print(f"Error agregando {file}: {e}")
                    
    print(f"\n✅ Snapshot Ligero completado: {os.path.abspath(OUTPUT_FILENAME)}")
    size_kb = os.path.getsize(OUTPUT_FILENAME) / 1024
    print(f"📁 Tamaño: {size_kb:.2f} KB (Archivos: {file_count})")

if __name__ == "__main__":
    create_light_snapshot()
