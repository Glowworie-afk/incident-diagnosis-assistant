"""Disposable local PostgreSQL only. Requires roles ida_worker, ida_reader."""

import os
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import psycopg
from alembic import command
from alembic.config import Config

from ida.intake import Annotation, accept
from ida.jobs import claim, dispatch, finish


def race(fn, *args):
    barrier = Barrier(len(args))

    def run(arg):
        with psycopg.connect() as d:
            barrier.wait(timeout=5)
            return fn(d, arg)

    with ThreadPoolExecutor(max_workers=len(args)) as pool:
        return list(pool.map(run, args))


def check():
    if os.getenv("PGDATABASE") != "ida_disposable_test" or not __debug__:
        raise RuntimeError(
            "Use an empty ida_disposable_test database with assertions enabled"
        )
    cfg = Config("alembic.ini")
    with psycopg.connect(autocommit=True) as db:
        assert db.execute("select to_regclass('intake')").fetchone() == (None,)
        command.upgrade(cfg, "t04")
        db.execute("""INSERT INTO intake(source,annotation_id,window_start,window_end,status,detail,note)
                    VALUES ('lab',1,now()-interval '10 minutes',now(),'Queued','Awaiting worker','original')""")
        command.upgrade(cfg, "head")
        command.upgrade(cfg, "head")
        orig = db.execute("SELECT ticket_id,revision,note FROM intake").fetchone()
        assert orig == (1, 1, "original")
        tokens = race(claim, "lab", "lab")
        assert tokens.count(None) == 1
        stale = next(t for t in tokens if t)

        def expire():
            db.execute(
                "UPDATE intake SET expires_at=now()-interval '1 second' WHERE status='Running'"
            )

        expire()
        token = claim(db, "lab")
        assert token and token != stale and not dispatch(db, stale)
        assert dispatch(db, token) and not dispatch(db, token)
        assert finish(db, token) and not finish(db, token)

        def revise(conn, n):
            now = time.time_ns() // 1000000
            accept(
                conn,
                "lab",
                Annotation(
                    id=n,
                    dashboardUID="ida-overview",
                    panelId=4,
                    created=now,
                    time=now,
                    timeEnd=now,
                    tags=["ida-revise"],
                    text="IDA-1 v1 mount=ro",
                ),
            )

        race(revise, 2, 3)
        revise(db, 2)
        assert db.execute("select status from intake order by status").fetchall() == [
            ("Completed",),
            ("Queued",),
            ("Rejected",),
        ]
        assert db.execute(
            "select count(distinct window_start),count(distinct window_end),max(revision) from intake"
        ).fetchone() == (1, 1, 2)
        new = claim(db, "lab")
        assert new and dispatch(db, new)
        expire()
        assert not finish(db, new) and claim(db, "lab") is None
        assert db.execute("select status from intake where revision=2").fetchone() == (
            "Failed",
        )
        assert db.execute(
            "select status,note from intake where revision=1"
        ).fetchone() == ("Completed", "original")
        print(
            "PASS: T04 upgrade, exclusive claim, lease recovery, revision race, replay, stale result, uncertain outcome"
        )


if __name__ == "__main__":
    check()
