r"""Drive a Windows desktop app that has no API: type a note in Notepad, save it
through the Save As dialog, then download the file and check it. Every control
is found by its UI Automation role and name, not by guessed coordinates.

    export PANES_API_KEY=pk_...
    python drive_notepad.py --text "Invoice 1042 approved"

Results go to ./notepad-run: result.json, the control tree before and after,
and a screenshot per step. Exits 1 if the check fails.
"""
import argparse
import json
import pathlib
import time

from panes import Panes

SAVE_AS = "C:\\work\\note.txt"


def find(tree, role, name):
    """The first on-screen control with this role and exact name, or None."""
    for node in tree["nodes"]:
        if node["role"] == role and node["name"] == name and node["bounds"]:
            return node
    return None


def wait_for(machine, role, name, seconds=30):
    """Read the control tree until the control appears; return it and the tree."""
    deadline = time.monotonic() + seconds
    while True:
        tree = machine.accessibility(max_nodes=400, max_depth=12)
        node = find(tree, role, name)
        if node:
            return node, tree
        if time.monotonic() > deadline:
            raise LookupError(f"no {role} named {name!r} after {seconds} s")
        time.sleep(1)


def click(machine, node):
    b = node["bounds"]
    machine.click(round(b["x"] + b["width"] / 2), round(b["y"] + b["height"] / 2))


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--text", default="Invoice 1042 approved")
    a.add_argument("--out", type=pathlib.Path, default=pathlib.Path("notepad-run"))
    args = a.parse_args()
    args.out.mkdir(exist_ok=True)
    result = {"text": args.text, "steps": []}

    def snap(step):
        result["steps"].append(step)
        (args.out / f"{len(result['steps'])}-{step}.png").write_bytes(machine.screenshot())

    began = time.monotonic()
    machine = Panes().machines.create("windows", name="notepad-recipe", auto_stop_minutes=15)
    try:
        result["ready_seconds"] = round(time.monotonic() - began)
        machine.exec("New-Item -ItemType Directory -Force C:\\work | Out-Null; Start-Process notepad",
                     desktop=True)
        editor, tree = wait_for(machine, "Document", "Text Editor")
        (args.out / "tree-before.json").write_text(json.dumps(tree, indent=1))
        snap("notepad-open")

        click(machine, editor)
        machine.type(args.text)
        snap("typed")

        machine.key("ctrl", "s")
        box, _ = wait_for(machine, "Edit", "File name:")
        click(machine, box)
        machine.key("ctrl", "a")
        machine.type(SAVE_AS)
        snap("save-as")

        save, _ = wait_for(machine, "Button", "Save")
        click(machine, save)
        deadline = time.monotonic() + 30
        while True:  # the dialog closes and Notepad writes the file
            try:
                saved = machine.files.read(SAVE_AS).decode("utf-8-sig")
                break
            except Exception:
                if time.monotonic() > deadline:
                    raise
                time.sleep(1)
        tree = machine.accessibility(max_nodes=400, max_depth=12)
        (args.out / "tree-after.json").write_text(json.dumps(tree, indent=1))
        snap("saved")
        result["dialog_closed"] = find(tree, "Edit", "File name:") is None
        result["window_titles"] = [n["name"] for n in tree["nodes"] if n["role"] == "Window"]
        result["saved_text"] = saved
        result["matches"] = saved == args.text
    except Exception as e:  # keep what was collected and report the failure
        result["error"] = f"{type(e).__name__}: {e}"
        try:
            snap("failed")
        except Exception:
            pass
    finally:
        machine.delete()
        result["computer_seconds"] = round(time.monotonic() - began)

    result["passed"] = ("error" not in result and result.get("matches") is True
                        and result.get("dialog_closed") is True)
    (args.out / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
