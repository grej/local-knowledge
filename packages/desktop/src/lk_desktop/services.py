"""Service definitions for the Local Knowledge ecosystem."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import tomllib


def readcast_web_url(config_path: Path | None = None) -> str:
    """Use the same endpoint as `readcast web`, without creating config or data."""
    path = config_path or Path("~/.readcast/config.toml").expanduser()
    try:
        with path.open("rb") as handle:
            web = tomllib.load(handle).get("web", {})
    except FileNotFoundError:
        web = {}
    host = web.get("host", "127.0.0.1")
    port = web.get("port", 43827)
    return f"http://{host}:{port}"


READCAST_WEB_URL = readcast_web_url()


@dataclass(slots=True)
class ServiceDef:
    slug: str
    display_name: str
    start_cmd: list[str] | None
    health_url: str | None = None
    stop_cmd: list[str] | None = None
    web_url: str | None = None
    depends_on: list[str] = field(default_factory=list)


SERVICES: list[ServiceDef] = [
    ServiceDef(
        slug="kokoro-edge",
        display_name="TTS Engine",
        start_cmd=None,
        health_url=None,
        stop_cmd=None,
    ),
    ServiceDef(
        slug="readcast",
        display_name="Readcast",
        start_cmd=["readcast", "web", "--no-open"],
        health_url=f"{READCAST_WEB_URL}/api/status",
        web_url=READCAST_WEB_URL,
        depends_on=["kokoro-edge"],
    ),
    ServiceDef(
        slug="lk-ui",
        display_name="Knowledge Base",
        start_cmd=["lk-ui"],
        health_url="http://127.0.0.1:8321/",
        web_url="http://127.0.0.1:8321",
    ),
    ServiceDef(
        slug="lk-mcp",
        display_name="MCP Server",
        start_cmd=["lk-mcp"],
        health_url="http://127.0.0.1:8322/sse",
    ),
]

SERVICE_MAP: dict[str, ServiceDef] = {s.slug: s for s in SERVICES}
