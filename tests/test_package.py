"""The scuti_bard package: speaking, voice checks and the HTTP connector. No model is loaded."""

import io
import subprocess
import sys
import wave

import httpx
import pytest

from scuti_bard import (Bard, EngineFailed, HttpConnector, ParadeeConnector, TextRejected, VoiceUnavailable,
                        VOICES, prepare)


def wav(seconds: float = 0.5, rate: int = 8000) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\0\0" * int(rate * seconds))
    return out.getvalue()


def connector(handler, token: str = "secret") -> HttpConnector:
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return HttpConnector("http://router.local:29656/", token, client=client)


def router(seen: list, status: int = 200):
    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path == "/v1/models":
            return httpx.Response(200, json={"data": [{"id": "paradee", "slot": "speech"}]})
        return httpx.Response(status, content=wav() if status == 200 else b"internal detail")
    return handle


def test_prepare_strips_markdown_and_bounds_length():
    assert prepare("# Hi\n**there** [docs](http://x) ```code```", 100) == "Hi there docs"
    with pytest.raises(TextRejected):
        prepare("```only code```", 100)
    with pytest.raises(TextRejected):
        prepare("abcdef", 3)


def test_import_needs_no_model_or_web_server():
    code = ("import sys, scuti_bard; "
            "print([m for m in ('scuti_tts_paradee', 'mcp', 'uvicorn', 'starlette') if m in sys.modules])")
    assert subprocess.check_output([sys.executable, "-c", code], text=True).strip() == "[]"


async def test_speak_sends_the_request_and_returns_wav():
    seen = []
    speech = await Bard(connector(router(seen))).speak("Hello")
    assert (speech.voice, speech.format, speech.duration_s) == ("af_heart", "wav", 0.5)
    post = seen[-1]
    assert post.url == "http://router.local:29656/v1/audio/speech"
    assert post.headers["authorization"] == "Bearer secret"
    assert post.read() == b'{"input":"Hello","voice":"af_heart","response_format":"wav"}'


async def test_unknown_voice_and_format_are_refused_before_any_call():
    seen = []
    bard = Bard(connector(router(seen)))
    with pytest.raises(VoiceUnavailable):
        await bard.speak("Hello", "en_US-lessac-medium")
    with pytest.raises(ValueError):
        await bard.speak("Hello", format="ogg")
    assert seen == []


@pytest.mark.parametrize("status,error", [(401, EngineFailed), (404, VoiceUnavailable), (422, EngineFailed),
                                          (500, EngineFailed), (302, EngineFailed)])
async def test_http_failures_hide_the_server(status, error):
    with pytest.raises(error) as caught:
        await Bard(connector(router([], status))).speak("Hello")
    assert "router.local" not in str(caught.value) and "internal detail" not in str(caught.value)
    assert "secret" not in str(caught.value)


async def test_identity_and_ready_follow_the_router():
    good = connector(router([]))
    assert await good.identity() == "http:http://router.local:29656:paradee"
    assert await good.ready()
    for body in ({"data": None}, {"data": []}, {}):
        bad = connector(lambda request, body=body: httpx.Response(200, json=body))
        assert await bad.identity() is None and not await bad.ready()
    broken = HttpConnector("http://[not-a-url", client=httpx.AsyncClient())
    assert not await broken.ready()


async def test_builtin_is_the_default_and_never_downloads_by_itself(tmp_path):
    bard = Bard(models_dir=tmp_path)
    assert isinstance(bard._connector, ParadeeConnector)
    assert not await bard.ready()
    with pytest.raises(EngineFailed, match="[Dd]ownload"):
        await bard.speak("Hello")
    assert list(tmp_path.iterdir()) == []


async def test_given_voices_replace_the_built_in_ones():
    custom = HttpConnector("http://x", voices=["nova"], client=httpx.AsyncClient(transport=httpx.MockTransport(router([]))))
    assert await Bard(custom).default_voice() == "nova" != VOICES[0]
