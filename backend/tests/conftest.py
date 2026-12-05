import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import anyio.to_thread
import pytest
from starlette.datastructures import Headers

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

TEST_DB_URL = os.environ.get("TEST_DATABASE_URL", "sqlite+pysqlite:///:memory:")
os.environ.setdefault("DATABASE_URL", TEST_DB_URL)
os.environ.setdefault("DISABLE_REDIS", "1")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.database.base import Base  # noqa: E402
from app.database.session import get_db  # noqa: E402
import app.models  # noqa: E402, F401
from app.main import app  # noqa: E402

connect_args = {"check_same_thread": False} if TEST_DB_URL.startswith("sqlite") else {}
engine_kwargs = {"poolclass": StaticPool} if TEST_DB_URL.startswith("sqlite") else {}

test_engine = create_engine(TEST_DB_URL, connect_args=connect_args, **engine_kwargs)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def _run_coro_inline(coro):
    """Drive an async coroutine to completion without an OS socketpair event loop."""
    try:
        while True:
            coro.send(None)
    except StopIteration as stop:
        return stop.value


class _InlineResponse:
    def __init__(self, status_code: int, headers: Dict[str, str], content: bytes):
        self.status_code = status_code
        self.headers = headers
        self.content = content

    @property
    def text(self) -> str:
        return self.content.decode("utf-8", errors="replace")

    def json(self) -> Any:
        return json.loads(self.content.decode("utf-8"))


class InlineASGITestClient:
    """Pure-Python ASGI client for sandboxed environments where OS socketpair is blocked."""

    def __init__(self, asgi_app):
        self.asgi_app = asgi_app

    def request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        json_body: Any = None,
        content: Optional[bytes] = None,
        data: Optional[Dict[str, Any]] = None,
        files: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> _InlineResponse:
        raw_headers = {k.lower(): v for k, v in (headers or {}).items()}
        body = b""

        if content is not None:
            body = content if isinstance(content, bytes) else content.encode("utf-8")
        elif json_body is not None:
            body = json.dumps(json_body).encode("utf-8")
            raw_headers.setdefault("content-type", "application/json")
        elif files is not None or data is not None:
            import uuid

            boundary = f"----VillageOneBoundary{uuid.uuid4().hex}"
            parts = []
            for k, v in (data or {}).items():
                if v is None:
                    continue
                parts.append(
                    f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode("utf-8")
                )
            for k, file_tuple in (files or {}).items():
                fname, fbytes, ctype = file_tuple
                parts.append(
                    (
                        f"--{boundary}\r\n"
                        f"Content-Disposition: form-data; name=\"{k}\"; filename=\"{fname}\"\r\n"
                        f"Content-Type: {ctype}\r\n\r\n"
                    ).encode("utf-8")
                    + fbytes
                    + b"\r\n"
                )
            parts.append(f"--{boundary}--\r\n".encode("utf-8"))
            body = b"".join(parts)
            raw_headers["content-type"] = f"multipart/form-data; boundary={boundary}"

        raw_headers.setdefault("content-length", str(len(body)))
        raw_headers.setdefault("host", "testserver")

        query_string = urlencode(params or {}, doseq=True).encode("ascii")
        scope = {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1",
            "method": method.upper(),
            "scheme": "http",
            "path": path,
            "raw_path": path.encode("ascii"),
            "query_string": query_string,
            "headers": [(k.encode("latin-1"), v.encode("latin-1")) for k, v in raw_headers.items()],
            "client": ("127.0.0.1", 50000),
            "server": ("testserver", 80),
        }

        body_sent = False

        async def receive():
            nonlocal body_sent
            if not body_sent:
                body_sent = True
                return {"type": "http.request", "body": body, "more_body": False}
            return {"type": "http.disconnect"}

        status_code = 500
        resp_headers: Dict[str, str] = {}
        resp_chunks: list[bytes] = []

        async def send(message):
            nonlocal status_code, resp_headers
            if message["type"] == "http.response.start":
                status_code = message["status"]
                resp_headers = {
                    k.decode("latin-1").lower(): v.decode("latin-1")
                    for k, v in Headers(raw=message.get("headers", [])).raw
                }
            elif message["type"] == "http.response.body":
                resp_chunks.append(message.get("body", b""))

        async def _inline_run_sync(func, *args, **kwargs):
            return func(*args)

        orig_run_sync = anyio.to_thread.run_sync
        anyio.to_thread.run_sync = _inline_run_sync  # type: ignore
        try:
            _run_coro_inline(self.asgi_app(scope, receive, send))
        finally:
            anyio.to_thread.run_sync = orig_run_sync  # type: ignore

        return _InlineResponse(status_code=status_code, headers=resp_headers, content=b"".join(resp_chunks))

    def get(self, path: str, **kwargs):
        return self.request("GET", path, **kwargs)

    def post(self, path: str, json=None, **kwargs):
        return self.request("POST", path, json_body=json, **kwargs)

    def patch(self, path: str, json=None, **kwargs):
        return self.request("PATCH", path, json_body=json, **kwargs)

    def delete(self, path: str, **kwargs):
        return self.request("DELETE", path, **kwargs)


@pytest.fixture(scope="function")
def db_session():
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture(scope="function")
def client(db_session):
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()
