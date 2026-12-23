"""The Bard service: routes, cache, the speech slot and the model download. No model is loaded."""

import re

import pytest
from starlette.testclient import TestClient

import scuti_bard.core
from scuti_bard import Bard, HttpConnector, ParadeeConnector
from scuti_bard.service.admin_auth import AdminAuth
from scuti_bard.service.app import build_app
from scuti_bard.service.backend import BardSelection
from scuti_bard.service.config import Settings
from tests.seed import PASSWORD, seed_token
from tests.test_package import wav

TOKEN = {"X-Internal-Token": "tok"}
ANN = {**TOKEN, "X-Requester-Username": "ann"}
BOB = {**TOKEN, "X-Requester-Username": "bob"}
ADMIN = {"X-Admin-Password": PASSWORD}


class Fake:
    def __init__(self, identity="fake:1"):
        self.name, self.calls, self.downloads = identity, [], 0

    async def voices(self):
        return ["af_heart", "am_puck"]

    async def synthesize(self, text, voice):
        self.calls.append((text, voice))
        return wav()

    async def identity(self):
        return self.name

    async def ready(self):
        return True

    async def download(self):
        self.downloads += 1


@pytest.fixture(autouse=True)
def no_ffmpeg(monkeypatch):
    async def encode(data, ffmpeg="ffmpeg"):
        return b"ID3fake"
    monkeypatch.setattr(scuti_bard.core, "encode_mp3", encode)


@pytest.fixture
def settings(tmp_path):
    return seed_token(Settings(data_dir=tmp_path))


def client_for(settings, connector):
    return TestClient(build_app(settings, bard_factory=lambda: Bard(connector)))


def test_speak_caches_per_owner_and_serves_the_file(settings):
    fake = Fake()
    with client_for(settings, fake) as client:
        first = client.post("/api/speak", json={"text": "**Hello**"}, headers=ANN).json()
        second = client.post("/api/speak", json={"text": "Hello"}, headers=ANN).json()
        assert first == second and first["voice"] == "af_heart"
        assert fake.calls == [("Hello", "af_heart")]
        url = f"/api/files/{first['file_id']}"
        assert client.get(url, headers=ANN).content == b"ID3fake"
        assert client.get(url, headers=BOB).status_code == 404
        assert client.post("/api/speak", json={"text": "Hi", "voice": "nova"}, headers=ANN).status_code == 400
        assert client.post("/api/speak", json={"text": "Hi"}, headers=TOKEN).status_code == 401
        assert client.post("/api/speak", json={"text": "Hi"}).status_code == 401


def test_unknown_model_is_never_cached(settings):
    fake = Fake(identity=None)
    with client_for(settings, fake) as client:
        ids = {client.post("/api/speak", json={"text": "Hi"}, headers=ANN).json()["file_id"] for _ in range(2)}
    assert len(ids) == 2 and len(fake.calls) == 2


def test_voices_and_health(settings):
    with client_for(settings, Fake()) as client:
        assert client.get("/health").json() == {"ok": True, "ready": True}
        body = client.get("/api/voices", headers=ANN).json()
        assert body["voices"] == ["af_heart", "am_puck"] == body["models"]["paradee"]


def test_download_needs_the_admin_password(settings):
    fake = Fake()
    with client_for(settings, fake) as client:
        assert client.post("/admin/download").status_code == 401
        assert fake.downloads == 0
        assert client.post("/admin/download", headers=ADMIN).json()["ok"] is True
        assert fake.downloads == 1


def test_without_downloaded_weights_the_service_stays_up(settings):
    with TestClient(build_app(settings)) as client:
        assert client.get("/health").json() == {"ok": True, "ready": False}
        assert client.get("/api/voices", headers=ANN).json()["voices"] == []
        reply = client.post("/api/speak", json={"text": "Hi"}, headers=ANN)
        assert reply.status_code == 503 and str(settings.data_dir) not in reply.text
        assert client.get("/admin/status", headers=ADMIN).status_code == 200


async def test_the_speech_slot_picks_the_connector(settings):
    app = build_app(settings)
    assert app is not None
    from scuti_bard.service.admin_api import Backends
    backends = Backends(settings.state_dir / "backends.json")
    selection = BardSelection(settings, backends, None)
    bard, connected, _ = await selection.current()
    assert not connected and isinstance(bard._connector, ParadeeConnector)
    backends.set("speech", "http://127.0.0.1:29656", "secret")
    bard, connected, _ = await selection.current()
    assert connected and isinstance(bard._connector, HttpConnector)
    assert await bard.voices() == ["af_heart", "bf_isabella", "am_puck", "bm_fable"]


def test_first_run_setup_closes_everything_then_limits_guesses(tmp_path):
    settings = Settings(data_dir=tmp_path)
    with TestClient(build_app(settings)) as client:
        assert client.get("/admin/state").json() == {"needs_setup": True}
        assert client.get("/api/voices", headers=ANN).status_code == 403
        assert client.post("/admin/tokens", headers=ADMIN, json={"name": "x"}).status_code == 401
        code = AdminAuth(tmp_path).reset_password()
        assert client.post("/admin/setup", json={"code": "x" * 32, "password": PASSWORD}).status_code == 401
        assert client.post("/admin/setup", json={"code": code, "password": "short"}).status_code == 422
        assert client.post("/admin/setup", json={"code": code, "password": PASSWORD}).status_code == 200
        assert client.post("/admin/setup", json={"code": code, "password": PASSWORD}).status_code == 409
        assert client.post("/admin/tokens", headers=ADMIN, json={"name": "x"}).status_code == 200
        wrong = {"X-Admin-Password": "not-the-password"}
        codes = [client.get("/admin/status", headers=wrong).status_code for _ in range(6)]
        assert codes == [401] * 5 + [429]


def test_the_admin_page_only_names_files_that_exist(settings):
    with client_for(settings, Fake()) as client:
        page = client.get("/admin/")
        assert "<title>Bard</title>" in page.text
        assert page.headers["cache-control"] == "no-cache"
        files = re.findall(r'(?:src|href)="\./([^"]+)"', page.text)
        replies = {name: client.get(f"/admin/{name}") for name in files}
        assert files and all(reply.status_code == 200 for reply in replies.values())
        scripts = [reply for name, reply in replies.items() if name.endswith(".js")]
        assert scripts and all(reply.headers["content-type"].startswith("text/javascript") for reply in scripts)
        assert client.get("/admin/status").status_code == 401
