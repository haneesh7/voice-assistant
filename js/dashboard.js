// WebSocket and state variables
let socket = null;
let reconnectInterval = 2000;
let assistantRunning = false;
let currentRMS = 0;
let visualState = "idle"; // idle, listening, processing, speaking, error

// Standalone Web-Only State Variables
let isStandaloneMode = false;
let speechRecognizer = null;
let audioContext = null;
let audioSource = null;
let audioAnalyser = null;
let micStream = null;
let wakeWords = ["jarvis", "hey jarvis", "assistant", "hey assistant"];
let requireWakeWord = true;
let isWoken = false;
let wokenTime = 0;
const WAKE_DURATION = 6000; // 6 seconds active listening grace period

// DOM Elements
const wsDot = document.getElementById("websocket-dot");
const wsText = document.getElementById("websocket-text");
const statusRing = document.getElementById("status-ring");
const stateText = document.getElementById("assistant-state-text");
const rmsLabel = document.getElementById("rms-label");
const btnToggle = document.getElementById("btn-toggle-assistant");
const chatMessages = document.getElementById("chat-messages");
const consoleInput = document.getElementById("console-input");
const btnSendCommand = document.getElementById("btn-send-command");
const btnClearChat = document.getElementById("btn-clear-chat");

// Dials
const cpuRing = document.getElementById("cpu-ring");
const cpuVal = document.getElementById("cpu-value");
const ramRing = document.getElementById("ram-ring");
const ramVal = document.getElementById("ram-value");
const batteryVal = document.getElementById("battery-value");
const batteryLabel = document.getElementById("battery-label");

// Notes & Terminal
const notesList = document.getElementById("notes-list");
const btnRefreshNotes = document.getElementById("btn-refresh-notes");
const terminalOutput = document.getElementById("terminal-output");
const historyTable = document.getElementById("history-tbody");

// Settings
const voiceSelect = document.getElementById("voice-select");
const speechRate = document.getElementById("speech-rate");
const rateVal = document.getElementById("rate-value");
const speechVolume = document.getElementById("speech-volume");
const volumeVal = document.getElementById("volume-value");
const btnSaveSettings = document.getElementById("btn-save-settings");

// Canvas setup
const canvas = document.getElementById("waveform-canvas");
const ctx = canvas.getContext("2d");
let animationFrameId = null;

// Initialize layout size
function resizeCanvas() {
    canvas.width = canvas.parentElement.clientWidth;
    canvas.height = canvas.parentElement.clientHeight;
}
window.addEventListener("resize", resizeCanvas);
resizeCanvas();

// Establish WebSocket Connection with Fallback to Standalone Browser Mode
function connectWebSocket() {
    // Force browser mode if not hosted locally
    if (window.location.hostname !== "localhost" && window.location.hostname !== "127.0.0.1") {
        switchToStandaloneMode();
        return;
    }

    const wsProto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = `${wsProto}//${window.location.host}/ws`;
    
    appendTerminalLine(`Connecting to WebSocket: ${wsUrl}...`, "cyan");
    
    const wsTimeout = setTimeout(() => {
        if (!socket || socket.readyState !== WebSocket.OPEN) {
            appendTerminalLine("WebSocket connection timeout. Falling back to Browser Standalone Mode...", "violet");
            switchToStandaloneMode();
        }
    }, 2500);

    socket = new WebSocket(wsUrl);
    
    socket.onopen = () => {
        clearTimeout(wsTimeout);
        wsDot.className = "status-dot connected";
        wsText.textContent = "CONNECTED";
        appendTerminalLine("WebSocket system telemetry active.", "green");
        
        // Initial fetches
        fetchStatus();
        fetchNotes();
        fetchSettings();
    };
    
    socket.onclose = () => {
        clearTimeout(wsTimeout);
        if (!isStandaloneMode) {
            wsDot.className = "status-dot disconnected";
            wsText.textContent = "DISCONNECTED";
            appendTerminalLine("WebSocket connection dropped. Reconnecting...", "red");
            setTimeout(connectWebSocket, reconnectInterval);
        }
    };
    
    socket.onerror = (error) => {
        clearTimeout(wsTimeout);
        console.error("WS Error:", error);
        if (!isStandaloneMode) {
            switchToStandaloneMode();
        }
    };
    
    socket.onmessage = (event) => {
        const msg = JSON.parse(event.data);
        handleSocketMessage(msg);
    };
}

function handleSocketMessage(msg) {
    switch (msg.type) {
        case "state":
            updateAssistantState(msg.value);
            break;
            
        case "rms":
            currentRMS = msg.value;
            rmsLabel.textContent = `${Math.round(currentRMS)}%`;
            break;
            
        case "transcript":
            appendChatBubble(msg.data.sender, msg.data.text);
            break;
            
        case "log":
            let color = "white";
            if (msg.value.includes("Error")) color = "red";
            else if (msg.value.includes("Success")) color = "green";
            else if (msg.value.includes("launch")) color = "violet";
            else if (msg.value.includes("initialized")) color = "cyan";
            appendTerminalLine(msg.value, color);
            break;
            
        case "command_log":
            appendCommandToHistory(msg.data);
            break;
    }
}

// Switch to Pure Offline Web Speech Fallback Mode
function switchToStandaloneMode() {
    isStandaloneMode = true;
    if (socket) {
        try { socket.close(); } catch(e) {}
    }
    
    wsDot.className = "status-dot connected";
    wsDot.style.backgroundColor = "var(--accent-cyan)";
    wsDot.style.boxShadow = "0 0 10px var(--accent-cyan)";
    wsText.textContent = "ONLINE (BROWSER MODE)";
    
    appendTerminalLine("[SYSTEM] Standalone Browser Mode active. Using Web Speech API.", "cyan");
    appendTerminalLine("[SYSTEM] Commands run inside client sandbox. No backend API required.", "green");
    
    updateAssistantState("OFFLINE");
    fetchNotes();
    fetchSettings();
}

// Update Assistant Status visual elements
function updateAssistantState(state) {
    visualState = state.toLowerCase();
    
    // Clear ring classes
    statusRing.className = "status-glow-ring";
    
    if (state === "OFFLINE" || state === "IDLE" || state === "ERROR") {
        consoleInput.disabled = true;
        btnSendCommand.disabled = true;
        assistantRunning = false;
        btnToggle.textContent = "START ASSISTANT";
        btnToggle.className = "btn btn-primary";
        
        if (state === "OFFLINE" || state === "IDLE") {
            statusRing.classList.add("state-idle");
            stateText.textContent = "IDLE";
        } else {
            statusRing.classList.add("state-error");
            stateText.textContent = "ERROR";
        }
    } else {
        consoleInput.disabled = false;
        btnSendCommand.disabled = false;
        assistantRunning = true;
        btnToggle.textContent = "STOP ASSISTANT";
        btnToggle.className = "btn btn-icon-text btn-clear-chat";
        
        if (state === "LISTENING") {
            statusRing.classList.add("state-listening");
            stateText.textContent = "LISTENING";
        } else if (state === "PROCESSING") {
            statusRing.classList.add("state-processing");
            stateText.textContent = "THINKING";
        } else if (state === "SPEAKING") {
            statusRing.classList.add("state-speaking");
            stateText.textContent = "SPEAKING";
        }
    }
}

// Fetch Status & Telemetry
async function fetchStatus() {
    if (isStandaloneMode) {
        // CPU and RAM simulation
        const cpu = Math.round(10 + Math.sin(Date.now() / 4000) * 6 + Math.random() * 4);
        const ram = Math.round(44 + Math.cos(Date.now() / 8000) * 2 + Math.random() * 2);
        
        let batteryPct = null;
        let batteryPlugged = false;
        
        if (navigator.getBattery) {
            try {
                const battery = await navigator.getBattery();
                batteryPct = Math.round(battery.level * 100);
                batteryPlugged = battery.charging;
            } catch(e) {}
        }
        
        updateDials(cpu, ram, batteryPct, batteryPlugged);
        return;
    }

    try {
        const response = await fetch("/api/status");
        const data = await response.json();
        
        updateAssistantState(data.status);
        updateDials(data.cpu, data.ram, data.battery_pct, data.battery_plugged);
    } catch (e) {
        console.error("Error fetching status:", e);
        if (!isStandaloneMode) {
            switchToStandaloneMode();
        }
    }
}

// Telemetry Polling (every 3 seconds)
setInterval(fetchStatus, 3000);

function setProgressRing(ringElement, percent) {
    const radius = ringElement.r.baseVal.value;
    const circumference = 2 * Math.PI * radius;
    const offset = circumference - (percent / 100) * circumference;
    ringElement.style.strokeDashoffset = offset;
}

function updateDials(cpu, ram, batteryPct, batteryPlugged) {
    setProgressRing(cpuRing, cpu);
    cpuVal.textContent = `${Math.round(cpu)}%`;
    
    setProgressRing(ramRing, ram);
    ramVal.textContent = `${Math.round(ram)}%`;
    
    if (batteryPct !== null) {
        batteryVal.textContent = `${batteryPct}%`;
        batteryVal.style.color = batteryPct > 20 ? "var(--accent-green)" : "var(--accent-red)";
        
        if (batteryPlugged) {
            batteryLabel.textContent = "CHARGING";
            batteryLabel.style.color = "var(--accent-cyan)";
        } else {
            batteryLabel.textContent = "BATTERY MODE";
            batteryLabel.style.color = "var(--text-muted)";
        }
    } else {
        batteryVal.textContent = "100%";
        batteryVal.style.color = "var(--accent-cyan)";
        batteryLabel.textContent = "AC DESKTOP";
        batteryLabel.style.color = "var(--text-muted)";
    }
}

// Chat functions
function appendChatBubble(sender, text) {
    const bubble = document.createElement("div");
    bubble.className = `chat-bubble ${sender}-bubble`;
    
    const info = document.createElement("div");
    info.className = "bubble-info";
    info.textContent = sender === "user" ? "USER UTTERANCE" : "JARVIS INTEL";
    
    const body = document.createElement("div");
    body.className = "bubble-body";
    body.textContent = text;
    
    bubble.appendChild(info);
    bubble.appendChild(body);
    chatMessages.appendChild(bubble);
    
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

// Keyboard input submit
consoleInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
        sendTypedCommand();
    }
});

btnSendCommand.addEventListener("click", sendTypedCommand);

function sendTypedCommand() {
    const text = consoleInput.value.trim();
    if (text) {
        if (isStandaloneMode) {
            appendTerminalLine(`[CONSOLE] Typed command: "${text}"`, "cyan");
            handleStandaloneInput(text);
            consoleInput.value = "";
        } else if (socket && socket.readyState === WebSocket.OPEN) {
            socket.send(JSON.stringify({
                type: "text_command",
                value: text
            }));
            consoleInput.value = "";
        }
    }
}

// Notes management
async function fetchNotes() {
    let notes = [];
    if (isStandaloneMode) {
        notes = getStandaloneNotes();
        notes.sort((a, b) => b.filename.localeCompare(a.filename));
    } else {
        try {
            const response = await fetch("/api/notes");
            notes = await response.json();
        } catch (e) {
            console.error("Error fetching notes:", e);
            notes = getStandaloneNotes();
        }
    }
    
    notesList.innerHTML = "";
    
    if (notes.length === 0) {
        notesList.innerHTML = `<p class="empty-state">No notes found. Try saying "create a note saying complete the dashboard logic."</p>`;
        return;
    }
    
    notes.forEach(note => {
        const noteItem = document.createElement("div");
        noteItem.className = "note-item";
        
        noteItem.innerHTML = `
            <div class="note-meta">
                <span class="note-date">${note.created_at}</span>
                <div class="note-actions">
                    <button class="btn btn-icon btn-small btn-speak-note" data-content="${encodeURIComponent(note.content)}" title="Speak note">
                        <svg viewBox="0 0 24 24" width="12" height="12" stroke="currentColor" stroke-width="2.5" fill="none">
                            <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"></polygon>
                            <path d="M19.07 4.93a10 10 0 0 1 0 14.14M15.54 8.46a5 5 0 0 1 0 7.07"></path>
                        </svg>
                    </button>
                    <button class="btn btn-icon btn-small btn-delete-note" data-filename="${note.filename}" title="Delete note">
                        <svg viewBox="0 0 24 24" width="12" height="12" stroke="currentColor" stroke-width="2.5" fill="none">
                            <polyline points="3 6 5 6 21 6"></polyline>
                            <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path>
                        </svg>
                    </button>
                </div>
            </div>
            <div class="note-content">${note.content}</div>
        `;
        notesList.appendChild(noteItem);
    });
    
    document.querySelectorAll(".btn-delete-note").forEach(btn => {
        btn.addEventListener("click", deleteNote);
    });
    
    document.querySelectorAll(".btn-speak-note").forEach(btn => {
        btn.addEventListener("click", (e) => {
            const target = e.currentTarget;
            const content = decodeURIComponent(target.dataset.content);
            if (isStandaloneMode) {
                speakStandalone(content);
            } else {
                if (socket && socket.readyState === WebSocket.OPEN) {
                    socket.send(JSON.stringify({
                        type: "text_command",
                        value: `read note content: ${content}`
                    }));
                }
            }
        });
    });
}

async function deleteNote(e) {
    const filename = e.currentTarget.dataset.filename;
    if (isStandaloneMode) {
        let notes = getStandaloneNotes();
        notes = notes.filter(n => n.filename !== filename);
        localStorage.setItem("jarvis_notes", JSON.stringify(notes));
        appendTerminalLine(`Deleted voice note: ${filename}`, "violet");
        fetchNotes();
        return;
    }

    try {
        await fetch(`/api/notes/${filename}`, { method: "DELETE" });
        appendTerminalLine(`Deleted voice note: ${filename}`, "violet");
        fetchNotes();
    } catch (err) {
        console.error("Delete note error:", err);
    }
}

btnRefreshNotes.addEventListener("click", fetchNotes);

// Settings
async function fetchSettings() {
    if (isStandaloneMode) {
        const rate = localStorage.getItem("jarvis_speech_rate") || 165;
        const volume = localStorage.getItem("jarvis_speech_volume") || 1.0;
        const reqWake = localStorage.getItem("jarvis_require_wake_word") !== "false";
        
        speechRate.value = rate;
        rateVal.textContent = rate;
        speechVolume.value = volume * 100;
        volumeVal.textContent = Math.round(volume * 100);
        
        const chkWakeWord = document.getElementById("chk-wake-word");
        chkWakeWord.checked = reqWake;
        requireWakeWord = reqWake;
        
        populateBrowserVoices();
        
        const deviceSelect = document.getElementById("device-select");
        deviceSelect.innerHTML = `<option value="-1">System default microphone (Managed by browser)</option>`;
        
        if (navigator.mediaDevices && navigator.mediaDevices.enumerateDevices) {
            try {
                const devs = await navigator.mediaDevices.enumerateDevices();
                const audioIn = devs.filter(d => d.kind === 'audioinput');
                audioIn.forEach((dev, idx) => {
                    const opt = document.createElement("option");
                    opt.value = idx;
                    opt.textContent = dev.label || `Microphone Input ${idx + 1}`;
                    deviceSelect.appendChild(opt);
                });
            } catch(e) {}
        }
        return;
    }

    try {
        const response = await fetch("/api/settings");
        const settings = await response.json();
        
        speechRate.value = settings.rate;
        rateVal.textContent = settings.rate;
        speechVolume.value = settings.volume * 100;
        volumeVal.textContent = Math.round(settings.volume * 100);
        
        const chkWakeWord = document.getElementById("chk-wake-word");
        chkWakeWord.checked = settings.require_wake_word;
        
        voiceSelect.innerHTML = "";
        settings.voices.forEach(voice => {
            const opt = document.createElement("option");
            opt.value = voice.index;
            opt.textContent = voice.name;
            if (voice.index === settings.selected_voice_index) {
                opt.selected = true;
            }
            voiceSelect.appendChild(opt);
        });

        const deviceSelect = document.getElementById("device-select");
        deviceSelect.innerHTML = `<option value="-1">System Default Microphone</option>`;
        if (settings.devices) {
            settings.devices.forEach(dev => {
                const opt = document.createElement("option");
                opt.value = dev.index;
                opt.textContent = `[Mic ${dev.index}] ${dev.name}`;
                if (dev.index === settings.selected_device_index) {
                    opt.selected = true;
                }
                deviceSelect.appendChild(opt);
            });
        }
    } catch (e) {
        console.error("Error settings fetch:", e);
    }
}

speechRate.addEventListener("input", () => {
    rateVal.textContent = speechRate.value;
});

speechVolume.addEventListener("input", () => {
    volumeVal.textContent = speechVolume.value;
});

btnSaveSettings.addEventListener("click", async () => {
    if (isStandaloneMode) {
        localStorage.setItem("jarvis_speech_rate", speechRate.value);
        localStorage.setItem("jarvis_speech_volume", parseFloat(speechVolume.value / 100));
        localStorage.setItem("jarvis_require_wake_word", document.getElementById("chk-wake-word").checked);
        requireWakeWord = document.getElementById("chk-wake-word").checked;
        appendTerminalLine("Speech configurations applied locally.", "cyan");
        return;
    }

    const payload = {
        rate: parseInt(speechRate.value),
        volume: parseFloat(speechVolume.value / 100),
        voice_index: parseInt(voiceSelect.value),
        require_wake_word: document.getElementById("chk-wake-word").checked,
        device_index: parseInt(document.getElementById("device-select").value)
    };
    
    try {
        const res = await fetch("/api/settings", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        if (res.ok) {
            appendTerminalLine("Speech and microphone configurations applied successfully.", "cyan");
        }
    } catch (e) {
        console.error("Error saving settings:", e);
    }
});

// Logs and command history logs
function appendTerminalLine(text, colorClass = "white") {
    const line = document.createElement("div");
    line.className = `log-line text-${colorClass}`;
    line.textContent = text;
    terminalOutput.appendChild(line);
    terminalOutput.scrollTop = terminalOutput.scrollHeight;
}

function appendCommandToHistory(cmd) {
    const emptyRow = historyTable.querySelector(".empty-row");
    if (emptyRow) {
        historyTable.removeChild(emptyRow);
    }
    
    const row = document.createElement("tr");
    
    let statusClass = "badge-success";
    if (cmd.status === "Failed") statusClass = "badge-failed";
    else if (cmd.status === "Warning") statusClass = "badge-warning";
    
    row.innerHTML = `
        <td>${cmd.time}</td>
        <td><span style="color: var(--accent-cyan)">${cmd.intent}</span></td>
        <td>${cmd.command}</td>
        <td>${cmd.duration}</td>
        <td><span class="badge ${statusClass}">${cmd.status.toUpperCase()}</span></td>
        <td>${cmd.message || 'Executed successfully'}</td>
    `;
    
    historyTable.insertBefore(row, historyTable.firstChild);
}

// Toggle Voice Assistant on / off
btnToggle.addEventListener("click", async () => {
    if (isStandaloneMode) {
        if (assistantRunning) {
            stopStandaloneSpeech();
        } else {
            startStandaloneSpeech();
        }
        return;
    }

    const endpoint = assistantRunning ? "/api/stop" : "/api/start";
    try {
        const response = await fetch(endpoint, { method: "POST" });
        const res = await response.json();
        appendTerminalLine(res.message, assistantRunning ? "violet" : "cyan");
        fetchStatus();
        if (!assistantRunning) {
            setTimeout(fetchNotes, 1500);
        }
    } catch (e) {
        console.error("Toggle assistant error:", e);
        appendTerminalLine("Connection failure toggling voice assistant.", "red");
    }
});

btnClearChat.addEventListener("click", () => {
    chatMessages.innerHTML = `
        <div class="chat-bubble system-bubble">
            <div class="bubble-info">SYSTEM INFO</div>
            <div class="bubble-body">Feed cleared. Assistant standing by...</div>
        </div>
    `;
});

// Bottom Drawer Tabs switching
document.querySelectorAll(".tab-btn").forEach(btn => {
    btn.addEventListener("click", () => {
        document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
        document.querySelectorAll(".tab-panel").forEach(p => p.classList.remove("active"));
        
        btn.classList.add("active");
        const panelId = btn.dataset.tab;
        document.getElementById(panelId).classList.add("active");
    });
});

// Soundwave Canvas visualizer draw loop
let wavePhase = 0;
function drawWave() {
    animationFrameId = requestAnimationFrame(drawWave);
    
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    
    const width = canvas.width;
    const height = canvas.height;
    const midY = height / 2;
    
    ctx.lineWidth = 2;
    wavePhase += 0.08;
    
    if (visualState === "listening") {
        const amp = Math.max(1.5, currentRMS * 0.4);
        
        ctx.fillStyle = "rgba(0, 240, 255, 0.02)";
        ctx.beginPath();
        ctx.moveTo(0, midY);
        for (let x = 0; x < width; x++) {
            const angle = (x / width) * Math.PI * 4 + wavePhase;
            const y = midY + Math.sin(angle) * amp;
            ctx.lineTo(x, y);
        }
        ctx.lineTo(width, height);
        ctx.lineTo(0, height);
        ctx.closePath();
        ctx.fill();
        
        ctx.strokeStyle = "rgba(0, 240, 255, 0.75)";
        ctx.beginPath();
        for (let x = 0; x < width; x++) {
            const angle = (x / width) * Math.PI * 5 + wavePhase;
            const y = midY + Math.sin(angle) * amp;
            if (x === 0) ctx.moveTo(x, y);
            else ctx.lineTo(x, y);
        }
        ctx.stroke();
        
        ctx.strokeStyle = "rgba(0, 240, 255, 0.25)";
        ctx.beginPath();
        for (let x = 0; x < width; x++) {
            const angle = (x / width) * Math.PI * 3.5 - wavePhase * 0.8;
            const y = midY + Math.cos(angle) * amp * 0.6;
            if (x === 0) ctx.moveTo(x, y);
            else ctx.lineTo(x, y);
        }
        ctx.stroke();
        
    } else if (visualState === "speaking") {
        const amp = 8 + Math.sin(wavePhase * 1.5) * 6;
        
        ctx.strokeStyle = "rgba(57, 255, 20, 0.8)";
        ctx.beginPath();
        for (let x = 0; x < width; x++) {
            const mod = Math.sin((x / width) * Math.PI);
            const angle = (x / width) * Math.PI * 8 + wavePhase * 1.2;
            const y = midY + Math.sin(angle) * amp * mod;
            if (x === 0) ctx.moveTo(x, y);
            else ctx.lineTo(x, y);
        }
        ctx.stroke();
        
        ctx.strokeStyle = "rgba(57, 255, 20, 0.3)";
        ctx.beginPath();
        for (let x = 0; x < width; x++) {
            const mod = Math.sin((x / width) * Math.PI);
            const angle = (x / width) * Math.PI * 6.5 - wavePhase * 1.5;
            const y = midY + Math.cos(angle) * amp * 0.7 * mod;
            if (x === 0) ctx.moveTo(x, y);
            else ctx.lineTo(x, y);
        }
        ctx.stroke();
        
    } else if (visualState === "processing") {
        ctx.strokeStyle = "rgba(189, 0, 255, 0.7)";
        ctx.beginPath();
        for (let x = 0; x < width; x++) {
            const angle = (x / width) * Math.PI * 15 + wavePhase * 2.5;
            const scale = Math.sin((x / width) * Math.PI);
            const y = midY + Math.sin(angle) * 4 * scale;
            if (x === 0) ctx.moveTo(x, y);
            else ctx.lineTo(x, y);
        }
        ctx.stroke();
        
    } else {
        ctx.strokeStyle = "rgba(255, 255, 255, 0.08)";
        ctx.beginPath();
        for (let x = 0; x < width; x++) {
            const noise = (Math.random() - 0.5) * 1.2;
            const y = midY + Math.sin((x / width) * Math.PI * 2 + wavePhase) * 1.5 + noise;
            if (x === 0) ctx.moveTo(x, y);
            else ctx.lineTo(x, y);
        }
        ctx.stroke();
    }
}

// Start visualizer loop
drawWave();

// Establish Initial Connection on load
window.addEventListener("DOMContentLoaded", () => {
    connectWebSocket();
});

// ==========================================
// STANDALONE WEB SPEECH INTEGRATION
// ==========================================

function getStandaloneNotes() {
    const raw = localStorage.getItem("jarvis_notes");
    return raw ? JSON.parse(raw) : [];
}

function saveStandaloneNote(content) {
    const notes = getStandaloneNotes();
    const date = new Date();
    const filename = `note_${date.getFullYear()}${(date.getMonth()+1).toString().padStart(2,'0')}${date.getDate().toString().padStart(2,'0')}_${date.getHours().toString().padStart(2,'0')}${date.getMinutes().toString().padStart(2,'0')}${date.getSeconds().toString().padStart(2,'0')}.txt`;
    
    const formattedDate = date.toLocaleDateString([], { month: 'short', day: '2-digit', year: 'numeric' }) + " at " + date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    
    notes.push({
        filename: filename,
        content: content,
        created_at: formattedDate
    });
    
    localStorage.setItem("jarvis_notes", JSON.stringify(notes));
    fetchNotes();
}

function populateBrowserVoices() {
    if (!window.speechSynthesis) return;
    const voices = window.speechSynthesis.getVoices();
    voiceSelect.innerHTML = "";
    voices.forEach((voice, index) => {
        const opt = document.createElement("option");
        opt.value = index;
        opt.textContent = `${voice.name} (${voice.lang})`;
        voiceSelect.appendChild(opt);
    });
}
if (window.speechSynthesis) {
    window.speechSynthesis.onvoiceschanged = populateBrowserVoices;
    populateBrowserVoices();
}

const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;

function initStandaloneSpeech() {
    if (!SpeechRecognition) {
        appendTerminalLine("ERROR: Web Speech API is not supported in this browser.", "red");
        return;
    }
    
    speechRecognizer = new SpeechRecognition();
    speechRecognizer.continuous = true;
    speechRecognizer.interimResults = false;
    speechRecognizer.lang = 'en-US';
    
    speechRecognizer.onstart = () => {
        appendTerminalLine("[SYSTEM] Standalone voice recognition active.", "green");
        updateAssistantState("LISTENING");
        startStandaloneMicAnalysis();
    };
    
    speechRecognizer.onresult = (event) => {
        const lastResultIndex = event.results.length - 1;
        const text = event.results[lastResultIndex][0].transcript.trim();
        if (text) {
            appendTerminalLine(`Speech Recognized: "${text}"`, "cyan");
            handleStandaloneInput(text);
        }
    };
    
    speechRecognizer.onerror = (event) => {
        console.error("Speech recognition error:", event.error);
        if (event.error === 'not-allowed') {
            appendTerminalLine("ERROR: Microphone permission is required.", "red");
            updateAssistantState("ERROR");
            stopStandaloneSpeech();
        }
    };
    
    speechRecognizer.onend = () => {
        if (assistantRunning && isStandaloneMode) {
            try {
                speechRecognizer.start();
            } catch(e) {}
        }
    };
}

function startStandaloneSpeech() {
    assistantRunning = true;
    btnToggle.textContent = "STOP ASSISTANT";
    btnToggle.className = "btn btn-icon-text btn-clear-chat";
    appendTerminalLine("Starting Standalone Voice Assistant...", "cyan");
    
    if (!speechRecognizer) {
        initStandaloneSpeech();
    }
    
    if (speechRecognizer) {
        try {
            speechRecognizer.start();
        } catch(e) {
            console.error("Speech recognition start failed:", e);
        }
    }
    
    fetchStatus();
}

function stopStandaloneSpeech() {
    assistantRunning = false;
    btnToggle.textContent = "START ASSISTANT";
    btnToggle.className = "btn btn-primary";
    appendTerminalLine("Stopping Standalone Voice Assistant...", "violet");
    
    if (speechRecognizer) {
        try {
            speechRecognizer.stop();
        } catch(e) {}
    }
    
    stopStandaloneMicAnalysis();
    updateAssistantState("OFFLINE");
}

async function startStandaloneMicAnalysis() {
    if (audioContext) return;
    try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
        micStream = stream;
        
        const AudioContextClass = window.AudioContext || window.webkitAudioContext;
        audioContext = new AudioContextClass();
        audioAnalyser = audioContext.createAnalyser();
        audioAnalyser.fftSize = 256;
        
        audioSource = audioContext.createMediaStreamSource(stream);
        audioSource.connect(audioAnalyser);
        
        const bufferLength = audioAnalyser.frequencyBinCount;
        const dataArray = new Uint8Array(bufferLength);
        
        function checkVolume() {
            if (!assistantRunning || !isStandaloneMode) {
                stopStandaloneMicAnalysis();
                return;
            }
            audioAnalyser.getByteFrequencyData(dataArray);
            let sum = 0;
            for (let i = 0; i < bufferLength; i++) {
                sum += dataArray[i];
            }
            const avg = sum / bufferLength;
            currentRMS = Math.min(100, (avg / 128) * 100);
            rmsLabel.textContent = `${Math.round(currentRMS)}%`;
            
            setTimeout(checkVolume, 50);
        }
        checkVolume();
    } catch(err) {
        console.error("Failed to start mic analysis for visualizer:", err);
    }
}

function stopStandaloneMicAnalysis() {
    if (micStream) {
        micStream.getTracks().forEach(track => track.stop());
        micStream = null;
    }
    if (audioContext) {
        audioContext.close();
        audioContext = null;
    }
    currentRMS = 0;
    rmsLabel.textContent = "0%";
}

function speakStandalone(text) {
    if (!window.speechSynthesis) {
        appendTerminalLine(`TTS unsupported: "${text}"`, "red");
        return;
    }
    
    if (speechRecognizer) {
        try {
            speechRecognizer.stop();
        } catch(e) {}
    }
    
    updateAssistantState("SPEAKING");
    appendChatBubble("assistant", text);
    
    const utterance = new SpeechSynthesisUtterance(text);
    
    const volumeVal = parseFloat(speechVolume.value) / 100;
    const rateVal = parseFloat(speechRate.value) / 160;
    utterance.volume = isNaN(volumeVal) ? 1.0 : volumeVal;
    utterance.rate = isNaN(rateVal) ? 1.0 : rateVal;
    
    const voices = window.speechSynthesis.getVoices();
    const selectedVoiceIdx = parseInt(voiceSelect.value);
    if (voices && voices[selectedVoiceIdx]) {
        utterance.voice = voices[selectedVoiceIdx];
    }
    
    utterance.onend = () => {
        updateAssistantState("LISTENING");
        if (assistantRunning && speechRecognizer) {
            try {
                speechRecognizer.start();
            } catch(e) {}
        }
    };
    
    utterance.onerror = (e) => {
        console.error("TTS playback error:", e);
        updateAssistantState("LISTENING");
        if (assistantRunning && speechRecognizer) {
            try {
                speechRecognizer.start();
            } catch(e) {}
        }
    };
    
    window.speechSynthesis.speak(utterance);
}

// Intent Keywords Mapping from configuration
const INTENT_KEYWORDS = {
    "SCREENSHOT": {"screenshot": 3.0, "capture": 2.0, "grab": 1.5, "snap": 1.5, "screen": 1.0},
    "BATTERY": {"battery": 3.0, "power": 1.5, "charge": 1.5, "percentage": 1.0, "plugged": 1.0},
    "VOLUME_UP": {"volume": 1.0, "sound": 1.0, "audio": 1.0, "increase": 2.0, "raise": 2.0, "louder": 3.0, "up": 1.5},
    "VOLUME_DOWN": {"volume": 1.0, "sound": 1.0, "audio": 1.0, "decrease": 2.0, "lower": 2.0, "quieter": 3.0, "down": 1.5},
    "VOLUME_MUTE": {"mute": 3.0, "silence": 2.0, "silent": 2.0, "hush": 2.0},
    "VOLUME_UNMUTE": {"unmute": 3.0, "unsilence": 2.0, "restore": 1.5},
    "SYSTEM_STATS": {"system": 1.0, "performance": 2.0, "cpu": 2.0, "ram": 2.0, "memory": 1.5, "telemetry": 1.5},
    "NOTE_CREATE": {"note": 2.0, "memo": 2.0, "write": 1.5, "create": 1.0, "add": 1.0, "remember": 1.5, "remind": 1.5, "record": 1.0},
    "NOTE_READ": {"read": 2.0, "speak": 1.5, "tell": 1.0, "list": 1.5, "get": 1.0, "show": 1.0, "notes": 2.0, "memos": 2.0},
    "NOTE_CLEAR": {"clear": 2.5, "delete": 2.5, "erase": 2.5, "remove": 2.0, "notes": 1.5, "memos": 1.5},
    "FILE_SEARCH": {"search": 2.0, "find": 2.0, "locate": 2.0, "look": 1.0, "file": 1.5, "files": 1.5, "document": 1.5, "documents": 1.5},
    "TIME": {"time": 3.0, "clock": 2.0, "hour": 1.5},
    "DATE": {"date": 3.0, "day": 2.0, "today": 1.5, "calendar": 1.5},
    "WIFI": {"wifi": 3.0, "network": 2.0, "internet": 1.5, "connection": 1.5, "ssid": 2.0, "signal": 1.5},
    "LOCK_SYSTEM": {"lock": 3.0, "workstation": 2.0, "computer": 1.0, "windows": 1.0, "pc": 1.0, "session": 1.0},
    "DISK_SPACE": {"disk": 2.0, "drive": 2.0, "storage": 2.0, "space": 2.0, "capacity": 2.0, "free": 1.5},
    "TOP_PROCESSES": {"process": 2.0, "processes": 2.0, "task": 1.5, "tasks": 1.5, "manager": 1.5, "resource": 2.0, "resources": 2.0, "memory": 1.0, "hog": 2.0, "running": 1.0},
    "MINIMIZE_WINDOWS": {"minimize": 3.0, "hide": 2.0, "clear": 1.0, "desktop": 1.5, "window": 1.0, "windows": 1.5},
    "RESTORE_WINDOWS": {"restore": 3.0, "maximize": 2.0, "undo": 1.5, "window": 1.0, "windows": 1.5},
    "GOOGLE_SEARCH": {"google": 3.5, "web": 1.5, "search": 1.0, "look": 0.5, "up": 0.5, "online": 1.0},
    "GREETING": {"hello": 2.0, "hi": 2.0, "hey": 1.5, "morning": 1.0, "afternoon": 1.0, "evening": 1.0, "greetings": 2.0},
    "HELP": {"help": 3.0, "commands": 2.0, "features": 1.5, "capabilities": 1.5},
    "SHUTDOWN": {"goodbye": 3.0, "exit": 2.5, "quit": 2.5, "shutdown": 2.5, "close": 1.5},
    "APP_LAUNCH": {"open": 2.0, "launch": 2.0, "start": 1.5, "run": 1.5}
};
const INTENT_THRESHOLD = 2.0;

function parseStandaloneIntent(text) {
    const text_lower = text.toLowerCase().trim();
    const clean_text = text_lower.replace(/[.,\/#!$%\^&\*;:{}=\-_`~()]/g,"");
    
    let scores = {};
    for (let intent in INTENT_KEYWORDS) {
        let score = 0;
        let kw_weights = INTENT_KEYWORDS[intent];
        for (let kw in kw_weights) {
            if (clean_text.includes(kw)) {
                score += kw_weights[kw];
            }
        }
        scores[intent] = score;
    }
    
    let best_intent = "UNKNOWN";
    let best_score = 0;
    for (let intent in scores) {
        if (scores[intent] > best_score) {
            best_score = scores[intent];
            best_intent = intent;
        }
    }
    
    appendTerminalLine(`[MATCH] Best intent: ${best_intent} (Score: ${best_score.toFixed(2)})`, "cyan");
    if (best_score < INTENT_THRESHOLD) {
        return ["UNKNOWN", text_lower];
    }
    
    let arg = "";
    
    if (best_intent === "APP_LAUNCH") {
        const words = text_lower.split(" ");
        const triggers = ["open", "launch", "start", "run"];
        for (let trigger of triggers) {
            const idx = words.indexOf(trigger);
            if (idx !== -1 && idx + 1 < words.length) {
                arg = words.slice(idx + 1).join(" ");
                break;
            }
        }
        if (!arg) arg = text_lower;
    } else if (best_intent === "NOTE_CREATE") {
        const markers = ["saying", "note down", "note that", "remember that", "remind me to", "write down", "write note"];
        for (let marker of markers) {
            if (text_lower.includes(marker)) {
                arg = text_lower.split(marker)[1].trim();
                break;
            }
        }
        if (!arg) {
            arg = text_lower.replace(/create|add|write|note|memo|make|a/gi, "").trim();
        }
    } else if (best_intent === "FILE_SEARCH" || best_intent === "GOOGLE_SEARCH") {
        const markers = ["search for", "find file", "look for", "search file", "find", "search", "google for", "search google for", "google"];
        for (let marker of markers) {
            if (text_lower.includes(marker)) {
                arg = text_lower.split(marker)[1].replace("named", "").trim();
                break;
            }
        }
        if (!arg) arg = text_lower;
    }
    
    return [best_intent, arg];
}

function handleStandaloneInput(text) {
    const cleanInput = text.replace("[Typed] ", "").trim();
    appendChatBubble("user", cleanInput);
    
    if (requireWakeWord && !isWoken) {
        const text_lower = cleanInput.toLowerCase();
        let activated = false;
        let cleanedText = text_lower;
        let wakeOnly = false;
        
        for (let word of wakeWords) {
            if (text_lower.startsWith(word)) {
                activated = true;
                cleanedText = text_lower.substring(word.length).trim();
                if (!cleanedText) {
                    wakeOnly = true;
                }
                break;
            }
        }
        
        if (activated) {
            isWoken = true;
            wokenTime = Date.now();
            if (wakeOnly) {
                speakStandalone("Yes, I am listening.");
                return;
            } else {
                const [intent, arg] = parseStandaloneIntent(cleanedText);
                executeStandaloneCommand(intent, arg);
            }
        } else {
            appendTerminalLine(`[WAKE FILTER] Ignored input. Wake word not found in: "${cleanInput}"`, "violet");
        }
    } else {
        if (requireWakeWord) {
            const elapsed = Date.now() - wokenTime;
            if (elapsed < WAKE_DURATION) {
                wokenTime = Date.now();
            } else {
                isWoken = false;
                handleStandaloneInput(cleanInput);
                return;
            }
        }
        const [intent, arg] = parseStandaloneIntent(cleanInput);
        executeStandaloneCommand(intent, arg);
    }
}

async function executeStandaloneCommand(intent, arg) {
    updateAssistantState("PROCESSING");
    const startTime = Date.now();
    let status = "Success";
    let logMsg = `Intent matched: ${intent}`;
    let speakText = "";
    
    try {
        if (intent === "GREETING") {
            speakText = "Hello! I am online and standing by in standalone web mode. How can I help you?";
            
        } else if (intent === "HELP") {
            speakText = "I am running in Standalone Browser Mode. I can manage local notes, check browser battery status, report network connection status, capture simulated screenshots, lock this interface, and perform Google searches.";
            
        } else if (intent === "APP_LAUNCH") {
            speakText = `I cannot launch external applications directly from a browser sandbox, but I can search the web for ${arg || 'applications'}.`;
            window.open(`https://www.google.com/search?q=${encodeURIComponent(arg || 'open ' + arg)}`, '_blank');
            logMsg = `Requested launch for: ${arg}. Redirected to browser search.`;
            
        } else if (intent === "SCREENSHOT") {
            speakText = "Capturing screen. Screenshot saved successfully to browser session.";
            
            const flash = document.createElement("div");
            flash.style.position = "fixed";
            flash.style.top = "0";
            flash.style.left = "0";
            flash.style.width = "100vw";
            flash.style.height = "100vh";
            flash.style.background = "#fff";
            flash.style.zIndex = "99999";
            flash.style.opacity = "0.8";
            flash.style.transition = "opacity 0.5s ease";
            document.body.appendChild(flash);
            setTimeout(() => {
                flash.style.opacity = "0";
                setTimeout(() => document.body.removeChild(flash), 500);
            }, 50);
            
            setTimeout(() => {
                const bubble = document.createElement("div");
                bubble.className = "chat-bubble assistant-bubble";
                bubble.innerHTML = `
                    <div class="bubble-info">JARVIS SCREEN CAPTURE</div>
                    <div class="bubble-body" style="padding-top: 8px;">
                        <div style="width: 100%; height: 120px; background: linear-gradient(135deg, var(--bg-dark), rgba(0,240,255,0.1)); border: 1px solid var(--accent-cyan); border-radius: 8px; display: flex; align-items: center; justify-content: center; font-size: 0.8rem; color: var(--accent-cyan);">
                            [ SCREENSHOT CAPTURED SUCCESSFULLY ]
                        </div>
                    </div>
                `;
                chatMessages.appendChild(bubble);
                chatMessages.scrollTop = chatMessages.scrollHeight;
            }, 600);
            
        } else if (intent === "BATTERY") {
            if (navigator.getBattery) {
                const battery = await navigator.getBattery();
                const level = Math.round(battery.level * 100);
                const chargingState = battery.charging ? "charging" : "discharging";
                speakText = `Your browser telemetry reports workstation battery is at ${level} percent, and currently ${chargingState}.`;
            } else {
                speakText = "Workstation battery status API is not fully supported in this browser environment. Assuming AC Power mode.";
            }
            
        } else if (intent === "VOLUME_UP") {
            const currentVol = parseInt(speechVolume.value);
            const newVol = Math.min(100, currentVol + 15);
            speechVolume.value = newVol;
            volumeVal.textContent = newVol;
            speakText = `Speech output volume increased to ${newVol} percent.`;
            
        } else if (intent === "VOLUME_DOWN") {
            const currentVol = parseInt(speechVolume.value);
            const newVol = Math.max(0, currentVol - 15);
            speechVolume.value = newVol;
            volumeVal.textContent = newVol;
            speakText = `Speech output volume decreased to ${newVol} percent.`;
            
        } else if (intent === "VOLUME_MUTE") {
            speechVolume.value = 0;
            volumeVal.textContent = 0;
            speakText = "Speech volume muted.";
            
        } else if (intent === "VOLUME_UNMUTE") {
            speechVolume.value = 100;
            volumeVal.textContent = 100;
            speakText = "Speech volume restored to maximum.";
            
        } else if (intent === "SYSTEM_STATS") {
            const cpu = Math.round(10 + Math.random() * 25);
            const ram = Math.round(40 + Math.random() * 15);
            speakText = `Telemetry analysis shows simulated CPU usage at ${cpu} percent and active browser memory utilization at ${ram} percent.`;
            
        } else if (intent === "NOTE_CREATE") {
            if (!arg) {
                speakText = "What text would you like me to write in the note?";
                updateAssistantState("LISTENING");
                return;
            }
            saveStandaloneNote(arg);
            speakText = `Note successfully recorded. I wrote: ${arg}`;
            
        } else if (intent === "NOTE_READ") {
            const notes = getStandaloneNotes();
            if (notes.length === 0) {
                speakText = "You have no notes saved in local browser storage.";
            } else {
                speakText = `Reading ${notes.length} notes.`;
                notes.forEach((n, i) => {
                    speakText += ` Note ${i+1}: ${n.content}.`;
                });
            }
            
        } else if (intent === "NOTE_CLEAR") {
            localStorage.setItem("jarvis_notes", JSON.stringify([]));
            fetchNotes();
            speakText = "I have cleared all notes from browser storage.";
            
        } else if (intent === "FILE_SEARCH") {
            speakText = `I cannot search physical workstation drives from a browser environment, but I have completed a search in your notes for ${arg}.`;
            const notes = getStandaloneNotes();
            const matches = notes.filter(n => n.content.toLowerCase().includes(arg.toLowerCase()));
            if (matches.length > 0) {
                speakText += ` Found ${matches.length} matching entries.`;
            } else {
                speakText += " No matches were found.";
            }
            
        } else if (intent === "WIFI") {
            const onlineStatus = navigator.onLine ? "active and online" : "offline";
            speakText = `Browser network latency checks show your internet connection is ${onlineStatus}.`;
            
        } else if (intent === "LOCK_SYSTEM") {
            speakText = "Locking voice assistant interface session.";
            document.body.style.filter = "blur(10px) brightness(0.3)";
            document.body.style.pointerEvents = "none";
            const unlockPrompt = document.createElement("div");
            unlockPrompt.style.position = "fixed";
            unlockPrompt.style.top = "50%";
            unlockPrompt.style.left = "50%";
            unlockPrompt.style.transform = "translate(-50%, -50%)";
            unlockPrompt.style.padding = "30px";
            unlockPrompt.style.background = "var(--bg-dark)";
            unlockPrompt.style.border = "2px solid var(--accent-cyan)";
            unlockPrompt.style.borderRadius = "12px";
            unlockPrompt.style.boxShadow = "var(--shadow-cyan-strong)";
            unlockPrompt.style.zIndex = "999999";
            unlockPrompt.style.textAlign = "center";
            unlockPrompt.style.filter = "none";
            unlockPrompt.innerHTML = `
                <h3 style="color: var(--accent-cyan); margin-bottom: 15px; font-family: Outfit;">SYSTEM LOCKED</h3>
                <button class="btn btn-primary" id="btn-unlock-system" style="padding: 10px 20px;">UNLOCK INTERFACE</button>
            `;
            document.documentElement.appendChild(unlockPrompt);
            document.getElementById("btn-unlock-system").addEventListener("click", () => {
                document.documentElement.removeChild(unlockPrompt);
                document.body.style.filter = "none";
                document.body.style.pointerEvents = "auto";
                appendTerminalLine("Interface unlocked.", "green");
            });
            
        } else if (intent === "DISK_SPACE") {
            speakText = "Standard sandbox quota allocates unlimited virtual drive capacity for notes.";
            
        } else if (intent === "TOP_PROCESSES") {
            speakText = "Telemetry process logs display JARVIS Dashboard core thread executing at 60 frames per second.";
            
        } else if (intent === "MINIMIZE_WINDOWS") {
            speakText = "Minimizing dashboard console cards.";
            document.querySelectorAll(".card").forEach(card => card.style.opacity = "0.1");
            setTimeout(() => {
                appendTerminalLine("Workstation cards minimized. Say 'restore windows' or 'maximize' to reveal.", "violet");
            }, 1000);
            
        } else if (intent === "RESTORE_WINDOWS") {
            speakText = "Restoring dashboard layouts.";
            document.querySelectorAll(".card").forEach(card => card.style.opacity = "1");
            
        } else if (intent === "GOOGLE_SEARCH") {
            if (!arg) {
                speakText = "What query would you like to search online?";
                updateAssistantState("LISTENING");
                return;
            }
            speakText = `Searching web for ${arg}`;
            window.open(`https://www.google.com/search?q=${encodeURIComponent(arg)}`, '_blank');
            
        } else if (intent === "TIME") {
            const timeStr = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
            speakText = `It is currently ${timeStr}.`;
            
        } else if (intent === "DATE") {
            const dateStr = new Date().toLocaleDateString([], { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' });
            speakText = `Today is ${dateStr}.`;
            
        } else if (intent === "SHUTDOWN") {
            speakText = "Resetting assistant dashboard telemetry state. Standing by.";
            setTimeout(() => {
                location.reload();
            }, 1500);
            
        } else {
            speakText = "I matched that command, but execution logic is undefined in browser mode.";
            status = "Warning";
        }
    } catch (e) {
        console.error(e);
        speakText = "An error occurred executing browser command.";
        status = "Failed";
    } finally {
        const duration = Date.now() - startTime;
        const cmdLog = {
            time: new Date().toLocaleTimeString(),
            intent: intent,
            command: arg || "N/A",
            duration: `${duration}ms`,
            status: status,
            message: logMsg
        };
        appendCommandToHistory(cmdLog);
        speakStandalone(speakText);
    }
}
