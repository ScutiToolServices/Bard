"""OpenAI speech, and the admin page's choice of API."""

import io
import json
import wave

import httpx
from mcp.server.fastmcp import FastMCP
from starlette.testclient import TestClient

from scuti_bard import OpenAIConnector
from tests.seed import PASSWORD, set_password
from scuti_bard.service.admin_api import Backends, Slot, Usage, register
from scuti_bard.service.tokens import TokenStore


async def test_openai_speech_names_the_model_and_offers_its_own_voices():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, content=b"\x01\x00" * 2400)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    connector = OpenAIConnector("tts-1", "k", client=client)
    assert "alloy" in await connector.voices() and "af_heart" not in await connector.voices()
    wav = await connector.synthesize("hello", "alloy")
    with wave.open(io.BytesIO(wav)) as audio:
        assert (audio.getframerate(), audio.getnframes()) == (24000, 2400)
    assert str(seen[0].url) == "https://api.openai.com/v1/audio/speech"
    assert json.loads(seen[0].content) == {"model": "tts-1", "input": "hello", "voice": "alloy", "response_format": "pcm"}


def test_the_speech_slot_takes_openai_but_not_anthropic(tmp_path):
    async def probe(url, token):
        return "ok"

    async def status():
        return []

    backends, mcp = Backends(tmp_path / "backends.json"), FastMCP("t")
    register(mcp, service="Bard", auth=set_password(tmp_path), usage=Usage(), backends=backends,
             tokens=TokenStore(tmp_path / "tokens.json", "t_"), status=status,
             slots=[Slot("speech", "Speech", "help", probe, apis=("localrouter", "openai"))])
    client, headers = TestClient(mcp.streamable_http_app()), {"X-Admin-Password": PASSWORD}
    body = {"url": "", "token": "k", "model": "m1"}
    assert client.put("/admin/backends/speech", headers=headers, json={**body, "api": "anthropic"}).status_code == 422
    assert client.put("/admin/backends/speech", headers=headers, json={**body, "api": "openai"}).status_code == 200
    assert backends.get("speech") == ("https://api.openai.com", "k")
    assert backends.provider("speech") == ("openai", "m1")
