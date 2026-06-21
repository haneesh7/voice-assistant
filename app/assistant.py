import os
import json
import queue
import time
import string
import threading
import datetime
import numpy as np
import pyttsx3
import sounddevice as sd
import vosk
import app.config as config
import app.integrations as integrations

class VoiceAssistant:
    def __init__(self, state_callback=None, transcript_callback=None, rms_callback=None, log_callback=None):
        self.state_callback = state_callback
        self.transcript_callback = transcript_callback
        self.rms_callback = rms_callback
        self.log_callback = log_callback
        
        self.state = "IDLE"  # IDLE, LISTENING, PROCESSING, SPEAKING, ERROR
        self.running = False
        self.audio_queue = queue.Queue()
        self.assistant_thread = None
        self.stream = None
        
        # Wake word and device settings
        self.wake_words = config.WAKE_WORDS
        self.wake_duration = config.WAKE_DURATION
        self.is_woken = False
        self.woken_time = 0.0
        self.require_wake_word = config.DEFAULT_REQUIRE_WAKE_WORD
        self.device_index = config.DEFAULT_DEVICE_INDEX
        
        # Initialize pyttsx3 engine
        self.tts_lock = threading.Lock()
        self.init_tts()
        
        # Initialize Vosk Model
        self.model = None
        self.recognizer = None
        
    def init_tts(self):
        """Initializes the Text-to-Speech engine."""
        try:
            self.tts_engine = pyttsx3.init()
            self.tts_engine.setProperty('rate', config.DEFAULT_SPEECH_RATE)
            self.tts_engine.setProperty('volume', config.DEFAULT_VOLUME)
            
            # Select default voice
            voices = self.tts_engine.getProperty('voices')
            if voices and len(voices) > config.DEFAULT_VOICE_INDEX:
                self.tts_engine.setProperty('voice', voices[config.DEFAULT_VOICE_INDEX].id)
            self.log("TTS engine initialized successfully.")
        except Exception as e:
            self.log(f"Error initializing TTS engine: {e}")
            self.tts_engine = None

    def change_tts_settings(self, rate=None, volume=None, voice_index=None, require_wake_word=None, device_index=None):
        """Allows dynamically updating speech and device characteristics from the web UI."""
        with self.tts_lock:
            if self.tts_engine:
                try:
                    if rate is not None:
                        self.tts_engine.setProperty('rate', int(rate))
                    if volume is not None:
                        self.tts_engine.setProperty('volume', float(volume))
                    if voice_index is not None:
                        voices = self.tts_engine.getProperty('voices')
                        if voices and 0 <= int(voice_index) < len(voices):
                            self.tts_engine.setProperty('voice', voices[int(voice_index)].id)
                    self.log("TTS settings updated.")
                except Exception as e:
                    self.log(f"Error changing TTS settings: {e}")
            
            if require_wake_word is not None:
                self.require_wake_word = bool(require_wake_word)
                self.log(f"Wake word requirement set to: {self.require_wake_word}")
                
            if device_index is not None:
                new_idx = None if (device_index == -1 or device_index == "none" or device_index is None) else int(device_index)
                if self.device_index != new_idx:
                    self.device_index = new_idx
                    self.log(f"Audio input device index updated to: {self.device_index}")
                    if self.running:
                        self.restart_audio_stream()

    def get_available_voices(self):
        """Returns a list of offline system voice profiles."""
        if not self.tts_engine:
            return []
        try:
            voices = self.tts_engine.getProperty('voices')
            return [{"index": i, "name": v.name, "id": v.id, "languages": v.languages} for i, v in enumerate(voices)]
        except Exception as e:
            self.log(f"Error reading voices: {e}")
            return []


    def log_input_devices(self):
        """Audits all audio cards and logs active recording profiles."""
        try:
            self.log("Auditing wireless/wired audio input hardware...")
            devices = sd.query_devices()
            default_input = sd.default.device[0]
            self.log(f"Active Default Recording Device Index: {default_input}")
            for idx, dev in enumerate(devices):
                if dev['max_input_channels'] > 0:
                    status = "[SYSTEM DEFAULT]" if idx == default_input else ""
                    self.log(f"  [Device {idx}] Name: {dev['name']} (Max Channels: {dev['max_input_channels']}) {status}")
        except Exception as e:
            self.log(f"Error auditing input hardware: {e}")

    def restart_audio_stream(self):
        """Closes active mic handle and spins up stream using new device index."""
        self.log("Re-binding recording handles to new device selection...")
        if self.stream:
            try:
                self.stream.stop()
                self.stream.close()
            except Exception:
                pass
            self.stream = None
            
        try:
            self.stream = sd.RawInputStream(
                device=self.device_index,
                samplerate=16000,
                blocksize=4000,
                dtype='int16',
                channels=1,
                callback=self.audio_callback
            )
            self.stream.start()
            self.log(f"Telemetry audio stream binding complete on Device Index: {self.device_index}.")
        except Exception as e:
            self.log(f"Audio stream restart failed: {e}")
            self.set_state("ERROR")

    def log(self, message):
        """Helper to print logs and relay them to UI."""
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        formatted = f"[{timestamp}] {message}"
        print(formatted)
        if self.log_callback:
            self.log_callback(formatted)

    def speak(self, text):
        """Synthesizes text into audio output asynchronously."""
        if not self.tts_engine:
            self.log(f"TTS offline. Assistant text output: {text}")
            return
        
        self.set_state("SPEAKING")
        self.log(f"Assistant: {text}")
        if self.transcript_callback:
            self.transcript_callback({"sender": "assistant", "text": text})
            
        with self.tts_lock:
            try:
                self.tts_engine.say(text)
                self.tts_engine.runAndWait()
            except Exception as e:
                self.log(f"Error in TTS playback: {e}")
                
        self.set_state("LISTENING")

    def set_state(self, state):
        """Updates internal state and broadcasts to dashboard."""
        self.state = state
        if self.state_callback:
            self.state_callback(state)

    def audio_callback(self, indata, frames, time, status):
        """Processes raw microphone input chunks."""
        if status:
            self.log(f"Audio stream status warning: {status}")
            
        # Calculate RMS amplitude for real-time waveform visualization
        try:
            audio_data = np.frombuffer(indata, dtype=np.int16)
            if len(audio_data) > 0:
                rms = float(np.sqrt(np.mean(audio_data.astype(np.float64)**2)))
                normalized_rms = min(100.0, (rms / 3000.0) * 100.0)
                if self.rms_callback:
                    self.rms_callback(normalized_rms)
        except Exception as e:
            pass

        # Discard audio while assistant is speaking or processing to prevent self-triggering
        if self.state == "LISTENING":
            self.audio_queue.put(bytes(indata))

    def check_wake_word(self, text):
        """
        Checks if the recognized sentence starts with a wake word or if the assistant is woken.
        Returns (activated, cleaned_text, wake_only)
        """
        text_lower = text.lower().strip()
        
        # 1. Check if currently woken (within WAKE_DURATION seconds)
        if self.is_woken:
            elapsed = time.time() - self.woken_time
            if elapsed < self.wake_duration:
                # Extend the wake timer
                self.woken_time = time.time()
                
                # If they say the wake word again anyway, strip it out
                for word in self.wake_words:
                    if text_lower.startswith(word):
                        cleaned = text_lower[len(word):].strip(",.?! ")
                        if not cleaned:
                            return True, "", True
                        return True, cleaned, False
                
                return True, text_lower, False
            else:
                self.is_woken = False
                self.log("Active listening grace period expired. Wake word required.")

        # 2. Check if text starts with one of the wake words
        for word in self.wake_words:
            if text_lower.startswith(word):
                cleaned = text_lower[len(word):].strip(",.?! ")
                if not cleaned:
                    return True, "", True # wake word only
                return True, cleaned, False
                
        return False, text_lower, False

    def parse_intent(self, text):
        """
        Calculates weighted keyword scores for each intent in config.INTENT_KEYWORDS.
        Supports fuzzy matching and handles argument extraction dynamically.
        Returns (intent_name, argument_text).
        """
        text_lower = text.lower().strip()
        
        # Remove punctuation for clean tokenization
        translator = str.maketrans('', '', string.punctuation)
        clean_text = text_lower.translate(translator)
        
        scores = {}
        for intent, kw_weights in config.INTENT_KEYWORDS.items():
            score = 0.0
            for kw, weight in kw_weights.items():
                if kw in clean_text:
                    score += weight
            scores[intent] = score
            
        best_intent = "UNKNOWN"
        best_score = 0.0
        for intent, score in scores.items():
            if score > best_score:
                best_score = score
                best_intent = intent
                
        self.log(f"Intent matching scores: {best_intent} (Score: {best_score:.2f})")
        
        if best_score < config.INTENT_THRESHOLD:
            return "UNKNOWN", text_lower
            
        arg = None
        
        # 1. APP_LAUNCH argument extraction
        if best_intent == "APP_LAUNCH":
            for app in config.APP_COMMANDS.keys():
                if app in text_lower:
                    arg = app
                    break
            if not arg:
                words = text_lower.split()
                for trigger in ["open", "launch", "start", "run"]:
                    if trigger in words:
                        idx = words.index(trigger)
                        if idx + 1 < len(words):
                            arg = " ".join(words[idx+1:])
                            break
                            
        # 2. NOTE_CREATE argument extraction
        elif best_intent == "NOTE_CREATE":
            for marker in ["saying", "note down", "note that", "remember that", "remind me to", "write down", "write note"]:
                if marker in text_lower:
                    arg = text_lower.split(marker, 1)[1].strip()
                    break
            if not arg:
                arg = text_lower
                for trg in ["create", "add", "write", "note", "memo", "make", "a"]:
                    arg = arg.replace(trg, "")
                arg = arg.strip()
                
        # 3. FILE_SEARCH argument extraction
        elif best_intent == "FILE_SEARCH":
            for marker in ["search for", "find file", "look for", "search file", "find", "search"]:
                if marker in text_lower:
                    arg = text_lower.split(marker, 1)[1].replace("named", "").strip()
                    break
            if not arg:
                arg = text_lower.strip()
                
        # 4. GOOGLE_SEARCH argument extraction
        elif best_intent == "GOOGLE_SEARCH":
            for marker in ["google search for", "google for", "search google for", "search web for", "search for", "google"]:
                if marker in text_lower:
                    arg = text_lower.split(marker, 1)[1].strip()
                    break
            if not arg:
                arg = text_lower.strip()
                
        return best_intent, arg

    def execute_command(self, intent, arg):
        """Executes logic mapped to an intent and speaks the result."""
        self.set_state("PROCESSING")
        
        start_time = datetime.datetime.now()
        status = "Success"
        log_msg = f"Intent matched: {intent}"
        
        try:
            if intent == "GREETING":
                self.speak("Hello! I am offline and standing by. How can I help you?")
                
            elif intent == "HELP":
                self.speak("I am a highly advanced offline workstation assistant. "
                           "I can search local files, manage notes, adjust volume, take screenshots, check Wi-Fi "
                           "signal capacity, check system metrics, lock your computer, or minimize windows.")
                
            elif intent == "APP_LAUNCH":
                result = integrations.launch_app(arg)
                self.speak(result)
                log_msg = f"Launched app: '{arg}'. Result: {result}"
                
            elif intent == "SCREENSHOT":
                res = integrations.take_screenshot()
                if res["success"]:
                    self.speak("I have taken a screenshot and saved it to the dashboard.")
                    log_msg = f"Screenshot taken. Saved: {res['filename']}"
                else:
                    self.speak(res["message"])
                    status = "Failed"
                    log_msg = f"Screenshot failed: {res['message']}"
                    
            elif intent == "BATTERY":
                battery_info = integrations.get_battery_status()
                self.speak(battery_info)
                log_msg = f"Queried battery. Status: {battery_info}"
                
            elif intent == "VOLUME_UP":
                res = integrations.adjust_volume("up")
                self.speak(res)
                
            elif intent == "VOLUME_DOWN":
                res = integrations.adjust_volume("down")
                self.speak(res)
                
            elif intent == "VOLUME_MUTE":
                res = integrations.adjust_volume("mute")
                self.speak(res)
                
            elif intent == "VOLUME_UNMUTE":
                res = integrations.adjust_volume("unmute")
                self.speak(res)
                
            elif intent == "SYSTEM_STATS":
                cpu = psutil.cpu_percent()
                ram = psutil.virtual_memory().percent
                msg = f"Active system checks show CPU load is at {cpu} percent, and RAM utilization is at {ram} percent."
                self.speak(msg)
                log_msg = f"System stats: CPU: {cpu}%, RAM: {ram}%"
                
            elif intent == "NOTE_CREATE":
                if not arg:
                    self.speak("What text would you like me to write in the note?")
                    return
                
                timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"note_{timestamp}.txt"
                filepath = os.path.join(config.NOTES_DIR, filename)
                
                with open(filepath, "w", encoding="utf-8") as f:
                    f.write(arg)
                
                self.speak(f"Note recorded. I wrote: {arg}")
                log_msg = f"Saved voice note to {filename}: '{arg}'"
                
            elif intent == "NOTE_READ":
                notes_files = [f for f in os.listdir(config.NOTES_DIR) if f.endswith(".txt")]
                if not notes_files:
                    self.speak("You have no voice notes saved.")
                else:
                    self.speak(f"Reading {len(notes_files)} notes.")
                    for i, nf in enumerate(notes_files, 1):
                        filepath = os.path.join(config.NOTES_DIR, nf)
                        with open(filepath, "r", encoding="utf-8") as f:
                            content = f.read()
                        self.speak(f"Note {i}: {content}")
                log_msg = f"Read {len(notes_files)} notes."
                
            elif intent == "NOTE_CLEAR":
                notes_files = [f for f in os.listdir(config.NOTES_DIR) if f.endswith(".txt")]
                for nf in notes_files:
                    os.remove(os.path.join(config.NOTES_DIR, nf))
                self.speak("I have cleared all notes from disk.")
                log_msg = f"Cleared {len(notes_files)} notes."
                
            elif intent == "FILE_SEARCH":
                if not arg:
                    self.speak("Please tell me what file name to search for.")
                    return
                res = integrations.search_files(arg)
                self.speak(res["message"])
                log_msg = f"File search for '{arg}'. Details: {res['message']}"

            # --- NEW ADVANCED COMMAND IMPLEMENTATIONS ---
            
            elif intent == "WIFI":
                wifi_info = integrations.check_wifi_status()
                self.speak(wifi_info)
                log_msg = f"Wifi status check: {wifi_info}"
                
            elif intent == "LOCK_SYSTEM":
                self.speak("Locking your workstation session.")
                res = integrations.lock_windows()
                log_msg = f"System lock triggered: {res}"
                
            elif intent == "DISK_SPACE":
                disk_info = integrations.check_disk_space()
                self.speak(disk_info)
                log_msg = f"Disk check: {disk_info}"
                
            elif intent == "TOP_PROCESSES":
                proc_info = integrations.get_top_processes()
                self.speak(proc_info)
                log_msg = f"Processes scanned: {proc_info}"
                
            elif intent == "MINIMIZE_WINDOWS":
                self.speak("Minimizing active applications.")
                res = integrations.minimize_all_windows()
                log_msg = f"Minimize all: {res}"
                
            elif intent == "RESTORE_WINDOWS":
                self.speak("Restoring window layout.")
                res = integrations.restore_all_windows()
                log_msg = f"Restore all: {res}"
                
            elif intent == "GOOGLE_SEARCH":
                if not arg:
                    self.speak("What query would you like to search online?")
                    return
                self.speak(f"Searching web for {arg}")
                res = integrations.search_web_forward(arg)
                log_msg = f"Web search: {res}"
                
            elif intent == "TIME":
                current_time = datetime.datetime.now().strftime("%I:%M %p")
                self.speak(f"It is currently {current_time}.")
                
            elif intent == "DATE":
                current_date = datetime.datetime.now().strftime("%A, %B %d, %Y")
                self.speak(f"Today is {current_date}.")
                
            elif intent == "SHUTDOWN":
                # Check restart/shutdown specifics
                arg_lower = arg.lower() if arg else ""
                if "restart" in arg_lower:
                    self.speak("Restarting computer workstation.")
                    integrations.system_shutdown("restart")
                elif "shutdown" in arg_lower or "power off" in arg_lower:
                    self.speak("Initiating PC power down sequence.")
                    integrations.system_shutdown("shutdown")
                else:
                    self.speak("Goodbye. Powering down the assistant interface.")
                    self.stop()
                log_msg = f"Power execution triggered: {arg_lower if arg_lower else 'assistant shutdown'}"
                
            else:
                self.speak("Command matching scores met the threshold, but execution logic is undefined.")
                status = "Warning"
                log_msg = f"Unmapped intent: '{intent}'"
                
        except Exception as e:
            status = "Failed"
            log_msg = f"Execution error in {intent}: {e}"
            self.speak("An error occurred executing that command.")
            
        finally:
            end_time = datetime.datetime.now()
            duration_ms = int((end_time - start_time).total_seconds() * 1000)
            
            if self.state_callback:
                cmd_log = {
                    "time": start_time.strftime("%H:%M:%S"),
                    "intent": intent,
                    "command": arg if arg else "N/A",
                    "duration": f"{duration_ms}ms",
                    "status": status,
                    "message": log_msg
                }
                self.state_callback(f"CMD_LOG:{json.dumps(cmd_log)}")
                
            self.set_state("LISTENING")

    def run_loop(self):
        """Worker thread executing speech decoding and command handling."""
        self.log("Background recognition loop started.")
        self.set_state("LISTENING")
        
        while self.running:
            try:
                try:
                    data = self.audio_queue.get(timeout=0.5)
                except queue.Empty:
                    continue
                
                if self.recognizer.AcceptWaveform(data):
                    result = json.loads(self.recognizer.Result())
                    text = result.get("text", "")
                    
                    if text:
                        self.log(f"Raw Speech: '{text}'")
                        
                        if not self.require_wake_word:
                            # Direct command listening mode
                            self.log(f"Direct command detected: '{text}'")
                            if self.transcript_callback:
                                self.transcript_callback({"sender": "user", "text": text})
                            intent, arg = self.parse_intent(text)
                            self.execute_command(intent, arg)
                        else:
                            # Filter speech through wake word checker
                            activated, cleaned_text, wake_only = self.check_wake_word(text)
                            
                            if activated:
                                if wake_only:
                                    # User only said wake word (e.g. "Jarvis")
                                    self.is_woken = True
                                    self.woken_time = time.time()
                                    self.log("[SYSTEM] Wake word detected. Transitioning to active conversation.")
                                    self.speak("Yes, I am listening.")
                                else:
                                    # User said wake word + command, OR they are in the active grace period
                                    self.log(f"Processing command: '{cleaned_text}'")
                                    if self.transcript_callback:
                                        self.transcript_callback({"sender": "user", "text": cleaned_text})
                                    
                                    # Match and execute command
                                    intent, arg = self.parse_intent(cleaned_text)
                                    self.execute_command(intent, arg)
                            else:
                                # Ignored utterance
                                self.log(f"[WAKE FILTER] Ignored input. Wake word not detected in: '{text}'")
                else:
                    # Partial result
                    pass
            except Exception as e:
                self.log(f"Error in recognition loop: {e}")
                self.set_state("ERROR")
                break
                
        self.set_state("IDLE")
        self.log("Background recognition loop terminated.")

    def start(self):
        """Launches microphone capture stream and processing loop thread."""
        if self.running:
            self.log("Voice Assistant is already running.")
            return True
            
        if not os.path.exists(config.MODEL_PATH):
            self.log(f"Vosk model path '{config.MODEL_PATH}' not found. Run setup_model.py first.")
            self.set_state("ERROR")
            return False
            
        try:
            self.log("Loading offline acoustic model from disk...")
            self.model = vosk.Model(config.MODEL_PATH)
            self.recognizer = vosk.KaldiRecognizer(self.model, 16000)
            self.log("Model loaded successfully.")
        except Exception as e:
            self.log(f"Failed to load Vosk model: {e}")
            self.set_state("ERROR")
            return False
            
        self.running = True
        self.audio_queue = queue.Queue()
        
        # Audit audio hardware and log to dashboard
        self.log_input_devices()
        
        try:
            self.stream = sd.RawInputStream(
                device=self.device_index,
                samplerate=16000,
                blocksize=4000,
                dtype='int16',
                channels=1,
                callback=self.audio_callback
            )
            self.stream.start()
            self.log(f"Microphone audio stream active (16000Hz, 1 Channel) on Device Index {self.device_index}.")
        except Exception as e:
            self.log(f"Microphone initialization failed on Device {self.device_index}: {e}")
            self.running = False
            self.set_state("ERROR")
            return False
            
        self.assistant_thread = threading.Thread(target=self.run_loop, name="VoiceAssistantThread", daemon=True)
        self.assistant_thread.start()
        return True

    def stop(self):
        """Cleans up audio capture streams and shuts down worker threads."""
        if not self.running:
            return
            
        self.log("Stopping Voice Assistant...")
        self.running = False
        self.is_woken = False
        
        if self.stream:
            try:
                self.stream.stop()
                self.stream.close()
                self.log("Microphone stream closed.")
            except Exception as e:
                pass
            self.stream = None
            
        if self.assistant_thread:
            self.assistant_thread.join(timeout=2.0)
            self.assistant_thread = None
            
        self.set_state("IDLE")
        self.log("Voice Assistant stopped.")
