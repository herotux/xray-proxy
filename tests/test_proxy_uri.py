from __future__ import annotations

import base64
from contextlib import nullcontext
import json
from io import BytesIO
from urllib.parse import quote

import pytest

from xray_proxy import ProxyError, SubscriptionFailoverSession, SubscriptionProxy, XrayProxy, parse_proxy_uri
from xray_proxy.proxy import _xray_rejected_vless_tag


def test_parse_vless_tls_websocket():
    config = parse_proxy_uri(
        "vless://11111111-1111-4111-8111-111111111111@example.com:443"
        "?type=ws&security=tls&host=cdn.example.com&path=%2Fedge&sni=cdn.example.com"
    )
    assert config["protocol"] == "vless"
    server = config["settings"]["vnext"][0]
    assert server["address"] == "example.com"
    assert server["port"] == 443
    assert server["users"][0]["id"] == "11111111-1111-4111-8111-111111111111"
    assert config["streamSettings"]["network"] == "ws"
    assert config["streamSettings"]["tlsSettings"]["serverName"] == "cdn.example.com"


def test_parse_vmess_base64():
    payload = {
        "add": "vmess.example.com", "port": "8443",
        "id": "11111111-1111-4111-8111-111111111111",
        "aid": "0", "net": "ws", "tls": "tls", "host": "cdn.example.com",
        "path": "/v2",
    }
    encoded = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    config = parse_proxy_uri("vmess://" + encoded)
    assert config["protocol"] == "vmess"
    assert config["settings"]["vnext"][0]["port"] == 8443
    assert config["streamSettings"]["wsSettings"]["path"] == "/v2"


@pytest.mark.parametrize("uri", [
    "https://example.com", "vless://example.com:443",
    "vless://uuid@example.com:99999?type=tcp",
])
def test_rejects_invalid_or_unsupported_uri(uri):
    with pytest.raises((ProxyError, ValueError)):
        parse_proxy_uri(uri)


def test_listener_rejects_non_loopback_host():
    with pytest.raises(ValueError):
        XrayProxy("vless://uuid@example.com:443", host="0.0.0.0")


def test_public_api_exports_all_proxy_modes():
    assert XrayProxy is not None
    assert SubscriptionProxy is not None
    assert SubscriptionFailoverSession is not None


def test_subscription_skips_incompatible_public_ip_and_deduplicates(monkeypatch, tmp_path):
    uris = [
        "vless://11111111-1111-4111-8111-111111111111@8.8.8.8:443?security=none",
        "vless://11111111-1111-4111-8111-111111111111@192.0.0.8:443?security=none",
        "vless://11111111-1111-4111-8111-111111111111@private.example:443?security=none",
        "vless://11111111-1111-4111-8111-111111111111@private.example:443?security=none",
        "vless://11111111-1111-4111-8111-111111111111@secure.example:443?security=tls",
        "vless://11111111-1111-4111-8111-111111111111@10.0.0.2:443?security=none",
    ]

    class Response(BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            self.close()

    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda *args, **kwargs: Response("\n".join(uris).encode()),
    )
    proxy = SubscriptionProxy(
        "https://provider.example/sub",
        ranking_file=str(tmp_path / "ranking.json"),
    )

    with pytest.warns(UserWarning, match="2 incompatible VLESS node"):
        nodes = proxy._download_nodes()

    assert [node["settings"]["vnext"][0]["address"] for node in nodes] == [
        "private.example",
        "secure.example",
        "10.0.0.2",
    ]


def test_subscription_errors_when_all_nodes_are_incompatible(monkeypatch, tmp_path):
    uri = "vless://11111111-1111-4111-8111-111111111111@8.8.8.8:443?security=none"

    class Response(BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            self.close()

    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda *args, **kwargs: Response(uri.encode()),
    )
    proxy = SubscriptionProxy(
        "https://provider.example/sub",
        ranking_file=str(tmp_path / "ranking.json"),
    )

    with pytest.raises(ProxyError, match="همهٔ لینک‌های VLESS"):
        proxy._download_nodes()


def test_xray_rejected_vless_tag_is_detected_only_for_known_policy_error():
    message = (
        "failed to build outbound config with tag sub-70 > "
        "vless without TLS or other encryption is prohibited"
    )
    assert _xray_rejected_vless_tag(message) == "sub-70"
    assert _xray_rejected_vless_tag("failed to build outbound config with tag sub-70") is None


def test_subscription_retries_without_xray_rejected_node(monkeypatch, tmp_path):
    proxy = SubscriptionProxy(
        "https://provider.example/sub",
        probe_warmup=0,
        ranking_file=str(tmp_path / "ranking.json"),
    )
    nodes = [
        {"tag": "sub-1", "protocol": "vless"},
        {"tag": "sub-2", "protocol": "vless"},
    ]
    proxy._download_nodes = lambda: nodes
    proxy.nodes = nodes

    class Process:
        def __init__(self, running):
            self.running = running
            self.returncode = None if running else 1

        def poll(self):
            return None if self.running else self.returncode

        def terminate(self):
            self.running = False
            self.returncode = 0

        def wait(self, timeout=None):
            return self.returncode

        def kill(self):
            self.terminate()

    calls = 0

    def fake_popen(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            kwargs["stdout"].write(b"deprecated warning\n" * 1000)
            kwargs["stdout"].write(
                b"failed to build outbound config with tag sub-2 > "
                b"vless without TLS or other encryption is prohibited"
            )
            return Process(running=False)
        return Process(running=True)

    monkeypatch.setattr("xray_proxy.proxy.subprocess.Popen", fake_popen)
    monkeypatch.setattr("xray_proxy.proxy.socket.create_connection", lambda *a, **k: nullcontext())

    with pytest.warns(UserWarning, match="Xray rejected incompatible VLESS node sub-2"):
        proxy.start()

    assert calls == 2
    assert [node["tag"] for node in proxy.nodes] == ["sub-1"]
    proxy.stop()
