# local-knowledge

Local-first personal knowledge engine for macOS. One install gives you a shared knowledge
base, hybrid search, a web UI, CLI, MCP server for Claude, and a menu bar app that manages
everything.

## Install

```bash
pixi global install --environment local-knowledge \
  --channel gjennings --channel conda-forge \
  --pinning-strategy no-pin local-knowledge readcast
```

This installs all commands into an isolated environment. No Python, no dependencies to
manage — just the commands.

## Getting started

```bash
lk-desktop
```

A menu bar icon appears. All services start automatically. On first run, the menu shows
the required TTS model download and its progress without blocking the menu. Click
**Readcast** or **Knowledge Base** to open their UIs. The menu bar shows health status
for each service and auto-restarts anything that crashes.

If the standalone **Local Knowledge.app** is installed, it opens after Readcast becomes
healthy. This is enabled by default and can be changed with the menu's **Open Client on
Startup** setting or in `~/.localknowledge/config.toml`:

```toml
[desktop]
open_client_on_start = true
```

To start on login: click the menu bar icon → **Start on Login**.

## Upgrade

Choose **Upgrade Local Knowledge…** from the LK menu, or run:

```bash
lk-desktop upgrade
```

The upgrade command stops only Local Knowledge processes from the installed Pixi
environment, updates both Local Knowledge and Readcast, and then restores the previous
LaunchAgent or manual desktop session. Configuration, databases, models, articles, and
audio under `~/.localknowledge` and `~/.readcast` are not modified.

## What's included

| Command | What it does |
|---------|-------------|
| `lk-desktop` | Menu bar app — starts and monitors all services |
| `lk` | CLI — add documents, search, manage tags and projects |
| `lk-ui` | Web UI at `http://127.0.0.1:8321` — browse and search your knowledge base |
| `lk-mcp` | MCP server — gives Claude (and other LLM tools) access to your knowledge base |

## MCP server for Claude

### Claude Desktop

Claude Desktop spawns MCP servers as subprocesses (stdio only). Add this to
`~/Library/Application Support/Claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "local-knowledge": {
      "command": "<HOME>/.pixi/envs/local-knowledge/bin/lk-mcp",
      "args": ["--stdio"]
    }
  }
}
```

Replace `<HOME>` with your home directory (e.g. `/Users/yourname`). Restart Claude Desktop
after editing.

### Claude Code

`lk-desktop` also runs an SSE server on port 8322 for clients that support HTTP connections:

```bash
claude mcp add local-knowledge http://localhost:8322/sse
```

### Available tools

The MCP server exposes these tools to Claude:

- **search** — hybrid full-text + semantic search across all documents
- **find_connections** — discover semantically related documents
- **get_context** — full context for a project (documents, topics, related projects)
- **ingest** — add text to the knowledge base
- **list_projects** — list projects with document counts and topics
- **tag** / **suggest_projects** — manage document metadata
- **refresh_project_context** — recompute project embeddings

## Products

Local Knowledge is a shared core that multiple products build on. Each product writes to
the same database at `~/.localknowledge/store.db`, so everything is cross-searchable.

- **[readcast](https://github.com/grej/readcast)** — captures web articles, auto-tags them,
  builds a knowledge graph, and generates audio podcasts via local TTS
- **Spock** *(coming soon)* — voice-first mastery tutor with spaced repetition

## Architecture

```
packages/
├── core/       localknowledge-core  — database, embeddings, search engine
├── cli/        lk-cli               — click CLI (lk command)
├── ui/         lk-ui                — FastAPI web interface
├── mcp/        lk-mcp               — MCP server (stdio + SSE)
├── desktop/    lk-desktop           — macOS menu bar app + service supervisor
└── readcast/   readcast-v2          — readcast adapter layer
```

All data lives in `~/.localknowledge/`:

- `store.db` — SQLite database (documents, embeddings, tags, knowledge graph)
- `config.toml` — configuration for all products
- `logs/` — service logs (managed by lk-desktop)

## Local TTS

Local Knowledge and readcast require `kokoro-edge >=0.2.0`. By default the shared TTS
runtime uses HTTP over a current-user Unix socket rather than a TCP port:

```toml
[tts]
transport = "unix"
socket_path = "~/.localknowledge/run/kokoro-edge.sock"
```

Inspect the daemon without exposing a local port:

```bash
curl --fail --unix-socket "$HOME/.localknowledge/run/kokoro-edge.sock" \
  http://kokoro-edge/v1/status
curl --fail --unix-socket "$HOME/.localknowledge/run/kokoro-edge.sock" \
  http://kokoro-edge/v1/voices
```

The runtime directory is restricted to mode `0700` and the socket to `0600`. Missing,
stale, unsafe, or permission-denied socket paths are reported; clients never silently
retry port 7777.

For explicit TCP rollback, set `transport = "tcp"` and
`server_url = "http://127.0.0.1:7777"`, stop the UDS daemon, and start `kokoro-edge`
with `--host 127.0.0.1 --port 7777`.

## Requirements

- macOS 15+, Apple Silicon
- `kokoro-edge >=0.2.0` for TTS

## Development

```bash
git clone https://github.com/grej/local-knowledge.git
cd local-knowledge
pixi install
pixi run test
pixi run lint
```

## Readcast server address

Readcast now defaults to `http://127.0.0.1:43827`. The menu bar launcher and native
app read `[web].host` and `[web].port` from `~/.readcast/config.toml` on startup.
To migrate an existing installation from port 8765, run:

```bash
readcast config set web.port 43827
```

Restart Local Knowledge and reload the Readcast browser extension after changing
the port. Custom ports remain supported through the same setting; set the
extension's server URL to match. Install the updated native app from the GitHub
release if you use the standalone window; the conda package updates the launcher.

## License

Local Knowledge is available under the [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE).
This source-available license excludes Anthropic and the other parties defined in
Section 2. Independent users may choose their own tools under Section 2(c).

Versions through [v0.6.9](https://github.com/grej/local-knowledge/blob/v0.6.9/LICENSE)
were released under the MIT License. This change does not alter permissions
already granted under MIT.
