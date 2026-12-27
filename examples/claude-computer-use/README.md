# Claude's computer use tool on a Panes Windows computer

`panes_computer.py` is a driver for the Anthropic Python SDK's `BetaAbstractComputerToolset20260801`, the client side of Claude's computer use tool (`computer_toolset_20260801`). It sends each action Claude asks for, such as a screenshot, a click or a key press, to a [Panes](https://usepanes.com/use-cases/computer-use-agents?ref=recipe) Windows computer. `run_claude.py` gives Claude a task on a new computer using the SDK's tool runner.

## Run it

```bash
python3 -m venv .venv
.venv/bin/python -m pip install anthropic pillow 'panes @ https://usepanes.com/sdk/panes-0.1.6-py3-none-any.whl'
export PANES_API_KEY=...        # from https://usepanes.com/signup
export ANTHROPIC_API_KEY=...    # or sign in with: ant auth login
.venv/bin/python run_claude.py "Open Notepad, write a short status note and save it in Documents"
```

The script prints the computer's id and a link where you can watch or take over the desktop. It asks before each keyboard action (pass `--yes` to skip that on a throwaway computer) and deletes the computer at the end, unless you pass `--keep`. We tested with anthropic 2.25.0.

## How the actions map

| Claude's action | On the Panes computer |
| --- | --- |
| `screenshot`, `zoom` | `machine.screenshot()`, scaled down only if the screen is over Claude's image limits; `zoom` crops at full resolution |
| `left_click`, `right_click`, `middle_click`, `double_click` | a move to the point, then the click, so it lands where Claude asked |
| `triple_click` | a double click and a click |
| `left_click_drag` | press, eight moves, release |
| `mouse_move`, `left_mouse_down`, `left_mouse_up` | the same input actions |
| `scroll` | wheel notches up or down at the point |
| `key` | a chord such as `ctrl+s`, with X11 names like `Page_Down` and `Super_L` mapped to Panes names |
| `type` | typed if a US keyboard can type it, otherwise pasted through the clipboard |
| `cursor_position` | read from Windows with a short PowerShell command |
| `wait` | a sleep, up to 30 seconds by default |
| `hold_key` | sent as disabled |

A click, drag or scroll that asks to hold a modifier (`text: "shift"`), and a sideways scroll, are refused with a message Claude can act on, because the Panes input API can't hold a key down between calls. Points outside the screen, very long waits and very large `repeat` or `scroll_amount` values are refused too.

## Test it without a model

The `test` folder has what we used. No Claude model runs, so it costs only the computer's time.

```bash
.venv/bin/python test/mock_api.py out &          # a scripted stand-in for the Messages API on port 8932
ANTHROPIC_BASE_URL=http://127.0.0.1:8932 ANTHROPIC_API_KEY=test \
  .venv/bin/python run_claude.py --yes --keep "Open Notepad and save a note"
.venv/bin/python test/test_members.py <computer id> out   # every action against a window that logs mouse and key events
```

`mock_api.py` answers with fixed turns in the documented `tool_use` format and records each `tool_result` the SDK sends back, saving images to `out/`. `test_members.py` calls each action through the SDK's `tool_result()` and saves the window's event log. Delete the computer afterwards.

## Our runs, December 27, 2026

No Claude model ran. `mock_api.py` stood in for the Messages API, and `run_claude.py` ran unchanged against it on a new 4 GB Panes computer (a 1024 by 768 screen, so screenshots went to Claude at full size).

- **The task script:** in four turns, 20 calls pressed Win+R, typed `notepad`, maximized it, clicked into it, typed a line, pasted `Café order: 2 crème brûlée` through the clipboard, saved through the Save As dialog and zoomed in on the title bar. The file we downloaded afterwards matched exactly. A fifth turn asked for a shift-click and then more typing: the click was refused with the driver's message, and the SDK returned "Not executed" for the typing. The run took 76 seconds, including 49 for the new computer to start.
- **Every action:** each action arrived at the requested pixel or as the requested key in the test window's event log. That covered clicks with all three buttons, double and triple clicks, button down and up, the drag, scrolling, chords such as `ctrl+shift+a`, `Page_Down`, `BackSpace` repeated three times, `F5` and typed text. `cursor_position` read back the point we had moved to. Pointer actions returned in about 250 ms, a screenshot in 0.3 s, and typing 17 characters took 1.5 s.
- **A bug we found in Panes:** in our first pass, a click at the top-left pixel, (0, 0), never moved the pointer, and points near the top edge landed a pixel short. We fixed the pointer math in Panes the same day; the rerun above put the corner click at (0, 0).
- **One stall:** in the rerun, the seventh move of the drag got no answer until the Panes SDK gave up after its five-minute timeout, so `members.json` shows that drag as an error. The driver returned the error as the tool result and released the mouse button. The move never reached the desktop, and 30 more drag moves right after each returned in about 250 ms, so we took it for a network stall.
- **Refused as expected:** a point outside the screen, a sideways scroll, an unknown key, a 999-second wait and a shift-click.

`sample/` has the files from those runs: `mock-log.jsonl` (what the SDK sent back each turn), the zoom and the last screenshot, plus `events.log` and `members.json` from the action test.

## Before you run it on anything that matters

- Whatever is on the screen can steer Claude. Treat window text, web pages and documents as untrusted, keep secrets off the computer, and keep the keyboard approval on unless the computer has nothing to lose. Anthropic's [computer use docs](https://platform.claude.com/docs/en/agents-and-tools/tool-use/computer-use-tool) cover more.
- Every screenshot goes back to Claude as input. Pass `max_long_edge` (such as 800) to send smaller ones.
- Pasting replaces whatever was on the computer's clipboard.
- A computer stops after 15 idle minutes; only Panes API calls and an open viewer count as activity.
- Panes computers run Windows Server 2025, not Windows 10 or 11.

Pricing: prepaid from $5 by card, billed per second while a computer runs, no subscription. A stopped computer keeps its disk at no charge.
