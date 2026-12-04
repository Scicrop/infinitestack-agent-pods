"""The external app checks X-IS-Identity: the token the IS signs gets in, anything else gets 401."""

import base64
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "service"))
sys.path.insert(0, str(ROOT / "tools"))

import is_identity  # noqa: E402
import main  # noqa: E402
import token_dev  # noqa: E402

KEY = bytes(range(32))
ENCODED = base64.urlsafe_b64encode(KEY).rstrip(b"=").decode("ascii")
APP = "external-demo-pod"
PREFIX = "/api/plugins/" + APP


def client(**env):
    return TestClient(main.create_app(env))


def checked():
    return client(IS_APP_IDENTITY_KEY=ENCODED, IS_PLUGIN_ID=APP, IS_PLUGIN_BASE_PATH=PREFIX)


def token(**kwargs):
    kwargs.setdefault("user", "maria@example.local")
    return token_dev.sign(KEY, kwargs.pop("app", APP), **kwargs)


def test_valid_token_gets_in_and_names_the_caller():
    r = checked().get(PREFIX + "/api/me", headers={"X-IS-Identity": token(role="ADMIN")})
    assert r.status_code == 200
    assert r.json() == {"username": "maria@example.local", "role": "ADMIN", "principal_type": "user"}


@pytest.mark.parametrize("headers", [
    {},
    {"X-IS-Identity": "not-a-token"},
    {"X-IS-Identity": token(ttl=-10)},
    {"X-IS-Identity": token(app="another-app")},
    {"X-IS-Identity": token_dev.sign(bytes(32), APP, "maria@example.local")},
    {"X-IS-User-Id": "maria@example.local", "X-IS-Role": "ADMIN"},
])
def test_without_a_valid_token_it_is_401(headers):
    r = checked().get(PREFIX + "/api/me", headers=headers)
    assert r.status_code == 401
    assert r.json()["code"] == "IDENTITY_REQUIRED"


def test_401_message_follows_the_language():
    r = checked().get(PREFIX + "/", headers={"Accept-Language": "pt-BR,pt;q=0.9"})
    assert r.status_code == 401
    assert r.json()["message"] == is_identity.MESSAGES["pt"]


def test_health_is_open_for_the_probes():
    r = checked().get(PREFIX + "/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "identity": "on"}


def test_token_unsigned_with_alg_none_is_refused():
    header = base64.urlsafe_b64encode(b'{"alg":"none"}').rstrip(b"=").decode()
    payload = token().split(".")[1]
    with pytest.raises(is_identity.IdentityError):
        is_identity.verify(header + "." + payload + ".", KEY, APP)


def test_five_seconds_of_leeway():
    expired = token(ttl=60, now=time.time() - 63)
    assert is_identity.verify(expired, KEY, APP)["sub"] == "maria@example.local"


def test_without_key_nothing_is_checked():
    c = client()
    assert c.get("/api/me").json()["username"] is None
    assert c.get("/health").json()["identity"] == "off"


def test_required_without_key_does_not_start():
    with pytest.raises(RuntimeError, match="IS_APP_IDENTITY_KEY is missing"):
        main.create_app({"IS_IDENTITY_REQUIRED": "1"})


def test_key_without_plugin_id_or_too_short_does_not_start():
    with pytest.raises(RuntimeError, match="IS_PLUGIN_ID"):
        main.create_app({"IS_APP_IDENTITY_KEY": ENCODED})
    with pytest.raises(RuntimeError, match="32 bytes"):
        main.create_app({"IS_APP_IDENTITY_KEY": "c2hvcnQ", "IS_PLUGIN_ID": APP})


def test_websocket_without_token_is_closed_1008():
    from fastapi import WebSocket
    from starlette.websockets import WebSocketDisconnect

    app = main.create_app({"IS_APP_IDENTITY_KEY": ENCODED, "IS_PLUGIN_ID": APP})

    @app.websocket("/ws")
    async def ws(websocket: WebSocket):
        await websocket.accept()
        await websocket.send_text("hi")

    with pytest.raises(WebSocketDisconnect) as closed:
        with TestClient(app).websocket_connect("/ws"):
            pass
    assert closed.value.code == 1008
    with TestClient(app).websocket_connect("/ws", headers={"X-IS-Identity": token()}) as ws_ok:
        assert ws_ok.receive_text() == "hi"

