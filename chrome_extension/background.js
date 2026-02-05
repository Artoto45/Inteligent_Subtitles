/**
 * VICIdial Intelligence Bridge - Background Service Worker
 * Handles message passing and persistent state
 */

// State
let logs = [];
let connectionStatus = "unknown";
let lastEvent = null;
let contentScriptActive = false;

// Listen for messages from content script
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    switch (message.type) {
        case "LOG":
            logs.push({
                message: message.message,
                level: message.level,
                timestamp: message.timestamp
            });
            // Keep only last 50 logs
            if (logs.length > 50) logs = logs.slice(-50);
            break;

        case "STATUS_UPDATE":
            connectionStatus = message.status;
            lastEvent = message.lastEvent || lastEvent;
            // Update badge
            updateBadge(connectionStatus);
            break;

        case "CONTENT_SCRIPT_READY":
            contentScriptActive = true;
            console.log("[OAM Background] Content script active on:", message.url);
            break;
    }

    return true;
});

// Message handler for popup requests
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (message.type === "GET_STATE") {
        sendResponse({
            logs: logs.slice(-20), // Last 20 logs
            connectionStatus: connectionStatus,
            lastEvent: lastEvent,
            contentScriptActive: contentScriptActive
        });
        return true;
    }
});

// Update extension badge based on connection status
function updateBadge(status) {
    let color, text;

    switch (status) {
        case "connected":
            color = "#4CAF50"; // Green
            text = "ON";
            break;
        case "disconnected":
            color = "#F44336"; // Red
            text = "OFF";
            break;
        case "error":
            color = "#FF9800"; // Orange
            text = "ERR";
            break;
        default:
            color = "#9E9E9E"; // Grey
            text = "?";
    }

    chrome.action.setBadgeBackgroundColor({ color: color });
    chrome.action.setBadgeText({ text: text });
}

// Initialize
console.log("[OAM Background] Service worker started");
updateBadge("unknown");
