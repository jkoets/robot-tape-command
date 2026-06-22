"""
ROBIE SR. — Audio Command Sequencer (pywebview edition)

A re-skin of the original Tkinter `robot-audio-sequencer.py` onto the
"VOXTRON SQ-8 Deluxe Programming Deck" design (see design_handoff_robie_sequencer).

The audio data model, smart command spacing, recording, playback, JSON
save/load and audio export are ported verbatim from the original app. Only the
UI shell changed: the Tkinter widget tree is replaced by an HTML/CSS/JS front
end (web/index.html) hosted in a native pywebview window, talking to the
UI-less `Api` class below over the JS<->Python bridge.
"""

import base64
import json
import os
import queue
import threading
import time
from datetime import timedelta

import numpy as np
import sounddevice as sd
import soundfile as sf
import webview

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.join(BASE_DIR, "web")

SAMPLE_RATE = 44100

DEBUG = os.environ.get("ROBIE_DEBUG") == "1"
_LOG_PATH = os.path.join(BASE_DIR, "_debug.log")


def _dbg(msg):
    if not DEBUG:
        return
    try:
        with open(_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%H:%M:%S')} {msg}\n")
    except Exception:
        pass


# The pywebview Window is kept at module scope, NOT as an attribute on the Api
# object. pywebview introspects/serializes the js_api object, and a reference to
# the native WinForms WebView2 control causes infinite-recursion serialization
# errors that break the JS<->Python bridge.
_window = None


def _resolve_wav(wav_file):
    """Resolve a command wav path robustly regardless of working directory."""
    if not wav_file:
        return None
    if os.path.isabs(wav_file) and os.path.exists(wav_file):
        return wav_file
    if os.path.exists(wav_file):
        return wav_file
    candidate = os.path.join(BASE_DIR, os.path.basename(wav_file))
    return candidate if os.path.exists(candidate) else None


class AudioCommand:
    """One block on the timeline. Identical to the original data model."""

    def __init__(self, name, wav_file, duration, position=0):
        self.name = name
        self.wav_file = wav_file
        self.duration = duration
        self.position = position
        self.audio_data = None
        self.sample_rate = None

    # ---- serialization for the front end -------------------------------
    def to_dict(self):
        d = {
            "name": self.name,
            "wav_file": self.wav_file,
            "duration": round(self.duration, 3),
            "position": round(self.position, 3),
            "isVoice": self.name == "Voice",
        }
        if self.name == "Voice" and self.audio_data is not None:
            d["waveform"] = _waveform_peaks(self.audio_data)
        return d


def _waveform_peaks(audio_data, bars=14):
    """Downsample audio into a small list of 0..1 peak heights for the
    faux-waveform drawn inside Voice blocks."""
    try:
        data = np.abs(np.asarray(audio_data, dtype=np.float32).flatten())
        if data.size == 0:
            return [0.3] * bars
        chunks = np.array_split(data, bars)
        peaks = np.array([float(c.max()) if c.size else 0.0 for c in chunks])
        m = peaks.max()
        if m > 0:
            peaks = peaks / m
        return [round(max(0.12, float(p)), 3) for p in peaks]
    except Exception:
        return [0.3] * bars


class Api:
    """All application logic, with no UI dependency. Methods are callable from
    JS as ``window.pywebview.api.<name>(...)``; they return JSON-serializable
    data the front end uses to redraw."""

    def __init__(self):
        # Command definitions (name -> wav file + nominal duration). Unchanged.
        self.command_defs = {
            "Light": ("wav5.wav", 1),
            "Bleep": ("wav2.wav", 1),
            "Forward": ("wav1.wav", 3),
            "Back": ("wav3.wav", 5),
            "Left": ("wav6.wav", 4),
            "Right": ("wav4.wav", 4),
            "SoundOn": ("wav7.wav", 1),
            "SoundOff": ("wav8.wav", 2),
        }

        # Timeline state
        self.commands = []
        self.selected_index = None

        # Recording state
        self.recording = False
        self.recording_queue = queue.Queue()
        self.volume_gain = 1.0
        self.current_db = -60.0
        self.stream = None

        # Playback state
        self.is_playing = False
        self.play_thread = None
        self.playhead_time = 0.0
        self.total_duration = 0.0

        self.status_text = "READY"

    def js_log(self, msg):
        """Called from the front end so JS-side milestones land in the log
        (only when ROBIE_DEBUG=1)."""
        _dbg(f"[js] {msg}")
        return True

    # ===================================================================
    # State helpers
    # ===================================================================
    def get_state(self):
        return {
            "ok": True,
            "commands": [c.to_dict() for c in self.commands],
            "selected": self.selected_index,
            "totalDuration": round(self.get_total_duration(), 3),
            "volumeGain": round(self.volume_gain, 2),
            "isRecording": self.recording,
            "isPlaying": self.is_playing,
            "status": self.status_text,
        }

    def get_runtime(self):
        """Lightweight, high-frequency poll target for live meters/playhead."""
        return {
            "db": round(float(self.current_db), 1),
            "playhead": round(float(self.playhead_time), 3),
            "totalDuration": round(self.get_total_duration(), 3),
            "isPlaying": self.is_playing,
            "isRecording": self.recording,
            "volumeGain": round(self.volume_gain, 2),
            "status": self.status_text,
        }

    def get_total_duration(self):
        if not self.commands:
            return 0.0
        last_cmd = max(self.commands, key=lambda c: c.position + c.duration)
        return last_cmd.position + last_cmd.duration + 2

    # ===================================================================
    # Timeline editing (smart spacing preserved from the original)
    # ===================================================================
    def _append_with_spacing(self, command):
        if self.commands:
            last_command = max(self.commands, key=lambda c: c.position + c.duration)
            # Only add a 2-second gap if the command type is different.
            if last_command.name == command.name:
                command.position = last_command.position + last_command.duration
            else:
                command.position = last_command.position + last_command.duration + 2
        else:
            command.position = 0
        self.commands.append(command)

    def add_command(self, cmd_name):
        _dbg(f"add_command({cmd_name})")
        if cmd_name not in self.command_defs:
            return self.get_state()
        wav_file, duration = self.command_defs[cmd_name]
        self._append_with_spacing(AudioCommand(cmd_name, wav_file, duration))
        self.status_text = f"+ {cmd_name.upper()}"
        return self.get_state()

    def add_rest(self, duration):
        try:
            duration = float(duration)
        except (TypeError, ValueError):
            return {**self.get_state(), "ok": False, "message": "Invalid duration"}
        if duration <= 0:
            return {**self.get_state(), "ok": False, "message": "Invalid duration"}
        self._append_with_spacing(AudioCommand("Rest", None, duration))
        self.status_text = "+ REST"
        return self.get_state()

    def select_command(self, index):
        if index is None or index < 0 or index >= len(self.commands):
            self.selected_index = None
        else:
            self.selected_index = int(index)
        return self.get_state()

    def move_command(self, index, new_position):
        """Drag-to-reposition. Keeps the list ordered by position afterward."""
        try:
            index = int(index)
            new_position = max(0.0, float(new_position))
        except (TypeError, ValueError):
            return self.get_state()
        if 0 <= index < len(self.commands):
            moved = self.commands[index]
            moved.position = new_position
            self.commands.sort(key=lambda c: c.position)
            # keep selection on the moved command
            self.selected_index = self.commands.index(moved)
        return self.get_state()

    def delete_selected(self):
        if self.selected_index is not None and 0 <= self.selected_index < len(self.commands):
            del self.commands[self.selected_index]
            self.selected_index = None
            self.status_text = "DELETED"
        return self.get_state()

    def delete_command(self, index):
        try:
            index = int(index)
        except (TypeError, ValueError):
            return self.get_state()
        if 0 <= index < len(self.commands):
            del self.commands[index]
            if self.selected_index == index:
                self.selected_index = None
            elif self.selected_index is not None and self.selected_index > index:
                self.selected_index -= 1
            self.status_text = "DELETED"
        return self.get_state()

    def clear_timeline(self):
        self.commands.clear()
        self.selected_index = None
        self.playhead_time = 0.0
        self.status_text = "CLEARED"
        return self.get_state()

    # ===================================================================
    # Volume + dB metering
    # ===================================================================
    def set_volume_gain(self, value):
        try:
            self.volume_gain = max(0.1, min(10.0, float(value)))
        except (TypeError, ValueError):
            pass
        return {"volumeGain": round(self.volume_gain, 2)}

    def calculate_db_level(self, audio_data):
        if len(audio_data) == 0:
            return -60.0
        rms = np.sqrt(np.mean(audio_data ** 2))
        if rms > 0:
            db = 20 * np.log10(rms)
            return float(max(-60.0, min(0.0, db)))
        return -60.0

    # ===================================================================
    # Recording
    # ===================================================================
    def toggle_recording(self):
        if not self.recording:
            return self.start_recording()
        return self.stop_recording()

    def start_recording(self):
        if self.recording:
            return self.get_state()
        self.recording = True
        self.recording_queue = queue.Queue()
        self.current_db = -60.0
        self.status_text = "RECORDING"

        def audio_callback(indata, frames, time_info, status):
            if self.recording:
                gained_audio = indata * self.volume_gain
                self.recording_queue.put(gained_audio.copy())
                self.current_db = self.calculate_db_level(gained_audio.flatten())

        try:
            self.stream = sd.InputStream(callback=audio_callback, channels=1,
                                         samplerate=SAMPLE_RATE)
            self.stream.start()
        except Exception as e:
            self.recording = False
            self.status_text = "MIC ERROR"
            return {**self.get_state(), "ok": False,
                    "message": f"Could not start recording: {e}"}
        return self.get_state()

    def stop_recording(self):
        if not self.recording:
            return self.get_state()
        self.recording = False
        try:
            self.stream.stop()
            self.stream.close()
        except Exception:
            pass
        self.current_db = -60.0

        # Drain the queue.
        chunks = []
        while not self.recording_queue.empty():
            chunks.append(self.recording_queue.get())

        if chunks:
            audio_data = np.concatenate(chunks)
            if audio_data.ndim > 1:
                audio_data = audio_data.flatten()
            duration = len(audio_data) / SAMPLE_RATE

            # Auto SoundOn -> Voice -> SoundOff wrap (unchanged behavior).
            self._append_with_spacing(AudioCommand("SoundOn", "wav7.wav", 1))
            voice_cmd = AudioCommand("Voice", None, duration)
            voice_cmd.audio_data = audio_data
            voice_cmd.sample_rate = SAMPLE_RATE
            self._append_with_spacing(voice_cmd)
            self._append_with_spacing(AudioCommand("SoundOff", "wav8.wav", 2))
            self.status_text = "VOICE SAVED"
        else:
            self.status_text = "READY"
        return self.get_state()

    # ===================================================================
    # Import existing audio file
    # ===================================================================
    def import_audio_file(self):
        result = _window.create_file_dialog(
            webview.OPEN_DIALOG, allow_multiple=False,
            file_types=("Audio files (*.wav;*.mp3;*.flac;*.ogg;*.m4a;*.aac)",
                        "All files (*.*)"))
        if not result:
            return self.get_state()
        filename = result[0] if isinstance(result, (list, tuple)) else result
        try:
            audio_data, sample_rate = sf.read(filename)
            if audio_data.ndim > 1:
                audio_data = np.mean(audio_data, axis=1)
            audio_data = audio_data * self.volume_gain
            if sample_rate != SAMPLE_RATE:
                import scipy.signal
                audio_data = scipy.signal.resample(
                    audio_data, int(len(audio_data) * SAMPLE_RATE / sample_rate))
                sample_rate = SAMPLE_RATE
            if audio_data.ndim > 1:
                audio_data = audio_data.flatten()
            duration = len(audio_data) / sample_rate

            self._append_with_spacing(AudioCommand("SoundOn", "wav7.wav", 1))
            voice_cmd = AudioCommand("Voice", None, duration)
            voice_cmd.audio_data = audio_data
            voice_cmd.sample_rate = sample_rate
            self._append_with_spacing(voice_cmd)
            self._append_with_spacing(AudioCommand("SoundOff", "wav8.wav", 2))

            base = os.path.basename(filename)
            self.status_text = "IMPORTED"
            return {**self.get_state(),
                    "message": f"Imported {base} · {duration:.2f}s · "
                               f"{self.volume_gain:.1f}x boost"}
        except Exception as e:
            return {**self.get_state(), "ok": False,
                    "message": f"Could not import audio: {e}"}

    # ===================================================================
    # Playback
    # ===================================================================
    def _build_buffer(self):
        sorted_commands = sorted(self.commands, key=lambda c: c.position)
        if not sorted_commands:
            return None
        total_duration = self.get_total_duration()
        total_samples = int(total_duration * SAMPLE_RATE)
        output_audio = np.zeros(total_samples)

        for cmd in sorted_commands:
            start_sample = int(cmd.position * SAMPLE_RATE)
            if cmd.name == "Rest":
                continue
            elif cmd.name == "Voice" and cmd.audio_data is not None:
                end_sample = start_sample + len(cmd.audio_data)
                if end_sample <= total_samples:
                    output_audio[start_sample:end_sample] = cmd.audio_data
            else:
                wav_path = _resolve_wav(cmd.wav_file)
                if wav_path:
                    audio_data, sr = sf.read(wav_path)
                    if audio_data.ndim > 1:
                        audio_data = np.mean(audio_data, axis=1)
                    if sr != SAMPLE_RATE:
                        audio_data = np.interp(
                            np.linspace(0, len(audio_data),
                                        int(len(audio_data) * SAMPLE_RATE / sr)),
                            np.arange(len(audio_data)), audio_data)
                    end_sample = start_sample + len(audio_data)
                    if end_sample <= total_samples:
                        seg = output_audio[start_sample:end_sample]
                        output_audio[start_sample:end_sample] = audio_data[:len(seg)]
        return output_audio

    def play(self):
        if self.is_playing:
            return self.get_state()
        if not self.commands:
            self.status_text = "NO COMMANDS"
            return self.get_state()
        self.is_playing = True
        self.status_text = "PLAYING"
        self.total_duration = self.get_total_duration()
        self.play_thread = threading.Thread(target=self._play_worker, daemon=True)
        self.play_thread.start()
        return self.get_state()

    def _play_worker(self):
        try:
            output_audio = self._build_buffer()
            if output_audio is None:
                return
            sd.play(output_audio, SAMPLE_RATE)
            start_time = time.perf_counter()
            while self.is_playing:
                stream = sd.get_stream()
                if stream is None or not stream.active:
                    break
                self.playhead_time = time.perf_counter() - start_time
                time.sleep(0.03)
            sd.wait()
        except Exception as e:
            self.status_text = f"PLAY ERROR"
            print("Playback error:", e)
        finally:
            self.is_playing = False
            self.playhead_time = 0.0
            if self.status_text == "PLAYING":
                self.status_text = "COMPLETE"

    def stop(self):
        self.is_playing = False
        try:
            sd.stop()
        except Exception:
            pass
        self.playhead_time = 0.0
        self.status_text = "STOPPED"
        return self.get_state()

    # ===================================================================
    # Save / Load / Export
    # ===================================================================
    def save_project(self):
        result = _window.create_file_dialog(
            webview.SAVE_DIALOG, save_filename="sequence.json",
            file_types=("JSON files (*.json)", "All files (*.*)"))
        if not result:
            return self.get_state()
        filename = result if isinstance(result, str) else result[0]
        if not filename.lower().endswith(".json"):
            filename += ".json"
        try:
            project_data = {"commands": []}
            for cmd in self.commands:
                cmd_data = {
                    "name": cmd.name,
                    "wav_file": cmd.wav_file,
                    "duration": cmd.duration,
                    "position": cmd.position,
                }
                if cmd.name == "Voice" and cmd.audio_data is not None:
                    audio_bytes = cmd.audio_data.astype(np.float32).tobytes()
                    cmd_data["audio_data"] = base64.b64encode(audio_bytes).decode()
                    cmd_data["sample_rate"] = cmd.sample_rate
                project_data["commands"].append(cmd_data)
            with open(filename, "w") as f:
                json.dump(project_data, f, indent=2)
            self.status_text = "SAVED"
            return {**self.get_state(),
                    "message": f"Saved {os.path.basename(filename)}"}
        except Exception as e:
            return {**self.get_state(), "ok": False, "message": f"Save failed: {e}"}

    def load_project(self):
        result = _window.create_file_dialog(
            webview.OPEN_DIALOG, allow_multiple=False,
            file_types=("JSON files (*.json)", "All files (*.*)"))
        if not result:
            return self.get_state()
        filename = result[0] if isinstance(result, (list, tuple)) else result
        try:
            with open(filename, "r") as f:
                project_data = json.load(f)
            self.commands.clear()
            self.selected_index = None
            for cmd_data in project_data["commands"]:
                cmd = AudioCommand(cmd_data["name"], cmd_data["wav_file"],
                                   cmd_data["duration"], cmd_data["position"])
                if cmd.name == "Voice" and "audio_data" in cmd_data:
                    audio_bytes = base64.b64decode(cmd_data["audio_data"])
                    cmd.audio_data = np.frombuffer(audio_bytes, dtype=np.float32)
                    cmd.sample_rate = cmd_data.get("sample_rate", SAMPLE_RATE)
                self.commands.append(cmd)
            self.commands.sort(key=lambda c: c.position)
            self.status_text = "LOADED"
            return {**self.get_state(),
                    "message": f"Loaded {os.path.basename(filename)}"}
        except Exception as e:
            return {**self.get_state(), "ok": False, "message": f"Load failed: {e}"}

    def export_audio(self):
        if not self.commands:
            return {**self.get_state(), "ok": False, "message": "No commands to export"}
        result = _window.create_file_dialog(
            webview.SAVE_DIALOG, save_filename="sequence.wav",
            file_types=("WAV files (*.wav)", "MP3 files (*.mp3)", "All files (*.*)"))
        if not result:
            return self.get_state()
        filename = result if isinstance(result, str) else result[0]
        try:
            output_audio = self._build_buffer()
            if output_audio is None:
                return {**self.get_state(), "ok": False, "message": "Nothing to export"}
            sf.write(filename, output_audio, SAMPLE_RATE)
            self.status_text = "EXPORTED"
            return {**self.get_state(),
                    "message": f"Exported {os.path.basename(filename)}"}
        except Exception as e:
            return {**self.get_state(), "ok": False, "message": f"Export failed: {e}"}


def main():
    global _window
    api = Api()
    _window = webview.create_window(
        "ROBIE SR. — Audio Command Sequencer",
        os.path.join(WEB_DIR, "index.html"),
        js_api=api,
        width=1280,
        height=1000,
        x=80,
        y=30,
        min_size=(1000, 720),
        background_color="#0e0b09",
    )

    # On some Windows/HiDPI setups pywebview's auto-placement parks the window
    # off-screen; nudge it onto the primary display once the GUI loop is up.
    def _place(window):
        try:
            window.move(80, 30)
        except Exception:
            pass

    webview.start(_place, _window)


if __name__ == "__main__":
    main()
