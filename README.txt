======================================================================
              JARVIS OFFLINE VOICE ASSISTANT - COMMAND REFERENCE
======================================================================

Welcome to the command reference manual for your offline voice assistant.
Because the system is powered by a fuzzy weighted-keyword scoring algorithm,
phrases do not need to be spoken exactly as written. As long as key words 
are present, the command will be recognized.

----------------------------------------------------------------------
[1] WAKE WORDS AND ACTIVATION
----------------------------------------------------------------------
By default, the assistant requires a wake word before executing commands:
* Wake phrase: "Jarvis" or "Hey Jarvis"

You have two ways to communicate:
1. DOUBLE-ACTION: Speak the wake word and the command together.
   Example: "Jarvis, what time is it?"
   
2. CONVERSATIONAL WINDOW: Say ONLY the wake word.
   Example: "Hey Jarvis"
   The assistant will reply "Yes, I am listening" and the glow ring will 
   turn pulsing cyan. You now have a 6-second window to speak commands 
   WITHOUT repeating the wake word.

* WAKE BYPASS: You can uncheck "Require Wake Word" in the Speech 
  Configuration tab on the dashboard. This allows speaking commands directly.

----------------------------------------------------------------------
[2] VOICE COMMANDS DIRECTORY
----------------------------------------------------------------------

--- SYSTEM CONTROLS ---
* Launch Applications
  Triggers: "open", "launch", "start", "run" + app name
  Examples: 
  - "Open Notepad" (Starts Windows Notepad)
  - "Launch Calculator" (Starts system calculator)
  - "Start Paint" (Starts MSPaint)
  - "Open Command Prompt" or "Start CMD"
  - "Open Explorer"

* Workstation Lock
  Triggers: "lock my computer", "lock workstation", "lock windows"
  Action: Instantly locks your Windows user session.

* Minimize / Clean Workspace
  Triggers: "minimize all windows", "minimize windows", "hide windows"
  Action: Minimizes all running windows to clean your desktop view.

* Restore Layout
  Triggers: "restore windows", "restore layout", "undo minimize"
  Action: Restores all minimized windows back to their original positions.

--- TELEMETRY & HARDWARE ---
* Battery Check
  Triggers: "check battery", "battery status", "power level", "percentage"
  Action: Speaks battery percent, charger plugged status, and time remaining.

* System Performance
  Triggers: "system performance", "cpu usage", "ram status", "cpu and ram"
  Action: Audits and speaks active CPU load and Memory consumption.

* Drive Space
  Triggers: "check disk space", "drive storage", "space capacity"
  Action: Speaks root partition capacity, used gigabytes, and free capacity.

* Wi-Fi Connection
  Triggers: "check my wifi", "network status", "wifi signal", "ssid strength"
  Action: Speaks wireless interface profile name (SSID) and signal strength.

* High Resource Processes
  Triggers: "what processes are running", "task manager check", "memory hog"
  Action: Identifies and speaks the top 3 memory-consuming processes.

--- OFFINE VOICE NOTES ---
* Create a note
  Triggers: "create a note saying...", "add note...", "write note down..."
  Action: Saves note text to a local text file, listing it on the dashboard.
  Example: "Create a note saying finish my coding project tonight"

* Read notes
  Triggers: "read notes", "read my notes", "speak notes", "what are my notes"
  Action: Speaks all saved voice notes sequentially.

* Clear notes
  Triggers: "clear notes", "delete notes", "clear my notes", "erase notes"
  Action: Deletes all saved voice note text files from disk.

--- SEARCH & UTILITIES ---
* Google Web Search
  Triggers: "google search for...", "search web for...", "google..."
  Action: Launches default web browser and searches Google for the query.
  Example: "Google search for solar eclipse schedules"

* Local File Search
  Triggers: "search file...", "find file...", "look for document..."
  Action: Recursively scans your workspace directory for name matches.
  Example: "Search file config"

* Time check
  Triggers: "what time is it", "tell me the time", "current time"
  Action: Speaks current clock time.

* Date check
  Triggers: "what date is it", "today's date", "tell me the date"
  Action: Speaks current calendar date.

--- DIAGNOSTIC / SHUTDOWN ---
* System Restart
  Triggers: "restart computer", "reboot workstation", "restart system"
  Action: Initiates local PC system restart protocol (reboots in 5 seconds).

* System Shutdown
  Triggers: "shutdown computer", "power down pc", "shutdown system"
  Action: Initiates local PC shutdown protocol (powers down in 5 seconds).

* Exit Assistant
  Triggers: "goodbye", "go to sleep", "exit", "shutdown assistant"
  Action: Shuts down background microphone stream and stops assistant.

======================================================================
