import subprocess
import sys
import importlib

# Lista de dependencias requeridas basada en el documento [cite: 86, 92-95]
REQUIRED = [
    ('websockets', 'websockets'),
    ('sounddevice', 'sounddevice'),
    ('numpy', 'numpy'),
    ('dotenv', 'python-dotenv'),
    ('uiautomation', 'uiautomation'),
    ('voicemeeterlib', 'voicemeeter-api'),
    ('win32com', 'pywin32'),
    ('streamlit', 'streamlit'),
    ('pandas', 'pandas'),
    ('pydantic_settings', 'pydantic-settings'),
    ('prometheus_client', 'prometheus_client'),
    ('whisper', 'openai-whisper'),
    # Tkinter es nativo de Python
]

def ensure_dependencies():
    """Verifica e instala dependencias automáticamente."""
    print("Verificando dependencias del sistema...")
    for import_name, pip_name in REQUIRED:
        try:
            importlib.import_module(import_name)
        except ImportError:
            print(f"Instalando {pip_name}...")
            try:
                subprocess.check_call([sys.executable, '-m', 'pip', 'install', pip_name])
                print(f"{pip_name} instalado correctamente.")
            except subprocess.CalledProcessError as e:
                print(f"Error crítico instalando {pip_name}: {e}")
                sys.exit(1)

if __name__ == '__main__':
    ensure_dependencies()