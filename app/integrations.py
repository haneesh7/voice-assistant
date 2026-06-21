import os
import subprocess
import ctypes
import datetime
import psutil
import webbrowser
import urllib.parse
from PIL import ImageGrab
from app.config import APP_COMMANDS, SCREENSHOTS_DIR, BASE_DIR

# Windows Virtual Key Codes for volume
VK_VOLUME_MUTE = 0xAD
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_UP = 0xAF
KEYEVENTF_KEYUP = 0x0002

def press_key(key_code):
    """Simulates a key press and release using ctypes."""
    try:
        ctypes.windll.user32.keybd_event(key_code, 0, 0, 0)  # Down
        ctypes.windll.user32.keybd_event(key_code, 0, KEYEVENTF_KEYUP, 0)  # Up
        return True
    except Exception as e:
        print(f"Error pressing virtual key: {e}")
        return False

def adjust_volume(direction):
    """Adjusts OS volume or mutes it."""
    if direction == "up":
        for _ in range(5):
            press_key(VK_VOLUME_UP)
        return "Increased system volume."
    elif direction == "down":
        for _ in range(5):
            press_key(VK_VOLUME_DOWN)
        return "Decreased system volume."
    elif direction == "mute":
        press_key(VK_VOLUME_MUTE)
        return "Toggled system volume mute."
    elif direction == "unmute":
        press_key(VK_VOLUME_MUTE)
        return "Toggled system volume mute."
    return "Invalid volume command."

def launch_app(app_name):
    """Launches system software or default applications."""
    app_name_lower = app_name.lower().strip()
    
    # 1. Check config file commands
    for name, cmd in APP_COMMANDS.items():
        if name in app_name_lower:
            try:
                if cmd.startswith("start "):
                    subprocess.Popen(cmd, shell=True)
                else:
                    subprocess.Popen(cmd)
                return f"Successfully launched {name}."
            except Exception as e:
                return f"Failed to launch {name}: {e}"
                
    # 2. Try OS default opening
    try:
        if "notepad" in app_name_lower:
            os.startfile("notepad.exe")
            return "Opened Notepad."
        elif "calc" in app_name_lower or "calculator" in app_name_lower:
            os.startfile("calc.exe")
            return "Opened Calculator."
        elif "paint" in app_name_lower or "mspaint" in app_name_lower:
            os.startfile("mspaint.exe")
            return "Opened Paint."
        else:
            subprocess.Popen(app_name_lower, shell=True)
            return f"Attempted to open {app_name} via shell command."
    except Exception as e:
        return f"Could not find or open application: {app_name}. Error: {e}"

def get_battery_status():
    """Queries physical battery statistics."""
    try:
        battery = psutil.sensors_battery()
        if battery is None:
            return "No battery detected. The system is running on direct AC power."
        
        percent = battery.percent
        plugged = battery.power_plugged
        status_str = "plugged in" if plugged else "discharging"
        
        message = f"Your battery is at {percent} percent and is currently {status_str}."
        if not plugged and battery.secsleft != -1:
            hours = battery.secsleft // 3600
            minutes = (battery.secsleft % 3600) // 60
            message += f" You have approximately {hours} hours and {minutes} minutes of power remaining."
        return message
    except Exception as e:
        return f"Failed to read battery status: {e}"

def take_screenshot():
    """Takes a full screen capture and saves it to static folder."""
    try:
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"screenshot_{timestamp}.png"
        filepath = os.path.join(SCREENSHOTS_DIR, filename)
        
        screenshot = ImageGrab.grab()
        screenshot.save(filepath)
        
        relative_path = f"/screenshots/{filename}"
        return {
            "success": True,
            "message": "Screenshot taken successfully.",
            "path": relative_path,
            "filename": filename
        }
    except Exception as e:
        return {
            "success": False,
            "message": f"Failed to capture screen: {e}",
            "path": None
        }

def search_files(query, search_dir=None):
    """Searches case-insensitively for files in a local directory."""
    if not search_dir:
        search_dir = BASE_DIR
        
    query = query.lower().strip()
    matches = []
    
    try:
        match_count = 0
        for root, dirs, files in os.walk(search_dir):
            dirs[:] = [d for d in dirs if not d.startswith('.') and d != 'model' and d != 'venv' and d != 'node_modules']
            
            for file in files:
                if query in file.lower():
                    full_path = os.path.join(root, file)
                    rel_path = os.path.relpath(full_path, BASE_DIR)
                    size = os.path.getsize(full_path)
                    
                    matches.append({
                        "filename": file,
                        "relative_path": rel_path,
                        "full_path": full_path,
                        "size_kb": round(size / 1024, 1)
                    })
                    match_count += 1
                    if match_count >= 15:
                        break
            if match_count >= 15:
                break
                
        if matches:
            response = f"Found {len(matches)} files matching your search query. Details have been logged to the dashboard."
            return {"message": response, "files": matches}
        else:
            return {"message": f"No files found matching '{query}' in directory '{os.path.basename(search_dir)}'.", "files": []}
            
    except Exception as e:
        return {"message": f"Error performing file search: {e}", "files": []}

# --- NEW ADVANCED SOFTWARE SYSTEM INTEGRATIONS ---

def lock_windows():
    """Locks the active Windows user workstation session."""
    try:
        subprocess.run("rundll32.exe user32.dll,LockWorkStation", shell=True)
        return "Command executed. Workstation locked."
    except Exception as e:
        return f"Failed to lock workstation: {e}"

def system_shutdown(action):
    """Triggers a local PC shutdown or restart protocol."""
    try:
        if action == "restart":
            # Restart in 5 seconds
            subprocess.run("shutdown /r /t 5", shell=True)
            return "System restart initiated. Re-booting in five seconds."
        elif action == "shutdown":
            # Shutdown in 5 seconds
            subprocess.run("shutdown /s /t 5", shell=True)
            return "System shutdown initiated. Powering down in five seconds."
    except Exception as e:
        return f"Failed to execute power action: {e}"

def minimize_all_windows():
    """Minimizes all open application windows using Windows Shell application COM object."""
    try:
        cmd = 'powershell -command "(New-Object -ComObject shell.application).MinimizeAll()"'
        subprocess.run(cmd, shell=True)
        return "Minimizing all windows."
    except Exception as e:
        return f"Failed to minimize windows: {e}"

def restore_all_windows():
    """Undos minimization of application windows."""
    try:
        cmd = 'powershell -command "(New-Object -ComObject shell.application).UndoMinimizeALL()"'
        subprocess.run(cmd, shell=True)
        return "Restoring application windows."
    except Exception as e:
        return f"Failed to restore windows: {e}"

def check_disk_space():
    """Calculates disk space metrics of the active root partition."""
    try:
        disk = psutil.disk_usage('/')
        total_gb = round(disk.total / (1024**3), 1)
        used_gb = round(disk.used / (1024**3), 1)
        free_gb = round(disk.free / (1024**3), 1)
        percent = disk.percent
        
        return (f"Your system drive has a total capacity of {total_gb} gigabytes. "
                f"Currently, {used_gb} gigabytes are used, and {free_gb} gigabytes are free, "
                f"which equals {percent} percent capacity utilization.")
    except Exception as e:
        return f"Failed to check drive space: {e}"

def check_wifi_status():
    """Retrieves SSIDs and signal properties of active WLAN cards."""
    try:
        # Run netsh tool
        res = subprocess.run("netsh wlan show interfaces", capture_output=True, text=True)
        output = res.stdout
        
        ssid = None
        signal = None
        
        for line in output.split('\n'):
            line_stripped = line.strip()
            if line_stripped.startswith("SSID"):
                ssid = line_stripped.split(':', 1)[1].strip()
            elif line_stripped.startswith("Signal"):
                signal = line_stripped.split(':', 1)[1].strip()
                
        if ssid:
            return f"You are connected to wireless network {ssid}. The active signal strength is at {signal}."
        else:
            # Check if output is empty (means no WLAN card interface)
            if "not running" in output or "no wireless interface" in output.lower():
                return "The system wireless service is not running or no Wi-Fi card was detected."
            return "You do not appear to be connected to a Wi-Fi network at the moment."
    except Exception as e:
        return f"Failed to read wireless network status: {e}"

def get_top_processes():
    """Queries running tasks to find top memory utilization processes."""
    try:
        processes = []
        for proc in psutil.process_iter(['name', 'memory_info']):
            try:
                info = proc.info
                name = info['name']
                mem_rss = info['memory_info'].rss
                processes.append((name, mem_rss))
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
                
        # Sort by RSS descending
        processes.sort(key=lambda x: x[1], reverse=True)
        
        top_list = []
        for i in range(min(3, len(processes))):
            name, rss = processes[i]
            rss_mb = round(rss / (1024*1024), 1)
            top_list.append(f"{name} consuming {rss_mb} megabytes")
            
        if top_list:
            top_str = ", ".join(top_list)
            return f"The top memory utilization processes currently running are: {top_str}."
        return "Could not identify running processes."
    except Exception as e:
        return f"Failed to scan running process details: {e}"

def search_web_forward(query):
    """Launches default web browser forwarding user search query to Google."""
    try:
        encoded_query = urllib.parse.quote(query.strip())
        url = f"https://www.google.com/search?q={encoded_query}"
        webbrowser.open(url)
        return f"Opening browser and searching Google for '{query}'."
    except Exception as e:
        return f"Failed to open browser: {e}"
