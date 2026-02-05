/**
 * VICIdial Intelligence Bridge - Popup Script
 */

const GATEWAY_URL = "http://localhost:8000/vici/event";

// DOM Elements
const statusDot = document.getElementById('statusDot');
const statusText = document.getElementById('statusText');
const lastEventBadge = document.getElementById('lastEventBadge');
const currentState = document.getElementById('currentState');
const callInfo = document.getElementById('callInfo');
const eventsToday = document.getElementById('eventsToday');
const callsTracked = document.getElementById('callsTracked');
const logsContainer = document.getElementById('logsContainer');

// Quick action buttons
const btnXfer = document.getElementById('btnXfer');
const btnSpxfer = document.getElementById('btnSpxfer');
const btnSale = document.getElementById('btnSale');

/**
 * Update UI with current state
 */
async function updateUI() {
    // Get state from storage
    const storage = await chrome.storage.local.get([
        'currentState', 'currentCallId', 'lastDisposition',
        'callStartTime', 'currentContext', 'eventsCount', 'callsCount'
    ]);

    // Update state display
    if (storage.currentState) {
        currentState.textContent = storage.currentState;
        currentState.className = `state-value ${storage.currentState}`;
    }

    // Update call info
    if (storage.currentContext) {
        const ctx = storage.currentContext;
        let info = [];
        if (ctx.call_id) info.push(`ID: <span>${ctx.call_id}</span>`);
        if (ctx.phone) info.push(`📞 <span>${ctx.phone}</span>`);
        if (ctx.campaign) info.push(`Campaign: <span>${ctx.campaign}</span>`);
        callInfo.innerHTML = info.join(' &bull; ');
    }

    // Update metrics
    eventsToday.textContent = storage.eventsCount || 0;
    callsTracked.textContent = storage.callsCount || 0;

    // Get logs from background
    chrome.runtime.sendMessage({ type: "GET_STATE" }, (response) => {
        if (chrome.runtime.lastError) {
            console.log("Background not available");
            return;
        }

        if (response) {
            // Update connection status
            statusDot.className = `status-dot ${response.connectionStatus || 'unknown'}`;
            statusText.textContent = capitalizeFirst(response.connectionStatus || 'Unknown');

            if (response.lastEvent) {
                lastEventBadge.textContent = `Last: ${response.lastEvent}`;
            }

            // Update logs
            if (response.logs && response.logs.length > 0) {
                logsContainer.innerHTML = response.logs
                    .slice(-10)
                    .reverse()
                    .map(log => `
                        <div class="log-entry ${log.level}">
                            <span class="log-time">${formatTime(log.timestamp)}</span>
                            ${log.message}
                        </div>
                    `).join('');
            }
        }
    });
}

/**
 * Send quick action
 */
async function sendQuickAction(type) {
    const storage = await chrome.storage.local.get(['currentCallId']);

    try {
        const response = await fetch(GATEWAY_URL, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                event_type: "QUICK_LOG",
                data: {
                    type: type,
                    call_id: storage.currentCallId,
                    source: "popup_button"
                },
                timestamp: new Date().toISOString()
            })
        });

        if (response.ok) {
            // Increment events counter
            const counts = await chrome.storage.local.get(['eventsCount']);
            await chrome.storage.local.set({
                eventsCount: (counts.eventsCount || 0) + 1
            });

            // Visual feedback
            const btn = document.getElementById(`btn${capitalizeFirst(type.toLowerCase())}`);
            if (btn) {
                btn.style.transform = 'scale(0.95)';
                setTimeout(() => btn.style.transform = '', 100);
            }

            updateUI();
        }
    } catch (err) {
        console.error("Quick action failed:", err);
    }
}

// Helpers
function capitalizeFirst(str) {
    return str.charAt(0).toUpperCase() + str.slice(1);
}

function formatTime(isoString) {
    if (!isoString) return '';
    const date = new Date(isoString);
    return date.toLocaleTimeString('en-US', {
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
        hour12: false
    });
}

// Event Listeners
btnXfer.addEventListener('click', () => sendQuickAction('XFER'));
btnSpxfer.addEventListener('click', () => sendQuickAction('SPXFER'));
btnSale.addEventListener('click', () => sendQuickAction('SALE'));

// Initialize
updateUI();

// Auto-refresh every 2 seconds
setInterval(updateUI, 2000);
