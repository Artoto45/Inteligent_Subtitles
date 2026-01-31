import sys
import tkinter as tk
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
CLEANUP_MS = CONFIG.get("subtitle_cleanup_delay_ms", 5000)

# Estilos
FONT_STYLE = ("Arial", 16, "bold")
BG_COLOR = "black"
TEXT_COLOR = "#FFFF00" # Amarillo para mejor contraste, o blanco puro
INITIAL_ALPHA = 0.8

class SubtitleOverlay:
    def __init__(self, root):
        self.root = root
        self.last_update_time = time.time()
        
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
        height = 150
        x = (screen_width // 2) - (width // 2)
        y = screen_height - 250
        self.root.geometry(f"{width}x{height}+{x}+{y}")
        
        # Drag & Drop
        self.root.bind("<Button-1>", self.start_move)
        self.root.bind("<B1-Motion>", self.do_move)

    def create_widgets(self):
        self.label = tk.Label(
            self.root, 
            text="... Esperando audio ...", 
            font=FONT_STYLE, 
            fg=TEXT_COLOR, 
            bg=BG_COLOR,
            wraplength=950,
            justify="center"
        )
        self.label.pack(expand=True, fill='both', padx=20, pady=20)
        
        # Botón cerrar
        close_btn = tk.Button(
            self.root, 
            text="✕", 
            command=self.close_app, 
            bg="#333", 
            fg="white", 
            bd=0,
            activebackground="#555",
            activeforeground="white",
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
            # Si el stdin se cierra (backend muere), cerramos la app
            if self.running:
                self.msg_queue.put("__CLOSE__")

    def check_queue(self):
        try:
            while True:
                msg = self.msg_queue.get_nowait()
                if msg == "__CLOSE__":
                    self.close_app()
                    return
                
                self.label.config(text=msg)
                self.last_update_time = time.time()
        except queue.Empty:
            pass
        
        if self.running:
            self.root.after(50, self.check_queue)

    def cleanup_check(self):
        """Borra el texto si pasó mucho tiempo."""
        if time.time() - self.last_update_time > (CLEANUP_MS / 1000.0):
            current_text = self.label.cget("text")
            if current_text != "":
                 self.label.config(text="")
        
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
        pass
