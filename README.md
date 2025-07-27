# Robot Audio Command Sequencer

A Python GUI application for creating custom audio programs for vintage robots that use audio cassette tapes for command input. Compatible with **Robie Sr.** and **OmniBot 2000 series** robots.

![Robot Audio Sequencer](https://img.shields.io/badge/Python-3.7+-blue.svg)
![License](https://img.shields.io/badge/License-MIT-green.svg)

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
pip install pygame numpy scipy sounddevice soundfile
```

### Installation
1. Clone this repository
2. Ensure robot command WAV files (wav1.wav - wav8.wav) are in the project directory
3. Run the application:
```bash
python robot-audio-sequencer.py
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

## Contributing

Contributions welcome! Please feel free to submit pull requests or open issues for bugs and feature requests.

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Acknowledgments

- Compatible with classic Tomy/RadioShack robot series
- Designed for vintage robot enthusiasts and collectors
- Built with Python and Tkinter for cross-platform compatibility