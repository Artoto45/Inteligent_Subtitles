import streamlit as st
import sqlite3
import database
import pandas as pd
import datetime
import time
from business_logic import PayrollCalculator
import src.ai.stats_db as stats_db
from src.ai.economics import NetProfitEngine
from src.ai.transfer_correlation import TransferCorrelationEngine

# v12.5: Visual Extractor for Disposition ID capture
try:
    from visual_extractor import get_disposition_call_id
except ImportError:
    def get_disposition_call_id(): return None

# Inicializar tablas de estadísticas
stats_db.init_stats_tables()

# Inicializar motor económico
profit_engine = NetProfitEngine()

# Inicializar motor de correlación (v12.5)
correlation_engine = TransferCorrelationEngine()

# Configuración
st.set_page_config(
    page_title="Intelligent Subtitling Dashboard",
    page_icon="📊",
    layout="wide"
)

# Cargar Modo y DB
import json
try:
    with open("config.json", "r") as f:
        config = json.load(f)
        MODE = config.get("mode", "operation")
except:
    MODE = "operation"

database.set_db_mode(MODE)
database.init_db() # Asegurar que la DB (test o prod) exista

# Inicializar Calculadora
payroll = PayrollCalculator()

# --- ESTILOS CSS ---
st.markdown("""
<style>
    .reportview-container {
        background: #0e1117;
    }
    .metric-card {
        background-color: #262730;
        padding: 15px;
        border-radius: 10px;
        color: white;
    }
    .stDataFrame {
        border: 1px solid #444;
    }
</style>
""", unsafe_allow_html=True)

# --- BASE DE DATOS ---
# DB_FILE removed - using database.py configuration

def get_connection():
    return database.get_connection()

def load_sessions():
    conn = get_connection()
    try:
        query = """
        SELECT 
            session_id, 
            start_time, 
            end_time, 
            avg_confidence,
            outcome,
            (SELECT COUNT(*) FROM transcripts t WHERE t.session_id = s.session_id) as phrases,
            (SELECT COUNT(DISTINCT phase) FROM transcripts t WHERE t.session_id = s.session_id) as unique_phases
        FROM sessions s
        ORDER BY start_time DESC
        """
        df = pd.read_sql_query(query, conn)
        return df
    finally:
        conn.close()

def get_global_confidence():
    conn = get_connection()
    try:
        # Calculate true average from all individual phrases
        query = "SELECT AVG(confidence) FROM transcripts"
        result = conn.execute(query).fetchone()[0]
        return result if result else 0.0
    finally:
        conn.close()

# --- LIVE DATA HELPERS ---
def load_latest_session_id():
    conn = get_connection()
    try:
        query = "SELECT session_id FROM sessions ORDER BY start_time DESC LIMIT 1"
        res = conn.execute(query).fetchone()
        return res[0] if res else None
    finally:
        conn.close()

def load_live_transcripts(session_id, limit=10):
    conn = get_connection()
    try:
        # Intentar cargar sentiment/suggestion si existen
        # Usamos SELECT * para flexibilidad o chequeamos columnas, pero para MVP asumimos existen si init_db corrió
        try:
            query = """
            SELECT timestamp, text, confidence, phase, duration_ms, speaker, sentiment, suggestion, suggestion_id 
            FROM transcripts 
            WHERE session_id = ? 
            ORDER BY timestamp DESC LIMIT ?
            """
            df = pd.read_sql_query(query, conn, params=(session_id, limit))
        except:
            # Fallback legacy DB
            query = """
            SELECT timestamp, text, confidence, phase, duration_ms, speaker, NULL as sentiment, NULL as suggestion, NULL as suggestion_id 
            FROM transcripts 
            WHERE session_id = ? 
            ORDER BY timestamp DESC LIMIT ?
            """
            df = pd.read_sql_query(query, conn, params=(session_id, limit))
            
        return df.iloc[::-1] # Invertir para mostrar cronológico (más antiguo arriba) o mantener DESC (más nuevo arriba)
    finally:
        conn.close()

# --- OAM GATEWAY LAUNCHER (Automated) ---
import socket
import subprocess
import sys

@st.cache_resource
def launch_gateway():
    """
    Checks if port 8000 is listening. If not, autostarts the Gateway.
    Uses cache_resource to ensure it only runs once per runtime session.
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    result = sock.connect_ex(('localhost', 8000))
    sock.close()
    
    if result != 0:
        # Port is closed, launch it
        # Note: We use Popen with creationflags to avoid popping open a cmd window if possible
        process = subprocess.Popen([sys.executable, "src/oam/gateway.py"], 
                                   stdout=subprocess.PIPE, 
                                   stderr=subprocess.PIPE)
        return "Started 🚀"
    return "Already Running 🟢"

gateway_status = launch_gateway()

# --- SIDEBAR ---
st.sidebar.title("🔍 Filtros & Control")
st.sidebar.caption(f"Gateway Status: {gateway_status}")
mode_view = st.sidebar.radio("Vista", ["📊 Analytics", "🧠 Live Assist"])

auto_refresh = st.sidebar.checkbox("Auto-Refresh", value=(mode_view == "🧠 Live Assist"))
if auto_refresh:
    time.sleep(1.5) # Refresh rate
    st.rerun()

if MODE == "test":
    st.sidebar.warning("🛠️ MODO PRUEBA ACTIVO")
    st.sidebar.info("DB: intel_subs_test.db")

# --- VISTAS ---

if mode_view == "🧠 Live Assist":
    st.title("🧠 AI Live Assist")
    
    current_id = load_latest_session_id()
    if not current_id:
        st.info("Esperando primera llamada...")
    else:
        st.subheader(f"En Llamada: `{current_id}`")
        
        # Cargar últimos msgs
        df = load_live_transcripts(current_id, limit=8)
        
        if not df.empty:
            # 0. LATEST REBUTTAL CARD (OAM-FEATURE)
            # Find last suggestion in the loaded dataframe
            df_sugg = df.copy()
            # Ensure cols exist even if old DB
            if 'suggestion' not in df_sugg.columns: df_sugg['suggestion'] = None
            if 'suggestion_category' not in df_sugg.columns: df_sugg['suggestion_category'] = 'Unknown'
            
            last_sugg_row = df_sugg[df_sugg['suggestion'].notna()].iloc[:1] # First row is newest due to reversed order later? No, load_live_transcripts sorts DESC LIMIT X
            # Actually load_live return inverted for chat stream? 
            # Let's re-query specifically for the latest suggestion card to be sure
            
            conn = get_connection()
            try:
                # Query optimized for Card
                cur = conn.cursor()
                cur.execute("""
                    SELECT suggestion, suggestion_category, suggestion_source 
                    FROM transcripts 
                    WHERE session_id = ? AND suggestion IS NOT NULL 
                    ORDER BY id DESC LIMIT 1
                """, (current_id,))
                latest_sugg = cur.fetchone()
                
                if latest_sugg:
                    s_text, s_cat, s_src = latest_sugg
                    st.success(f"🎯 **Suggested Rebuttal:**\n### {s_text}\n\n*(Cat: {s_cat} | Src: {s_src})*", icon="💡")
            except:
                pass
            finally:
                conn.close()

            # 1. SENTIMENT GAUGE (Último sentimiento del cliente)
            client_msgs = df[df['speaker'] == 'client']
            if not client_msgs.empty:
                last_sent = client_msgs.iloc[-1].get('sentiment', 'neutral')
                if not last_sent: last_sent = 'neutral'
                
                # Mapeo color
                s_color = "grey"
                s_emoji = "😐"
                if "positive" in str(last_sent): s_color = "green"; s_emoji = "😊"
                elif "negative" in str(last_sent): s_color = "red"; s_emoji = "😡"
                
                st.markdown(f"**Customer Mood:** <span style='color:{s_color}; font-size: 20px;'>{s_emoji} {last_sent}</span>", unsafe_allow_html=True)
        
            # 2. CHAT STREAM
            # (Show only last 6 messages to keep it clean)
            chat_df = df.tail(6) 
            for index, row in chat_df.iterrows():
                speaker = row.get('speaker', 'client')
                text = row['text']
                sugg = row.get('suggestion')
                
                # DEBUG LOG FOR USER
                if sugg and pd.notna(sugg):
                    print(f"[Dashboard] 💡 Rendering Suggestion: {sugg} (ID: {row.get('suggestion_id')})")
                
                # Diseño mensaje
                if speaker == "agent":
                     st.markdown(f"<div style='text-align: right; background-color: #2b313e; padding: 10px; border-radius: 10px; margin: 5px 0 5px 50px;'>{text}</div>", unsafe_allow_html=True)
                else:
                     # CLIENTE
                     border_color = "#444"
                     bg_color = "#333"
                     
                     # Si hay sugerencia, resaltar
                     if sugg and pd.notna(sugg):
                         border_color = "#FFD700" # Gold
                         
                     st.markdown(f"""
                     <div style='text-align: left; background-color: {bg_color}; padding: 10px; border-radius: 10px; margin: 5px 50px 5px 0; border-left: 5px solid {border_color};'>
                        <div>{text}</div>
                     </div>
                     """, unsafe_allow_html=True)
                     
                     # MOSTRAR SUGERENCIA DEBAJO (Small inline)
                     if sugg and pd.notna(sugg):
                         st.info(f"💡 {sugg}")
                         
                         # Feedback Loop v5
                         s_id = row.get('suggestion_id')
                         if s_id and pd.notna(s_id):
                             col_f1, col_f2, col_space = st.columns([1, 1, 15])
                             with col_f1:
                                 if st.button("👍", key=f"up_{index}", help="Esta sugerencia funcionó"):
                                     if stats_db.log_feedback(current_id, s_id, 1):
                                         st.toast(f"Aprendido: {s_id} funciona!")
                             with col_f2:
                                 if st.button("👎", key=f"down_{index}", help="Esta sugerencia falló"):
                                     if stats_db.log_feedback(current_id, s_id, -1):
                                         st.toast(f"Aprendido: Evitar {s_id}...")

            # 3. ADVANCED REBUTTAL LOG (Table)
            st.divider()
            with st.expander("🧩 Live AI Rebuttals (Tactical Suggestions)", expanded=True):
                 # Load deeper history for this table
                 conn = get_connection()
                 try:
                     hist_df = pd.read_sql_query("""
                        SELECT timestamp, text as 'Client Says', suggestion as 'AI Rebuttal', 
                               suggestion_category as 'Category', suggestion_source as 'Source', suggestion_pattern as 'Pattern'
                        FROM transcripts 
                        WHERE session_id = ? AND suggestion IS NOT NULL
                        ORDER BY id DESC
                     """, conn, params=(current_id,))
                     
                     if not hist_df.empty:
                        st.dataframe(hist_df, use_container_width=True, hide_index=True)
                     else:
                        st.caption("No explicit rebuttals triggered yet in this session.")
                 except Exception as e:
                     st.error(f"Error loading table: {e}")
                 finally:
                     conn.close()

        else:
            st.write("Esperando audio...")

else:
    # --- 🏦 CFO TERMINAL (v10 - FIL) ---
    st.title("🏦 CFO Terminal")
    
    # Init FIL
    from src.ai.financial_intelligence import FinancialBrain
    cfo = FinancialBrain(profit_engine)
    report = cfo.analyze()
    
    pnl = report["pnl"]
    kpis = report["kpis"]
    proj = report["projections"]
    
    # 🚨 OAM ALERTS GRID
    if report["alerts"]:
        for alert in report["alerts"]:
            if alert["level"] == "critical":
                st.error(f"🚨 {alert['msg']}")
            else:
                st.warning(f"⚠️ {alert['msg']}")
    
    # 1. HERO METRICS (Profit & Projection)
    col_hero_1, col_hero_2, col_hero_3 = st.columns(3)
    
    with col_hero_1:
        st.metric("Net Profit (Real-Time)", f"${pnl['net_profit']:.2f}", 
            delta=f"${kpis['pph']:.2f}/hr Loop", delta_color="normal")
            
    with col_hero_2:
        st.metric("Projected Today (EOD)", f"${proj['daily_end']:.2f}",
            help="Based on current Profit Per Hour")
            
    with col_hero_3:
        st.metric("Projected Month", f"${proj['monthly']:.0f}",
            help="If you work 22 days like this")

    st.markdown("---")
    
    # 2. TRANSFERS TODAY (v12.5)
    st.subheader("📞 Transfers Today")
    
    try:
        conn = get_connection()
        
        # Query transfer counts for today
        df_transfers = pd.read_sql_query("""
            SELECT 
                disposition,
                COUNT(*) as count
            FROM transfer_log 
            WHERE date(timestamp, 'localtime') = date('now', 'localtime')
            GROUP BY disposition
        """, conn)
        
        spxfer_count = 0
        xfer_count = 0
        
        if not df_transfers.empty:
            for _, row in df_transfers.iterrows():
                if row['disposition'] == 'SPXFER':
                    spxfer_count = row['count']
                elif row['disposition'] == 'XFER':
                    xfer_count = row['count']
        
        total_transfers = spxfer_count + xfer_count
        
        # Metrics Row
        col_t1, col_t2, col_t3 = st.columns(3)
        
        with col_t1:
            st.metric("🇪🇸 SPXFER (Español)", spxfer_count, 
                delta=f"${spxfer_count * 0.75:.2f}" if spxfer_count > 0 else None)
        
        with col_t2:
            st.metric("🇺🇸 XFER (Inglés)", xfer_count,
                delta=f"${xfer_count * 0.50:.2f}" if xfer_count > 0 else None)
        
        with col_t3:
            st.metric("📊 Total Transfers", total_transfers)
        
        # Recent Transfers Table
        with st.expander("📋 Recent Transfers (Last 20)", expanded=False):
            df_recent = pd.read_sql_query("""
                SELECT 
                    call_id,
                    timestamp,
                    disposition as type,
                    outcome,
                    json_extract(metadata, '$.disposition_call_id') as dispo_id,
                    json_extract(metadata, '$.source') as source
                FROM transfer_log 
                ORDER BY timestamp DESC 
                LIMIT 20
            """, conn)
            
            if not df_recent.empty:
                st.dataframe(df_recent, use_container_width=True, hide_index=True)
            else:
                st.info("No transfers registered yet. Use Ctrl+S/E in the Overlay or register from here.")
        
        conn.close()
        
    except Exception as e:
        st.error(f"Error loading transfers: {e}")
    
    st.markdown("---")

    # 2. REVENUE & COST BREAKDOWN (v12.3 + Sentiment Cost)
    st.subheader("💰 Revenue & Costs")
    r1, r2, r3, r4, r5 = st.columns(5)
    with r1:
        base_rev = pnl.get('base_revenue', 0)
        st.metric("Hourly Earnings", f"${base_rev:.2f}", 
            help=f"$4/hr × {pnl.get('elapsed_hours', 0):.1f} hrs")
    with r2:
        bonus_rev = pnl.get('bonus_revenue', 0)
        st.metric("Transfer Bonuses", f"${bonus_rev:.2f}",
            help="EN×$0.50 + ES×$0.25 + Sales×$5")
    with r3:
        cost_dg = pnl.get('cost_deepgram', pnl.get('cost', 0))
        # Calculate sentiment portion (approx 10.4% of Deepgram cost when enabled)
        # $0.0010 / ($0.0086 + $0.0010) ≈ 10.4%
        cost_sentiment = cost_dg * 0.104  # Estimated sentiment portion
        st.metric("Deepgram (STT)", f"${cost_dg - cost_sentiment:.3f}",
            help="Speech-to-Text: $0.0043/min × 2 streams")
    with r4:
        st.metric("Deepgram (Sentiment)", f"${cost_sentiment:.4f}",
            delta="Active ✓" if cost_sentiment > 0 else None,
            delta_color="off",
            help="Sentiment Analysis: $0.0005/min × 2 streams")
    with r5:
        cost_ai = pnl.get('cost_ai', 0)
        st.metric("AI (Embeddings)", f"${cost_ai:.4f}",
            help="OpenAI Embeddings for semantic search")

    st.markdown("---")

    # 3. EFFICIENCY DASHBOARD
    c1, c2, c3, c4 = st.columns(4)
    with c1: 
        st.metric("Profit Margin", f"{kpis['margin_pct']:.1f}%", help="% of Revenue kept as Profit")
    with c2:
        st.metric("Break-Even (Transfers)", f"{kpis['bet']:.1f}", help="Transfers needed to cover costs")
    with c3:
         st.metric("Cost / Minute", f"${kpis['cpm']:.3f}")
    with c4:
        st.metric("Unlock Progress", f"{pnl['goal_progress']}/{pnl['goal_target']}")
        
    # ProgressBar
    st.progress(report["meta"]["shift_progress"])
    st.caption(f"Shift Progress: {report['meta']['elapsed_hours']:.1f} / 8.0 hrs")

    st.markdown("---")

    st.markdown("---")

    # 3. TOM DISPOSITION PANEL (v10.1 OPS)
    from src.ai.transfer_outcome import TransferOutcomeModule
    tom = TransferOutcomeModule()
    
    # v12.5: Helper to get recent agent phrases for correlation
    def get_recent_agent_phrases(limit=5):
        try:
            conn = database.get_connection()
            c = conn.cursor()
            c.execute("""
                SELECT text FROM transcripts 
                WHERE speaker = 'agent' AND text IS NOT NULL
                ORDER BY timestamp DESC LIMIT ?
            """, (limit,))
            phrases = [r[0] for r in c.fetchall()]
            conn.close()
            return list(reversed(phrases))  # Oldest first
        except:
            return []

    with st.expander("📝 Disposition Console (TOM)", expanded=True):
        st.caption("Strict Compliance Mode Active")
        
        # Row 1: Positive Outcomes
        c1, c2, c3 = st.columns(3)
        if c1.button("✅ XFER (English)"):
            try:
                # v12.5: Try to auto-capture Disposition ID from visible screen
                dispo_id = get_disposition_call_id()
                metadata = {"disposition_call_id": dispo_id} if dispo_id else {}
                
                cid = tom.register_transfer("XFER", metadata=metadata)
                profit_engine.log_event("transfer_en")
                
                # Capture phrases for correlation learning
                phrases = get_recent_agent_phrases(5)
                session_key = dispo_id if dispo_id else "active"
                if phrases:
                    correlation_engine.capture_pre_transfer_context(cid, session_key, phrases)
                
                dispo_msg = f" | Dispo: {dispo_id}" if dispo_id else ""
                st.toast(f"XFER Logged! ID: {cid}{dispo_msg} (📝 {len(phrases)} phrases)")
                time.sleep(0.5); st.rerun()
            except ValueError as e: st.error(str(e))
            
        if c2.button("✅ SPXFER (Spanish)"):
            try:
                # v12.5: Try to auto-capture Disposition ID
                dispo_id = get_disposition_call_id()
                metadata = {"disposition_call_id": dispo_id} if dispo_id else {}
                
                cid = tom.register_transfer("SPXFER", metadata=metadata)
                profit_engine.log_event("transfer_es")
                
                # Capture phrases for correlation learning
                phrases = get_recent_agent_phrases(5)
                session_key = dispo_id if dispo_id else "active"
                if phrases:
                    correlation_engine.capture_pre_transfer_context(cid, session_key, phrases)
                
                dispo_msg = f" | Dispo: {dispo_id}" if dispo_id else ""
                st.toast(f"SPXFER Logged! ID: {cid}{dispo_msg} (📝 {len(phrases)} phrases)")
                time.sleep(0.5); st.rerun()
            except ValueError as e: st.error(str(e))
            
        if c3.button("💰 SALE (Manual)"):
            # Sale is effectively a closed transfer outcome or direct sale. 
            # Ideally tied to a CallID, but for quick log we allow direct credit.
            profit_engine.log_event("sale") 
            st.toast("SALE Recorded (+$5.00)")
            time.sleep(0.5); st.rerun()

        # Row 2: Negative/Neutral
        c4, c5, c6 = st.columns(3)
        if c4.button("❌ NI (Not Interested)"):
            tom.register_transfer("NI")
            st.toast("Disposition: NI")
        if c5.button("📞 CALLBK (Callback)"):
            tom.register_transfer("CALLBK")
            st.toast("Disposition: CALLBK")
        if c6.button("🚫 DNC (Do Not Call)"):
            tom.register_transfer("DNC")
            st.toast("Disposition: DNC")

    # 4. PENDING TRANSFERS REVIEW
    st.subheader("⏳ Pending Outcomes")
    pending = tom.list_pending()
    if pending:
        for p in pending:
            pid, pts, pdisp = p
            # Mini widget per pending call
            cols = st.columns([3, 2, 2])
            cols[0].write(f"**{pdisp}**")
            cols[0].caption(f"ID: {pid} | {pts[11:16]}")
            
            if cols[1].button("💰 Sold", key=f"s_{pid}"):
                tom.update_outcome(pid, "SALE")
                # v12.5: Update correlation learning
                correlation_engine.update_outcome(pid, "SALE")
                st.toast("Marked as SALE ✅ Phrases analyzed!")
                time.sleep(0.5); st.rerun()
                
            if cols[2].button("🚫 No Sale", key=f"n_{pid}"):
                tom.update_outcome(pid, "NO_SALE")
                # v12.5: Update correlation learning
                correlation_engine.update_outcome(pid, "NO_SALE")
                st.toast("Marked as NO_SALE")
                time.sleep(0.5); st.rerun()
    else:
        st.caption("No pending transfers to review.")

    # 4.5 MANUAL VICIDIAL ID LOOKUP (v12.5)
    st.divider()
    st.subheader("🔍 Mark Outcome by Vicidial Call ID")
    st.caption("Enter the Vicidial Call ID (e.g., 3528438962) to mark a specific call's outcome.")
    
    col_input, col_sale, col_nosale = st.columns([3, 1, 1])
    
    vici_call_id = col_input.text_input("Vicidial Call ID", placeholder="3528438962", key="vici_lookup")
    
    if vici_call_id:
        # Try to find transcripts for this session/call
        try:
            conn = database.get_connection()
            c = conn.cursor()
            
            # Look for transcripts matching this call ID (stored in session_id)
            c.execute("""
                SELECT COUNT(*), MIN(timestamp), MAX(timestamp)
                FROM transcripts 
                WHERE session_id LIKE ?
            """, (f"%{vici_call_id}%",))
            result = c.fetchone()
            transcript_count = result[0]
            
            # Get agent phrases for this call
            c.execute("""
                SELECT text FROM transcripts 
                WHERE session_id LIKE ? AND speaker = 'agent'
                ORDER BY timestamp DESC LIMIT 5
            """, (f"%{vici_call_id}%",))
            agent_phrases = [r[0] for r in c.fetchall()]
            conn.close()
            
            if transcript_count > 0:
                st.success(f"✅ Found {transcript_count} transcripts for call {vici_call_id}")
                
                if col_sale.button("💰 SALE", key="vici_sale"):
                    # Register a new transfer with this Vicidial ID and mark as SALE
                    try:
                        # Create transfer record with Vicidial ID
                        from src.ai.transfer_outcome import TransferOutcomeModule
                        tom_local = TransferOutcomeModule()
                        # v12.5: Use standardized key 'disposition_call_id'
                        cid = tom_local.register_transfer("XFER", metadata={"disposition_call_id": vici_call_id})
                        
                        # Capture phrases and mark as sale
                        if agent_phrases:
                            correlation_engine.capture_pre_transfer_context(cid, vici_call_id, list(reversed(agent_phrases)))
                        
                        tom_local.update_outcome(cid, "SALE")
                        correlation_engine.update_outcome(cid, "SALE")
                        
                        st.toast(f"✅ Call {vici_call_id} marked as SALE! Phrases analyzed.")
                        time.sleep(0.5); st.rerun()
                    except Exception as e:
                        st.error(f"Error: {e}")
                
                if col_nosale.button("🚫 NO SALE", key="vici_nosale"):
                    try:
                        from src.ai.transfer_outcome import TransferOutcomeModule
                        tom_local = TransferOutcomeModule()
                        # v12.5: Use standardized key 'disposition_call_id'
                        cid = tom_local.register_transfer("XFER", metadata={"disposition_call_id": vici_call_id})
                        
                        if agent_phrases:
                            correlation_engine.capture_pre_transfer_context(cid, vici_call_id, list(reversed(agent_phrases)))
                        
                        tom_local.update_outcome(cid, "NO_SALE")
                        correlation_engine.update_outcome(cid, "NO_SALE")
                        
                        st.toast(f"❌ Call {vici_call_id} marked as NO_SALE")
                        time.sleep(0.5); st.rerun()
                    except Exception as e:
                        st.error(f"Error: {e}")
            else:
                st.warning(f"⚠️ No transcripts found for call ID '{vici_call_id}'. Make sure the call was processed by the system.")
        except Exception as e:
            st.error(f"Lookup error: {e}")

    # 5. PHRASE EFFECTIVENESS REPORT (v12.5)
    st.divider()
    st.subheader("🎯 Phrase Effectiveness (Transfer → Sale)")
    
    try:
        report = correlation_engine.generate_insights_report()
        
        # Summary metrics
        m1, m2, m3 = st.columns(3)
        m1.metric("Transfers Resolved", report.get('total_transfers_resolved', 0))
        m2.metric("Sales", report.get('total_sales', 0))
        m3.metric("Conversion Rate", report.get('overall_conversion_pct', '0%'))
        
        # Top phrases
        top_phrases = report.get('top_phrases', [])
        if top_phrases:
            st.markdown("**🏆 Top Converting Phrases:**")
            for i, p in enumerate(top_phrases[:5], 1):
                phrase_display = p['phrase'][:60] + "..." if len(p['phrase']) > 60 else p['phrase']
                st.markdown(f"{i}. **\"{phrase_display}\"** → {p['conversion_pct']} ({p['times_used']}×)")
        else:
            st.info("💡 Mark transfer outcomes above to start learning which phrases convert best!")
    except Exception as e:
        st.caption(f"Phrase analysis pending... ({str(e)[:40]})")

    # 6. RAW LOGS
    st.divider()
    st.caption("System Status: OAM Watchdog Active 🟢")

st.markdown("---")
st.caption(f"DB Mode: {MODE} | Visual Extractor: Active | Correlation Learning: Active")
