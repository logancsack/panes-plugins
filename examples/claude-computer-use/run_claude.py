r"""Give Claude a Panes Windows computer through the computer use tool.

    export PANES_API_KEY=pk_...         # and ANTHROPIC_API_KEY, or run: ant auth login
    python run_claude.py "Open Notepad, write a short status note and save it in Documents"

Prints a link to watch or take over the desktop, asks before each keyboard
action (pass --yes to skip that on a throwaway computer), and deletes the
computer at the end unless you pass --keep.
"""
import argparse

from anthropic import Anthropic
from panes import Panes

from panes_computer import PanesComputer

SYSTEM = ("You are using a Windows Server desktop. End each group of actions with a screenshot "
          "and check that the step worked before you go on.")


def ask(context):
    shown = {k: v for k, v in context.input.to_dict().items() if v is not None}
    return input(f"Allow {context.member} {shown}? [y/N] ").strip().lower() == "y"


def main():
    a = argparse.ArgumentParser()
    a.add_argument("task")
    a.add_argument("--model", default="claude-opus-5-5")
    a.add_argument("--max-turns", type=int, default=30)
    a.add_argument("--yes", action="store_true", help="approve keyboard actions without asking")
    a.add_argument("--keep", action="store_true", help="leave the computer running at the end")
    args = a.parse_args()

    machine = Panes().machines.create("windows", name="claude-computer-use", auto_stop_minutes=15)
    print("Computer", machine.id, "- watch or take over:", machine.viewer())
    try:
        confirm = (lambda c: True) if args.yes else (lambda c: c.member not in ("type", "key") or ask(c))
        with PanesComputer(machine, confirm=confirm) as computer:
            runner = Anthropic().beta.messages.tool_runner(
                model=args.model,
                max_tokens=4096,
                max_iterations=args.max_turns,
                thinking={"type": "adaptive"},
                system=SYSTEM,
                tools=[computer],
                messages=[{"role": "user", "content": args.task}],
            )
            for message in runner:
                for block in message.content:
                    if block.type == "text":
                        print(block.text)
                    elif block.type == "tool_use":
                        print("->", block.name, block.input)
    finally:
        if not args.keep:
            machine.delete()


if __name__ == "__main__":
    main()
