-- View untuk halaman Power BI "Perbandingan ETL vs ELT"
CREATE OR REPLACE VIEW meta.v_experiment_summary AS
SELECT pipeline, fraction, count(*) AS n_runs, round(avg(rows_out)) AS rows_out,
  avg(extract_s) AS extract_s, avg(transform_s) AS transform_s, avg(load_s) AS load_s,
  avg(total_s) AS total_s, stddev_samp(total_s) AS total_sd, avg(peak_python_mb) AS python_mb,
  avg(peak_postgres_mb) AS postgres_mb, avg(storage_mb) AS storage_mb,
  100.0*sum(checks_passed)/sum(checks_total) AS quality_pct, avg(avg_temp_c) AS avg_temp_c,
  avg(total_precip_mm) AS total_precip_mm, avg(rainy_hour_pct) AS rainy_hour_pct
FROM meta.experiment_result GROUP BY pipeline, fraction;

CREATE OR REPLACE VIEW meta.v_latest_run AS
SELECT DISTINCT ON (pipeline) * FROM meta.pipeline_run WHERE status='SUCCESS'
ORDER BY pipeline, started_at DESC;

CREATE OR REPLACE VIEW meta.v_latest_quality AS
SELECT v.pipeline, v.phase, v.rule, v.violations, v.status
FROM meta.validation_result v JOIN meta.v_latest_run r USING (batch_id);

CREATE OR REPLACE VIEW meta.v_storage AS
SELECT CASE WHEN n.nspname='etl' THEN 'ETL' ELSE 'ELT' END AS pipeline, n.nspname AS schema_name,
       c.relname AS table_name, pg_total_relation_size(c.oid)/1e6 AS size_mb
FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
WHERE n.nspname IN ('etl','raw','staging','elt_mart') AND c.relkind='r';
