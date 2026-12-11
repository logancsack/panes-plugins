# Panes plugin

Gives Claude Code, Cursor and other clients that read plugins a persistent Windows computer through the Panes MCP server, plus a skill that tells the agent when and how to use it.

Use it when a task needs Windows: desktop Excel, Word or PowerPoint, Windows-only software with no API such as QuickBooks Desktop or SAP GUI, installer and desktop app tests, or PowerShell on a real Windows desktop. The agent runs commands, moves files, takes screenshots and sends mouse and keyboard input. You watch or take over in a browser viewer.

## Setup

1. Create an account at [usepanes.com/signup](https://usepanes.com/signup) and an API key. Usage is prepaid from $5 and billed per second.
2. Set `PANES_API_KEY` in the environment that starts your agent.
3. Install the plugin:

```bash
claude plugin marketplace add logancsack/panes-plugins
claude plugin install panes@panes
```

In Cursor, install the plugin and set `PANES_API_KEY` under **Plugins** → **Configure** in the dashboard. The plugin's Cursor manifest is in `.cursor-plugin/plugin.json` and its MCP config in `mcp.json`.

Without a key the server still answers `catalog`, `signup` and `signup_verify`, so an agent can show prices or create an account with an inbox you control.

## What is included

- MCP server `panes` at `https://api.usepanes.com/mcp/agent`, authenticated with `Authorization: Bearer $PANES_API_KEY`.
- Skill `windows-computer`: choosing a size, creating and stopping computers, desktop commands, files, screenshots and input, viewer links for sign-ins, and the Office licensing rules.

## Limits to know

Panes computers run Windows Server 2025 with Remote Desktop Services. Excel, Word and PowerPoint activate only with your own Microsoft 365 plan that includes shared computer activation (Apps for enterprise, E3, E5, Business Premium); see [Office and licensing](https://usepanes.com/docs/office). Computers reach the internet but not private networks, and there is no GPU.

[Docs](https://usepanes.com/docs) · [Privacy](https://usepanes.com/privacy) · [Terms](https://usepanes.com/terms) · support@usepanes.com
