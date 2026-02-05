import sys
import tkinter as tk
from tkinter import ttk
from threading import Thread
import queue
import json
import time
import os

# from src.config.settings import settings # Lazy import preferred or handled inside class if possible to avoid circular dep issues in UI scripts
# However, this is a standalone UI script in many cases.
# Let's keep reading config.json for UI specific things like "cleanup_delay" if not in settings, 
# BUT migration plan was to remove config.json dependence.
# Implementation Plan said: "Use settings for Deepgram key and URL". But Overlay doesn't direct connect to Deepgram (Runtime does).
# Overlay uses `config` mostly for UI parameters.
# Let's stick to reading config.json for UI params for now to be safe, as Settings class didn't include CLEANUP_MS.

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
        
        # Hotkeys (v12.5)
        # Note: These only work if the window has focus.
        # For global hotkeys without focus, we'd need 'keyboard' library, 
        # but user asked for "keyboard command" from "subtitler", so this implies interaction.
        self.root.bind("<Control-s>", lambda e: self.trigger_transfer("SPXFER"))
        self.root.bind("<Control-e>", lambda e: self.trigger_transfer("XFER"))
        self.root.bind("<Control-b>", lambda e: self.open_bulk_import_dialog())
        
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

    def trigger_transfer(self, category):
        """Handle hotkey transfer registration."""
        def _bg_register():
            try:
                # Lazy import
                # Ensure src is reachable
                sys.path.append(os.path.abspath(os.curdir)) 
                
                from src.ai.transfer_outcome import TransferOutcomeModule
                from src.ai.financial_intelligence import get_profit_engine
                import sqlite3
                import database
                
                tom = TransferOutcomeModule()
                profit = get_profit_engine()
                
                # Fetch latest disposition ID from DB (IPC via DB)
                dispo_id = None
                try:
                    conn = sqlite3.connect(database.get_db_file(), timeout=10)
                    c = conn.cursor()
                    # Get latest active disposition from history (last 5 mins)
                    c.execute("""
                        SELECT disposition_call_id 
                        FROM disposition_history 
                        WHERE timestamp > datetime('now', '-5 minutes')
                        ORDER BY timestamp DESC LIMIT 1
                    """)
                    row = c.fetchone()
                    if row:
                        dispo_id = row[0]
                    conn.close()
                except Exception as e:
                    print(f"DB Error getting dispo: {e}")
                
                meta = {
                    "source": "overlay_hotkey",
                    "disposition_call_id": dispo_id
                }
                
                tom.register_transfer(category, metadata=meta)
                
                # Update financials
                evt = "transfer_es" if category == "SPXFER" else "transfer_en"
                profit.log_event(evt)
                
                # Notify UI via queue
                msg = f"SUGGESTION: ✅ {category} Saved! "
                if dispo_id:
                    msg += f"(ID: {dispo_id})"
                else: 
                    msg += "(No ID linked)"
                self.msg_queue.put(msg)
                
            except Exception as e:
                self.msg_queue.put(f"SUGGESTION: ❌ Error: {str(e)[:20]}")

        Thread(target=_bg_register, daemon=True).start()

    def open_bulk_import_dialog(self):
        """Open a dialog for bulk transfer import."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Bulk Transfer Import")
        dialog.geometry("500x400")
        dialog.configure(bg="#222")
        dialog.attributes("-topmost", True)
        
        tk.Label(dialog, text="Paste your transfer log:", font=("Arial", 12), fg="white", bg="#222").pack(pady=10)
        tk.Label(dialog, text="Format: DD/MM/YYYY (first line), then ID #TypeSPA/ENG", font=("Arial", 9), fg="#888", bg="#222").pack()
        
        text_area = tk.Text(dialog, height=15, width=55, bg="#333", fg="white", insertbackground="white")
        text_area.pack(padx=10, pady=10)
        
        def process_bulk():
            content = text_area.get("1.0", tk.END).strip()
            if not content:
                self.msg_queue.put("SUGGESTION: ❌ No data to process")
                dialog.destroy()
                return
            
            Thread(target=lambda: self._process_bulk_import(content, dialog), daemon=True).start()
        
        btn_frame = tk.Frame(dialog, bg="#222")
        btn_frame.pack(pady=10)
        
        tk.Button(btn_frame, text="Process", command=process_bulk, bg="#28a745", fg="white", width=12).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Cancel", command=dialog.destroy, bg="#dc3545", fg="white", width=12).pack(side=tk.LEFT, padx=5)

    def _process_bulk_import(self, content, dialog):
        """Process bulk import in background."""
        try:
            sys.path.append(os.path.abspath(os.curdir))
            from src.ai.transfer_outcome import TransferOutcomeModule
            import re
            import datetime
            
            lines = content.split('\n')
            date_str = lines[0].strip()
            
            # Parse date
            try:
                datetime.datetime.strptime(date_str, "%d/%m/%Y")
            except ValueError:
                self.msg_queue.put("SUGGESTION: ❌ Invalid date format")
                self.root.after(100, dialog.destroy)
                return
            
            tom = TransferOutcomeModule()
            count = 0
            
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
                        "source": "bulk_import_overlay",
                        "log_date": date_str
                    }
                    tom.register_transfer(category, metadata=meta)
                    count += 1
            
            self.msg_queue.put(f"SUGGESTION: ✅ Imported {count} transfers!")
            self.root.after(100, dialog.destroy)
            
        except Exception as e:
            self.msg_queue.put(f"SUGGESTION: ❌ Error: {str(e)[:30]}")
            self.root.after(100, dialog.destroy)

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

        # 3. FOOTER: Hotkey Hints (Persistent)
        self.footer_label = tk.Label(
            self.main_frame,
            text="Ctrl+S: SPXFER | Ctrl+E: XFER | Ctrl+B: Bulk Import",
            font=("Arial", 10),
            fg="#777777",
            bg=BG_COLOR
        )
        self.footer_label.pack(side=tk.BOTTOM, fill=tk.X, pady=(5, 0))

        # 2. BOTTOM: AI Rebuttal (Dynamic)
        self.ai_label = tk.Label(
            self.main_frame, 
            text="", # Clean start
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
                
                elif msg.startswith("PREDICTION:"):
                    # --- NEW: Call Outcome Prediction ---
                    # Expecting JSON string after "PREDICTION:"
                    try:
                        import json
                        data = json.loads(msg.replace("PREDICTION:", "").strip())
                        
                        prob = data.get("probability", 0.0)
                        outcome = data.get("outcome", "Unknown")
                        conf_text = data.get("confidence_text", "0%")
                        
                        # Color logic
                        color = "#FFFFFF"
                        icon = "🔮"
                        if prob > 0.7:
                            color = "#00FF00" # Green for High Transfer Chance
                            icon = "⭐"
                        elif prob < 0.3:
                            color = "#FF0000" # Red for Low Chance
                            icon = "🛑"
                        
                        self.root.title(f"Subtitulado Inteligente - {icon} {outcome} ({conf_text})")
                        
                        # Also flash it in the HUD (ai_label)
                        self.ai_label.config(text=f"{icon} PREDICCIÓN: {outcome} ({conf_text})", fg=color)
                        self.last_ai_update = time.time() # Update AI label timestamp
                    except json.JSONDecodeError:
                        print(f"Error decoding PREDICTION JSON: {msg}")
                    except Exception as e:
                        print(f"Error processing PREDICTION message: {e}")
                    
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
        # Mostrar ayuda si está vacío
        if now - self.last_ai_update > ((CLEANUP_MS + 5000) / 1000.0):
            if self.ai_label.cget("text") != "Ctrl+S: SPXFER | Ctrl+E: XFER":
                 self.ai_label.config(text="Ctrl+S: SPXFER | Ctrl+E: XFER")
        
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
