# PROJECT ALICIIZATION (ALICE)

An autonomous AI Game Boy Advance (GBA) gameplay agent powered by Gemini Vision. `ALICE.py` captures your emulator screen, asks Gemini to choose the next GBA input, sends the corresponding keystroke to the active window, and speaks its commentary aloud via text-to-speech.

## Features

- **Screen Capture (`ScreenCapture`)**: Captures the primary monitor—or a custom region—with `mss` and downscales frames to native GBA resolution (`240x160`) before sending them to the model.
- **Vision Decision Loop (`VisionAgent`)**: Uses the `google-genai` SDK (`gemini-3.8-flash`) with structured JSON output (`action` and `commentary`).
- **Short- & Long-Term Memory (`MemoryBuffer`)**: Keeps your long-term `OBJECTIVE` alongside the last 5 executed actions in the prompt.
- **Automated Input (`InputController`)**: Sends keystrokes (`0.15s` press duration) to the currently focused emulator window using `pynput`.
- **Voice Commentary (`TTSWorker`)**: Speaks the model's `commentary` asynchronously in a background thread via `pyttsx3`.

## Requirements

- Python 3.10+ (tested on Python 3.12)
- A Google Gemini API key (`GOOGLE_API_KEY`)
- A GBA emulator window (configured to accept the key bindings below)

Python dependencies (listed in `requirements.txt`):
- `pygame>=2.5.2`
- `Pillow>=10.4.0`
- `pyttsx3>=2.9.0`
- `google-genai>=2.29.0`
- `mss>=9.0.1`
- `pynput>=1.7.6`

## Installation

1. Create and activate a virtual environment:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Configuration

Set the required and optional environment variables before running `ALICE.py`:

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `GOOGLE_API_KEY` | **Yes** | — | Your Google Gemini API key. |
| `OBJECTIVE` | No | `"You are playing a Game Boy Advance game. Keep progressing through the current challenge while staying safe."` | Long-term goal included in every prompt. |
| `SCREEN_REGION` | No | Primary monitor (`monitors[1]`) | Capture area formatted as `left,top,width,height` (e.g., `100,100,480,320`). |
| `AI_INTERVAL_SECONDS` | No | `1.5` | Delay in seconds between capture/decision ticks. |

## Emulator Key Bindings

Make sure your GBA emulator's controls match the keys sent by `ALICE.py`:

| GBA Button | Key Sent |
| --- | --- |
| `UP` | Up Arrow |
| `DOWN` | Down Arrow |
| `LEFT` | Left Arrow |
| `RIGHT` | Right Arrow |
| `A` | `z` |
| `B` | `x` |
| `L` | `q` |
| `R` | `e` |
| `START` | `Enter` |
| `SELECT` | `Shift` |

## Usage

1. Launch your GBA emulator and keep its window focused (since `pynput` sends keystrokes to the active window).
2. Export your API key (and any optional settings) and run `ALICE.py`:
   ```bash
   export GOOGLE_API_KEY="your-api-key-here"
   export SCREEN_REGION="0,0,480,320"   # optional
   export OBJECTIVE="Explore the starting town and talk to NPCs."  # optional
   python3 ALICE.py
   ```
3. Press `Ctrl+C` in the terminal at any time to stop the agent.

## Notes & Limitations

- Because `pynput` sends global keystrokes to whichever window is currently focused, avoid typing or switching away from the emulator while the agent is running.
- On Linux, `mss` and `pynput` require an active desktop session (X11 is generally most reliable for global synthetic key events; Wayland compositors may restrict synthetic input).
- `pyttsx3` relies on system TTS voices (e.g., `espeak` / `espeak-ng` on Linux). If TTS initialization fails, the agent continues running silently.
