import http.server
import socketserver
import json
import sys
import os

# Ensure project root is in path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))

from src.ai.transfer_outcome import TransferOutcomeModule
from src.ai.economics import NetProfitEngine

PORT = 8000

class OAMHandler(http.server.SimpleHTTPRequestHandler):
    def _set_headers(self, code=200):
        self.send_response(code)
        self.send_header('Content-type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*') # Allow from Tampermonkey
        self.end_headers()

    def do_OPTIONS(self):
        self._set_headers()

    def do_POST(self):
        if self.path == '/vici/event':
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length)
            
            try:
                event = json.loads(post_data.decode('utf-8'))
                self.handle_event(event)
                self._set_headers(200)
                self.wfile.write(json.dumps({"status": "ok"}).encode('utf-8'))
            except Exception as e:
                print(f"[Gateway] Error: {e}", file=sys.stderr)
                self._set_headers(500)
                self.wfile.write(json.dumps({"status": "error", "msg": str(e)}).encode('utf-8'))
        else:
            self._set_headers(404)

    def handle_event(self, event):
        """
        Dispatches event to TOM or Economics.
        Event schema: { "event_type": "...", "data": {...} }
        """
        evt_type = event.get("event_type")
        data = event.get("data", {})
        
        print(f"⚡ [OAM Gateway] Received: {evt_type} | {data}")
        
        tom = TransferOutcomeModule()
        
        if evt_type == "LIVE_CALL":
            # Just log context, maybe store in DB if we had a 'context' table
            # For v10.1 we rely on Transfer event mainly
            pass
            
        elif evt_type == "DISPO_CLICK":
            dispo = data.get("disposition")
            # Logic: If dispo is XFER/SPXFER, register transfer
            if dispo in ["XFER", "SPXFER"]:
                # Try to use Vici UID as Call ID logic?
                # For now, let's just log it. 
                # Ideally, we should pass metadata (uid).
                try:
                    # We create a new transfer record
                    # If we wanted to map VICIdial UID, we'd need to modify TOM to accept custom ID or store it in metadata
                    metadata = {
                        "vici_uid": data.get("uid"),
                        "phone": data.get("phone"),
                        "campaign": data.get("campaign")
                    }
                    tom.register_transfer(dispo, metadata)
                    
                    # Also log to PnL
                    profit = NetProfitEngine()
                    if dispo == "XFER": profit.log_event("transfer_en")
                    if dispo == "SPXFER": profit.log_event("transfer_es")
                    
                    print(f"✅ [Gateway] Auto-Logged Transfer: {dispo}")
                except Exception as e:
                    print(f"❌ [Gateway] Transfer Log Failed: {e}")

if __name__ == "__main__":
    with socketserver.TCPServer(("", PORT), OAMHandler) as httpd:
        print(f"🚀 [OAM Gateway] Listening on port {PORT}")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
