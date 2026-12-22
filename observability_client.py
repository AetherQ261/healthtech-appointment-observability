"""Small Infrai client used by the appointment workflow."""

from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: object, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.status = status


@dataclass
class InfraiClient:
    key: str
    base_url: str = "https://api.infrai.cc"

    @classmethod
    def from_environment(cls) -> "InfraiClient":
        return cls(os.environ["INFRAI_API_KEY"])

    def call(self, method: str, path: str, payload: dict | None = None) -> dict:
        body = json.dumps(payload).encode() if payload is not None else None
        request = Request(
            f"{self.base_url}{path}",
            data=body,
            method=method,
            headers={
                "Authorization": f"Bearer {self.key}",
                "Content-Type": "application/json",
                "Idempotency-Key": str(uuid.uuid5(uuid.NAMESPACE_URL, f"{method}:{path}:{body}")),
            },
        )
        for attempt in range(4):
            try:
                with urlopen(request, timeout=20) as response:
                    status = response.status
                    raw = response.read()
            except HTTPError as exc:
                status = exc.code
                raw = exc.read()
                if status >= 500:
                    raise
                if status == 429 and attempt < 3:
                    retry_after = exc.headers.get("Retry-After")
                    delay = float(retry_after) if retry_after else 2**attempt
                    time.sleep(delay)
                    continue
            except URLError:
                raise
            envelope = json.loads(raw)
            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
            return envelope.get("data") or {}
        raise RuntimeError("request retry budget exhausted")


class _Errors:
    def __init__(self, client: InfraiClient):
        self.client = client

    def capture(self, **payload: object) -> dict:
        return self.client.call("POST", "/v1/errors/capture", payload)


class _Metrics:
    def __init__(self, client: InfraiClient):
        self.client = client

    def report(self, **payload: object) -> dict:
        return self.client.call("POST", "/v1/metrics/report", payload)


class _Cron:
    def __init__(self, client: InfraiClient):
        self.client = client

    def create(self, **payload: object) -> dict:
        return self.client.call("POST", "/v1/cron/create", payload)


class Infrai:
    def __init__(self, client: InfraiClient):
        self.errors = _Errors(client)
        self.metrics = _Metrics(client)
        self.cron = _Cron(client)


def infrai_from_environment() -> Infrai:
    return Infrai(InfraiClient.from_environment())
