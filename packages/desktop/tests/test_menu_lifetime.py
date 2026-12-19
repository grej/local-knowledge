"""Exercise real rumps menus without starting the app, services, or database."""

from types import SimpleNamespace
from unittest.mock import Mock

import objc
import pytest
from rumps.rumps import Menu, NSApp

from lk_desktop import app as desktop
from lk_desktop.services import SERVICE_MAP
from lk_desktop.supervisor import ServiceState
from localknowledge.tts import TTSModelStatus


@pytest.fixture
def app(monkeypatch, tmp_path):
    states = {slug: ServiceState() for slug in SERVICE_MAP}
    config = SimpleNamespace(auto_start_services=False, open_client_on_start=False)

    def init_menu_only(self, *args, **kwargs):
        self._menu = Menu()

    monkeypatch.setattr(desktop.rumps.App, "__init__", init_menu_only)
    monkeypatch.setattr(desktop.Config, "load", lambda: SimpleNamespace(base_dir=tmp_path))
    monkeypatch.setattr(desktop.DesktopConfig, "load", lambda _: config)
    monkeypatch.setattr(desktop, "ProcessSupervisor", lambda _: SimpleNamespace(states=states))
    monkeypatch.setattr(desktop, "is_installed", lambda: False)
    monkeypatch.setattr(NSApp, "_ns_to_py_and_callback", {})
    return desktop.LKDesktopApp()


def test_refresh_reuses_registered_menu_items(app):
    # rumps 0.4 keeps native items in this table even after Menu.clear().
    registry = NSApp._ns_to_py_and_callback
    tts = app.supervisor.states["kokoro-edge"]
    readcast = app.supervisor.states["readcast"]
    app._doc_count = 0
    tts.status = "setup_required"
    app._refresh_menu()  # Warm both optional rows.
    warm = set(registry)

    for _ in range(1000):
        with objc.autorelease_pool():
            app._refresh_menu()
    assert set(registry) == warm
    assert len(warm) == 13  # Four services, stats, download and seven permanent actions.

    for i in range(1000):
        with objc.autorelease_pool():
            stats = bool(i % 2)
            setup = i % 4 >= 2
            app._doc_count = i if stats else None
            tts.status = "setup_required" if setup else "running"
            readcast.status = ("running", "error", "starting")[i % 3]
            app._refresh_menu()
            assert len(app.menu) == app.menu._menu.numberOfItems() == 14 + 2 * stats + setup
            assert ("stats" in app.menu) == stats
            assert ("download" in app.menu) == setup
    assert set(registry) == warm


def test_setup_required_menu_exposes_download_action(app, monkeypatch):
    assert len(app.menu) == 14
    assert all(app.menu[slug].callback is None for slug in SERVICE_MAP)
    assert app.menu["start"].callback == app._start_all
    assert app.menu["stop"].callback == app._stop_all
    assert app.menu["quit"].callback == app._quit

    notify = Mock()
    monkeypatch.setattr(desktop.rumps, "notification", notify)
    app._mark_model_setup_required(TTSModelStatus("kokoro-82m", False, 0, 341_747_187))
    app.menu_tick(None)
    assert app.menu["kokoro-edge"].title == "○ TTS Engine    Model download required (341.7 MB)"
    assert app.menu["download"].title == "Download TTS Model (341.7 MB)…"
    assert app.menu["download"].callback == app._start_all
    assert app.menu["start"].title == "Start All Services"
    assert app.menu["upgrade"].title == "Upgrade Local Knowledge…"
    assert app.menu["client"].title == "Open Client on Startup"

    tts = app.supervisor.states["kokoro-edge"]
    tts.status = "starting"
    tts.detail = "Downloading model (50%)"
    app.menu_tick(None)
    assert "download" not in app.menu
    assert "Downloading model (50%)" in app.menu["kokoro-edge"].title
    notify.assert_called_once()


def test_refresh_updates_in_place_without_rebuilding(app, monkeypatch):
    app._doc_count = 0
    app._refresh_menu()
    stats = app.menu["stats"]
    assert "0 documents" in stats.title
    assert not app.menu["login"].state and not app.menu["client"].state

    # Rebuilding the menu would create fresh separators even if all rows were cached.
    separator = app.menu["after-stats"]
    app._refresh_menu()
    assert app.menu["after-stats"] is separator
    app._doc_count, app._project_count = 42, 3
    app.desktop_config.open_client_on_start = True
    monkeypatch.setattr(desktop, "is_installed", lambda: True)
    app._refresh_menu()
    assert app.menu["after-stats"] is separator
    assert app.menu["stats"] is stats
    assert "42 documents · 3 projects" in stats.title
    assert app.menu["login"].state and app.menu["client"].state


@pytest.mark.parametrize("slug", ["readcast", "lk-ui"])
def test_web_action_tracks_service_health(app, monkeypatch, slug):
    opened = []
    monkeypatch.setattr(desktop, "_open_native_client", lambda: False)
    monkeypatch.setattr(desktop.webbrowser, "open", opened.append)
    item = app.menu[slug]
    state = app.supervisor.states[slug]
    state.status = "running"
    app._refresh_menu()
    item.callback(item)
    assert opened == [SERVICE_MAP[slug].web_url]

    state.status = "error"
    state.detail = "offline"
    app._refresh_menu()
    assert item.callback is None
    assert "Error: offline" in item.title

    state.status = "running"
    app._refresh_menu()
    assert app.menu[slug] is item
    item.callback(item)
    assert opened == [SERVICE_MAP[slug].web_url] * 2


def test_only_readcast_opens_installed_native_client(app, monkeypatch):
    native = Mock(return_value=True)
    browser = Mock()
    monkeypatch.setattr(desktop, "_open_native_client", native)
    monkeypatch.setattr(desktop.webbrowser, "open", browser)
    for slug in ("readcast", "lk-ui"):
        app.supervisor.states[slug].status = "running"
    app._refresh_menu()
    app.menu["readcast"].callback(app.menu["readcast"])
    native.assert_called_once()
    browser.assert_not_called()
    app.menu["lk-ui"].callback(app.menu["lk-ui"])
    native.assert_called_once()
    browser.assert_called_once_with(SERVICE_MAP["lk-ui"].web_url)
