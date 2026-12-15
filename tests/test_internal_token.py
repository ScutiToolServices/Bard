import os

from scuti_bard.service.admin_auth import AdminAuth
from scuti_bard.service.internal_token import INTERNAL_TOKEN_ENV, load_internal_token
from scuti_bard.service.middleware import TokenMiddleware
from scuti_bard.service.tokens import TokenStore
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route
from starlette.testclient import TestClient


def test_the_token_is_made_once_and_an_empty_file_is_replaced(tmp_path):
    path = tmp_path / "shared" / "token"
    env = {INTERNAL_TOKEN_ENV: str(path)}
    assert load_internal_token({}) is None
    first = load_internal_token(env)
    assert len(first) == 64 and load_internal_token(env) == first
    if os.name == "posix":
        assert path.stat().st_mode & 0o777 == 0o600
    path.write_text("")
    assert len(load_internal_token(env)) == 64
    assert list(path.parent.iterdir()) == [path]  # no temporary file left


def test_the_internal_token_opens_only_after_setup(tmp_path):
    auth = AdminAuth(tmp_path)
    app = Starlette(routes=[Route("/api/x", lambda request: PlainTextResponse("ok"))])
    app.add_middleware(TokenMiddleware, tokens=TokenStore(tmp_path / "tokens.json", "t_"),
                       auth=auth, internal_token="internal-secret")
    client = TestClient(app)
    header = {"X-Internal-Token": "internal-secret"}
    refused = client.get("/api/x", headers=header)
    assert refused.status_code == 403 and refused.json() == {"error": "Admin setup is required"}
    assert auth.setup(auth.reset_password(), "correct-horse-battery")
    assert client.get("/api/x", headers=header).status_code == 200
    assert client.get("/api/x", headers={"X-Internal-Token": "internal-secreT"}).status_code == 401
    assert client.get("/api/x").status_code == 401
