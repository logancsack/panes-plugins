# Run your Python tests on Windows from a Linux or Mac agent

`run_tests_on_windows.py` copies a project to a [Panes](https://usepanes.com/use-cases/run-tests-on-windows?ref=recipe) Windows computer, runs pytest there and brings back the results. It keeps the computer stopped between runs. A stopped computer costs nothing and keeps Python and your requirements, so only the first run waits for setup. The script exits with pytest's exit code.

## Run it

```bash
python3 -m venv .venv
.venv/bin/python -m pip install 'panes @ https://usepanes.com/sdk/panes-0.1.6-py3-none-any.whl'
export PANES_API_KEY=...   # from https://usepanes.com/signup
.venv/bin/python run_tests_on_windows.py ./sample
```

The project needs a `requirements.txt` that includes pytest. Options:

- `--name`: the computer to use (default `windows-tests`).
- `--timeout`: a limit for the test run, in seconds (default 1800).
- `--delete`: delete the computer at the end instead of stopping it.

Results go to `./windows-test-run`:
- `result.json`, with each failed test and its message, the Python version and how long each step took.
- pytest's output, saved even when the tests time out.
- Its JUnit XML.

## How it works

1. Finds the computer by name, and starts it if it's stopped. If none exists, it creates one.
2. Zips the project and uploads it through the files API. The zip leaves out `.git`, virtual environments, caches and `.env` files.
3. On the first run, downloads Python 3.15.3 from python.org and checks its SHA-256. It then makes a virtual environment and installs `requirements.txt` from the project folder, so a line like `-e .` works. Requirements are reinstalled only when that file changes.
4. Runs `python -m pytest`, downloads the JUnit XML, and stops (or deletes) the computer.

## Our runs (December 21, 2026)

[`sample/`](sample) writes a CSV report and returns the SHA-256 the file should have. Both of its tests pass on Linux.

- **First run** ([`results/first-run.json`](results/first-run.json)). The script created a computer and installed Python and pytest in 22 seconds. One test failed: on Windows, Python's text mode wrote `\r\n` line endings, so the file's hash didn't match. The run took 34 seconds.
- **After the fix** ([`results/after-the-fix.json`](results/after-the-fix.json)). The fix is one argument: `open(path, "w", encoding="utf-8", newline="\n")`. The next run started the stopped computer in 2.5 seconds and skipped setup. Both tests passed in 0.7 seconds. The whole run took 6 seconds, including deleting the computer.
- **A forced timeout.** We added a test that sleeps for two minutes and ran with `--timeout 20`. The script reported the timeout, saved pytest's output up to that point (the two tests that passed), exited 1 and stopped the computer.
- **An editable install.** A separate project whose `requirements.txt` starts with `-e .` installed itself and passed.

An earlier version of the script showed what a timeout can leave behind. The timeout ended PowerShell, but the Python it started kept running. A stopped computer keeps memory, so on the next start that Python still held the project folder open, and the copy failed. The script now ends leftover Python before each run and after a timeout. To check this, we left two Python processes running in the project folder; the next run ended them and passed.

Billing recorded 73 seconds for the computer that ran the final script three times ($0.0067 at $0.33 an hour). It cost nothing while stopped.

## Limits

- Panes computers run Windows Server 2025, not Windows 10 or 11.
- Commands run as the system account, with no signed-in desktop. Temporary files go under `C:\Windows\Temp`. Tests that open windows need `desktop=True` in `machine.exec()`.
- To test another Python version, change `PYTHON_URL` and `PYTHON_SHA256` together, and use a new `--name`. A computer that already has `C:\py` keeps its Python.
- Packages with no Windows wheel try to compile, and there is no C compiler on the computer.
- If your tests start programs other than Python, end those after a timeout too.

Pricing: prepaid from $5 by card, billed per second while a computer runs, no subscription.
