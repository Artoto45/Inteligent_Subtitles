import tkinter as tk
from tkinter import ttk, messagebox
import json
import os
import subprocess
import sys

# Definición de Modos
MODES = {
    "Operación (Producción)": "operation",
    "Pruebas (Simulador)": "test",
    "Entrenamiento (Mock Audio)": "training",
    "Pruebas Unitarias": "unittest",
    "Pruebas Modulares": "modular"
}
REVERSE_MODES = {v: k for k, v in MODES.items()}

class LauncherApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Campaign Kings - Intelligent Subtitling Launcher")
        self.root.geometry("500x450")
        
        # Estilo Dark
        self.style = ttk.Style()
        self.style.theme_use('clam')
        self.configure_styles()
        self.root.configure(bg="#2E2E2E")

        self.config_data = self.load_config()
        
        self.create_widgets()

    def configure_styles(self):
        self.style.configure("TFrame", background="#2E2E2E")
        self.style.configure("TLabel", background="#2E2E2E", foreground="white", font=("Arial", 11))
        self.style.configure("TButton", font=("Arial", 12, "bold"), background="#4CAF50", foreground="white")
        self.style.configure("TCheckbutton", background="#2E2E2E", foreground="white", font=("Arial", 10))
        self.style.map("TButton", background=[("active", "#45a049")])
        self.style.configure("Header.TLabel", font=("Arial", 16, "bold"), foreground="#FFD700")

    def load_config(self):
        try:
            with open("config.json", "r", encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return {"mode": "operation", "voicemeeter": {"enabled": True}}

    def save_config(self):
        # Actualizar data local con valores de UI
        selected_label = self.mode_var.get()
        mode_key = MODES.get(selected_label, "operation")
        self.config_data["mode"] = mode_key
        
        # Voicemeeter settings
        if "voicemeeter" not in self.config_data:
            self.config_data["voicemeeter"] = {}
            
        self.config_data["voicemeeter"]["enabled"] = self.vm_enabled_var.get()
        self.config_data["voicemeeter"]["client_device_name_substr"] = self.vm_device_var.get()

        try:
            with open("config.json", "w", encoding="utf-8") as f:
                json.dump(self.config_data, f, indent=4)
            return True
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo guardar config.json: {e}")
            return False

    def create_widgets(self):
        main_frame = ttk.Frame(self.root, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # Header
        ttk.Label(main_frame, text="🚀 Configuración de Arranque", style="Header.TLabel").pack(pady=(0, 20))

        # 1. Selector de MODO
        mode_frame = ttk.LabelFrame(main_frame, text="Modo de Ejecución", padding="10")
        mode_frame.pack(fill=tk.X, pady=10)
        
        ttk.Label(mode_frame, text="Selecciona el entorno:").pack(anchor=tk.W)
        
        current_mode = self.config_data.get("mode", "operation")
        default_label = REVERSE_MODES.get(current_mode, "Operación (Producción)")
        
        self.mode_var = tk.StringVar(value=default_label)
        mode_combo = ttk.Combobox(mode_frame, textvariable=self.mode_var, values=list(MODES.keys()), state="readonly", font=("Arial", 10))
        mode_combo.pack(fill=tk.X, pady=5)
        
        # Descripción dinámica
        self.desc_label = ttk.Label(mode_frame, text="Carga base de datos real y conecta servicios.", font=("Arial", 9, "italic"), foreground="#AAAAAA")
        self.desc_label.pack(anchor=tk.W)
        mode_combo.bind("<<ComboboxSelected>>", self.update_description)
        self.update_description(None) # Init

        # 2. Configuración de Audio (Voicemeeter)
        vm_frame = ttk.LabelFrame(main_frame, text="Audio Automation (Voicemeeter)", padding="10")
        vm_frame.pack(fill=tk.X, pady=10)
        
        vm_config = self.config_data.get("voicemeeter", {})
        self.vm_enabled_var = tk.BooleanVar(value=vm_config.get("enabled", True))
        
        cb_vm = ttk.Checkbutton(vm_frame, text="Habilitar Control Automático Voicemeeter", variable=self.vm_enabled_var, command=self.toggle_vm_options)
        cb_vm.pack(anchor=tk.W)
        
        # Opciones avanzadas de VM
        self.vm_options_frame = ttk.Frame(vm_frame)
        self.vm_options_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(self.vm_options_frame, text="Dispositivo Cliente (Output):").pack(anchor=tk.W)
        self.vm_device_var = tk.StringVar(value=vm_config.get("client_device_name_substr", "Voicemeeter Out B1"))
        ttk.Entry(self.vm_options_frame, textvariable=self.vm_device_var).pack(fill=tk.X)

        self.toggle_vm_options() # Init state

        # 3. Botón de Lanzamiento
        launch_btn = ttk.Button(main_frame, text="GUARDAR Y EJECUTAR", command=self.launch)
        launch_btn.pack(fill=tk.X, pady=(30, 0), ipady=10)
        
        ttk.Label(main_frame, text="v1.0 - Campaign Kings", font=("Arial", 8), foreground="#555").pack(side=tk.BOTTOM, pady=10)

    def toggle_vm_options(self):
        if self.vm_enabled_var.get():
            for child in self.vm_options_frame.winfo_children():
                try: child.configure(state='normal')
                except tk.TclError: pass  # Widget doesn't support state config
        else:
            for child in self.vm_options_frame.winfo_children():
                try: child.configure(state='disabled')
                except tk.TclError: pass  # Widget doesn't support state config

    def update_description(self, event):
        label = self.mode_var.get()
        mode = MODES.get(label)
        descriptions = {
            "operation": "🟢 PROD: Base de datos REAL, Deepgram activo, Monitor visual.",
            "test": "🟡 TEST: Simulador Vicidial / ChatGPT Voice (Chrome).",
            "training": "🟣 TRAIN: Modo práctica con audios pre-grabados (WIP).",
            "unittest": "🔵 DEV: Ejecuta diagnósticos de sistema.",
            "modular": "🧪 DEV: Pruebas aisladas de componentes."
        }
        self.desc_label.config(text=descriptions.get(mode, ""))

    def launch(self):
        if self.save_config():
            self.root.destroy()
            print("[Launcher] Iniciando sistema principal...")
            # Ejecutar main.py en el mismo proceso para evitar que la IDE cierre la sesión
            try:
                import main
                main.main()
            except Exception as e:
                print(f"[Launcher] Error crítico lanzando main: {e}")
                input("Presiona ENTER para salir...")

if __name__ == "__main__":
    root = tk.Tk()
    app = LauncherApp(root)
    root.mainloop()
