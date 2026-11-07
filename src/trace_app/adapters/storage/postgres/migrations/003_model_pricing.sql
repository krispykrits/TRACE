-- Configure and verify the rate card before deploying a worker that requires it.
ALTER TABLE trace_model_budget
    ADD COLUMN IF NOT EXISTS model_id TEXT,
    ADD COLUMN IF NOT EXISTS model_version TEXT,
    ADD COLUMN IF NOT EXISTS deployment_type TEXT,
    ADD COLUMN IF NOT EXISTS max_input_tokens INTEGER,
    ADD COLUMN IF NOT EXISTS input_usd_per_million NUMERIC(20,6),
    ADD COLUMN IF NOT EXISTS cached_input_usd_per_million NUMERIC(20,6),
    ADD COLUMN IF NOT EXISTS cache_write_usd_per_million NUMERIC(20,6),
    ADD COLUMN IF NOT EXISTS output_usd_per_million NUMERIC(20,6);
