"""Create four synthetic annotations in a disposable Grafana, then verify receipts."""

import os
import time

import httpx


def check(c: httpx.Client) -> None:
    now = time.time_ns() // 1_000_000
    tickets = []
    for panel, tag, end in [
        (4, "ida-start", now),
        (4, "ida-start", now - 10000),
        (5, "ida-start", now),
        (4, "other", now),
    ]:
        response = c.post(
            "/api/annotations",
            json=dict(
                dashboardUID="ida-overview",
                panelId=panel,
                time=now - 10000,
                timeEnd=end,
                text="Synthetic intake check",
                tags=[tag],
            ),
        )
        response.raise_for_status()
        tickets.append("IDA-" + str(response.json()["id"]))
    expected = sorted(
        zip(
            tickets[:3],
            ["Dry run only - no AI", "Invalid interval", "Unmapped panel"],
            strict=True,
        )
    )
    query = dict(
        refId="A",
        datasource={"type": "postgres", "uid": "ida-receipts"},
        rawSql="SELECT ticket, detail FROM receipts ORDER BY received_at DESC LIMIT 100",
        format="table",
    )
    for _ in range(15):
        time.sleep(1)
        result = c.post("/api/ds/query", json={"queries": [query]})
        result.raise_for_status()
        frames = result.json()["results"]["A"]["frames"]
        rows = [
            (ticket, detail)
            for frame in frames
            for ticket, detail in zip(*frame["data"]["values"], strict=True)
            if ticket in tickets
        ]
        if sorted(rows) == expected:
            print("PASS", expected)
            return
    raise AssertionError("Unexpected receipts. Check the intake logs.")


if __name__ == "__main__":
    port = int(os.getenv("GRAFANA_PORT", "3000"))
    with httpx.Client(
        base_url=f"http://127.0.0.1:{port}",
        auth=("admin", os.environ["GRAFANA_PASSWORD"]),
        trust_env=False,
    ) as client:
        check(client)
