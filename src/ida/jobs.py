"""Lease-based execution for the isolated lab. No LLM is called."""

import logging
import os
import time
from uuid import UUID, uuid4

import psycopg
from psycopg.types.json import Jsonb

DB = psycopg.Connection[tuple[object, ...]]


def claim(db: DB, source: str) -> UUID | None:
    token = uuid4()
    db.execute(
        """UPDATE intake SET status='Failed',detail='Outcome unknown; review before retry',
                  lease_id=NULL,expires_at=NULL
                  WHERE source=%s AND status='Running' AND dispatched AND expires_at<=clock_timestamp()""",
        (source,),
    )
    row = db.execute(
        """WITH candidate AS (
        SELECT annotation_id FROM intake WHERE source=%s AND
        (status='Queued' OR (status='Running' AND NOT dispatched AND expires_at<=clock_timestamp()))
        ORDER BY received_at,annotation_id LIMIT 1 FOR UPDATE SKIP LOCKED)
        UPDATE intake AS t SET status='Running', detail='Processing', lease_id=%s,
        expires_at=clock_timestamp()+interval '180 seconds'
        FROM candidate WHERE t.source=%s AND t.annotation_id=candidate.annotation_id
        RETURNING t.annotation_id""",
        (source, token, source),
    ).fetchone()
    return token if row else None


def dispatch(db: DB, token: UUID) -> bool:
    return (
        db.execute(
            """UPDATE intake SET dispatched=true WHERE lease_id=%s AND
        NOT dispatched AND status='Running' AND expires_at>clock_timestamp()""",
            (token,),
        ).rowcount
        == 1
    )


def finish(db: DB, token: UUID) -> bool:
    return (
        db.execute(
            """UPDATE intake SET status='Completed', detail=CASE WHEN revision=1
        THEN 'Dry run only - no AI' ELSE 'New user evidence - no AI' END,
        result=%s,lease_id=NULL,expires_at=NULL WHERE lease_id=%s AND dispatched
        AND status='Running' AND expires_at>clock_timestamp()""",
            (Jsonb({"mode": "synthetic", "inference": False}), token),
        ).rowcount
        == 1
    )


def main() -> None:
    if os.environ.get("IDA_MODE") != "synthetic":
        raise SystemExit("Only synthetic lab mode is enabled")
    source = os.environ["IDA_SOURCE"]
    while True:
        try:
            with psycopg.connect() as db:
                token = claim(db, source)
            if token:
                with psycopg.connect() as db:
                    ready = dispatch(db, token)
                if ready:
                    # T08 inference belongs here, outside the database transaction.
                    with psycopg.connect() as db:
                        finish(db, token)
                continue
        except psycopg.Error as exc:
            logging.error("worker failed (%s)", type(exc).__name__)
        time.sleep(2)


if __name__ == "__main__":
    main()
