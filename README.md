# Robot Audio Command Sequencer

A Python GUI application for creating custom audio programs for vintage robots that use audio cassette tapes for command input. Compatible with **Robie Sr.** and **OmniBot 2000 series** robots.

> **New deluxe UI (pywebview).** The app has a redesigned front end. Run it with `python robie_sequencer.py`. 
> The original Tkinter version (`robot-audio-sequencer.py`) is unchanged and still works. **The audio engine,
> data model, smart spacing, recording, save/load and export are identical** — only the shell changed.

![frontend](screenshot.PNG) 

## Features

- **Visual Timeline Editor** - Drag-and-drop command sequencing with unlimited scrolling
- **8 Robot Commands** - Forward, Back, Left, Right, Light, Bleep, SoundOn, SoundOff
- **Voice Recording** - Real-time microphone recording with volume boost (0.1x to 10x)
- **Audio Import** - Support for WAV, MP3, FLAC, OGG, M4A, AAC files
- **Real-time Level Meter** - Visual feedback for optimal recording levels
- **Smart Command Spacing** - Automatic gaps only between different command types
- **Project Save/Load** - JSON-based project files for session management
- **Audio Export** - MP3/WAV export for cassette recording


## Quick Start

### Prerequisites
```bash
# Deluxe pywebview UI (recommended)
pip install -r requirements.txt
#   ↳ pywebview numpy scipy sounddevice soundfile

# Original Tkinter UI also needs pygame:
pip install pygame
```

On Windows the deluxe UI renders through the Edge **WebView2** runtime, which ships
with Windows 10/11 (installed automatically with Edge). The three console fonts
(Baloo 2, Saira Condensed, VT323) are bundled under `web/fonts/`, so the app works
fully offline.

### Installation
1. Clone this repository
2. Ensure robot command WAV files (wav1.wav - wav8.wav) are in the project directory
3. Run the application:
```bash
python robie_sequencer.py        # deluxe console UI
# or
python robot-audio-sequencer.py  # original Tkinter UI
```

### Project layout (pywebview edition)
```
robie_sequencer.py     # native window + UI-less Api backend (audio/threading/export)
web/
  index.html           # the console UI
  styles.css           # design tokens (cream chassis, CRT, keys, VU meter)
  app.js               # timeline rendering + control wiring + live meters
  fonts/               # bundled Baloo 2 / Saira Condensed / VT323 (woff2)
```

## Robot Compatibility

This software generates audio commands for:
- **Robie Sr.** robots
- **OmniBot 2000 series** robots  
- Other vintage robots using audio cassette command systems

## Usage

1. **Add Commands** - Click command buttons to add to timeline
2. **Record Voice** - Use built-in recording with volume boost control  
3. **Import Audio** - Add existing audio files as voice commands
4. **Arrange Timeline** - Drag commands to reposition, zoom for detail
5. **Export Program** - Save as audio file for cassette recording

## Command Reference

| Command | Duration | Function |
|---------|----------|----------|
| Forward | 3.4s | Move forward |
| Back | 5.1s | Move backward |
| Left | 4.2s | Turn left |
| Right | 4.5s | Turn right |
| Light | 0.5s | Activate lights |
| Bleep | 0.5s | Make beep sound |
| SoundOn | 0.4s | Enable audio system |
| SoundOff | 3.0s | Disable audio system |

## Documentation

See [USER_GUIDE.md](USER_GUIDE.md) for complete documentation including:
- Detailed interface guide
- Programming techniques  
- Cassette recording process
- Troubleshooting tips


## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Acknowledgments

- Compatible with classic Tomy/RadioShack robot series
- Designed for vintage robot enthusiasts and collectors
- Built with Python; deluxe UI uses pywebview (HTML/CSS/JS), original UI uses Tkinter