# Robot Audio Command Sequencer - User Guide

## Overview
The Robot Audio Command Sequencer is a powerful tool for creating custom audio programs for vintage robots that use audio cassette tapes for command input. This software is compatible with **Robie Sr.** and **OmniBot 2000 series** robots, allowing you to create sophisticated movement sequences, lighting effects, and voice recordings.

## Getting Started

### System Requirements
- Python 3.7 or higher
- Required packages: pygame, numpy, scipy, sounddevice, soundfile
- Microphone (for voice recordings)
- Audio output device
- Cassette recorder (for final robot programming)

### Installation
1. Ensure all required Python packages are installed:
   ```bash
   pip install pygame numpy scipy sounddevice soundfile
   ```
2. Place the 8 robot command WAV files (wav1.wav through wav8.wav) in the same directory as the program
3. Run: `python robot-audio-sequencer.py`

## Robot Commands

### Basic Movement Commands
- **Forward** (3.4s) - Robot moves forward
- **Back** (5.1s) - Robot moves backward  
- **Left** (4.2s) - Robot turns left
- **Right** (4.5s) - Robot turns right

### Special Commands
- **Light** (0.5s) - Activates robot's lights
- **Bleep** (0.5s) - Robot makes a beep sound
- **SoundOn** (0.4s) - Enables robot's audio system
- **SoundOff** (3.0s) - Disables robot's audio system

### Custom Commands
- **Rest (Silent)** - Creates a pause of specified duration
- **Voice Recording** - Records and integrates your voice with automatic SoundOn/SoundOff wrapping
- **Import Audio File** - Adds existing audio files (WAV, MP3, FLAC, OGG, M4A, AAC)

## Using the Interface

### 1. Command Buttons
Click any command button to add it to your timeline. Commands are automatically positioned after the previous command.

**Smart Spacing:**
- Identical consecutive commands (e.g., Right → Right) have no gap between them
- Different command types have a 2-second separation for robot processing

### 2. Timeline
The timeline shows your complete command sequence with color-coded blocks:
- **Green**: Forward movement
- **Red**: Back movement  
- **Orange**: Left/Right turns
- **Yellow**: Light command
- **Purple**: Bleep sound
- **Cyan**: SoundOn/SoundOff
- **Pink**: Voice recordings
- **Gray**: Rest periods

**Timeline Features:**
- **Drag and Drop**: Click and drag commands to reposition them
- **Mouse Wheel**: Zoom in/out for detailed editing
- **Horizontal Scrolling**: Navigate through long sequences using the scrollbar
- **Auto-scroll**: Timeline automatically follows the red playhead during playback

### 3. Voice Recording Controls

#### Volume Boost (0.1x to 10.0x)
- Amplifies microphone input for better recording levels
- Adjust before or during recording
- Applied to both live recordings and imported audio files

#### Real-time Level Meter
- **Green**: Good recording levels (-60dB to -20dB)
- **Yellow**: Loud levels (-20dB to -6dB) 
- **Red**: Very loud - risk of clipping (-6dB to 0dB)
- Aim for green/yellow levels for best quality

#### Recording Process
1. Set desired volume boost level
2. Click "Record Voice" to start
3. Speak into microphone while monitoring the level meter
4. Click "Record Voice" again to stop
5. System automatically adds: SoundOn → Your Voice → SoundOff

#### Import Audio Files
1. Set volume boost level
2. Click "Import Audio File"
3. Select supported audio file (WAV, MP3, FLAC, OGG, M4A, AAC)
4. File is automatically processed and added with SoundOn/SoundOff wrapper

### 4. Playback Controls
- **▶ Play**: Start sequence playback with visual playhead
- **⏹ Stop**: Stop playback and reset playhead
- **Status Display**: Shows current operation status

### 5. Timeline Management
- **Clear All**: Remove all commands (with confirmation)
- **Delete Selected**: Remove the currently selected command
- **Selection**: Click any command block to select it

### 6. File Operations
- **Save Project**: Export timeline as JSON file for later editing
- **Load Project**: Import previously saved project
- **Export to MP3**: Create final audio file for cassette recording

## Creating Robot Programs

### Basic Sequence Example
1. Click "Forward" → "Right" → "Forward" → "Light" → "Bleep"
2. Add a voice recording: "Hello, I am your robot!"
3. Click "Play" to test your sequence
4. Export to MP3 when satisfied

### Advanced Programming Tips

#### Movement Patterns
- Use consecutive identical commands for extended actions (no gaps)
- Add Rest periods for dramatic pauses
- Combine turns with forward movement for complex navigation

#### Voice Integration
- Always use SoundOn before voice/audio content
- Monitor recording levels to avoid distortion
- Import pre-recorded messages for consistent quality
- Use SoundOff to return to normal robot operation

#### Timing Considerations
- Account for robot mechanical response time
- Test sequences before final cassette recording
- Use Rest commands to synchronize with physical actions

## Cassette Recording Process

### Preparation
1. Create and test your complete sequence in the software
2. Export to MP3 or WAV format
3. Ensure good audio quality with no clipping

### Recording to Cassette
1. Use a high-quality cassette recorder
2. Set recording levels appropriately (not too loud)
3. Record your exported audio file to cassette
4. Test the cassette with your robot before final use

### Robot Compatibility
This software generates audio commands compatible with:
- **Robie Sr.** robots
- **OmniBot 2000 series** robots
- Other vintage robots using similar audio cassette command systems

## Troubleshooting

### Audio Issues
- **No sound during playback**: Check system audio settings
- **Distorted recordings**: Reduce volume boost, aim for green/yellow meter levels
- **Commands not working on robot**: Verify WAV files are correct robot commands

### Performance Issues
- **Slow timeline**: Reduce zoom level for better performance with long sequences
- **Memory usage**: Close and restart application for very long sessions

### File Issues
- **Cannot import audio**: Ensure file format is supported (WAV, MP3, FLAC, OGG, M4A, AAC)
- **Project won't load**: Check JSON file format and integrity

## Tips for Best Results

1. **Start Simple**: Begin with basic movement sequences before adding complex voice content
2. **Test Frequently**: Use the Play button to verify sequences before exporting
3. **Monitor Levels**: Keep voice recordings in the green/yellow range
4. **Save Often**: Use Save Project to preserve your work
5. **Organize Commands**: Use the visual timeline to plan complex sequences
6. **Cassette Quality**: Use high-quality cassette tapes for reliable robot operation

## Support

For technical support, feature requests, or bug reports, please refer to the project documentation or contact the development team.

---

**Compatible Robots:** Robie Sr., OmniBot 2000 series  
**Audio Format:** Cassette tape input  
**Software Version:** 1.0