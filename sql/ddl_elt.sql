-- Lapisan ELT. Tabel raw bertipe teks; staging dan mart dibangun oleh elt/sql/*.sql
CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS elt_mart;
CREATE TABLE IF NOT EXISTS raw.source1_weather(
  "date_time" text, "maxtempC" text, "mintempC" text, "totalSnow_cm" text, "sunHour" text,
  "uvIndex" text, "uvIndex_1" text, "moon_illumination" text, "moonrise" text, "moonset" text,
  "sunrise" text, "sunset" text, "DewPointC" text, "FeelsLikeC" text, "HeatIndexC" text,
  "WindChillC" text, "WindGustKmph" text, "cloudcover" text, "humidity" text, "precipMM" text,
  "pressure" text, "tempC" text, "visibility" text, "winddirDegree" text, "windspeedKmph" text,
  _row_num bigserial, _loaded_at timestamptz NOT NULL DEFAULT now(), _source_file text NOT NULL,
  _file_sha256 text NOT NULL, _batch_id text NOT NULL);
CREATE INDEX IF NOT EXISTS ix_raw1_file ON raw.source1_weather(_file_sha256, _source_file);
CREATE TABLE IF NOT EXISTS raw.source2_cities(
  payload jsonb NOT NULL, _loaded_at timestamptz NOT NULL DEFAULT now(), _source_file text NOT NULL,
  _file_sha256 text NOT NULL, _batch_id text NOT NULL);
