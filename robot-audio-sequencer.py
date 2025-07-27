import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import pygame
import numpy as np
from scipy.io import wavfile
import sounddevice as sd
import soundfile as sf
import json
import os
from datetime import timedelta
import threading
import queue

class AudioCommand:
    def __init__(self, name, wav_file, duration, position=0):
        self.name = name
        self.wav_file = wav_file
        self.duration = duration
        self.position = position
        self.audio_data = None
        self.sample_rate = None
        
    def load_audio(self):
        if self.wav_file and os.path.exists(self.wav_file):
            self.audio_data, self.sample_rate = sf.read(self.wav_file)
            
class Timeline(tk.Canvas):
    def __init__(self, parent, width=800, height=150):
        super().__init__(parent, width=width, height=height, bg='#2b2b2b')
        self.width = width
        self.height = height
        self.zoom_level = 10  # pixels per second
        self.commands = []
        self.selected_command = None
        self.drag_data = {"x": 0, "item": None}
        self.playhead_pos = 0
        self.playhead_line = None
        
        # Timeline setup
        self.timeline_y = 50
        self.command_height = 40
        self.min_timeline_width = width  # Minimum timeline width
        
        # Bind events
        self.bind("<Button-1>", self.on_click)
        self.bind("<B1-Motion>", self.on_drag)
        self.bind("<ButtonRelease-1>", self.on_release)
        self.bind("<MouseWheel>", self.on_zoom)
        
        self.draw_timeline()
        
    def draw_timeline(self):
        self.delete("timeline")
        
        # Calculate required timeline width based on content
        content_width = self.min_timeline_width
        if self.commands:
            max_end_time = max(cmd.position + cmd.duration for cmd in self.commands)
            content_width = max(self.min_timeline_width, (max_end_time + 10) * self.zoom_level)
        
        # Update scroll region
        self.configure(scrollregion=(0, 0, content_width, self.height))
        
        # Draw time ruler
        total_seconds = int(content_width // self.zoom_level) + 1
        for i in range(0, total_seconds + 1):
            x = i * self.zoom_level
            if i % 5 == 0:
                self.create_line(x, 20, x, 40, fill='white', tags="timeline")
                time_str = str(timedelta(seconds=i))[2:7]  # MM:SS format
                self.create_text(x, 10, text=time_str, fill='white', 
                               font=('Arial', 8), tags="timeline")
            else:
                self.create_line(x, 30, x, 40, fill='gray', tags="timeline")
                
        # Draw main timeline line
        self.create_line(0, self.timeline_y, content_width, self.timeline_y, 
                        fill='white', width=2, tags="timeline")
        
    def add_command(self, command):
        # Find the next available position
        if self.commands:
            last_command = max(self.commands, key=lambda c: c.position + c.duration)
            # Only add 2-second gap if the command type is different
            if last_command.name == command.name:
                command.position = last_command.position + last_command.duration
            else:
                command.position = last_command.position + last_command.duration + 2
        else:
            command.position = 0
            
        self.commands.append(command)
        self.draw_command(command)
        # Redraw timeline to update scroll region
        self.draw_timeline()
        
    def draw_command(self, command):
        x1 = command.position * self.zoom_level
        x2 = (command.position + command.duration) * self.zoom_level
        y1 = self.timeline_y - self.command_height // 2
        y2 = self.timeline_y + self.command_height // 2
        
        # Choose color based on command type
        colors = {
            'Forward': '#4CAF50', 'Back': '#F44336', 'Left': '#FF9800', 
            'Right': '#2196F3', 'Light': '#FFEB3B', 'Bleep': '#9C27B0',
            'SoundOn': '#00BCD4', 'SoundOff': '#00BCD4', 'Voice': '#E91E63',
            'Rest': '#757575'
        }
        color = colors.get(command.name, '#666666')
        
        # Create command rectangle
        rect_id = self.create_rectangle(x1, y1, x2, y2, fill=color, 
                                       outline='white', width=2, 
                                       tags=f"command_{id(command)}")
        
        # Add command text
        text_id = self.create_text((x1 + x2) // 2, self.timeline_y, 
                                  text=command.name, fill='white', 
                                  font=('Arial', 10, 'bold'),
                                  tags=f"command_{id(command)}")
        
        # Store references
        command.rect_id = rect_id
        command.text_id = text_id
        
    def on_click(self, event):
        # Find clicked command
        item = self.find_closest(event.x, event.y)[0]
        tags = self.gettags(item)
        
        for tag in tags:
            if tag.startswith("command_"):
                # Find the command object
                for cmd in self.commands:
                    if f"command_{id(cmd)}" in tags:
                        self.selected_command = cmd
                        self.drag_data["x"] = event.x
                        self.drag_data["item"] = cmd
                        break
                return
                
    def on_drag(self, event):
        if self.drag_data["item"]:
            dx = event.x - self.drag_data["x"]
            self.move(f"command_{id(self.drag_data['item'])}", dx, 0)
            self.drag_data["x"] = event.x
            
    def on_release(self, event):
        if self.drag_data["item"]:
            # Update command position
            cmd = self.drag_data["item"]
            bbox = self.bbox(f"command_{id(cmd)}")
            if bbox:
                new_position = bbox[0] / self.zoom_level
                cmd.position = max(0, new_position)
                
            self.drag_data["item"] = None
            self.redraw_all_commands()
            
    def on_zoom(self, event):
        # Zoom in/out
        if event.delta > 0:
            self.zoom_level = min(50, self.zoom_level + 2)
        else:
            self.zoom_level = max(5, self.zoom_level - 2)
            
        self.draw_timeline()
        self.redraw_all_commands()
        
    def redraw_all_commands(self):
        # Sort commands by position
        self.commands.sort(key=lambda c: c.position)
        
        # Clear and redraw
        for cmd in self.commands:
            self.delete(f"command_{id(cmd)}")
            self.draw_command(cmd)
            
    def update_playhead(self, position):
        if self.playhead_line:
            self.delete(self.playhead_line)
            
        x = position * self.zoom_level
        self.playhead_line = self.create_line(x, 0, x, self.height, 
                                             fill='red', width=2)
        
        # Auto-scroll to keep playhead visible
        try:
            visible_left = self.canvasx(0)
            visible_right = self.canvasx(self.winfo_width())
            scroll_region = self.cget("scrollregion").split()
            
            if x < visible_left or x > visible_right:
                # Center the playhead in the visible area
                if len(scroll_region) >= 3 and float(scroll_region[2]) > 0:
                    scroll_fraction = max(0, min(1, (x - self.winfo_width() / 2) / float(scroll_region[2])))
                    self.xview_moveto(scroll_fraction)
        except:
            pass  # Ignore scrolling errors
        
    def get_total_duration(self):
        if not self.commands:
            return 0
        last_cmd = max(self.commands, key=lambda c: c.position + c.duration)
        return last_cmd.position + last_cmd.duration + 2

class RobotAudioSequencer:
    def __init__(self, root):
        self.root = root
        self.root.title("Robot Audio Command Sequencer")
        self.root.geometry("1000x600")
        
        # Initialize pygame mixer
        pygame.mixer.init()
        
        # Command definitions
        self.command_defs = {
            'Light': ('wav5.wav', 1),
            'Bleep': ('wav2.wav', 1),
            'Forward': ('wav1.wav', 3),
            'Back': ('wav3.wav', 5),
            'Left': ('wav6.wav', 4),
            'Right': ('wav4.wav', 4),
            'SoundOn': ('wav7.wav', 1),
            'SoundOff': ('wav8.wav', 2)
        }
        
        # Audio recording setup
        self.recording = False
        self.recorded_audio = []
        self.recording_queue = queue.Queue()
        self.volume_gain = 1.0  # Default volume multiplier
        self.current_db = -60   # Current decibel level
        
        # Playback control
        self.is_playing = False
        self.play_thread = None
        
        self.setup_ui()
        
    def setup_ui(self):
        # Main container
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Command buttons frame
        cmd_frame = ttk.LabelFrame(main_frame, text="Commands", padding="10")
        cmd_frame.grid(row=0, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=5)
        
        # Create command buttons
        col = 0
        for cmd_name in self.command_defs:
            btn = ttk.Button(cmd_frame, text=cmd_name, 
                           command=lambda n=cmd_name: self.add_command(n))
            btn.grid(row=0, column=col, padx=5)
            col += 1
            
        # Special commands
        ttk.Button(cmd_frame, text="Rest (Silent)", 
                  command=self.add_rest).grid(row=0, column=col, padx=5)
        col += 1
        ttk.Button(cmd_frame, text="Record Voice", 
                  command=self.toggle_recording).grid(row=0, column=col, padx=5)
        
        # Voice recording controls (moved to bottom)
        voice_frame = ttk.LabelFrame(main_frame, text="Voice Recording", padding="10")
        voice_frame.grid(row=4, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=5)
        
        # Volume gain control
        ttk.Label(voice_frame, text="Volume Boost:").grid(row=0, column=0, padx=5)
        self.volume_var = tk.DoubleVar(value=1.0)
        volume_scale = ttk.Scale(voice_frame, from_=0.1, to=10.0, variable=self.volume_var, 
                                orient=tk.HORIZONTAL, length=100)
        volume_scale.grid(row=0, column=1, padx=5)
        volume_scale.bind("<Motion>", self.update_volume_gain)
        
        self.volume_label = ttk.Label(voice_frame, text="1.0x")
        self.volume_label.grid(row=0, column=2, padx=5)
        
        # Decibel meter
        ttk.Label(voice_frame, text="Level:").grid(row=1, column=0, padx=5)
        self.db_canvas = tk.Canvas(voice_frame, width=120, height=20, bg='black')
        self.db_canvas.grid(row=1, column=1, columnspan=2, padx=5, pady=5)
        self.update_db_meter(-60)  # Initialize meter
        
        # Import audio file button
        ttk.Button(voice_frame, text="Import Audio File", 
                  command=self.import_audio_file).grid(row=2, column=0, columnspan=3, pady=5)
        
        # Timeline frame
        timeline_frame = ttk.LabelFrame(main_frame, text="Timeline", padding="10")
        timeline_frame.grid(row=1, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=5)
        
        # Create scrollable timeline container
        timeline_container = ttk.Frame(timeline_frame)
        timeline_container.pack(fill=tk.BOTH, expand=True)
        
        self.timeline = Timeline(timeline_container)
        
        # Add horizontal scrollbar
        h_scrollbar = ttk.Scrollbar(timeline_container, orient=tk.HORIZONTAL, command=self.timeline.xview)
        h_scrollbar.pack(side=tk.BOTTOM, fill=tk.X)
        
        self.timeline.configure(xscrollcommand=h_scrollbar.set)
        self.timeline.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        
        # Timeline controls
        timeline_controls = ttk.Frame(timeline_frame)
        timeline_controls.pack(fill=tk.X, pady=5)
        
        ttk.Button(timeline_controls, text="Clear All", 
                  command=self.clear_timeline).pack(side=tk.LEFT, padx=5)
        ttk.Button(timeline_controls, text="Delete Selected", 
                  command=self.delete_selected).pack(side=tk.LEFT, padx=5)
        
        # Playback controls
        playback_frame = ttk.LabelFrame(main_frame, text="Playback", padding="10")
        playback_frame.grid(row=2, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=5)
        
        ttk.Button(playback_frame, text="▶ Play", 
                  command=self.play_sequence).grid(row=0, column=0, padx=5)
        ttk.Button(playback_frame, text="⏹ Stop", 
                  command=self.stop_playback).grid(row=0, column=1, padx=5)
        
        self.status_label = ttk.Label(playback_frame, text="Ready")
        self.status_label.grid(row=0, column=2, padx=20)
        
        # File operations
        file_frame = ttk.LabelFrame(main_frame, text="File Operations", padding="10")
        file_frame.grid(row=3, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=5)
        
        ttk.Button(file_frame, text="Save Project", 
                  command=self.save_project).grid(row=0, column=0, padx=5)
        ttk.Button(file_frame, text="Load Project", 
                  command=self.load_project).grid(row=0, column=1, padx=5)
        ttk.Button(file_frame, text="Export to MP3", 
                  command=self.export_mp3).grid(row=0, column=2, padx=5)
    
    def update_volume_gain(self, event=None):
        """Update the volume gain multiplier from slider"""
        self.volume_gain = self.volume_var.get()
        self.volume_label.config(text=f"{self.volume_gain:.1f}x")
        
    def update_db_meter(self, db_level):
        """Update the decibel meter display"""
        self.db_canvas.delete("all")
        
        # Draw meter background
        self.db_canvas.create_rectangle(2, 2, 118, 18, outline='gray', fill='#1a1a1a')
        
        # Calculate meter position (-60dB to 0dB range)
        db_normalized = max(0, min(1, (db_level + 60) / 60))
        meter_width = int(db_normalized * 114)
        
        # Color coding: green -> yellow -> red
        if db_level < -20:
            color = '#00ff00'  # Green
        elif db_level < -6:
            color = '#ffff00'  # Yellow
        else:
            color = '#ff0000'  # Red
            
        if meter_width > 0:
            self.db_canvas.create_rectangle(2, 2, 2 + meter_width, 18, 
                                          outline=color, fill=color)
        
        # Add dB text
        db_text = f"{db_level:.1f}dB" if db_level > -60 else "Silent"
        self.db_canvas.create_text(60, 10, text=db_text, fill='white', 
                                  font=('Arial', 8))
    
    def calculate_db_level(self, audio_data):
        """Calculate RMS dB level from audio data"""
        if len(audio_data) == 0:
            return -60
        
        # Calculate RMS
        rms = np.sqrt(np.mean(audio_data**2))
        
        # Convert to dB (with safety check for zero)
        if rms > 0:
            db = 20 * np.log10(rms)
            return max(-60, min(0, db))
        else:
            return -60
        
    def add_command(self, cmd_name):
        wav_file, duration = self.command_defs[cmd_name]
        cmd = AudioCommand(cmd_name, wav_file, duration)
        self.timeline.add_command(cmd)
        
    def add_rest(self):
        # Ask for duration
        dialog = tk.Toplevel(self.root)
        dialog.title("Rest Duration")
        dialog.geometry("300x100")
        
        ttk.Label(dialog, text="Rest duration (seconds):").pack(pady=10)
        duration_var = tk.StringVar(value="3")
        entry = ttk.Entry(dialog, textvariable=duration_var)
        entry.pack(pady=5)
        
        def ok():
            try:
                duration = float(duration_var.get())
                cmd = AudioCommand("Rest", None, duration)
                self.timeline.add_command(cmd)
                dialog.destroy()
            except ValueError:
                messagebox.showerror("Error", "Invalid duration")
                
        ttk.Button(dialog, text="OK", command=ok).pack(pady=10)
        
    def toggle_recording(self):
        if not self.recording:
            self.start_recording()
        else:
            self.stop_recording()
            
    def start_recording(self):
        self.recording = True
        self.recorded_audio = []
        self.status_label.config(text="Recording voice...")
        
        def audio_callback(indata, frames, time, status):
            if self.recording:
                # Apply volume gain to input
                gained_audio = indata * self.volume_gain
                self.recording_queue.put(gained_audio.copy())
                
                # Update decibel meter in real-time
                db_level = self.calculate_db_level(gained_audio.flatten())
                self.current_db = db_level
                # Schedule UI update on main thread
                self.root.after_idle(lambda: self.update_db_meter(db_level))
                
        self.stream = sd.InputStream(callback=audio_callback, channels=1, 
                                    samplerate=44100)
        self.stream.start()
        
    def stop_recording(self):
        if self.recording:
            self.recording = False
            self.stream.stop()
            self.stream.close()
            
            # Process recorded audio
            audio_data = []
            while not self.recording_queue.empty():
                audio_data.append(self.recording_queue.get())
                
            if audio_data:
                audio_data = np.concatenate(audio_data)
                
                # Flatten to 1D array if needed (remove extra dimensions)
                if len(audio_data.shape) > 1:
                    audio_data = audio_data.flatten()
                
                duration = len(audio_data) / 44100
                
                # Add voice command with SoundOn/SoundOff
                self.timeline.add_command(AudioCommand("SoundOn", "wav7.wav", 1))
                
                voice_cmd = AudioCommand("Voice", None, duration)
                voice_cmd.audio_data = audio_data
                voice_cmd.sample_rate = 44100
                self.timeline.add_command(voice_cmd)
                
                self.timeline.add_command(AudioCommand("SoundOff", "wav8.wav", 2))
                
            self.status_label.config(text="Recording complete")
    
    def import_audio_file(self):
        """Import an existing audio file and add it as a voice command"""
        filename = filedialog.askopenfilename(
            title="Select Audio File",
            filetypes=[
                ("Audio files", "*.wav *.mp3 *.flac *.ogg *.m4a *.aac"),
                ("WAV files", "*.wav"),
                ("MP3 files", "*.mp3"),
                ("FLAC files", "*.flac"),
                ("OGG files", "*.ogg"),
                ("All files", "*.*")
            ]
        )
        
        if filename:
            try:
                # Load the audio file
                audio_data, sample_rate = sf.read(filename)
                
                # Convert stereo to mono if needed
                if len(audio_data.shape) > 1:
                    audio_data = np.mean(audio_data, axis=1)
                
                # Apply volume gain
                audio_data = audio_data * self.volume_gain
                
                # Resample to 44.1kHz if needed
                if sample_rate != 44100:
                    import scipy.signal
                    audio_data = scipy.signal.resample(
                        audio_data, int(len(audio_data) * 44100 / sample_rate)
                    )
                    sample_rate = 44100
                
                # Ensure it's a 1D array
                if len(audio_data.shape) > 1:
                    audio_data = audio_data.flatten()
                
                duration = len(audio_data) / sample_rate
                
                # Add voice command with SoundOn/SoundOff wrapper
                self.timeline.add_command(AudioCommand("SoundOn", "wav7.wav", 1))
                
                voice_cmd = AudioCommand("Voice", None, duration)
                voice_cmd.audio_data = audio_data
                voice_cmd.sample_rate = sample_rate
                self.timeline.add_command(voice_cmd)
                
                self.timeline.add_command(AudioCommand("SoundOff", "wav8.wav", 2))
                
                # Show success message with file info
                import os
                filename_only = os.path.basename(filename)
                messagebox.showinfo("Success", 
                    f"Imported audio file: {filename_only}\n"
                    f"Duration: {duration:.2f} seconds\n"
                    f"Volume boost: {self.volume_gain:.1f}x applied")
                
                self.status_label.config(text=f"Imported: {filename_only}")
                
            except Exception as e:
                messagebox.showerror("Import Error", 
                    f"Could not import audio file:\n{str(e)}\n\n"
                    f"Supported formats: WAV, MP3, FLAC, OGG, M4A, AAC")
            
    def delete_selected(self):
        if self.timeline.selected_command:
            self.timeline.commands.remove(self.timeline.selected_command)
            self.timeline.delete(f"command_{id(self.timeline.selected_command)}")
            self.timeline.selected_command = None
            self.timeline.redraw_all_commands()
            
    def clear_timeline(self):
        if messagebox.askyesno("Clear Timeline", "Remove all commands?"):
            self.timeline.commands.clear()
            self.timeline.delete("all")
            self.timeline.draw_timeline()
            
    def play_sequence(self):
        if self.is_playing:
            return
            
        self.is_playing = True
        self.play_thread = threading.Thread(target=self._play_worker)
        self.play_thread.start()
        
    def _play_worker(self):
        try:
            # Sort commands by position
            sorted_commands = sorted(self.timeline.commands, key=lambda c: c.position)
            
            if not sorted_commands:
                self.status_label.config(text="No commands to play")
                return
                
            # Generate complete audio
            total_duration = self.timeline.get_total_duration()
            sample_rate = 44100
            total_samples = int(total_duration * sample_rate)
            output_audio = np.zeros(total_samples)
            
            for cmd in sorted_commands:
                start_sample = int(cmd.position * sample_rate)
                
                if cmd.name == "Rest":
                    # Silent section - already zeros
                    continue
                elif cmd.name == "Voice" and cmd.audio_data is not None:
                    # Insert recorded voice
                    end_sample = start_sample + len(cmd.audio_data)
                    if end_sample <= total_samples:
                        output_audio[start_sample:end_sample] = cmd.audio_data
                else:
                    # Load and insert wav file
                    if cmd.wav_file and os.path.exists(cmd.wav_file):
                        audio_data, sr = sf.read(cmd.wav_file)
                        
                        # Convert stereo to mono if needed
                        if len(audio_data.shape) > 1:
                            audio_data = np.mean(audio_data, axis=1)
                            
                        if sr != sample_rate:
                            # Resample if needed
                            audio_data = np.interp(
                                np.linspace(0, len(audio_data), int(len(audio_data) * sample_rate / sr)),
                                np.arange(len(audio_data)),
                                audio_data
                            )
                        end_sample = start_sample + len(audio_data)
                        if end_sample <= total_samples:
                            output_audio[start_sample:end_sample] = audio_data[:len(output_audio[start_sample:end_sample])]
                            
                # Add 2-second gap after command (silence already in zeros)
                
            # Play the audio
            sd.play(output_audio, sample_rate)
            
            # Update playhead during playback
            start_time = pygame.time.get_ticks()
            while sd.get_stream().active and self.is_playing:
                elapsed = (pygame.time.get_ticks() - start_time) / 1000
                self.timeline.update_playhead(elapsed)
                pygame.time.wait(50)
                
            sd.wait()
            
        except Exception as e:
            messagebox.showerror("Playback Error", str(e))
        finally:
            self.is_playing = False
            self.timeline.update_playhead(0)
            self.status_label.config(text="Playback complete")
            
    def stop_playback(self):
        self.is_playing = False
        sd.stop()
        self.timeline.update_playhead(0)
        self.status_label.config(text="Stopped")
        
    def save_project(self):
        filename = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        
        if filename:
            project_data = {
                'commands': []
            }
            
            for cmd in self.timeline.commands:
                cmd_data = {
                    'name': cmd.name,
                    'wav_file': cmd.wav_file,
                    'duration': cmd.duration,
                    'position': cmd.position
                }
                
                # Save voice data as base64
                if cmd.name == "Voice" and cmd.audio_data is not None:
                    import base64
                    audio_bytes = cmd.audio_data.astype(np.float32).tobytes()
                    cmd_data['audio_data'] = base64.b64encode(audio_bytes).decode()
                    cmd_data['sample_rate'] = cmd.sample_rate
                    
                project_data['commands'].append(cmd_data)
                
            with open(filename, 'w') as f:
                json.dump(project_data, f, indent=2)
                
            messagebox.showinfo("Success", "Project saved successfully")
            
    def load_project(self):
        filename = filedialog.askopenfilename(
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        
        if filename:
            try:
                with open(filename, 'r') as f:
                    project_data = json.load(f)
                    
                self.clear_timeline()
                
                for cmd_data in project_data['commands']:
                    cmd = AudioCommand(
                        cmd_data['name'],
                        cmd_data['wav_file'],
                        cmd_data['duration'],
                        cmd_data['position']
                    )
                    
                    # Load voice data
                    if cmd.name == "Voice" and 'audio_data' in cmd_data:
                        import base64
                        audio_bytes = base64.b64decode(cmd_data['audio_data'])
                        cmd.audio_data = np.frombuffer(audio_bytes, dtype=np.float32)
                        cmd.sample_rate = cmd_data['sample_rate']
                        
                    self.timeline.commands.append(cmd)
                    
                self.timeline.redraw_all_commands()
                messagebox.showinfo("Success", "Project loaded successfully")
                
            except Exception as e:
                messagebox.showerror("Load Error", str(e))
                
    def export_mp3(self):
        filename = filedialog.asksaveasfilename(
            defaultextension=".mp3",
            filetypes=[("MP3 files", "*.mp3"), ("WAV files", "*.wav")]
        )
        
        if filename:
            try:
                # Generate complete audio (same as play)
                sorted_commands = sorted(self.timeline.commands, key=lambda c: c.position)
                
                if not sorted_commands:
                    messagebox.showwarning("Warning", "No commands to export")
                    return
                    
                total_duration = self.timeline.get_total_duration()
                sample_rate = 44100
                total_samples = int(total_duration * sample_rate)
                output_audio = np.zeros(total_samples)
                
                for cmd in sorted_commands:
                    start_sample = int(cmd.position * sample_rate)
                    
                    if cmd.name == "Rest":
                        continue
                    elif cmd.name == "Voice" and cmd.audio_data is not None:
                        end_sample = start_sample + len(cmd.audio_data)
                        if end_sample <= total_samples:
                            output_audio[start_sample:end_sample] = cmd.audio_data
                    else:
                        if cmd.wav_file and os.path.exists(cmd.wav_file):
                            audio_data, sr = sf.read(cmd.wav_file)
                            
                            # Convert stereo to mono if needed
                            if len(audio_data.shape) > 1:
                                audio_data = np.mean(audio_data, axis=1)
                                
                            if sr != sample_rate:
                                audio_data = np.interp(
                                    np.linspace(0, len(audio_data), int(len(audio_data) * sample_rate / sr)),
                                    np.arange(len(audio_data)),
                                    audio_data
                                )
                            end_sample = start_sample + len(audio_data)
                            if end_sample <= total_samples:
                                output_audio[start_sample:end_sample] = audio_data[:len(output_audio[start_sample:end_sample])]
                                
                # Save audio file
                sf.write(filename, output_audio, sample_rate)
                messagebox.showinfo("Success", f"Audio exported to {filename}")
                
            except Exception as e:
                messagebox.showerror("Export Error", str(e))

if __name__ == "__main__":
    root = tk.Tk()
    app = RobotAudioSequencer(root)
    root.mainloop()