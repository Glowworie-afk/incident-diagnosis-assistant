"""Run against the isolated Compose lab. Uses only the Python standard library."""

import base64
import json
import os
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener
from uuid import uuid4

client = build_opener(ProxyHandler({}))


def trigger(path: str, status: int) -> str:
    try:
        response = client.open("http://127.0.0.1:8080/" + path, timeout=5)
    except HTTPError as exc:
        response = exc
    with response:
        assert response.code == status
        return str(json.load(response)["request_id"])


def lookup(request_id: str) -> list[dict[str, object]]:
    auth = base64.b64encode(
        ("admin:" + os.environ["GRAFANA_PASSWORD"]).encode()
    ).decode()
    query = (
        '{service="ida-lab",environment="test"} | json | request_id="'
        + request_id
        + '"'
    )
    port = int(os.getenv("GRAFANA_PORT", "3000"))
    url = f"http://127.0.0.1:{port}/api/datasources/proxy/uid/ida-loki/loki/api/v1/query_range?"
    req = Request(
        url + urlencode({"query": query, "since": "15m"}),
        headers={"Authorization": "Basic " + auth},
    )
    with client.open(req, timeout=25) as r:
        streams = json.load(r)["data"]["result"]
    return [json.loads(line) for s in streams for _, line in s["values"]]


if __name__ == "__main__":
    failed, ok = trigger("fail", 500), trigger("ok", 200)
    assert failed != ok
    for _ in range(40):
        errors, success = lookup(failed), lookup(ok)
        if errors and success:
            break
        time.sleep(1)
    assert [(e["request_id"], e["status"]) for e in errors] == [(failed, 500)]
    assert [(e["request_id"], e["status"]) for e in success] == [(ok, 200)]
    assert not lookup(uuid4().hex)
    print(f"PASS · 500={failed} · 200={ok} · unknown ID returned no rows")
