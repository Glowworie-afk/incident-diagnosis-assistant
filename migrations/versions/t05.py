from alembic import op

revision = "t05"
down_revision = "t04"


def upgrade() -> None:
    op.get_bind().exec_driver_sql("""
    ALTER TABLE intake DROP CONSTRAINT intake_status_check,
        ADD COLUMN ticket_id bigint,
        ADD COLUMN revision integer,
        ADD COLUMN lease_id uuid,
        ADD COLUMN expires_at timestamptz,
        ADD COLUMN dispatched boolean NOT NULL DEFAULT false,
        ADD COLUMN result jsonb,
        ADD CONSTRAINT valid_status CHECK(status IN ('Rejected','Queued','Running','Completed','Failed')),
        ADD UNIQUE(source,ticket_id,revision);
    UPDATE intake SET ticket_id=annotation_id,revision=1 WHERE status='Queued';
    ALTER TABLE intake ADD CONSTRAINT valid_version CHECK(
      (status='Rejected' AND ticket_id IS NULL AND revision IS NULL) OR
      (status<>'Rejected' AND ticket_id IS NOT NULL AND revision IS NOT NULL AND revision>0));
    GRANT SELECT ON intake TO ida_worker;
    GRANT UPDATE(status,detail,lease_id,expires_at,dispatched,result) ON intake TO ida_worker;
    CREATE OR REPLACE VIEW receipts AS
    SELECT received_at, 'IDA-' || coalesce(ticket_id,annotation_id) AS ticket,status,detail,
           window_start,window_end,revision,annotation_id AS submission
    FROM intake;
    """)


def downgrade() -> None:
    raise RuntimeError(
        "Restore the T04 backup to a separate database; retain T05 history"
    )
