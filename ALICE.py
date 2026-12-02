#!/usr/bin/env python3
"""Autonomous AI GBA agent that observes a game window, decides on a next action,
and sends that action as a keystroke to the emulator.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
from collections import deque
from queue import Queue
from typing import Any, Deque, Dict, Optional

import mss
import pyttsx3
from PIL import Image
from pynput.keyboard import Controller, Key

try:
    from google import genai
    from google.genai import types
except ImportError:  # pragma: no cover
    genai = None
    types = None


VALID_ACTIONS = {"UP", "DOWN", "LEFT", "RIGHT", "A", "B", "L", "R", "START", "SELECT"}
ACTION_MAP = {
    "UP": Key.up,
    "DOWN": Key.down,
    "LEFT": Key.left,
    "RIGHT": Key.right,
    "A": "z",
    "B": "x",
    "L": "q",
    "R": "e",
    "START": Key.enter,
    "SELECT": Key.shift,
}


class MemoryBuffer:
    """Tracks short-term action history and a long-term goal for the model prompt."""

    def __init__(self, objective: str, max_actions: int = 5) -> None:
        self.objective = (objective or "Continue the current objective carefully.").strip()
        self.recent_actions: Deque[str] = deque(maxlen=max_actions)

    def push(self, action: str) -> None:
        normalized = normalize_action(action)
        if normalized:
            self.recent_actions.append(normalized)

    def format_for_prompt(self) -> str:
        recent = ", ".join(self.recent_actions) if self.recent_actions else "No recent actions yet"
        return (
            f"Long-term goal: {self.objective}\n"
            f"Short-term memory: [{recent}]\n"
        )


class TTSWorker:
    """Non-blocking speech worker using pyttsx3 in a dedicated thread."""

    def __init__(self) -> None:
        self.queue: Queue[str] = Queue()
        self.enabled = pyttsx3 is not None
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def speak(self, text: str) -> None:
        if not text or not self.enabled:
            return
        self.queue.put(str(text).strip())

    def _run(self) -> None:
        if not self.enabled:
            return
        try:
            engine = pyttsx3.init()
            engine.setProperty("rate", 170)
            while True:
                item = self.queue.get()
                if item is None:
                    break
                engine.say(item)
                engine.runAndWait()
        except Exception:
            pass


class ScreenCapture:
    """Captures a monitor region with mss and resizes it to 240x160."""

    def __init__(self, region: Optional[Dict[str, int]] = None) -> None:
        self.region = region
        self.sct = mss.MSS()

    def get_default_region(self) -> Dict[str, int]:
        monitor = self.sct.monitors[1]
        return {
            "left": int(monitor["left"]),
            "top": int(monitor["top"]),
            "width": int(monitor["width"]),
            "height": int(monitor["height"]),
        }

    def capture(self) -> Image.Image:
        capture_region = self.region or self.get_default_region()
        shot = self.sct.grab(capture_region)
        image = Image.frombytes("RGB", shot.size, shot.rgb)
        image = image.resize((240, 160), Image.Resampling.LANCZOS if hasattr(Image, "Resampling") else Image.LANCZOS)
        return image


def normalize_action(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip().upper()
    text = re.sub(r"[^A-Z]", "", text)
    if text in VALID_ACTIONS:
        return text
    aliases = {
        "W": "UP",
        "S": "DOWN",
        "A": "LEFT",
        "D": "RIGHT",
        "J": "A",
        "K": "B",
        "Q": "L",
        "E": "R",
        "ENTER": "START",
        "SHIFT": "SELECT",
    }
    return aliases.get(text)


class VisionAPIError(RuntimeError):
    """Raised when Gemini cannot provide a usable gameplay decision."""


class VisionAgent:
    """Calls Gemini Vision and returns a JSON gameplay decision."""

    def __init__(self) -> None:
        if genai is None or types is None:
            raise VisionAPIError("google-genai is not installed. Run: pip install -r requirements.txt")
        if not os.getenv("GOOGLE_API_KEY"):
            raise VisionAPIError("GOOGLE_API_KEY must be set before starting the agent.")

        # The SDK reads GOOGLE_API_KEY from the environment automatically.
        self.client = genai.Client()

    def query(self, image: Image.Image, memory: MemoryBuffer) -> str:
        prompt = self._build_prompt(memory)

        try:
            response = self.client.models.generate_content(
                model="gemini-3.8-flash",
                contents=[prompt, image],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_json_schema={
                        "type": "object",
                        "properties": {
                            "action": {"type": "string", "enum": sorted(VALID_ACTIONS)},
                            "commentary": {"type": "string"},
                        },
                        "required": ["action", "commentary"],
                        "additionalProperties": False,
                    },
                    temperature=0.2,
                    max_output_tokens=120,
                ),
            )
            response_text = response.text
        except Exception as exc:
            raise VisionAPIError(f"Gemini request failed: {exc}") from exc

        if not response_text or not response_text.strip():
            raise VisionAPIError("Gemini returned no text response.")
        return response_text

    def _build_prompt(self, memory: MemoryBuffer) -> str:
        return (
            "You are a GBA gameplay agent. Analyze the screenshot and output only valid JSON with keys "
            "'action' and 'commentary'.\n"
            "Allowed actions: UP, DOWN, LEFT, RIGHT, A, B, L, R, START, SELECT.\n"
            "Use the shortest sensible move that progresses the game or avoids danger.\n"
            f"{memory.format_for_prompt()}\n"
            "Strict JSON example: {\"action\": \"A\", \"commentary\": \"I pressed A to advance.\"}"
        )


def parse_ai_response(raw_text: str) -> Optional[Dict[str, str]]:
    """Parse Gemini's required JSON response without inventing a game action."""
    try:
        payload = json.loads(raw_text)
    except (TypeError, json.JSONDecodeError):
        return None

    if not isinstance(payload, dict):
        return None

    action = normalize_action(payload.get("action"))
    commentary = payload.get("commentary")
    if action is None or not isinstance(commentary, str) or not commentary.strip():
        return None
    return {"action": action, "commentary": commentary.strip()}


class InputController:
    """Sends key presses to the active emulator window."""

    def __init__(self) -> None:
        self.keyboard = Controller()

    def press(self, action: str, hold_seconds: float = 0.15) -> None:
        key = ACTION_MAP.get(normalize_action(action) or "A")
        if key is None:
            return
        try:
            self.keyboard.press(key)
            time.sleep(hold_seconds)
            self.keyboard.release(key)
        except Exception:
            pass


def parse_region_env(value: Optional[str]) -> Optional[Dict[str, int]]:
    if not value:
        return None
    try:
        parts = [int(p.strip()) for p in value.split(",")]
        if len(parts) != 4:
            raise ValueError
        left, top, width, height = parts
        if width <= 0 or height <= 0:
            raise ValueError
        return {"left": left, "top": top, "width": width, "height": height}
    except ValueError:
        print("SCREEN_REGION must be formatted as: left,top,width,height")
        return None


def main() -> None:
    objective = os.getenv(
        "OBJECTIVE",
        "You are playing a Game Boy Advance game. Keep progressing through the current challenge while staying safe.",
    )
    memory = MemoryBuffer(objective=objective, max_actions=5)
    tts = TTSWorker()
    screen_capture = ScreenCapture(region=parse_region_env(os.getenv("SCREEN_REGION")))
    try:
        vision = VisionAgent()
    except VisionAPIError as exc:
        print(f"Unable to start Gemini Vision: {exc}")
        return
    input_controller = InputController()

    print("AI GBA agent started.")
    print("Press Ctrl+C to stop.")

    interval = float(os.getenv("AI_INTERVAL_SECONDS", "1.5"))
    last_tick = 0.0

    try:
        while True:
            now = time.time()
            if now - last_tick >= interval:
                last_tick = now
                try:
                    image = screen_capture.capture()
                    raw = vision.query(image, memory)
                    decision = parse_ai_response(raw)
                except VisionAPIError as exc:
                    print(exc)
                    continue

                if decision is None:
                    print("Gemini returned an invalid gameplay response; no input was sent.")
                    continue

                action = decision["action"]
                commentary = decision["commentary"]

                memory.push(action)
                input_controller.press(action, hold_seconds=0.15)
                tts.speak(commentary)
            time.sleep(0.05)
    except KeyboardInterrupt:
        print("\nStopping agent.")


if __name__ == "__main__":
    main()
