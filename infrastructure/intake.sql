CREATE TABLE activation (started_ms bigint NOT NULL);
INSERT INTO activation VALUES (floor(extract(epoch FROM clock_timestamp())*1000));
CREATE TABLE intake (
    source text NOT NULL,
    annotation_id bigint NOT NULL,
    window_start timestamptz,
    window_end timestamptz,
    status text NOT NULL CHECK (status IN ('Rejected','Queued')),
    detail text NOT NULL,
    note text NOT NULL,
    received_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY(source,annotation_id)
);
CREATE VIEW receipts AS
SELECT received_at, 'IDA-' || annotation_id AS ticket, status, detail,
       window_start, window_end FROM intake;
GRANT SELECT ON activation TO ida_worker;
GRANT INSERT ON intake TO ida_worker;
GRANT SELECT(annotation_id,source) ON intake TO ida_worker;
GRANT SELECT ON receipts TO ida_reader;
