# Release Notes

## v1.0.0 — Initial Archive Release

### Overview
Initial release of **PROJECT ALICIIZATION** (`ALICE.py`), an autonomous AI Game Boy Advance (GBA) gameplay agent that observes an emulator screen, decides on the next controller input using Gemini Vision, sends keystrokes to the active window, and narrates its actions.

### What's Included
- **`ALICE.py`**:
  - Real-time screen capture (`mss` + `Pillow`) resized to `240x160` GBA resolution, with optional `SCREEN_REGION` cropping (`left,top,width,height`).
  - Gemini Vision integration (`google-genai`, `gemini-3.8-flash`) with strict JSON schema output (`action` and `commentary`).
  - Short-term action memory (`MemoryBuffer`, last 5 actions) combined with a configurable `OBJECTIVE`.
  - Automated GBA keystroke dispatch (`pynput`) supporting `UP`, `DOWN`, `LEFT`, `RIGHT`, `A`, `B`, `L`, `R`, `START`, and `SELECT`.
  - Non-blocking text-to-speech commentary (`pyttsx3`) running in a background daemon thread.
- **`requirements.txt`**: Pinned minimum versions for `pygame`, `Pillow`, `pyttsx3`, `google-genai`, `mss`, and `pynput`.
- **`README.md`**: Setup, configuration, key-binding, and usage instructions.

### Quick Start
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
export GOOGLE_API_KEY="your-api-key-here"
python3 ALICE.py
```

### Known Limitations
- Keystrokes are sent to the currently focused window; keep the emulator focused while running.
- Requires `GOOGLE_API_KEY` to be set in the environment before launch.
- Wayland sessions on Linux may block or restrict global key injection via `pynput`.
