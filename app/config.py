import os

# Server Configurations
HOST = "127.0.0.1"
PORT = 8000
WS_URL = f"ws://{HOST}:{PORT}/ws"

# Paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_PATH = os.path.join(BASE_DIR, "model")
NOTES_DIR = os.path.join(BASE_DIR, "notes")
SCREENSHOTS_DIR = os.path.join(BASE_DIR, "app", "static", "screenshots")

# Ensure directories exist
os.makedirs(NOTES_DIR, exist_ok=True)
os.makedirs(SCREENSHOTS_DIR, exist_ok=True)

# Default TTS Settings
DEFAULT_SPEECH_RATE = 165  # Words per minute
DEFAULT_VOLUME = 1.0       # 0.0 to 1.0
DEFAULT_VOICE_INDEX = 0    # Usually 0 is male, 1 is female in Windows SAPI5

# Wake Word Settings
WAKE_WORDS = ["jarvis", "hey jarvis", "assistant", "hey assistant"]
WAKE_DURATION = 6.0  # Duration (in seconds) the assistant remains awake without wake words
DEFAULT_REQUIRE_WAKE_WORD = True
DEFAULT_DEVICE_INDEX = None

# Intent scoring definitions: mapping intents to keyword weights
INTENT_KEYWORDS = {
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
}

# Threshold score required to trigger an intent (avoids accidental triggers)
INTENT_THRESHOLD = 2.0

# Software Application mappings to system commands/executables on Windows
APP_COMMANDS = {
    "notepad": "notepad.exe",
    "calculator": "calc.exe",
    "browser": "start explorer.exe http://www.google.com",
    "chrome": "start chrome.exe",
    "edge": "start msedge.exe",
    "command prompt": "cmd.exe",
    "cmd": "cmd.exe",
    "paint": "mspaint.exe",
    "mspaint": "mspaint.exe",
    "explorer": "explorer.exe"
}
