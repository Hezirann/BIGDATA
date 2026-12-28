CREATE SCHEMA IF NOT EXISTS meta;
CREATE TABLE IF NOT EXISTS meta.pipeline_run(
  batch_id text PRIMARY KEY, pipeline text NOT NULL CHECK (pipeline IN ('ETL','ELT')),
  source_files text, status text NOT NULL, started_at timestamptz NOT NULL DEFAULT now(),
  finished_at timestamptz, extract_s double precision, transform_s double precision,
  load_s double precision, total_s double precision, peak_python_mb double precision,
  peak_postgres_mb double precision, rows_in bigint, rows_out bigint, message text);
CREATE TABLE IF NOT EXISTS meta.stage_log(
  log_id bigserial PRIMARY KEY, logged_at timestamptz NOT NULL DEFAULT now(),
  batch_id text REFERENCES meta.pipeline_run, pipeline text, stage text, source text, format text,
  rows bigint, cols int, size_mb double precision, duration_s double precision, status text, message text);
CREATE TABLE IF NOT EXISTS meta.load_log(
  load_id bigserial PRIMARY KEY, batch_id text REFERENCES meta.pipeline_run, table_name text,
  source text, format text, row_count bigint, column_count int, size_mb double precision,
  columns_and_types text, file_sha256 text, loaded_at timestamptz NOT NULL DEFAULT now(), status text);
CREATE TABLE IF NOT EXISTS meta.validation_result(
  result_id bigserial PRIMARY KEY, batch_id text REFERENCES meta.pipeline_run, pipeline text,
  phase text, rule text, violations bigint, status text, detail text,
  checked_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS meta.experiment_result(
  exp_id bigserial PRIMARY KEY, pipeline text, fraction int, repetition int,
  extract_s double precision, transform_s double precision, load_s double precision,
  total_s double precision, peak_python_mb double precision, peak_postgres_mb double precision,
  rows_out bigint, storage_mb double precision, checks_passed int, checks_total int,
  avg_temp_c double precision, total_precip_mm double precision, rainy_hour_pct double precision,
  measured_at timestamptz NOT NULL DEFAULT now());
