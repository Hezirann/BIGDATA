-- Star schema hasil ETL
CREATE SCHEMA IF NOT EXISTS etl;
CREATE TABLE IF NOT EXISTS etl.dim_city(
  city_id serial PRIMARY KEY, city_name text NOT NULL UNIQUE, state_name text NOT NULL,
  state_code text, latitude double precision, longitude double precision, timezone text,
  source2_city_id int);
CREATE TABLE IF NOT EXISTS etl.dim_date(
  date_id int PRIMARY KEY, full_date date NOT NULL UNIQUE, year int NOT NULL, quarter int NOT NULL,
  month int NOT NULL, day int NOT NULL, day_of_week int NOT NULL, is_weekend boolean NOT NULL,
  season text NOT NULL, season_winter smallint NOT NULL, season_summer smallint NOT NULL,
  season_monsoon smallint NOT NULL, season_post_monsoon smallint NOT NULL);
CREATE TABLE IF NOT EXISTS etl.dim_time(
  time_id int PRIMARY KEY, hour int NOT NULL, day_part text NOT NULL);
CREATE TABLE IF NOT EXISTS etl.dim_rain(
  rain_id int PRIMARY KEY, rain_category text NOT NULL UNIQUE, ordinal_code int NOT NULL);
INSERT INTO etl.dim_rain VALUES (0,'Tidak hujan',0),(1,'Ringan',1),(2,'Sedang',2),(3,'Lebat',3)
  ON CONFLICT DO NOTHING;
CREATE TABLE IF NOT EXISTS etl.fact_weather(
  weather_id bigserial PRIMARY KEY,
  city_id int NOT NULL REFERENCES etl.dim_city, date_id int NOT NULL REFERENCES etl.dim_date,
  time_id int NOT NULL REFERENCES etl.dim_time, rain_id int NOT NULL REFERENCES etl.dim_rain,
  date_time timestamp NOT NULL,
  temp_c double precision NOT NULL, max_temp_c double precision, min_temp_c double precision,
  feels_like_c double precision, heat_index_c double precision, dew_point_c double precision,
  wind_chill_c double precision, humidity_pct double precision NOT NULL, pressure_mb double precision NOT NULL,
  precip_mm double precision NOT NULL, cloud_cover_pct double precision, visibility_km double precision,
  wind_speed_kmph double precision, wind_gust_kmph double precision, wind_dir_degree double precision,
  sun_hour double precision, uv_index_daily double precision, uv_index_hourly double precision,
  moon_illumination double precision, total_snow_cm double precision,
  temp_range_c double precision, feels_like_diff_c double precision, daily_precip_mm double precision,
  is_rainy boolean, is_daytime boolean, is_extreme_heat boolean, comfort_category text,
  temp_c_norm double precision, humidity_norm double precision, wind_speed_norm double precision,
  is_outlier boolean NOT NULL, is_imputed boolean NOT NULL, batch_id text NOT NULL,
  UNIQUE (city_id, date_time));
CREATE INDEX IF NOT EXISTS ix_fact_date ON etl.fact_weather(date_id);
CREATE INDEX IF NOT EXISTS ix_fact_time ON etl.fact_weather(time_id);
CREATE OR REPLACE VIEW etl.v_dashboard AS
SELECT c.city_name, c.state_name, c.latitude, c.longitude, f.date_time, d.full_date, d.year, d.month,
       d.season, t.hour, t.day_part, r.rain_category, f.comfort_category, f.temp_c, f.feels_like_c,
       f.humidity_pct, f.pressure_mb, f.precip_mm, f.wind_speed_kmph, f.is_rainy, f.is_extreme_heat,
       f.is_daytime
FROM etl.fact_weather f
JOIN etl.dim_city c USING(city_id) JOIN etl.dim_date d USING(date_id)
JOIN etl.dim_time t USING(time_id) JOIN etl.dim_rain r USING(rain_id);
