import tkinter as tk
import time
import random

class MockVicidial:
    def __init__(self, root):
        self.root = root
        # El título DEBE coincidir con el Regex de visual_extractor ("Agent web client" o "Vicidial")
        self.root.title("Agent web client - Google Chrome")
        self.root.geometry("600x400")
        
        self.status_var = tk.StringVar(value="STATUS: READY")
        self.phone_var = tk.StringVar(value="(555) 000-0000")
        self.name_var = tk.StringVar(value="John Doe")
        
        # UI Layout simulando Vicidial
        tk.Label(root, text="VICIDIAL SYSTEM", font=("Arial", 20, "bold")).pack(pady=10)
        
        # STATUS line (Clave para detectar inicio)
        tk.Label(root, textvariable=self.status_var, font=("Courier", 14), fg="red").pack(pady=5)
        
        # Formulario
        frame = tk.Frame(root)
        frame.pack(pady=20)
        
        tk.Label(frame, text="First Name:").grid(row=0, column=0)
        tk.Entry(frame, textvariable=self.name_var).grid(row=0, column=1)
        
        tk.Label(frame, text="Phone:").grid(row=1, column=0)
        tk.Entry(frame, textvariable=self.phone_var).grid(row=1, column=1)
        
        # Controles de Simulación
        btn_frame = tk.Frame(root)
        btn_frame.pack(pady=30)
        
        tk.Button(btn_frame, text="📞 Nueva Llamada", command=self.new_call, bg="#4CAF50", fg="white", font=("Arial", 12)).pack(side=tk.LEFT, padx=10)
        tk.Button(btn_frame, text="⛔ Colgar", command=self.hangup, bg="#f44336", fg="white", font=("Arial", 12)).pack(side=tk.LEFT, padx=10)
        
        self.calls = [
            {"phone": "(212) 555-0199", "name": "Alice Smith"},
            {"phone": "(310) 555-0145", "name": "Bob Jones"},
            {"phone": "(415) 555-0123", "name": "Charlie Brown"},
            {"phone": "(202) 555-0188", "name": "Diana Prince"}
        ]

    def new_call(self):
        call = random.choice(self.calls)
        self.status_var.set("STATUS: INCALL")
        self.phone_var.set(call["phone"])
        self.name_var.set(call["name"])
        self.root.title(f"Agent web client - Google Chrome - {call['phone']}") # A veces el titulo cambia

    def hangup(self):
        self.status_var.set("STATUS: DISPO")
        self.phone_var.set("(000) 000-0000")
        
if __name__ == "__main__":
    root = tk.Tk()
    app = MockVicidial(root)
    root.mainloop()
