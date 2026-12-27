"""Claude's computer use tool (computer_toolset_20260801) on a Panes Windows computer.

A driver for the Anthropic Python SDK's BetaAbstractComputerToolset20260801. Pass an
instance in tools, and the SDK's tool runner sends Claude's clicks, keys and
screenshots to the computer:

    machine = Panes().machines.create("windows", auto_stop_minutes=15)
    with PanesComputer(machine, confirm=confirm) as computer:
        runner = Anthropic().beta.messages.tool_runner(
            model="claude-opus-5-5", max_tokens=4096, tools=[computer], messages=[...])

Implements 16 of the 17 tools. hold_key is sent as disabled: the Panes input API
presses and releases each chord in one call. Tested with anthropic 2.25.0, Pillow
and the Panes Python SDK 0.1.6.
"""
import base64
import io
import math
import time

from anthropic.tools import ToolError
from anthropic.tools.computer import (
    BetaAbstractComputerToolset20260801,
    BetaComputerCursorPositionResult,
    BetaScreenshotResult,
)
from panes import PanesError
from PIL import Image

MAX_EDGE, MAX_TOKENS = 2576, 4784  # image limits of the models that take this toolset
NO_MODIFIERS = ("Panes can't hold a key during a click, drag or scroll. "
                "Use keyboard shortcuts instead, such as shift+End to select.")
# X11-style names Claude may send, as Panes key names. Panes lowercases names
# and already knows Return, BackSpace, Escape, Tab, Delete, Home, End, F1-F24...
KEYS = {"page_down": "pagedown", "next": "pagedown", "page_up": "pageup", "prior": "pageup",
        "super_l": "win", "super_r": "win", "meta_l": "win", "meta_r": "win",
        "control_l": "ctrl", "control_r": "ctrl", "ctrl_l": "ctrl", "ctrl_r": "ctrl",
        "alt_l": "alt", "alt_r": "alt", "shift_l": "shift", "shift_r": "shift",
        "period": "dot", "grave": "grave_accent", "bracketleft": "bracket_left",
        "bracketright": "bracket_right", "kp_return": "kp_enter"}
TYPABLE = {chr(c) for c in range(32, 127)} | {"\n", "\t"}  # US-layout keys
CURSOR = "Add-Type -AssemblyName System.Windows.Forms; $p = [System.Windows.Forms.Cursor]::Position; \"$($p.X) $($p.Y)\""
PASTE = "param($Text) Set-Clipboard -Value $Text"


class PanesComputer(BetaAbstractComputerToolset20260801):
    def __init__(self, machine, *, max_long_edge=MAX_EDGE, max_wait=30, max_repeat=20, max_scroll=25, **options):
        super().__init__(**options)
        self.machine = machine
        self.max_wait, self.max_repeat, self.max_scroll = max_wait, max_repeat, max_scroll
        width, height = Image.open(io.BytesIO(machine.screenshot())).size
        scale = min(1.0, max_long_edge / max(width, height))
        while math.ceil(width * scale / 28) * math.ceil(height * scale / 28) > MAX_TOKENS:
            scale *= 0.99
        self.display = (width, height)
        self.size = (int(width * scale), int(height * scale))  # every screenshot Claude sees

    # Coordinates: Claude's points are in screenshot pixels.
    def _point(self, coordinate):
        x, y = coordinate
        width, height = self.size
        if not (0 <= x < width and 0 <= y < height):
            raise ToolError(f"[{x}, {y}] is outside the {width}x{height} screenshot")
        return x * self.display[0] // width, y * self.display[1] // height

    def _input(self, actions):
        try:
            self.machine.input(actions)
        except PanesError as e:
            raise ToolError(f"Panes refused the input: {e}") from None

    def _image(self, image):
        out = io.BytesIO()
        image.save(out, "PNG")
        return BetaScreenshotResult(data=base64.b64encode(out.getvalue()).decode(), media_type="image/png")

    def _grab(self):
        image = Image.open(io.BytesIO(self.machine.screenshot()))
        if image.size != self.display:
            raise ToolError(f"the display changed size to {image.size[0]}x{image.size[1]}")
        return image

    def screenshot(self, context, input):
        image = self._grab()
        if image.size != self.size:
            image = image.resize(self.size, Image.LANCZOS)
        return self._image(image)

    def zoom(self, context, input):
        x0, y0, x1, y1 = input.region
        if not (x0 < x1 and y0 < y1):
            raise ToolError("region must be [x0, y0, x1, y1] with x0 < x1 and y0 < y1")
        left, top = self._point([x0, y0])
        right, bottom = self._point([x1 - 1, y1 - 1])
        crop = self._grab().crop((left, top, right + 1, bottom + 1))
        fit = min(self.size[0] / crop.width, self.size[1] / crop.height)
        return self._image(crop.resize((max(1, round(crop.width * fit)), max(1, round(crop.height * fit))), Image.LANCZOS))

    def cursor_position(self, context, input):
        result = self.machine.exec(CURSOR, desktop=True, timeout_s=30)
        if result.exit_code:
            raise ToolError("could not read the cursor position")
        x, y = map(int, result.stdout.split())
        return BetaComputerCursorPositionResult(x=x * self.size[0] // self.display[0],
                                                y=y * self.size[1] // self.display[1])

    # Mouse.
    def _click(self, input, button="left", kind="click", extra=()):
        if input.text:
            raise ToolError(NO_MODIFIERS)
        actions = []
        if input.coordinate is not None:
            x, y = self._point(input.coordinate)
            actions.append({"type": "move", "x": x, "y": y})  # an explicit move also reaches (0, 0)
        self._input(actions + [{"type": kind, "button": button}, *extra])

    def left_click(self, context, input):
        self._click(input)

    def right_click(self, context, input):
        self._click(input, "right")

    def middle_click(self, context, input):
        self._click(input, "middle")

    def double_click(self, context, input):
        self._click(input, kind="double_click")

    def triple_click(self, context, input):
        self._click(input, kind="double_click", extra=[{"type": "click", "button": "left"}])

    def mouse_move(self, context, input):
        x, y = self._point(input.coordinate)
        self._input([{"type": "move", "x": x, "y": y}])

    def left_mouse_down(self, context, input):
        self._input([{"type": "down", "button": "left"}])

    def left_mouse_up(self, context, input):
        self._input([{"type": "up", "button": "left"}])

    def left_click_drag(self, context, input):
        if input.text:
            raise ToolError(NO_MODIFIERS)
        (x0, y0), (x1, y1) = self._point(input.start_coordinate), self._point(input.coordinate)
        self._input([{"type": "move", "x": x0, "y": y0}, {"type": "down", "button": "left"}])
        try:  # separate moves, so the app sees the pointer travel while the button is down
            for i in range(1, 9):
                self._input([{"type": "move", "x": x0 + (x1 - x0) * i // 8, "y": y0 + (y1 - y0) * i // 8}])
        finally:
            self._input([{"type": "up", "button": "left"}])

    def scroll(self, context, input):
        if input.text:
            raise ToolError(NO_MODIFIERS)
        if input.scroll_direction not in ("up", "down"):
            raise ToolError("Panes scrolls up and down only. To move sideways, use the Left and Right keys "
                            "or drag the scroll bar.")
        if not 1 <= input.scroll_amount <= self.max_scroll:
            raise ToolError(f"scroll_amount must be 1 to {self.max_scroll}")
        actions = []
        if input.coordinate is not None:
            x, y = self._point(input.coordinate)
            actions.append({"type": "move", "x": x, "y": y})
        dy = input.scroll_amount if input.scroll_direction == "down" else -input.scroll_amount
        self._input(actions + [{"type": "scroll", "dy": dy}])

    # Keyboard.
    def key(self, context, input):
        repeat = input.repeat or 1
        if not 1 <= repeat <= self.max_repeat:
            raise ToolError(f"repeat must be 1 to {self.max_repeat}")
        keys = [KEYS.get(k.strip().lower(), k.strip()) for k in input.text.split("+")]
        if not all(keys):
            raise ToolError(f"{input.text!r} is not a key or a +-joined combination")
        self._input([{"type": "key", "keys": keys}] * repeat)

    def type(self, context, input):
        text = input.text.replace("\r\n", "\n").replace("\r", "\n")
        if set(text) <= TYPABLE:
            for i in range(0, len(text), 200):  # stays well inside the input API's pacing limit
                self._input([{"type": "type", "text": text[i:i + 200]}])
            return None
        # Characters outside US-layout ASCII go through the clipboard. A string param, never script text.
        if self.machine.exec(PASTE, desktop=True, timeout_s=30, params={"Text": text}).exit_code:
            raise ToolError("could not put the text on the clipboard")
        self._input([{"type": "key", "keys": ["ctrl", "v"]}])
        return "Pasted through the clipboard, since the text has characters the keyboard can't type."

    def wait(self, context, input):
        if not 0 <= input.duration <= self.max_wait:
            raise ToolError(f"duration must be 0 to {self.max_wait} seconds")
        time.sleep(input.duration)
