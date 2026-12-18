# Test a Windows installer on a fresh Panes computer

`test_installer.py` installs an MSI or EXE on a new [Panes](https://usepanes.com/use-cases/test-windows-installer?ref=recipe) Windows computer, checks that the install worked, saves the evidence and deletes the computer. It exits 1 when the test fails, so a CI job fails with it.

A run passes when:

1. The installer exits 0, or 3010 (installed, restart needed).
2. A new entry appears in Windows' list of installed programs (the machine-wide Uninstall registry keys).
3. The optional `--smoke` PowerShell command exits 0.

## Run it

```bash
python3 -m venv .venv
.venv/bin/python -m pip install 'panes @ https://usepanes.com/sdk/panes-0.1.5-py3-none-any.whl'
export PANES_API_KEY=...   # from https://usepanes.com/signup
.venv/bin/python test_installer.py 7z2606-x64.msi \
  --smoke "& 'C:\Program Files\7-Zip\7z.exe' i | Select-Object -First 3" \
  --launch "C:\Program Files\7-Zip\7zFM.exe"
```

Results go to a folder named after the installer: `result.json`, `install.log` (MSI only) and `screenshot.png` (with `--launch`). `--timeout` sets how long the installer may run, 900 seconds by default. A timed-out install fails with `installer_timed_out: true`, and the script still saves what it collected.

## Our run

[`sample/`](sample) holds the result and screenshot from a run on December 18, 2026, using the 64-bit 7-Zip 26.06 MSI from the [project's GitHub release](https://github.com/ip7z/7zip/releases/tag/26.06). msiexec exited 0, the new entry was `7-Zip 26.06 (x64 edition)`, and `7z i` printed the version. The run took 14 seconds from create to delete and was billed $0.0013 at $0.33 an hour. We also forced two failures, a smoke command that exits 3 and `--timeout 1`. Both exited 1, wrote `result.json` and deleted their computers. They took 55 and 53 seconds, mostly waiting for a new computer. A new computer can take about a minute to be ready, so allow for that in CI timeouts.

## Limits

- Panes computers run Windows Server 2025, not Windows 10 or 11. Keep a test on the Windows editions you support.
- Commands run as SYSTEM unless you pass `desktop=True`, and the check reads only machine-wide registry entries. A per-user installer will fail the check.
- `/S` is the NSIS silent flag. Inno Setup uses `/VERYSILENT`, and other installer tools have their own flags.
- The script does not restart Windows after exit code 3010. Stopping a Panes computer keeps its running state, so it is not a restart.
- The computer reaches the internet but not your private network.

Pricing: prepaid from $5 by card, billed per second while a computer runs, no subscription.
