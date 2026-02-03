/**
 * VICIdial Intelligence Bridge - Content Script
 * Captures call state, dispositions, and agent information from VICIdial pages
 */

(function () {
    'use strict';

    // Check if this is a VICIdial page before proceeding
    const pageUrl = window.location.href.toLowerCase();
    const pageText = document.body ? document.body.innerText.toLowerCase() : '';
    const isVicidialPage =
        pageUrl.includes('vicidial') ||
        pageUrl.includes('/agc/') ||
        pageUrl.includes('alwaysbeclosing') ||
        pageText.includes('vicidial') ||
        document.querySelector('#VICIdLogo, #agent_status, .vici_form');

    if (!isVicidialPage) {
        // Not a VICIdial page, don't initialize
        return;
    }

    // Configuration
    const GATEWAY_URL = "http://localhost:8000/vici/event";
    const POLL_INTERVAL = 500; // ms
    const DEBUG = true;

    // State tracking
    let lastState = "UNKNOWN";
    let lastCallId = null;
    let lastDisposition = null;
    let connectionStatus = "disconnected";

    // Logging
    function log(msg, level = "info") {
        if (DEBUG || level === "error") {
            console.log(`[OAM-Bridge] ${msg}`);
        }
        // Also send to background for popup display
        chrome.runtime.sendMessage({
            type: "LOG",
            message: msg,
            level: level,
            timestamp: new Date().toISOString()
        });
    }

    // Send event to gateway
    async function sendEvent(eventType, data) {
        try {
            const payload = {
                event_type: eventType,
                data: data,
                timestamp: new Date().toISOString(),
                source: "chrome_extension"
            };

            const response = await fetch(GATEWAY_URL, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });

            if (response.ok) {
                connectionStatus = "connected";
                log(`✅ Event sent: ${eventType}`);
            } else {
                connectionStatus = "error";
                log(`❌ Gateway error: ${response.status}`, "error");
            }

            // Update popup status
            chrome.runtime.sendMessage({
                type: "STATUS_UPDATE",
                status: connectionStatus,
                lastEvent: eventType
            });

            return response.ok;
        } catch (err) {
            connectionStatus = "disconnected";
            log(`❌ Connection failed: ${err.message}`, "error");
            chrome.runtime.sendMessage({
                type: "STATUS_UPDATE",
                status: "disconnected"
            });
            return false;
        }
    }

    // ========== EXTRACTORS ==========

    /**
     * Extract comprehensive context from VICIdial page
     */
    function extractContext() {
        const bodyText = document.body.innerText || "";
        const html = document.body.innerHTML || "";

        // Try to get text from parent frame if available (VICIdial uses framesets)
        let parentText = "";
        let topText = "";
        try {
            if (window.parent && window.parent !== window && window.parent.document && window.parent.document.body) {
                parentText = window.parent.document.body.innerText || "";
            }
            if (window.top && window.top !== window && window.top.document && window.top.document.body) {
                topText = window.top.document.body.innerText || "";
            }
        } catch (e) {
            // Cross-origin frame access blocked, that's expected
        }

        // Method 2: Use localStorage to share state between frames
        // Each frame that can detect a state will update localStorage with timestamp
        let storedState = "";
        let directlyDetectedState = "";

        try {
            const now = Date.now();

            // First, detect state directly from THIS frame's text
            if (bodyText.includes("YOU ARE PAUSED") || bodyText.includes("NO LIVE CALL")) {
                directlyDetectedState = "PAUSED";
                localStorage.setItem('oam_vici_state', JSON.stringify({ state: 'PAUSED', ts: now }));
            } else if (bodyText.includes("LIVE CALL") || bodyText.includes("HANGUP CUSTOMER") ||
                bodyText.includes("STATUS: Incoming") || bodyText.includes("RECORDING FILE")) {
                directlyDetectedState = "LIVE_CALL";
                localStorage.setItem('oam_vici_state', JSON.stringify({ state: 'LIVE_CALL', ts: now }));
            } else if (bodyText.includes("CALL DISPOSITION") || bodyText.includes("DISPOSITION CALL")) {
                directlyDetectedState = "DISPOSITION";
                localStorage.setItem('oam_vici_state', JSON.stringify({ state: 'DISPOSITION', ts: now }));
            } else if (bodyText.includes("DEAD") || bodyText.includes("HUNGUP")) {
                directlyDetectedState = "DEAD_CALL";
                localStorage.setItem('oam_vici_state', JSON.stringify({ state: 'DEAD_CALL', ts: now }));
            }

            // Read stored state (only use if fresh - within 5 seconds)
            const stored = localStorage.getItem('oam_vici_state');
            if (stored) {
                try {
                    const parsed = JSON.parse(stored);
                    // Only use stored state if it's fresh (less than 5 seconds old)
                    if (parsed.ts && (now - parsed.ts) < 5000) {
                        storedState = parsed.state;
                    }
                } catch (e) {
                    // Old format, just use the string
                    storedState = stored;
                }
            }
        } catch (e) { /* localStorage blocked */ }

        // If we directly detected a state, use that; otherwise use stored state
        const effectiveStoredState = directlyDetectedState || storedState;

        // Combined text from all accessible frames + stored state
        const allText = bodyText + " " + parentText + " " + topText + " STATE:" + effectiveStoredState;

        // DEBUG: Log what we see
        if (DEBUG && Math.random() < 0.05) { // Log 5% of polls
            console.log("[OAM-Bridge] URL:", window.location.pathname);
            console.log("[OAM-Bridge] Direct detected:", directlyDetectedState);
            console.log("[OAM-Bridge] Stored state:", storedState);
            console.log("[OAM-Bridge] Text (first 300):", allText.substring(0, 300));
        }

        // 1. Detect Agent State - Multiple patterns for different VICIdial versions
        let state = "UNKNOWN";

        // PRIORITY 1: Use directly detected state if available
        if (directlyDetectedState) {
            state = directlyDetectedState;
        }
        // PRIORITY 2: Check stored state from localStorage (with timestamp validation)
        if (state === "UNKNOWN" && effectiveStoredState) {
            state = effectiveStoredState;
        }

        // PRIORITY 3: Pattern matching as fallback (only if state is still UNKNOWN)
        // PAUSED states
        if (state === "UNKNOWN" && (allText.includes("YOU ARE PAUSED") ||
            allText.includes("NO LIVE CALL") ||
            html.includes("PausedAgent") ||
            html.includes(">PAUSED<") ||
            document.querySelector('#PauseCodeSelectBox, .pause_code_select'))) {
            state = "PAUSED";
        }
        // LIVE CALL states - check for HANGUP CUSTOMER button
        // The button might be in the parent frame, so we check multiple ways
        let hangupButtonExists = false;
        try {
            // Check in current frame
            hangupButtonExists = !!document.querySelector('input[value*="HANGUP"], button:contains("HANGUP"), [onclick*="hangup"], #HangupBothLines');
            // Check in parent frame
            if (!hangupButtonExists && window.parent && window.parent.document) {
                hangupButtonExists = !!window.parent.document.querySelector('input[value*="HANGUP"], [onclick*="hangup"]');
            }
            // Check in top frame
            if (!hangupButtonExists && window.top && window.top.document) {
                hangupButtonExists = !!window.top.document.querySelector('input[value*="HANGUP"], [onclick*="hangup"]');
            }
        } catch (e) { /* cross-origin */ }

        if (state === "UNKNOWN" && (allText.includes("LIVE CALL") ||
            allText.includes("On Call") ||
            allText.includes("INCALL") ||
            allText.includes("HANGUP CUSTOMER") ||
            allText.includes("STATUS: Incoming") ||  // VICIdial shows this during calls
            allText.includes("RECORDING FILE") ||     // Recording indicator during live call
            allText.includes("STOP RECORDING") ||     // Stop recording button = live call
            allText.includes("Incoming:") ||
            html.includes("HangupChannel") ||
            hangupButtonExists ||
            document.querySelector('#HangupBothLines, #ParkCall, [onclick*="customer_3way_hangup"]'))) {
            state = "LIVE_CALL";
        }
        // DISPOSITION states
        if (state === "UNKNOWN" && (allText.includes("CALL DISPOSITION") ||
            allText.includes("Dispositioning") ||
            allText.includes("DispoSelectBox") ||
            html.includes("DispoSelection") ||
            document.querySelector('#DispoSelectContent, #DispoSelectBox'))) {
            state = "DISPOSITION";
        }
        // DEAD CALL / HUNGUP states
        if (state === "UNKNOWN" && (allText.includes("DEAD CALL") ||
            allText.includes("CALL HUNGUP") ||
            allText.includes("Call Ended") ||
            allText.includes("HUNGUP") ||
            allText.includes("DEAD") ||
            html.includes(">HUNGUP<") ||
            document.querySelector('[onclick*="HANGUP"], #CalLHungupButton'))) {
            state = "DEAD_CALL";
        }
        // READY states
        if (state === "UNKNOWN" && (allText.includes("READY") ||
            allText.includes("Waiting for Call") ||
            allText.includes("NO LIVE CALL") ||
            html.includes("WaitingForCall"))) {
            state = "READY";
        }
        // RINGING states
        if (state === "UNKNOWN" && (allText.includes("RING") ||
            allText.includes("Ringing") ||
            allText.includes("INCOMING"))) {
            state = "RINGING";
        }

        // 2. Extract Agent Info
        const agentMatch = allText.match(/Logged in as User:\s*(\d+)/i) ||
            allText.match(/Agent:\s*(\d+)/i) ||
            allText.match(/user[=:]\s*(\d+)/i);

        const campMatch = allText.match(/to campaign:\s*([A-Z0-9_]+)/i) ||
            bodyText.match(/Campaign:\s*([A-Z0-9_]+)/i);

        // 3. Extract Call Info
        const callIdMatch = bodyText.match(/UID:\s*([A-Z0-9\-]+)/i) ||
            bodyText.match(/Call ID:\s*(\d+)/i) ||
            bodyText.match(/uniqueid[=:]\s*([0-9\.]+)/i) ||
            html.match(/uniqueid[='"]\s*([0-9\.]+)/i);

        const phoneMatch = bodyText.match(/Phone:\s*\(?(\d{3})\)?[\s\-]?(\d{3})[\s\-]?(\d{4})/i) ||
            bodyText.match(/\((\d{3})\)\s*(\d{3})-(\d{4})/);

        // 4. Extract Lead Info
        const leadIdMatch = bodyText.match(/Lead ID:\s*(\d+)/i) ||
            html.match(/lead_id[='"]\s*(\d+)/i);

        const nameMatch = bodyText.match(/Name:\s*([A-Za-z\s]+)/i);

        // 5. Extract Disposition (if on dispo screen)
        let currentDisposition = null;
        if (state === "DISPOSITION") {
            // Look for selected disposition
            const selectedDispo = document.querySelector('.dispo_selected, .selected_dispo, [class*="selected"]');
            if (selectedDispo) {
                currentDisposition = selectedDispo.innerText.trim();
            }
            // Also check for common disposition selectors
            const dispoOptions = document.querySelectorAll('[onclick*="DispoSelect"], [onclick*="dispo"], .dispo_option');
            dispoOptions.forEach(el => {
                if (el.classList.contains('selected') || el.getAttribute('checked')) {
                    currentDisposition = el.innerText.trim() || el.value;
                }
            });
        }

        // 6. Extract Auxiliary Status
        const pauseCodeMatch = bodyText.match(/Pause Code:\s*([A-Z0-9_]+)/i);

        return {
            state: state,
            agent_user: agentMatch ? agentMatch[1] : null,
            campaign: campMatch ? campMatch[1] : null,
            call_id: callIdMatch ? callIdMatch[1] : null,
            phone: phoneMatch ? `(${phoneMatch[1]}) ${phoneMatch[2]}-${phoneMatch[3]}` : null,
            lead_id: leadIdMatch ? leadIdMatch[1] : null,
            customer_name: nameMatch ? nameMatch[1].trim() : null,
            disposition: currentDisposition,
            pause_code: pauseCodeMatch ? pauseCodeMatch[1] : null,
            url: window.location.href
        };
    }

    /**
     * Extract visible disposition options from dispo screen
     */
    function extractDispositionOptions() {
        const options = [];

        // Common selectors for disposition buttons/links
        const selectors = [
            'a[onclick*="DispoSelect"]',
            'input[name="DispoSelection"]',
            '.dispo_option',
            'button[data-dispo]',
            'a[href*="dispo"]'
        ];

        selectors.forEach(selector => {
            document.querySelectorAll(selector).forEach(el => {
                const text = (el.innerText || el.value || el.getAttribute('data-dispo') || '').trim();
                if (text && text.length < 30) {
                    options.push({
                        code: text,
                        element: el.tagName
                    });
                }
            });
        });

        return options;
    }

    // ========== EVENT HANDLERS ==========

    /**
     * Main polling loop
     */
    function pollState() {
        const ctx = extractContext();

        // Always save current state to storage for popup (not just on change)
        chrome.storage.local.set({
            currentState: ctx.state,
            currentContext: ctx,
            lastUpdate: new Date().toISOString()
        });

        // 1. State Change Detection
        if (ctx.state !== lastState) {
            log(`🔄 State: ${lastState} → ${ctx.state}`);
            sendEvent("STATE_CHANGE", {
                previous_state: lastState,
                new_state: ctx.state,
                ...ctx
            });
            lastState = ctx.state;
        }

        // 2. New Call Detection
        if (ctx.call_id && ctx.call_id !== lastCallId) {
            log(`📞 New Call: ${ctx.call_id}`);
            sendEvent("NEW_CALL", ctx);
            lastCallId = ctx.call_id;

            chrome.storage.local.set({
                currentCallId: ctx.call_id,
                callStartTime: new Date().toISOString()
            });
        }

        // 3. Disposition Screen - Extract Options
        if (ctx.state === "DISPOSITION" && lastState !== "DISPOSITION") {
            const options = extractDispositionOptions();
            if (options.length > 0) {
                sendEvent("DISPO_OPTIONS", {
                    options: options,
                    call_id: ctx.call_id
                });
            }
        }

        // Store current context
        chrome.storage.local.set({ currentContext: ctx });
    }

    /**
     * Click listener for disposition selection
     */
    function setupDispositionListener() {
        document.addEventListener("click", function (e) {
            // Debug: Log ALL clicks when in any state
            if (DEBUG && e.target) {
                const targetInfo = {
                    tag: e.target.tagName,
                    text: (e.target.innerText || e.target.value || "").substring(0, 50),
                    class: e.target.className,
                    id: e.target.id
                };
                console.log(`[OAM-Bridge] Click detected | State: ${lastState} | Target:`, targetInfo);
            }

            // Accept disposition clicks during LIVE_CALL or DISPOSITION states
            // VICIdial shows dispositions while still in LIVE_CALL state
            if (lastState !== "DISPOSITION" && lastState !== "LIVE_CALL") {
                if (DEBUG && Math.random() < 0.1) {
                    console.log(`[OAM-Bridge] Ignoring click - not in DISPOSITION or LIVE_CALL state (current: ${lastState})`);
                }
                return;
            }

            // Get clicked element text
            let targetText = e.target.innerText || e.target.value || e.target.alt || "";
            targetText = targetText.trim();

            // Filter obvious non-dispositions
            if (!targetText || targetText.length > 30 || targetText.length < 2) {
                if (DEBUG) console.log(`[OAM-Bridge] Ignoring click - text invalid: "${targetText}"`);
                return;
            }

            // Common disposition patterns
            const dispoPatterns = [
                /^(XFER|SPXFER|SALE|NI|DNC|CALLBK|A|B|N|NA|PU|VM|BUSY|DEAD|WN|WRONG)$/i,
                /^[A-Z]{2,10}$/,
                /transfer/i,
                /sale/i,
                /callback/i,
                /not interested/i,
                /do not call/i,
                /wrong/i,
                /busy/i,
                /answering machine/i
            ];

            const isLikelyDispo = dispoPatterns.some(p => p.test(targetText));

            if (DEBUG) {
                console.log(`[OAM-Bridge] Checking if "${targetText}" is disposition: ${isLikelyDispo}`);
            }

            if (isLikelyDispo) {
                log(`📝 Disposition Selected: ${targetText}`);
                sendEvent("DISPO_SELECTED", {
                    disposition: targetText,
                    call_id: lastCallId,
                    element: e.target.tagName,
                    element_class: e.target.className
                });

                lastDisposition = targetText;

                chrome.storage.local.set({
                    lastDisposition: targetText,
                    dispositionTime: new Date().toISOString()
                });
            }
        }, true);
    }

    /**
     * Form submission listener for final disposition
     */
    function setupFormListener() {
        document.addEventListener("submit", function (e) {
            if (lastState === "DISPOSITION" && lastDisposition) {
                log(`📤 Disposition Submitted: ${lastDisposition}`);

                // Get full context for database
                const ctx = extractContext();

                sendEvent("DISPO_SUBMITTED", {
                    disposition: lastDisposition,
                    call_id: lastCallId || ctx.call_id,
                    lead_id: ctx.lead_id,
                    phone: ctx.phone,
                    campaign: ctx.campaign,
                    agent_user: ctx.agent_user,
                    customer_name: ctx.customer_name,
                    state: ctx.state,
                    url: ctx.url
                });
            }
        }, true);

        // Also listen for specific disposition submit buttons
        document.addEventListener("click", function (e) {
            const target = e.target;
            if (target.tagName === "INPUT" && target.type === "submit") {
                if (target.value.toLowerCase().includes("submit") ||
                    target.value.toLowerCase().includes("dispo")) {
                    if (lastDisposition) {
                        // Get full context for database
                        const ctx = extractContext();

                        sendEvent("DISPO_SUBMITTED", {
                            disposition: lastDisposition,
                            call_id: lastCallId || ctx.call_id,
                            lead_id: ctx.lead_id,
                            phone: ctx.phone,
                            campaign: ctx.campaign,
                            agent_user: ctx.agent_user,
                            customer_name: ctx.customer_name,
                            state: ctx.state,
                            url: ctx.url
                        });
                    }
                }
            }
        }, true);
    }

    /**
     * Keyboard shortcuts
     */
    function setupKeyboardShortcuts() {
        document.addEventListener("keydown", function (e) {
            // Ctrl+Shift+S = Quick SALE log
            if (e.ctrlKey && e.shiftKey && e.key === "S") {
                e.preventDefault();
                sendEvent("QUICK_LOG", {
                    type: "SALE",
                    call_id: lastCallId,
                    source: "keyboard_shortcut"
                });
                log("⚡ Quick Log: SALE");
            }
            // Ctrl+Shift+X = Quick XFER log
            if (e.ctrlKey && e.shiftKey && e.key === "X") {
                e.preventDefault();
                sendEvent("QUICK_LOG", {
                    type: "XFER",
                    call_id: lastCallId,
                    source: "keyboard_shortcut"
                });
                log("⚡ Quick Log: XFER");
            }
            // Ctrl+Shift+E = Quick SPXFER (Español) log
            if (e.ctrlKey && e.shiftKey && e.key === "E") {
                e.preventDefault();
                sendEvent("QUICK_LOG", {
                    type: "SPXFER",
                    call_id: lastCallId,
                    source: "keyboard_shortcut"
                });
                log("⚡ Quick Log: SPXFER");
            }
        });
    }

    // ========== INITIALIZATION ==========

    function init() {
        log("🚀 VICIdial Intelligence Bridge loaded");

        // Initial context extraction
        const ctx = extractContext();
        lastState = ctx.state;
        lastCallId = ctx.call_id;

        // DEBUG: Visual indicator that extension is running
        if (DEBUG) {
            const indicator = document.createElement('div');
            indicator.id = 'oam-debug-indicator';
            indicator.innerHTML = `🔌 OAM Bridge: <b>${ctx.state}</b>`;
            indicator.style.cssText = `
                position: fixed;
                bottom: 10px;
                right: 10px;
                background: rgba(0,0,0,0.8);
                color: #4FC3F7;
                padding: 8px 15px;
                border-radius: 5px;
                font-family: Arial, sans-serif;
                font-size: 12px;
                z-index: 999999;
                cursor: pointer;
            `;
            indicator.onclick = () => indicator.remove();
            document.body.appendChild(indicator);

            // Update indicator periodically
            setInterval(() => {
                const ind = document.getElementById('oam-debug-indicator');
                if (ind) {
                    const currentCtx = extractContext();
                    ind.innerHTML = `🔌 OAM: <b>${currentCtx.state}</b> | 📡 ${connectionStatus}`;
                }
            }, 1000);
        }

        // Start polling
        setInterval(pollState, POLL_INTERVAL);

        // Setup listeners
        setupDispositionListener();
        setupFormListener();
        setupKeyboardShortcuts();

        // Notify popup that content script is active
        chrome.runtime.sendMessage({
            type: "CONTENT_SCRIPT_READY",
            url: window.location.href
        });

        // Initial status
        sendEvent("BRIDGE_INIT", {
            url: window.location.href,
            initial_state: ctx.state
        });
    }

    // Wait for DOM to be ready
    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", init);
    } else {
        init();
    }

})();
