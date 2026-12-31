"""Single-workspace, synthetic-data-only Grafana intake."""

import logging
import os
import re
import time
from datetime import UTC, datetime

import httpx
import psycopg
from pydantic import BaseModel, Field, ValidationError

REVISION = re.compile(r"IDA-0*([1-9][0-9]{0,17}) v([1-9][0-9]{0,7}) (\S[^\r\n]*)")
DAY = 86_400_000
DASHBOARD = "ida-overview"


class Annotation(BaseModel, strict=True):
    id: int = Field(gt=0)
    dashboardUID: str
    panelId: int
    created: int
    time: int
    timeEnd: int
    tags: list[str]
    text: str


def reason(a: Annotation) -> str | None:
    if (a.dashboardUID, a.panelId) != (DASHBOARD, 4):
        return "Unmapped panel"
    if a.tags not in (["ida-start"], ["ida-revise"]):
        return "Ambiguous tags"
    if len(a.text) > 500:
        return "Note too long"
    if a.tags == ["ida-revise"]:
        return None if REVISION.fullmatch(a.text.strip()) else "Use IDA-N vN evidence"
    if not (
        a.created - DAY <= a.time < a.timeEnd <= a.created
        and a.timeEnd - a.time <= 3600000
    ):
        return "Invalid interval"
    return None


def poll(
    client: httpx.Client, db: psycopg.Connection[tuple[object, ...]], source: str
) -> None:
    now = time.time_ns() // 1000000
    # Search by event time, not by the previous poll timestamp.
    for tag in ("ida-start", "ida-revise"):
        read_tag(client, db, source, now, tag)


def read_tag(
    client: httpx.Client,
    db: psycopg.Connection[tuple[object, ...]],
    source: str,
    now: int,
    tag: str,
) -> None:
    response = client.get(
        "/api/annotations",
        params={
            "dashboardUID": DASHBOARD,
            "from": now - 2 * DAY,
            "to": now + DAY,
            "tags": tag,
            "limit": 1001,
        },
    )
    response.raise_for_status()
    rows = response.json()
    if not isinstance(rows, list) or len(rows) > 1000:
        raise ValueError("Incomplete source window")
    for row in rows:
        try:
            a = Annotation.model_validate(row)
        except ValidationError:
            logging.warning("invalid annotation schema")
            continue
        if tag in a.tags and a.dashboardUID == DASHBOARD:
            accept(db, source, a)


def accept(
    db: psycopg.Connection[tuple[object, ...]], source: str, a: Annotation
) -> None:
    if db.execute(
        "SELECT 1 FROM intake WHERE source=%s AND annotation_id=%s", (source, a.id)
    ).fetchone():
        return
    why = reason(a)
    ticket, version, note = a.id, 1, a.text
    start = end = None
    if not why and a.tags == ["ida-revise"]:
        match = REVISION.fullmatch(a.text.strip())
        assert match
        ticket, base, note = int(match[1]), int(match[2]), match[3]
        # Serialize revisions on the original row. Read latest in a fresh statement.
        db.execute(
            """SELECT 1 FROM intake WHERE source=%s AND ticket_id=%s
                      AND revision=1 FOR UPDATE""",
            (source, ticket),
        )
        row = db.execute(
            """SELECT revision,status,window_start,window_end FROM intake
                         WHERE source=%s AND ticket_id=%s ORDER BY revision DESC LIMIT 1""",
            (source, ticket),
        ).fetchone()
        if not row or row[0] != base:
            why = "Version conflict - refresh"
        elif row[1] not in ("Completed", "Failed"):
            why = "Wait for current revision"
        else:
            version = base + 1
            start, end = row[2], row[3]
    elif not why:
        start = datetime.fromtimestamp(a.time / 1000, UTC)
        end = datetime.fromtimestamp(a.timeEnd / 1000, UTC)
    db.execute(
        """INSERT INTO intake(source,annotation_id,window_start,window_end,status,detail,note,ticket_id,revision)
        SELECT %s,%s,%s,%s,%s,%s,%s,%s,%s FROM activation WHERE started_ms<=%s
        ON CONFLICT (source,annotation_id) DO NOTHING""",
        (
            source,
            a.id,
            start,
            end,
            "Rejected" if why else "Queued",
            why or "Awaiting worker",
            note if not why else "",
            None if why else ticket,
            None if why else version,
            a.created,
        ),
    )


def main() -> None:
    if os.environ.get("IDA_MODE") != "synthetic":
        raise SystemExit("Only isolated synthetic mode is supported")
    token = os.environ["IDA_VIEWER_TOKEN"]
    if not token:
        raise SystemExit("Set IDA_VIEWER_TOKEN for an isolated Viewer")
    source = os.environ["IDA_SOURCE"]
    with httpx.Client(
        base_url=os.environ["GRAFANA_URL"],
        headers={"Authorization": "Bearer " + token},
        timeout=5,
        trust_env=False,
    ) as client:
        while True:
            try:
                with psycopg.connect() as db:
                    poll(client, db, source)
            except (httpx.HTTPError, psycopg.Error, ValueError) as exc:
                logging.error("poll failed (%s)", type(exc).__name__)
            time.sleep(5)


if __name__ == "__main__":
    main()
