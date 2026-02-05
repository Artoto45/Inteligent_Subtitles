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
     * Helper: Try to find an element's value across all accessible frames
     */
    function findValueInFrames(selectors) {
        // Convert single selector to array
        if (!Array.isArray(selectors)) selectors = [selectors];

        // 1. Search in current window
        for (let sel of selectors) {
            const el = document.querySelector(sel);
            if (el) {
                return (el.innerText || el.value || "").trim();
            }
        }

        // 2. Search in all frames recursively (BFS)
        const queue = [window.top];
        const visited = new Set();

        while (queue.length > 0) {
            const win = queue.shift();
            if (visited.has(win)) continue;
            visited.add(win);

            try {
                const doc = win.document;
                if (doc) {
                    for (let sel of selectors) {
                        const el = doc.querySelector(sel);
                        if (el) {
                            const val = (el.innerText || el.value || "").trim();
                            if (val) return val;
                        }
                    }
                }

                // Add child frames to queue
                if (win.frames) {
                    for (let i = 0; i < win.frames.length; i++) {
                        queue.push(win.frames[i]);
                    }
                }
            } catch (e) {
                // Cross-origin access blocked
            }
        }
        return null;
    }

    /**
     * Extract comprehensive context from VICIdial page
     */
    function extractContext() {
        // Collect text from all frames for State Detection
        let allText = document.body.innerText || "";
        try {
            if (window.top && window.top.document) {
                allText += " " + window.top.document.body.innerText;
                // Also traverse frames for text
                for (let i = 0; i < window.top.frames.length; i++) {
                    try {
                        allText += " " + window.top.frames[i].document.body.innerText;
                    } catch (e) { }
                }
            }
        } catch (e) { }

        // --- 1. Detect Agent State ---
        // Enhanced State Detection using aggregated text
        let state = "UNKNOWN";

        // PAUSED
        if (allText.includes("YOU ARE PAUSED") ||
            allText.includes("NO LIVE CALL") ||
            findValueInFrames('#PauseCodeSelectBox')) state = "PAUSED";

        // LIVE CALL (Priority)
        if (allText.includes("LIVE CALL") ||
            allText.includes("INCALL") ||
            allText.includes("HANGUP CUSTOMER") ||
            findValueInFrames('input[value*="HANGUP"]')) state = "LIVE_CALL";

        // DISPOSITION
        if (allText.includes("CALL DISPOSITION") ||
            findValueInFrames('#DispoSelectContent')) state = "DISPOSITION";

        // DEAD
        if (allText.includes("DEAD CALL") || allText.includes("Call Ended")) state = "DEAD_CALL";

        // WAITING
        if (allText.includes("Waiting for Call")) state = "READY";


        // --- 2. Extract Metadata (Deep Search) ---

        // A. Agent User
        // Look for "Logged in as User: 1001" or inputs
        let agentUser = findValueInFrames(['#user', 'input[name="user"]', 'input[name="PHP_AUTH_USER"]']);
        if (!agentUser) {
            const m = allText.match(/User:\s*(\d+)/i);
            if (m) agentUser = m[1];
        }

        // B. Campaign
        let campaign = findValueInFrames(['#campaign', 'input[name="campaign"]', '#VD_campaign']);
        if (!campaign) {
            const m = allText.match(/Campaign:\s*([A-Z0-9_]+)/i);
            if (m) campaign = m[1];
        }

        // C. Phone Number
        let phone = findValueInFrames([
            '#phone_number',
            'input[name="phone_number"]',
            '#phone_number_display',
            'span[id*="phone"]'
        ]);
        if (!phone) {
            const m = allText.match(/\(?(\d{3})\)?[\s.-]?(\d{3})[\s.-]?(\d{4})/);
            if (m) phone = m[0];
        }

        // D. Lead ID
        let leadId = findValueInFrames(['#lead_id', 'input[name="lead_id"]', '#LeadId_display']);

        // E. Customer Name
        let name = findValueInFrames(['#first_name', 'input[name="first_name"]']);
        const lastName = findValueInFrames(['#last_name', 'input[name="last_name"]']);
        if (name && lastName) name = `${name} ${lastName}`;


        return {
            state: state,
            agent_user: agentUser,
            campaign: campaign,
            call_id: (function () {
                // 1. Try to exact match the Header ID (User Priority)
                // "DISPOSITION CALL : 3055288101"
                const headerMatch = allText.match(/DISPOSITION\s*CALL\s*[:\s]*(\d+)/i);
                if (headerMatch && headerMatch[1]) return headerMatch[1];

                // 2. Try standard hidden fields
                const fieldId = findValueInFrames(['#vendor_lead_code', 'input[name="vendor_lead_code"]']);
                if (fieldId) return fieldId;

                // 3. ROBUST FIX: Check URL parameters (e.g. dialed_number)
                // Matches the user's "missing" ID usually
                try {
                    const urlObj = new URL(window.location.href);
                    const dialedParams = ['dialed_number', 'phone_number', 'phone'];
                    for (let p of dialedParams) {
                        const val = urlObj.searchParams.get(p);
                        if (val && /^\d+$/.test(val) && val.length > 5) return val;
                    }
                } catch (e) { }

                // 4. Stable Fallback: Use Lead ID if available (Don't use random Gen- spam)
                if (leadId) return `Lead-${leadId}`;

                // 5. Last Resort (Session Stable)
                if (!window.sessionCallId) window.sessionCallId = `Gen-${Date.now()}`;
                return window.sessionCallId;
            })(),
            disposition: null, // Will be filled by dispo listener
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

                // ROBUST FIX: Last second check for Call ID from text
                // Sometimes ID loads milliseconds after page load, so re-scan text now.
                let currentCtx = extractContext();

                // If context found a real ID (digits) and lastCallId was generic, swap it
                if (currentCtx.call_id && /^\d+$/.test(currentCtx.call_id)) {
                    if (!lastCallId || lastCallId.startsWith("Gen-")) {
                        lastCallId = currentCtx.call_id;
                        log(`🔄 Updated Call ID at click time: ${lastCallId}`);
                    }
                }

                sendEvent("DISPO_SUBMITTED", {
                    disposition: lastDisposition,
                    call_id: lastCallId || currentCtx.call_id,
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

    // ========== DEBUGGING TOOL ==========

    function scanDOM(win = window, depth = 0) {
        let structure = {
            url: win.location.href,
            depth: depth,
            inputs: [],
            frames: []
        };

        try {
            const doc = win.document;

            // 1. Capture potentially interesting inputs/elements
            const elements = doc.querySelectorAll('input, select, textarea, span[id], div[id], b, font');
            elements.forEach(el => {
                // Filter only potentially interesting elements to reduce noise
                const id = el.id || "";
                const name = el.name || "";
                const cls = el.className || "";
                const val = (el.value || el.innerText || "").trim().substring(0, 50); // Truncate value

                // Keep if it has ID, Name, or interesting text
                if (id || name || (val.length > 2 && val.length < 50)) {
                    structure.inputs.push({
                        tag: el.tagName,
                        id: id,
                        name: name,
                        class: cls,
                        value: val,
                        // Parent hint
                        parent: el.parentElement ? (el.parentElement.id || el.parentElement.className) : ""
                    });
                }
            });

            // 2. Recurse into frames
            if (win.frames && win.frames.length > 0) {
                for (let i = 0; i < win.frames.length; i++) {
                    try {
                        structure.frames.push(scanDOM(win.frames[i], depth + 1));
                    } catch (e) {
                        structure.frames.push({ error: "Access Denied (Cross-Origin)" });
                    }
                }
            }

        } catch (e) {
            structure.error = e.message;
        }

        return structure;
    }



    function createDebugButton() {
        if (document.getElementById('oam-debug-btn')) return;

        const btn = document.createElement('button');
        btn.id = 'oam-debug-btn';
        btn.innerHTML = "🕵️ EXTRAER DATOS (DEBUG)";
        btn.style.cssText = `
            position: fixed;
            bottom: 50px;
            right: 10px;
            z-index: 999999;
            background: #d32f2f;
            color: white;
            border: none;
            padding: 10px;
            border-radius: 5px;
            font-weight: bold;
            cursor: pointer;
            box-shadow: 0 2px 5px rgba(0,0,0,0.3);
        `;
        btn.onclick = function () {
            btn.innerHTML = "⏳ ESCANEANDO...";
            const fullDump = scanDOM(window);
            sendEvent("DEBUG_DOM_DUMP", fullDump);
            setTimeout(() => {
                btn.innerHTML = "✅ ENVIADO";
                setTimeout(() => btn.innerHTML = "🕵️ EXTRAER DATOS (DEBUG)", 2000);
            }, 500);
        };
        document.body.appendChild(btn);
    }

    // ========== INITIALIZATION ==========

    function init() {
        log("🚀 VICIdial Intelligence Bridge loaded");

        createDebugButton(); // Inject button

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
