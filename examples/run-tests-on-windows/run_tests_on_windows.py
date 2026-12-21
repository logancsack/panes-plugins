r"""Run a Python project's tests on a Windows computer from Linux or macOS, and
keep that computer stopped between runs so the next run skips setup.

    export PANES_API_KEY=pk_...
    python run_tests_on_windows.py ./sample

The first run creates a computer named "windows-tests", installs Python from
python.org (checking its SHA-256) and the project's requirements.txt, then runs
pytest. Later runs start the same stopped computer, copy the project again and
run the tests; requirements are reinstalled only when requirements.txt changes.
The copy leaves out .git, virtual environments, caches and .env files.

Results go to ./windows-test-run: result.json, pytest's output and its JUnit
XML. Exits with pytest's exit code, or 1 if the run itself failed.
"""
import argparse
import io
import json
import pathlib
import time
import xml.etree.ElementTree as ET
import zipfile

from panes import Panes

PYTHON_URL = "https://www.python.org/ftp/python/3.15.3/python-3.15.3-amd64.zip"
PYTHON_SHA256 = "dbc2e800084e725942726e67cc8d9e65574b3c8287f3f09bb89429a8ac284307"
SKIP = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "node_modules"}

# A command that times out can leave the programs it started running, and a
# stopped computer keeps them in memory, so end any Python from an earlier run.
CLEAN = r"""
Get-Process python, pythonw -ErrorAction SilentlyContinue |
  Where-Object { $_.Path -like 'C:\py\*' -or $_.Path -like 'C:\tests\*' } |
  Stop-Process -Force -PassThru | Wait-Process -Timeout 30 -ErrorAction SilentlyContinue
"""

UNPACK = CLEAN + r"""
$ErrorActionPreference = 'Stop'
if (Test-Path C:\tests\project) { Remove-Item C:\tests\project -Recurse -Force }
Expand-Archive C:\tests\project.zip C:\tests\project
Remove-Item C:\tests\project.zip
"""

SETUP = r"""
param($PythonUrl, $PythonSha256)
$ErrorActionPreference = 'Stop'
if (-not (Test-Path C:\py\python.exe)) {
  curl.exe -fsSL -o C:\tests\python.zip $PythonUrl
  if ($LASTEXITCODE) { throw "Python download failed: curl exit $LASTEXITCODE" }
  if ((Get-FileHash C:\tests\python.zip -Algorithm SHA256).Hash -ne $PythonSha256) {
    throw 'The Python download does not match its SHA-256'
  }
  Expand-Archive C:\tests\python.zip C:\py
  Remove-Item C:\tests\python.zip
  'installed Python'
}
if (-not (Test-Path C:\tests\venv\Scripts\python.exe)) {
  & C:\py\python.exe -m venv C:\tests\venv
  if ($LASTEXITCODE) { exit $LASTEXITCODE }
}
Set-Location C:\tests\project  # so "-e ." and other relative paths resolve
$req = 'C:\tests\project\requirements.txt'
if (Test-Path $req) {
  $hash = (Get-FileHash $req -Algorithm SHA256).Hash
  if ((Get-Content C:\tests\requirements.sha256 -ErrorAction SilentlyContinue) -ne $hash) {
    & C:\tests\venv\Scripts\python.exe -m pip install --disable-pip-version-check -q -r $req
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    Set-Content C:\tests\requirements.sha256 $hash
    'installed requirements'
  }
}
& C:\tests\venv\Scripts\python.exe -VV
"""

TEST = r"""
Remove-Item C:\tests\junit.xml -ErrorAction SilentlyContinue
Set-Location C:\tests\project
$env:PYTHONUNBUFFERED = '1'  # so the output so far comes back if the run times out
& C:\tests\venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --junitxml C:\tests\junit.xml
exit $LASTEXITCODE
"""


def zip_project(folder):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(folder.rglob("*")):
            rel = path.relative_to(folder)
            if path.is_file() and not SKIP.intersection(rel.parts) and not path.name.startswith(".env"):
                z.write(path, rel.as_posix())
    return buf.getvalue()


def ready(panes, name, seconds=600):
    """The running computer with this name, started or created as needed."""
    found = [m for m in panes.machines.list() if m.name == name]
    if not found:
        return panes.machines.create("windows", name=name, auto_stop_minutes=30), "created"
    machine, how = found[0], "already running"
    deadline = time.monotonic() + seconds
    while machine.state != "running":
        if machine.state == "stopped":
            machine.start()
            how = "started"
            continue
        if time.monotonic() > deadline:
            raise TimeoutError(f"{name} is still {machine.state} after {seconds} s")
        time.sleep(3)
        machine.refresh()
    return machine, how


def run(machine, script, timeout_s, params=None):
    r = machine.exec(script, timeout_s=timeout_s, params=params)
    if r.timed_out:
        raise TimeoutError(f"command timed out after {timeout_s} s: {r.stderr[-500:]}")
    return r


def main():
    a = argparse.ArgumentParser()
    a.add_argument("project", type=pathlib.Path)
    a.add_argument("--name", default="windows-tests")
    a.add_argument("--out", type=pathlib.Path, default=pathlib.Path("windows-test-run"))
    a.add_argument("--timeout", type=int, default=1800, help="seconds for the test run")
    a.add_argument("--delete", action="store_true", help="delete the computer instead of stopping it")
    args = a.parse_args()
    args.out.mkdir(exist_ok=True)
    result = {"project": str(args.project), "seconds": {}}
    began = time.monotonic()
    tick = began

    def lap(step):
        nonlocal tick
        now = time.monotonic()
        result["seconds"][step] = round(now - tick, 1)
        tick = now

    panes = Panes()
    machine = None
    tests = None
    try:
        machine, result["computer"] = ready(panes, args.name)
        lap("computer_ready")
        run(machine, r"New-Item -ItemType Directory -Force C:\tests | Out-Null", 60)
        machine.files.write(r"C:\tests\project.zip", zip_project(args.project))
        r = run(machine, UNPACK, 300)
        if r.exit_code:
            raise RuntimeError(f"unpacking the project failed: {r.stderr[-500:]}")
        lap("copy_project")
        r = run(machine, SETUP, 900, {"PythonUrl": PYTHON_URL, "PythonSha256": PYTHON_SHA256})
        if r.exit_code:
            raise RuntimeError(f"setup failed ({r.exit_code}): {(r.stderr or r.stdout)[-800:]}")
        result["setup"] = r.stdout.strip().splitlines()
        lap("setup")
        tests = machine.exec(TEST, timeout_s=args.timeout)
        lap("tests")
        (args.out / "pytest-output.txt").write_text(tests.stdout + tests.stderr)
        if tests.timed_out:
            raise TimeoutError(f"the tests timed out after {args.timeout} s; see pytest-output.txt")
        result["exit_code"] = tests.exit_code
        junit = machine.files.read(r"C:\tests\junit.xml")
        (args.out / "junit.xml").write_bytes(junit)
        root = ET.fromstring(junit)
        suite = root if root.tag == "testsuite" else root.find("testsuite")
        result["tests"] = {k: int(suite.get(k, 0)) for k in ("tests", "failures", "errors", "skipped")}
        result["failed"] = []
        for case in suite.iter("testcase"):
            bad = case.find("failure")
            if bad is None:
                bad = case.find("error")
            if bad is not None:
                result["failed"].append({"test": f"{case.get('classname')}.{case.get('name')}",
                                         "message": (bad.get("message") or "")[:300]})
    except Exception as e:  # keep what was collected and report the failure
        result["error"] = f"{type(e).__name__}: {e}"
    finally:
        if machine is not None:
            if "error" in result and not args.delete:
                try:
                    machine.exec(CLEAN, timeout_s=60)
                except Exception:
                    pass  # the next run cleans up too
            try:
                if args.delete:
                    machine.delete()
                    result["computer_after"] = "deleted"
                else:
                    machine.stop()
                    result["computer_after"] = "stopped (costs nothing until the next run)"
            except Exception as e:
                result["error"] = result.get("error") or f"stopping the computer failed: {e}"
                result["computer_after"] = f"check it in the dashboard: {e}"
        result["seconds"]["total"] = round(time.monotonic() - began, 1)

    (args.out / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    raise SystemExit(1 if "error" in result or tests is None else tests.exit_code)


if __name__ == "__main__":
    main()
