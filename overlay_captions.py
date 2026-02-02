import sys
import tkinter as tk
from tkinter import ttk
from threading import Thread
import queue
import json
import time

def load_config():
    try:
        with open("config.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {}

CONFIG = load_config()
CLEANUP_MS = CONFIG.get("subtitle_cleanup_delay_ms", 10000)

# Estilos
FONT_CLIENT = ("Arial", 16, "bold")
FONT_AI = ("Arial", 14, "italic")
BG_COLOR = "black"
TEXT_CLIENT_COLOR = "#FFFF00" # Amarillo
TEXT_AI_COLOR = "#00FFFF"     # Cyan
INITIAL_ALPHA = 0.85

class SubtitleOverlay:
    def __init__(self, root):
        self.root = root
        self.last_client_update = time.time()
        self.last_ai_update = time.time()
        
        self.setup_window()
        self.create_widgets()
        
        # Cola de mensajes
        self.msg_queue = queue.Queue()
        self.running = True
        
        # Thread de escucha
        self.listener_thread = Thread(target=self.read_stdin, daemon=True)
        self.listener_thread.start()
        
        # Loop de GUI
        self.check_queue()
        self.cleanup_check()

    def setup_window(self):
        self.root.overrideredirect(True)
        self.root.wm_attributes("-topmost", True)
        self.root.wm_attributes("-alpha", INITIAL_ALPHA)
        self.root.configure(bg=BG_COLOR)
        
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        width = 1000
        height = 200 # Taller for split view
        x = (screen_width // 2) - (width // 2)
        y = screen_height - 300
        self.root.geometry(f"{width}x{height}+{x}+{y}")
        
        # Drag & Drop
        self.root.bind("<Button-1>", self.start_move)
        self.root.bind("<B1-Motion>", self.do_move)

    def create_widgets(self):
        # Container
        self.main_frame = tk.Frame(self.root, bg=BG_COLOR)
        self.main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # 1. TOP: Client Speech
        self.client_label = tk.Label(
            self.main_frame, 
            text="... Listening ...", 
            font=FONT_CLIENT, 
            fg=TEXT_CLIENT_COLOR, 
            bg=BG_COLOR,
            wraplength=950,
            justify="center"
        )
        self.client_label.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        # Separator (Visual)
        self.separator = tk.Frame(self.main_frame, bg="#333", height=2)
        self.separator.pack(fill=tk.X, pady=5)

        # 2. BOTTOM: AI Rebuttal
        self.ai_label = tk.Label(
            self.main_frame, 
            text="", 
            font=FONT_AI, 
            fg=TEXT_AI_COLOR, 
            bg=BG_COLOR,
            wraplength=950,
            justify="center"
        )
        self.ai_label.pack(side=tk.BOTTOM, fill=tk.BOTH, expand=True)
        
        # Botón cerrar
        close_btn = tk.Button(
            self.root, 
            text="✕", 
            command=self.close_app, 
            bg="#333", 
            fg="white", 
            bd=0,
            activebackground="#555", 
            font=("Arial", 10)
        )
        close_btn.place(x=970, y=5, width=25, height=25)

    def start_move(self, event):
        self.x = event.x
        self.y = event.y

    def do_move(self, event):
        deltax = event.x - self.x
        deltay = event.y - self.y
        x = self.root.winfo_x() + deltax
        y = self.root.winfo_y() + deltay
        self.root.geometry(f"+{x}+{y}")

    def read_stdin(self):
        """Lee de stdin hasta EOF."""
        try:
            for line in sys.stdin:
                if not self.running: break
                text = line.strip()
                if text:
                    self.msg_queue.put(text)
        except Exception:
            pass
        finally:
            if self.running:
                self.msg_queue.put("__CLOSE__")

    def check_queue(self):
        try:
            while True:
                msg = self.msg_queue.get_nowait()
                if msg == "__CLOSE__":
                    self.close_app()
                    return
                
                # Protocol Parsing
                if msg.startswith("TRANSCRIPT:"):
                    clean_text = msg.replace("TRANSCRIPT:", "").strip()
                    self.client_label.config(text=clean_text)
                    self.last_client_update = time.time()
                
                elif msg.startswith("SUGGESTION:"):
                    clean_text = msg.replace("SUGGESTION:", "").strip()
                    self.ai_label.config(text=f"💡 {clean_text}")
                    self.last_ai_update = time.time()
                    
                else:
                    # Fallback (Legacy or Plain Print)
                    if msg.startswith(">"): self.client_label.config(text=msg)
                    else: print(msg) # Ignorar stderr logs en UI

        except queue.Empty:
            pass
        
        if self.running:
            self.root.after(50, self.check_queue)

    def cleanup_check(self):
        """Borra texto viejo."""
        now = time.time()
        
        # Limpiar Cliente
        if now - self.last_client_update > (CLEANUP_MS / 1000.0):
            if self.client_label.cget("text") != "":
                 self.client_label.config(text="")
        
        # Limpiar AI (dura un poco más, por ejemplo +5s extra)
        if now - self.last_ai_update > ((CLEANUP_MS + 5000) / 1000.0):
            if self.ai_label.cget("text") != "":
                 self.ai_label.config(text="")
        
        if self.running:
            self.root.after(1000, self.cleanup_check)

    def close_app(self):
        self.running = False
        self.root.destroy()
        sys.exit(0)

if __name__ == "__main__":
    try:
        root = tk.Tk()
        app = SubtitleOverlay(root)
        root.mainloop()
    except Exception as e:
        with open("overlay_crash.log", "w") as f:
            f.write(str(e))
