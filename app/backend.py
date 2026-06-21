import os
import json
import asyncio
from typing import List
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import app.config as config
from app.assistant import VoiceAssistant

app = FastAPI(title="Jarvis Offline Voice Assistant Dashboard")

# Enable CORS for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Active WebSocket connections
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        # We need a copy of connections to avoid issues during iteration
        for connection in list(self.active_connections):
            try:
                await connection.send_json(message)
            except Exception:
                # If connection is dead, remove it
                self.disconnect(connection)

manager = ConnectionManager()

# Global voice assistant reference
assistant = None
event_loop = None

def get_loop():
    """Access current event loop safely."""
    global event_loop
    if event_loop is None:
        try:
            event_loop = asyncio.get_event_loop()
        except RuntimeError:
            event_loop = asyncio.new_event_loop()
            asyncio.set_event_loop(event_loop)
    return event_loop

# Callbacks from Voice Assistant to broadcast telemetry over Websockets
def on_state_change(state):
    """Callback for assistant state transitions."""
    loop = get_loop()
    if state.startswith("CMD_LOG:"):
        # Custom payload for command execution logs
        try:
            log_data = json.loads(state.replace("CMD_LOG:", "", 1))
            asyncio.run_coroutine_threadsafe(
                manager.broadcast({"type": "command_log", "data": log_data}),
                loop
            )
        except Exception as e:
            print(f"Error parsing command log callback: {e}")
    else:
        asyncio.run_coroutine_threadsafe(
            manager.broadcast({"type": "state", "value": state}),
            loop
        )

def on_transcript(transcript_dict):
    """Callback for transcribed user speech and verbal responses."""
    loop = get_loop()
    asyncio.run_coroutine_threadsafe(
        manager.broadcast({"type": "transcript", "data": transcript_dict}),
        loop
    )

def on_rms_level(rms_value):
    """Callback for live microphone amplitude levels."""
    loop = get_loop()
    asyncio.run_coroutine_threadsafe(
        manager.broadcast({"type": "rms", "value": rms_value}),
        loop
    )

def on_log(log_line):
    """Callback for terminal diagnostic messages."""
    loop = get_loop()
    asyncio.run_coroutine_threadsafe(
        manager.broadcast({"type": "log", "value": log_line}),
        loop
    )

# Models
class SettingsUpdate(BaseModel):
    rate: int = None
    volume: float = None
    voice_index: int = None
    require_wake_word: bool = None
    device_index: int = None

class NoteCreate(BaseModel):
    content: str

# API Routes
@app.on_event("startup")
async def startup_event():
    global assistant, event_loop
    event_loop = asyncio.get_running_loop()
    
    # Initialize assistant and start it automatically
    assistant = VoiceAssistant(
        state_callback=on_state_change,
        transcript_callback=on_transcript,
        rms_callback=on_rms_level,
        log_callback=on_log
    )
    
    # Attempt to start the assistant background thread
    assistant.start()

@app.on_event("shutdown")
async def shutdown_event():
    global assistant
    if assistant:
        assistant.stop()

@app.get("/api/status")
def get_status():
    import psutil
    cpu = psutil.cpu_percent()
    ram = psutil.virtual_memory().percent
    
    battery = psutil.sensors_battery()
    battery_pct = battery.percent if battery else None
    battery_plugged = battery.power_plugged if battery else None
    
    if not assistant:
        return {
            "status": "OFFLINE",
            "running": False,
            "cpu": cpu,
            "ram": ram,
            "battery_pct": battery_pct,
            "battery_plugged": battery_plugged
        }
    return {
        "status": assistant.state,
        "running": assistant.running,
        "cpu": cpu,
        "ram": ram,
        "battery_pct": battery_pct,
        "battery_plugged": battery_plugged
    }

@app.post("/api/start")
def start_assistant():
    if not assistant:
        raise HTTPException(status_code=500, detail="Assistant not initialized")
    success = assistant.start()
    if success:
        return {"message": "Assistant started successfully."}
    else:
        raise HTTPException(status_code=500, detail="Failed to load assistant model or audio device.")

@app.post("/api/stop")
def stop_assistant():
    if not assistant:
        raise HTTPException(status_code=500, detail="Assistant not initialized")
    assistant.stop()
    return {"message": "Assistant stopped successfully."}

@app.get("/api/settings")
def get_settings():
    if not assistant:
        raise HTTPException(status_code=500, detail="Assistant not initialized")
    
    # Query audio input devices
    import sounddevice as sd
    input_devices = []
    try:
        for idx, dev in enumerate(sd.query_devices()):
            if dev['max_input_channels'] > 0:
                input_devices.append({
                    "index": idx,
                    "name": dev['name']
                })
    except Exception:
        pass

    return {
        "rate": assistant.tts_engine.getProperty('rate') if assistant.tts_engine else config.DEFAULT_SPEECH_RATE,
        "volume": assistant.tts_engine.getProperty('volume') if assistant.tts_engine else config.DEFAULT_VOLUME,
        "voices": assistant.get_available_voices(),
        "selected_voice_index": config.DEFAULT_VOICE_INDEX,
        "require_wake_word": assistant.require_wake_word,
        "selected_device_index": assistant.device_index if assistant.device_index is not None else -1,
        "devices": input_devices
    }

@app.post("/api/settings")
def update_settings(settings: SettingsUpdate):
    if not assistant:
        raise HTTPException(status_code=500, detail="Assistant not initialized")
    assistant.change_tts_settings(
        rate=settings.rate,
        volume=settings.volume,
        voice_index=settings.voice_index,
        require_wake_word=settings.require_wake_word,
        device_index=settings.device_index
    )
    return {"message": "Settings updated successfully."}

@app.get("/api/notes")
def get_notes():
    os.makedirs(config.NOTES_DIR, exist_ok=True)
    notes_files = [f for f in os.listdir(config.NOTES_DIR) if f.endswith(".txt")]
    notes = []
    for f in notes_files:
        filepath = os.path.join(config.NOTES_DIR, f)
        # Parse timestamp from filename: note_YYYYMMDD_HHMMSS.txt
        created_at = "Unknown"
        if f.startswith("note_") and len(f) >= 20:
            try:
                date_part = f[5:13]
                time_part = f[14:20]
                dt = datetime.datetime.strptime(f"{date_part}_{time_part}", "%Y%m%d_%H%M%S")
                created_at = dt.strftime("%b %d, %Y at %I:%M %p")
            except Exception:
                pass
        
        with open(filepath, "r", encoding="utf-8") as file:
            content = file.read()
            
        notes.append({
            "filename": f,
            "content": content,
            "created_at": created_at
        })
    # Sort notes by filename descending (newest first)
    notes.sort(key=lambda x: x["filename"], reverse=True)
    return notes

@app.post("/api/notes")
def create_note(note: NoteCreate):
    import datetime
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"note_{timestamp}.txt"
    os.makedirs(config.NOTES_DIR, exist_ok=True)
    filepath = os.path.join(config.NOTES_DIR, filename)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(note.content)
    return {"message": "Note created.", "filename": filename}

@app.delete("/api/notes/{filename}")
def delete_note(filename: str):
    filepath = os.path.join(config.NOTES_DIR, filename)
    if os.path.exists(filepath):
        try:
            os.remove(filepath)
            return {"message": f"Deleted note {filename}."}
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Could not delete note: {e}")
    raise HTTPException(status_code=404, detail="Note not found.")

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        # Send initial settings and notes upon connection
        if assistant:
            await websocket.send_json({"type": "state", "value": assistant.state})
        
        while True:
            # Read messages if the client sends them (e.g. ping or manually typed commands)
            data = await websocket.receive_text()
            # If the user types a command in the dashboard console, we process it as text
            try:
                msg = json.loads(data)
                if msg.get("type") == "text_command":
                    cmd_text = msg.get("value", "")
                    if assistant and cmd_text:
                        # Feed the command directly to the assistant processing logic
                        on_transcript({"sender": "user", "text": f"[Typed] {cmd_text}"})
                        # Execute in a separate thread so it doesn't block the async loop
                        intent, arg = assistant.parse_intent(cmd_text)
                        asyncio.get_event_loop().run_in_executor(
                            None, assistant.execute_command, intent, arg
                        )
            except Exception as e:
                print(f"Error handling websocket text command: {e}")
                
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception:
        manager.disconnect(websocket)

# Mount static files (HTML, CSS, JS dashboard)
static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
os.makedirs(static_dir, exist_ok=True)
app.mount("/", StaticFiles(directory=static_dir, html=True), name="static")

import datetime # Required inside get_notes timestamp parse
