from lk_desktop.services import readcast_web_url


def test_missing_config_uses_default_without_creating_files(tmp_path):
    path = tmp_path / "missing" / "config.toml"
    assert readcast_web_url(path) == "http://127.0.0.1:43827"
    assert not path.parent.exists()


def test_custom_readcast_endpoint(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text('[web]\nhost = "localhost"\nport = 32123\n')
    assert readcast_web_url(path) == "http://localhost:32123"


def test_partial_web_config_uses_default_port(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text('[web]\nhost = "localhost"\n')
    assert readcast_web_url(path) == "http://localhost:43827"


def test_explicit_legacy_port_is_respected(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text('[web]\nport = 8765\n')
    assert readcast_web_url(path) == "http://127.0.0.1:8765"
