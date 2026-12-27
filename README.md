<a href="https://usepanes.com">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/panes-dark.svg">
    <img src="assets/panes-light.svg" alt="Panes" width="180">
  </picture>
</a>

# Panes for Claude, Claude Code, Codex, Gemini CLI, Cursor and Cline

[Panes](https://usepanes.com) gives AI agents persistent Windows computers. Your agent runs on macOS, Linux or in the cloud; the Windows work runs on a Panes computer it controls through MCP. Use it for desktop Excel, Word and PowerPoint, Windows-only software with no API (QuickBooks Desktop, SAP GUI, tax suites, legacy line-of-business apps), installer and desktop app tests, and PowerShell on a real Windows desktop. You watch or take over in a browser viewer.

This repository holds the Panes plugin for Claude Code, the Panes extension for Gemini CLI and the setup for Claude and other MCP clients. The MCP server is hosted at `https://api.usepanes.com/mcp/agent` (Streamable HTTP). It is also listed in the [Official MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.logancsack%2Fpanes/versions/latest) as `io.github.logancsack/panes`.

## 1. Get a key

Create an account and an API key at [usepanes.com/signup](https://usepanes.com/signup), then set it where your agent starts:

```bash
export PANES_API_KEY=...
```

Usage is prepaid from $5 by card and billed per second while a computer runs: 2 vCPU / 4 GB is $0.33 an hour, and 4 vCPU / 16 GB with Excel, Word and PowerPoint installed is $0.75. A stopped computer keeps its state and costs nothing. No subscription.

Without a key the server still answers `catalog`, `signup` and `signup_verify`, so an agent can check prices or create an account through an inbox you control.

## 2. Connect your agent

### Claude Code (plugin)

```bash
claude plugin marketplace add logancsack/panes-plugins
claude plugin install panes@panes
```

The plugin adds the `panes` MCP server and a `windows-computer` skill that tells Claude when to use a Windows computer, how to keep cost down, and the Office licensing rules. To add only the server:

```bash
claude mcp add --transport http panes https://api.usepanes.com/mcp/agent \
  --header "Authorization: Bearer $PANES_API_KEY"
```

### Codex

```bash
codex mcp add panes --url https://api.usepanes.com/mcp/agent --bearer-token-env-var PANES_API_KEY
```

### Gemini CLI (extension)

```bash
gemini extensions install https://github.com/logancsack/panes-plugins
```

The install asks for your Panes API key and keeps it in your system keychain. Leave it empty to look at prices or sign up from Gemini first, then set it with `gemini extensions config panes PANES_API_KEY`. The extension adds the `panes` MCP server and the same Windows computer instructions as the Claude Code skill.

### Cursor

This repo is also a Cursor plugin marketplace (`.cursor-plugin/marketplace.json`), with the plugin in `plugins/panes`. After you install it, set `PANES_API_KEY` under **Plugins** → **Configure**.

To add only the MCP server, add this to `~/.cursor/mcp.json` or `.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "panes": {
      "url": "https://api.usepanes.com/mcp/agent",
      "headers": { "Authorization": "Bearer ${env:PANES_API_KEY}" }
    }
  }
}
```

### Cline

Add to `cline_mcp_settings.json`, with your key in place of `YOUR_PANES_API_KEY`:

```json
{
  "mcpServers": {
    "panes": {
      "type": "streamableHttp",
      "url": "https://api.usepanes.com/mcp/agent",
      "headers": { "Authorization": "Bearer YOUR_PANES_API_KEY" },
      "disabled": false,
      "autoApprove": []
    }
  }
}
```

### Claude, Claude Desktop and Cowork (custom connector)

In Claude, open **Customize** → **Connectors**, click **+ Add**, then **Add custom connector**. Enter `https://api.usepanes.com/mcp/agent` and click **Continue**. Under **Sign-in method** choose **API key**, set **Send as** to **Authorization: Bearer**, paste your key and click **Add**. Turn Panes on in a conversation from **+** → **Connectors**.

These steps are for individual plans. On Team and Enterprise plans, an owner should add `https://api.usepanes.com/mcp` with **OAuth** instead, so each member signs in with their own Panes account and approves each action on Panes. An API-key connector added for the whole organization gives every member full control of that Panes account, including creating new API keys. Custom connectors can't use Claude's file transfers, so files move through the Panes file tools (up to 1 MiB each). Steps follow [Anthropic's custom connector guide](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp); see also [Give Claude a Windows computer](https://usepanes.com/use-cases/claude-connector).

### Any other MCP client

Streamable HTTP at `https://api.usepanes.com/mcp/agent`, with the header `Authorization: Bearer <key>`.

## 3. Try it

Ask your agent:

- "Use Panes to open this workbook in desktop Excel, refresh its Power Query connections and send back the updated file."
- "Create a Panes Windows computer, install our MSI, launch the app and screenshot the first screen."
- "Run this PowerShell script on a Panes Windows computer and show me the output."

For CI, [`examples/windows-installer-test`](examples/windows-installer-test) is a Python script that installs an MSI or EXE on a fresh computer, checks it, saves a screenshot and deletes the computer.

[`examples/drive-desktop-app`](examples/drive-desktop-app) drives a desktop app with no API: it finds Notepad's boxes and buttons by name, saves a file through the Save As dialog and checks the downloaded file.

[`examples/run-tests-on-windows`](examples/run-tests-on-windows) runs a Python project's tests on Windows from a Linux or Mac agent, and keeps the computer stopped between runs so later runs skip setup.

[`examples/claude-computer-use`](examples/claude-computer-use) connects Claude's computer use tool to a Panes computer: a driver for the Anthropic Python SDK's computer toolset, a script that gives Claude a task, and the tests we ran.

Tools include `catalog`, `account`, `machine_create`, `exec`, `file_read`, `file_write`, `screenshot`, `input`, `viewer`, `snapshot`, `fork`, `template_create` and `machine_stop`.

## Limits to know

- Panes computers run Windows Server 2025 with Remote Desktop Services, not a client edition of Windows.
- Excel, Word and PowerPoint activate only with your own Microsoft 365 plan that includes shared computer activation: Apps for enterprise, E3, E5 or Business Premium. Business Standard and Basic open view-only. Office automation with no person present needs Microsoft's Unattended License, which cannot be used on shared servers like Panes. See [Office and licensing](https://usepanes.com/docs/office).
- You install and license any other software yourself.
- Computers reach the internet but not private networks, the host or each other, and nothing on the internet can connect in. Outbound port 25 is blocked. No GPU.

## Links

[Docs](https://usepanes.com/docs) · [Quickstart for agents](https://usepanes.com/docs/quickstart.md) · [llms.txt](https://usepanes.com/llms.txt) · [Privacy](https://usepanes.com/privacy) · [Terms](https://usepanes.com/terms) · support@usepanes.com

Panes is a product of Renaissance Superintelligence Corporation. The plugin files in this repository are MIT licensed.
