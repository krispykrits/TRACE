ALTER TABLE trace_execution_calls ADD COLUMN ordinal BIGINT GENERATED ALWAYS AS IDENTITY;
CREATE TABLE generations (id TEXT PRIMARY KEY, manifest TEXT NOT NULL);
CREATE TABLE chunks (generation_id TEXT REFERENCES generations(id) ON DELETE CASCADE,
        chunk_id TEXT NOT NULL, document_id TEXT NOT NULL, payload TEXT NOT NULL,
        PRIMARY KEY(generation_id, chunk_id));
CREATE TABLE sources (document_id TEXT PRIMARY KEY, metadata TEXT NOT NULL,
        status TEXT NOT NULL CHECK(status IN ('active','deleted','revoked')), withdrawn_at TEXT);
CREATE TABLE revisions (document_id TEXT NOT NULL, source_revision TEXT NOT NULL,
        content_sha256 TEXT NOT NULL, PRIMARY KEY(document_id, source_revision));
CREATE TABLE versions (document_id TEXT NOT NULL, version TEXT NOT NULL,
        fingerprint TEXT NOT NULL, PRIMARY KEY(document_id, version));
CREATE TABLE current_generation (singleton INTEGER PRIMARY KEY CHECK(singleton=1), id TEXT NOT NULL);
CREATE INDEX chunks_document ON chunks(document_id);
