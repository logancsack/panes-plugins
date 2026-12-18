r"""Test a Windows installer on a fresh Panes computer, then delete the computer.

    export PANES_API_KEY=pk_...
    python test_installer.py 7z2606-x64.msi \
        --smoke "& 'C:\Program Files\7-Zip\7z.exe' i | Select-Object -First 3" \
        --launch "C:\Program Files\7-Zip\7zFM.exe"

Results go to a folder named after the installer: result.json, install.log
(MSI only) and screenshot.png (with --launch). Exits 1 if the test fails.
"""
import argparse
import hashlib
import json
import pathlib
import time

from panes import Panes

# Every installed program Windows lists under Apps, as "name|version".
UNINSTALL = r"""
$keys = 'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*',
        'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*'
Get-ItemProperty $keys -ErrorAction SilentlyContinue | Where-Object DisplayName |
  ForEach-Object { "$($_.DisplayName)|$($_.DisplayVersion)" }
"""


def main():
    a = argparse.ArgumentParser()
    a.add_argument("installer", type=pathlib.Path)
    a.add_argument("--smoke", help="PowerShell to run after the install; it must exit 0")
    a.add_argument("--launch", help="program to open on the desktop for the screenshot")
    a.add_argument("--timeout", type=int, default=900, help="seconds the installer may run")
    args = a.parse_args()
    out = args.installer.with_suffix("")
    out.mkdir(exist_ok=True)
    msi = args.installer.suffix.lower() == ".msi"
    data = args.installer.read_bytes()
    result = {"installer": args.installer.name, "sha256": hashlib.sha256(data).hexdigest()}

    panes = Panes()
    began = time.monotonic()
    machine = panes.machines.create("windows", name="installer-test", auto_stop_minutes=15)
    try:
        result["ready_seconds"] = round(time.monotonic() - began)
        remote = "C:\\work\\" + args.installer.name
        machine.files.write(remote, data)  # the upload creates the folder

        before = set(machine.exec(UNINSTALL, desktop=False).stdout.splitlines())
        if msi:
            run = f"""(Start-Process msiexec -ArgumentList '/i','"{remote}"','/qn','/norestart','/l*v','C:\\work\\install.log' -Wait -PassThru).ExitCode"""
        else:  # many EXE installers take /S; check the flag for yours
            run = f"(Start-Process '{remote}' -ArgumentList '/S' -Wait -PassThru).ExitCode"
        r = machine.exec(run, desktop=False, timeout_s=args.timeout)
        result["installer_timed_out"] = r.timed_out
        code = r.stdout.strip()  # empty if the installer was still running at the timeout
        result["installer_exit_code"] = int(code) if code.lstrip("-").isdigit() else None
        after = set(machine.exec(UNINSTALL, desktop=False).stdout.splitlines())
        result["new_uninstall_entries"] = sorted(after - before)

        if args.smoke:
            s = machine.exec(args.smoke, desktop=False, timeout_s=300)
            result["smoke"] = {"exit_code": s.exit_code, "stdout": s.stdout.strip()[:2000]}
        if args.launch:
            machine.exec(f"Start-Process '{args.launch}'", desktop=True)
            time.sleep(5)
            (out / "screenshot.png").write_bytes(machine.screenshot())
        if msi:
            (out / "install.log").write_bytes(machine.files.read("C:\\work\\install.log"))
    except Exception as e:  # keep what was collected and report the failure
        result["error"] = f"{type(e).__name__}: {e}"
    finally:
        machine.delete()
        result["computer_seconds"] = round(time.monotonic() - began)

    result["passed"] = ("error" not in result
                        and result.get("installer_exit_code") in (0, 3010)  # 3010: installed, restart needed
                        and bool(result.get("new_uninstall_entries"))
                        and result.get("smoke", {}).get("exit_code", 0) == 0)
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
