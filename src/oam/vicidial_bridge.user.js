// ==UserScript==
// @name         VICIdial OAM Bridge (v10.1)
// @namespace    http://tampermonkey.net/
// @version      1.0
// @description  Connects VICIdial to Local OAM Intelligence Stack
// @author       OAM (Antigravity)
// @match        *://*/*vicidial.php*
// @grant        GM_xmlhttpRequest
// ==/UserScript==

(function () {
    'use strict';

    const GATEWAY = "http://localhost:8000/vici/event";
    let lastState = "UNKNOWN";
    let lastUid = null;

    function log(msg) {
        console.log(`[OAM-Bridge] ${msg}`);
    }

    function sendEvent(type, data) {
        log(`Sending ${type}...`);
        GM_xmlhttpRequest({
            method: "POST",
            url: GATEWAY,
            data: JSON.stringify({
                event_type: type,
                data: data,
                timestamp: new Date().toISOString()
            }),
            headers: { "Content-Type": "application/json" },
            onload: function (response) {
                log(`Response: ${response.status}`);
            },
            onerror: function (err) {
                log(`Error sending event: ${err}`);
            }
        });
    }

    // --- EXTRACTORS ---
    function extractContext() {
        const bodyText = document.body.innerText;

        // 1. Detect State
        let state = "UNKNOWN";
        if (bodyText.includes("YOU ARE PAUSED")) state = "PAUSED";
        else if (bodyText.includes("LIVE CALL")) state = "LIVE_CALL";
        else if (bodyText.includes("CALL DISPOSITION")) state = "DISPOSITION";

        // 2. Extract Fields (Regex from Blueprint)
        const agentMatch = document.body.innerText.match(/Logged in as User:\s*(\d+)/);
        const campMatch = document.body.innerText.match(/to campaign:\s*([A-Z0-9_]+)/);
        const uidMatch = document.body.innerText.match(/UID:\s*([A-Z0-9\-]+)/);
        const phoneMatch = document.body.innerText.match(/STATUS:\s*(?:Incoming|Outbound):\s*([()0-9\-\s]+)/);

        return {
            state: state,
            agent_user: agentMatch ? agentMatch[1] : null,
            campaign: campMatch ? campMatch[1] : null,
            uid: uidMatch ? uidMatch[1] : null,
            phone: phoneMatch ? phoneMatch[1] : null
        };
    }

    // --- MAIN LOOP ---
    setInterval(() => {
        const ctx = extractContext();

        // State Change Detection
        if (ctx.state !== lastState) {
            log(`State Change: ${lastState} -> ${ctx.state}`);
            sendEvent("STATE_CHANGE", ctx);
            lastState = ctx.state;
        }

        // New Call Detection (UID Change)
        if (ctx.state === "LIVE_CALL" && ctx.uid && ctx.uid !== lastUid) {
            log(`New Call Detected: ${ctx.uid}`);
            sendEvent("LIVE_CALL", ctx);
            lastUid = ctx.uid;
        }

    }, 800); // Check every 800ms

    // --- DISPOSITION CLICK LISTENER ---
    // VICIdial uses links/images for dispositions. We listen to clicks on likely candidates.
    document.addEventListener("click", function (e) {
        // Heuristic: If we are in DISPO screen and user clicks something looking like a dispo
        if (lastState === "DISPOSITION") {
            // Log the text of what was clicked
            let targetText = e.target.innerText || e.target.alt || "UNKNOWN";
            // Clean up
            targetText = targetText.trim();

            if (targetText.length > 0 && targetText.length < 20) {
                sendEvent("DISPO_CLICK", {
                    disposition: targetText,
                    uid: lastUid
                });
            }
        }
    }, true);

    log("Bridge Loaded & Active.");

})();
