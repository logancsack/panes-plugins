# Installing the Panes MCP server (instructions for AI agents)

Panes is a hosted, remote MCP server. There is nothing to clone, build, download or install, and no command to run. Setup is one entry in the MCP settings file.

## Cline

1. Read the user's existing `cline_mcp_settings.json` first. Keep every server already in it.
2. Add this entry under `mcpServers`. If your instructions name the server (Cline's marketplace uses `github.com/logancsack/panes-plugins`), use that name as the key instead of `panes`:

```json
"panes": {
  "type": "streamableHttp",
  "url": "https://api.usepanes.com/mcp/agent",
  "headers": { "Authorization": "Bearer YOUR_PANES_API_KEY" },
  "disabled": false,
  "autoApprove": []
}
```

3. The key:
   - If the user gives you a Panes API key, put it in place of `YOUR_PANES_API_KEY`. Don't echo it back or write it anywhere else.
   - If they don't have one, leave the placeholder. The server still connects, and the `catalog`, `signup` and `signup_verify` tools work without a key. The user can also create a key at https://usepanes.com/signup and replace the placeholder later.
4. Check the connection by calling the `catalog` tool. It needs no key and returns the Windows templates and hourly prices.
   - If MCP tools aren't available in this session yet, check from the shell instead. A plain GET returns "Method Not Allowed", which is normal for Streamable HTTP. Call the tool with a POST:

```sh
curl -s https://api.usepanes.com/mcp/agent \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"catalog","arguments":{}}}'
```

   A JSON result listing the `windows` and `windows-16gb` templates means the server is reachable.

## Other clients

- Claude Code: `claude plugin marketplace add logancsack/panes-plugins`, then `claude plugin install panes@panes`.
- Gemini CLI: `gemini extensions install https://github.com/logancsack/panes-plugins`. It asks for the key and stores it in the system keychain.
- Codex: `codex mcp add panes --url https://api.usepanes.com/mcp/agent --bearer-token-env-var PANES_API_KEY`.
- Any client: Streamable HTTP at `https://api.usepanes.com/mcp/agent` with the header `Authorization: Bearer <key>`.

## Before you use it

Panes is a paid service: prepaid credit from $5, then $0.33 an hour for 2 vCPU / 4 GB or $0.75 an hour for 4 vCPU / 16 GB, billed per second while a computer runs. Stopped computers cost nothing. Tell the user the price before creating a computer, and never pay or top up without their explicit approval.
