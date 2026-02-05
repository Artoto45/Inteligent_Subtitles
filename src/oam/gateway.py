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

class OAMHandler(http.server.BaseHTTPRequestHandler):
    """
    Receives events from VICIdial (via userscript or Chrome extension)
    and dispatches them to TransferOutcomeModule or Economics.
    """
    
    # Track recent dispositions to prevent duplicates
    recent_dispositions = {}  # {call_id: (disposition, timestamp)}
    def _set_headers(self, code=200):
        self.send_response(code)
        self.send_header('Content-type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Accept, Origin')
        self.end_headers()

    def do_OPTIONS(self):
        self._set_headers(200)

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

    def save_disposition(self, disposition, call_id, data):
        """
        Save disposition to database with deduplication
        Returns True if successful, False otherwise
        """
        import sqlite3
        from datetime import datetime, timedelta
        
        # Check for duplicates (same call_id + disposition within 5 seconds)
        now = datetime.now()
        if call_id in self.recent_dispositions:
            last_dispo, last_time = self.recent_dispositions[call_id]
            if last_dispo == disposition:
                time_diff = (now - last_time).total_seconds()
                if time_diff < 5:
                    print(f"⚠️  [Gateway] Duplicate detected - skipping: {disposition} (Call: {call_id}, {time_diff:.1f}s ago)")
                    return False
        
        try:
            conn = sqlite3.connect('intel_subs.db')
            cur = conn.cursor()
            
            cur.execute("""
                INSERT INTO disposition_history 
                (disposition, call_id, lead_id, phone, campaign, agent_user, 
                 customer_name, source, metadata, timestamp, disposition_call_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                disposition,
                call_id,
                data.get('lead_id'),
                data.get('phone'),
                data.get('campaign'),
                data.get('agent_user'),
                data.get('customer_name'),
                data.get('source', 'chrome_extension'),
                json.dumps(data),  # Store full event as JSON
                now.isoformat(),
                call_id  # Also populate old column for compatibility
            ))
            
            conn.commit()
            conn.close()
            
            # Track this disposition
            self.recent_dispositions[call_id] = (disposition, now)
            
            # Clean up old entries (older than 1 minute)
            cutoff = now - timedelta(minutes=1)
            self.recent_dispositions = {
                cid: (d, t) for cid, (d, t) in self.recent_dispositions.items()
                if t > cutoff
            }
            
            return True
        except Exception as e:
            print(f"❌ [Gateway] DB Save Failed: {e}", file=sys.stderr)
            return False

    def handle_event(self, event):
        """
        Dispatches event to TOM or Economics.
        Event schema: { "event_type": "...", "data": {...}, "source": "..." }
        Supports: Tampermonkey userscript and Chrome Extension
        """
        evt_type = event.get("event_type")
        data = event.get("data", {})
        source = event.get("source", "unknown")
        
        print(f"⚡ [OAM Gateway] Received: {evt_type} | Source: {source} | {data}")
        
        tom = TransferOutcomeModule()
        profit = NetProfitEngine()
        
        # ========== STATE EVENTS ==========
        if evt_type == "STATE_CHANGE":
            new_state = data.get("new_state")
            prev_state = data.get("previous_state")
            print(f"📊 [Gateway] Agent State: {prev_state} → {new_state}")
            # Could store in DB for shift analytics
            
        elif evt_type == "NEW_CALL" or evt_type == "LIVE_CALL":
            call_id = data.get("call_id") or data.get("uid")
            phone = data.get("phone")
            print(f"📞 [Gateway] New Call: {call_id} | Phone: {phone}")
            # Could trigger session start in main app
            
        # ========== DISPOSITION EVENTS ==========
        elif evt_type in ["DISPO_CLICK", "DISPO_SELECTED"]:
            dispo = data.get("disposition")
            call_id = data.get("call_id") or data.get("uid")
            
            # Save disposition with deduplication (prevents duplicates within 5 seconds)
            if dispo and call_id:
                if self.save_disposition(dispo, call_id, data):
                    print(f"💾 [Gateway] Disposition Saved: {dispo} (Call: {call_id})")
                # If save_disposition returns False, it was a duplicate (already logged internally)
            
            # Auto-register transfers to TOM and Economics
            if dispo in ["XFER", "SPXFER"]:
                try:
                    metadata = {
                        "disposition_call_id": call_id,
                        "phone": data.get("phone"),
                        "campaign": data.get("campaign"),
                        "source": source
                    }
                    tom.register_transfer(dispo, metadata)
                    
                    if dispo == "XFER": 
                        profit.log_event("transfer_en")
                    elif dispo == "SPXFER": 
                        profit.log_event("transfer_es")
                    
                    print(f"✅ [Gateway] Auto-Logged Transfer: {dispo} (Call: {call_id})")
                except Exception as e:
                    print(f"❌ [Gateway] Transfer Log Failed: {e}")
                    
        elif evt_type == "DISPO_SUBMITTED":
            dispo = data.get("disposition")
            call_id = data.get("call_id")
            
            # Save disposition on submit (fallback if DISPO_SELECTED wasn't triggered)
            if dispo and call_id:
                if self.save_disposition(dispo, call_id, data):
                    print(f"✅ [Gateway] Disposition Confirmed & Saved: {dispo} (Call: {call_id})")
                else:
                    print(f"⚠️  [Gateway] Disposition Confirmed but Save Failed: {dispo}")
            else:
                print(f"✅ [Gateway] Disposition Confirmed: {dispo} (Call: {call_id})")
            
        elif evt_type == "DISPO_OPTIONS":
            options = data.get("options", [])
            print(f"📋 [Gateway] Available Dispositions: {len(options)} options")
            
        # ========== QUICK ACTIONS (Extension) ==========
        elif evt_type == "QUICK_LOG":
            log_type = data.get("type")
            call_id = data.get("call_id")
            
            try:
                metadata = {
                    "disposition_call_id": call_id,
                    "source": source
                }
                
                if log_type == "XFER":
                    tom.register_transfer("XFER", metadata)
                    profit.log_event("transfer_en")
                    print(f"⚡ [Gateway] Quick XFER logged")
                    
                elif log_type == "SPXFER":
                    tom.register_transfer("SPXFER", metadata)
                    profit.log_event("transfer_es")
                    print(f"⚡ [Gateway] Quick SPXFER logged")
                    
                elif log_type == "SALE":
                    profit.log_event("sale")
                    print(f"⚡ [Gateway] Quick SALE logged (+$5.00)")
                    
            except Exception as e:
                print(f"❌ [Gateway] Quick Log Failed: {e}")
                
        # ========== DEBUGGING ==========
        elif evt_type == "DEBUG_DOM_DUMP":
            print(f"🕵️ [Gateway] Received DOM Dump (~{len(str(data))} bytes)")
            try:
                # Save to Project Root for visibility
                root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))
                dump_path = os.path.join(root_dir, "debug_dom_dump.json")
                
                with open(dump_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2)
                    
                print(f"💾 [Gateway] Saved DOM Dump to: {dump_path}")
            except Exception as e:
                print(f"❌ [Gateway] Failed to save dump: {e}")

        # ========== BRIDGE EVENTS ==========
        elif evt_type == "BRIDGE_INIT":
            url = data.get("url", "unknown")
            initial_state = data.get("initial_state", "unknown")
            print(f"🔌 [Gateway] Bridge Connected: {source} | State: {initial_state}")
            print(f"   URL: {url}")

if __name__ == "__main__":
    with socketserver.TCPServer(("", PORT), OAMHandler) as httpd:
        print(f"🚀 [OAM Gateway] Listening on port {PORT}")
        print(f"   Supports: Tampermonkey + Chrome Extension")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
