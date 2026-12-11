---
name: windows-computer
description: "Use when a task needs Windows: desktop Excel, Word or PowerPoint (macros, Power Query, PivotTables, add-ins, native file fidelity), Windows-only desktop software with no API (QuickBooks Desktop, SAP GUI, tax suites, legacy line-of-business apps), Windows installer or desktop app testing, or PowerShell on a real Windows desktop. Runs the work on a Panes Windows computer through the panes MCP server."
---

# Work on a Panes Windows computer

Panes gives you a persistent Windows Server 2025 desktop (Remote Desktop Services) that you control through the `panes` MCP tools. The person you work for can watch or take over in a browser viewer. Usage is prepaid and billed per second, so start computers only when needed and stop them when done.

## Before you start

1. Call `catalog`. It lists templates, hourly prices and `office_status` for each template. Tell the user which size you will use and its hourly price.
2. If `account` fails with an auth error, the user has no key set. Either ask them to create one at https://usepanes.com/signup and set `PANES_API_KEY` in the environment that starts this agent (in Gemini CLI: `gemini extensions config panes PANES_API_KEY`), then restart the session; or, if they want you to do it, use `signup` and `signup_verify` with an inbox they can read. Never ask for or store card numbers. Funding uses `topup_quote` and `topup_pay`, which returns a checkout URL the user opens. Only pay once per quote; if a payment reply is lost, call `topup_status` instead of paying again.
3. Check `account` for balance. If it is too low for the task, tell the user before creating anything.

## Choose a template

- `windows`: 2 vCPU, 4 GB. PowerShell and Edge. Use for PowerShell, browser tasks, installers and most third-party apps.
- `windows-16gb`: 4 vCPU, 16 GB, with Excel, Word and PowerPoint installed. Use for Office work.
- A private template from `templates`: use it when the user already installed and signed in to their software.

## Run the task

1. `machine_create` with a unique `request_key` you keep, `prevent_cloning: true`, and `auto_stop_minutes` (15 is a good default). If the reply is lost, call `machine_request` with the same key; never create again blindly.
2. Run commands with `exec`. PowerShell `script` or an `argv` array. Use `desktop: true` for anything that needs the signed-in desktop, including Office and GUI apps; the default runs as SYSTEM. Check `exit_code`, `stderr` and `timed_out` in every result.
3. Move files with `file_write` and `file_read` (up to 1 MiB through MCP; use the HTTP API or SDKs for larger files).
4. For GUI steps, take a `screenshot`, then send `input` using screenshot pixel coordinates. Keep a full gesture in one `input` call and look at the screen again before the next one.
5. When a person must act (a Microsoft 365 sign-in, an MFA prompt, a license dialog), create a `viewer` link and give it to the user. Wait for them to say they are done.
6. Before a risky step, `snapshot` the computer so you can return to it.
7. When finished, copy results off the computer, then `machine_stop`. A stopped computer keeps its state and has no running charge. Use `machine_delete` only if the user asks; it cannot be undone.

## Office rules

- Excel, Word and PowerPoint activate only with the user's own Microsoft 365 plan that includes shared computer activation: Microsoft 365 Apps for enterprise, E3, E5, Business Premium (and A3/A5). Business Standard, Basic, Personal and Family open view-only. If `office_status` is `sign_in_required`, give the user a viewer link to sign in, then suggest saving the computer as a private template with `template_create` so later computers start signed in.
- Office automation with no person present needs Microsoft's Unattended License, which cannot be used on shared servers like Panes. Keep a person in the loop for Office work.
- Details: https://usepanes.com/docs/office

## Other software

The user installs and licenses their own third-party software and is responsible for its terms. Panes computers reach the internet but not private networks, the host or each other, and nothing on the internet can connect in. A system on the user's office network must be reachable over the internet. Outbound port 25 is blocked. There is no GPU.

## References

- Quickstart: https://usepanes.com/docs/quickstart.md
- MCP setup: https://usepanes.com/docs/mcp
- Full docs for agents: https://usepanes.com/llms.txt
