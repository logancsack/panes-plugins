"""Check every driver tool against a Windows test window that logs mouse and key events.

Calls go through the SDK's own tool_result(), exactly as the tool runner makes them.
Usage, from the example folder: python test/test_members.py MACHINE_ID OUT_DIR
"""
import base64
import io
import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))  # panes_computer.py

from anthropic.types.beta import BetaToolUseBlock
from panes import Panes
from PIL import Image

from panes_computer import PanesComputer

LOGGER = r"""
Add-Type -AssemblyName System.Windows.Forms
$script:log = 'C:\Users\Public\events.log'
[IO.File]::WriteAllText($script:log, '')
function W($t) { [IO.File]::AppendAllText($script:log, "$t`r`n") }
$f = New-Object System.Windows.Forms.Form
$f.FormBorderStyle = 'None'; $f.WindowState = 'Maximized'; $f.TopMost = $true; $f.KeyPreview = $true
$f.BackColor = 'White'; $f.Text = 'Panes event log'
$f.Add_MouseDown({ param($s, $e) $p = $f.PointToScreen($e.Location); W "down $($e.Button) $($p.X) $($p.Y)" })
$f.Add_MouseUp({ param($s, $e) $p = $f.PointToScreen($e.Location); W "up $($e.Button) $($p.X) $($p.Y)" })
$f.Add_MouseDoubleClick({ param($s, $e) $p = $f.PointToScreen($e.Location); W "double $($e.Button) $($p.X) $($p.Y)" })
$f.Add_MouseWheel({ param($s, $e) $p = $f.PointToScreen($e.Location); W "wheel $($e.Delta) $($p.X) $($p.Y)" })
$f.Add_MouseMove({ param($s, $e) if ($e.Button -ne 'None') { $p = $f.PointToScreen($e.Location); W "drag $($p.X) $($p.Y)" } })
$f.Add_KeyDown({ param($s, $e) W "key $($e.KeyData)" })
$f.Add_KeyPress({ param($s, $e) W "char $([int]$e.KeyChar)" })
$f.Add_Shown({ W 'shown' })
[System.Windows.Forms.Application]::Run($f)
"""

machine = Panes().machines.get(sys.argv[1])
out = pathlib.Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
machine.exec("Stop-Process -Name notepad -Force -ErrorAction SilentlyContinue", desktop=True)
machine.files.write("C:\\Users\\Public\\logger.ps1", LOGGER)
machine.exec("Start-Process powershell -WindowStyle Hidden -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','C:\\Users\\Public\\logger.ps1'", desktop=True)
for _ in range(30):
    try:
        if "shown" in machine.files.read_text("C:\\Users\\Public\\events.log"):
            break
    except Exception:
        pass
    time.sleep(1)

n = 0
computer = PanesComputer(machine, confirm=lambda c: True)
W, H = computer.size
results = []


def call(name, **inp):
    global n
    n += 1
    block = BetaToolUseBlock(id=f"toolu_m{n}", type="tool_use", name=name, input=inp, toolset_name="computer")
    began = time.monotonic()
    r = computer.tool_result(block)
    content = r.get("content")
    shown = []
    for part in content if isinstance(content, list) else [content]:
        if isinstance(part, dict) and part.get("type") == "image":
            shown.append({"image": list(Image.open(io.BytesIO(base64.b64decode(part["source"]["data"]))).size)})
        else:
            shown.append(part.get("text") if isinstance(part, dict) else part)
    rec = {"call": name, "input": inp, "is_error": bool(r.get("is_error")), "toolset_name": r.get("toolset_name"),
           "result": shown, "ms": round((time.monotonic() - began) * 1000)}
    results.append(rec)
    print(json.dumps(rec))
    time.sleep(0.4)  # let the window log the event before the next mark
    return rec


def mark(label):
    machine.exec(f"[IO.File]::AppendAllText('C:\\Users\\Public\\events.log', \"mark {label}`r`n\")", desktop=True)


mark("start")
call("left_click", coordinate=[0, 0]); mark("corner")
call("left_click", coordinate=[100, 100]); mark("left")
call("right_click", coordinate=[200, 150]); mark("right")
call("middle_click", coordinate=[300, 200]); mark("middle")
call("double_click", coordinate=[400, 250]); mark("double")
call("triple_click", coordinate=[500, 300]); mark("triple")
call("mouse_move", coordinate=[640, 360])
call("cursor_position"); mark("cursor")
call("left_mouse_down"); call("mouse_move", coordinate=[700, 400]); call("left_mouse_up"); mark("down-move-up")
call("left_click_drag", start_coordinate=[100, 500], coordinate=[600, 500]); mark("drag")
call("scroll", scroll_direction="down", scroll_amount=3, coordinate=[800, 400]); mark("scroll-down")
call("scroll", scroll_direction="up", scroll_amount=2); mark("scroll-up")
call("left_click", coordinate=[900, 600]); mark("refocus")
call("key", text="ctrl+shift+a"); mark("chord")
call("key", text="Page_Down"); call("key", text="BackSpace", repeat=3); call("key", text="F5"); mark("keys")
call("type", text="Hello, World! 123"); mark("type")
call("zoom", region=[0, 0, 320, 200])
call("screenshot")
call("wait", duration=1)
for bad in [("scroll", {"scroll_direction": "left", "scroll_amount": 1}),
            ("left_click", {"coordinate": [W + 50, 10]}),
            ("key", {"text": "notakey"}),
            ("wait", {"duration": 999}),
            ("left_click", {"coordinate": [10, 10], "text": "shift"}),
            ("hold_key", {"text": "shift", "duration": 1})]:
    call(bad[0], **bad[1])
mark("end")
events = machine.files.read_text("C:\\Users\\Public\\events.log")
(out / "events.log").write_text(events)
(out / "members.json").write_text(json.dumps({"size": [W, H], "display": list(computer.display),
                                              "tools_entry": computer.to_dict(), "results": results}, indent=1))
print("TOOLS", json.dumps(computer.to_dict()))
print(events)
