# Drive a Windows desktop app with no API

`drive_notepad.py` types a note in Notepad on a new [Panes](https://usepanes.com/use-cases/drive-windows-desktop-app?ref=recipe) Windows computer, saves it through the Save As dialog, then downloads the file and checks it. It finds every box and button by its UI Automation role and name, not by guessed coordinates, so the same approach works for desktop apps that have no API. It exits 1 when the check fails.

A run passes when:

1. The downloaded file holds exactly the text the script typed.
2. The Save As dialog has closed.

## Run it

```bash
python3 -m venv .venv
.venv/bin/python -m pip install 'panes @ https://usepanes.com/sdk/panes-0.1.6-py3-none-any.whl'
export PANES_API_KEY=...   # from https://usepanes.com/signup
.venv/bin/python drive_notepad.py --text "Invoice 1042 approved"
```

It needs SDK 0.1.6 or later, which reports classic controls such as those in Save dialogs by their real roles and labels. Results go to `./notepad-run`, or the folder you pass with `--out`: `result.json`, the control tree before and after, and a screenshot after each step.

## How it works

- `machine.accessibility()` returns the control tree with each control's role, name and screen bounds. The script waits for `Document "Text Editor"`, `Edit "File name:"` and `Button "Save"`.
- `machine.click()` at the center of a control's bounds, `machine.type()` and `machine.key("ctrl", "s")` do the input.
- `machine.files.read()` downloads the saved file for the check.

## Our runs

[`sample/`](sample) holds the result and two screenshots from a run on December 20, 2026. It typed "Invoice 1042 approved", the saved file matched, and the run took 14 seconds from create to delete, billed $0.0012 at $0.33 an hour. A second run with different text also passed; it took 61 seconds, 49 of them waiting for a new computer to start.

Our first two runs failed. They waited for a window titled `note.txt - Notepad`, but Windows hides known file extensions, so the title was `note - Notepad` even though the file had saved. The script now waits for the file itself. We also made it fail on purpose by never clicking Save. It stopped after 30 seconds, exited 1, kept a screenshot of the open dialog and deleted its computer.

## Limits

- Some apps expose a poor control tree: custom-drawn interfaces, games and some cross-platform toolkits. Compare the tree with a screenshot, and fall back to screenshots and coordinates where a control is missing.
- Names change with language and version. Classic dialogs also keep stable automation IDs, such as 1001 for the file name box and 1 for Save.
- The control reader never returns text typed into boxes, and password boxes come back with no name. Check content by downloading the file, as the script does.
- Panes computers run Windows Server 2025, not Windows 10 or 11.

Pricing: prepaid from $5 by card, billed per second while a computer runs, no subscription.
