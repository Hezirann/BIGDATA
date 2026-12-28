-- MART utama: fitur dihitung dengan SQL dan window function
SET LOCAL work_mem = '128MB';
DROP TABLE IF EXISTS elt_mart.weather_hourly CASCADE;
CREATE TABLE elt_mart.weather_hourly AS
SELECT j.*,
  date_time::date AS full_date,
  EXTRACT(year FROM date_time)::int AS year, EXTRACT(month FROM date_time)::int AS month,
  EXTRACT(hour FROM date_time)::int AS hour,
  EXTRACT(isodow FROM date_time)::int AS day_of_week,
  EXTRACT(isodow FROM date_time) >= 6 AS is_weekend,
  CASE WHEN EXTRACT(month FROM date_time) IN (1,2) THEN 'Winter'
       WHEN EXTRACT(month FROM date_time) BETWEEN 3 AND 5 THEN 'Summer'
       WHEN EXTRACT(month FROM date_time) BETWEEN 6 AND 9 THEN 'Monsoon'
       ELSE 'Post-Monsoon' END AS season,
  CASE WHEN EXTRACT(hour FROM date_time)<6 THEN 'Dini hari' WHEN EXTRACT(hour FROM date_time)<12 THEN 'Pagi'
       WHEN EXTRACT(hour FROM date_time)<18 THEN 'Siang' ELSE 'Malam' END AS day_part,
  max_temp_c - min_temp_c AS temp_range_c,
  feels_like_c - temp_c AS feels_like_diff_c,
  SUM(precip_mm) OVER (PARTITION BY city_name, date_time::date) AS daily_precip_mm,
  precip_mm > 0 AS is_rainy,
  CASE WHEN precip_mm<=0 THEN 'Tidak hujan' WHEN precip_mm<=2.5 THEN 'Ringan'
       WHEN precip_mm<=7.6 THEN 'Sedang' ELSE 'Lebat' END AS rain_category,
  COALESCE(date_time::time BETWEEN
      CASE WHEN sunrise ~ '^[0-9]{1,2}:[0-9]{2} [AP]M$' THEN to_timestamp(sunrise,'HH12:MI AM')::time END
  AND CASE WHEN sunset  ~ '^[0-9]{1,2}:[0-9]{2} [AP]M$' THEN to_timestamp(sunset,'HH12:MI AM')::time END,
      false) AS is_daytime,
  temp_c >= 40 AS is_extreme_heat,
  CASE WHEN feels_like_c<20 THEN 'Sejuk' WHEN feels_like_c<30 THEN 'Nyaman'
       WHEN feels_like_c<40 THEN 'Panas' ELSE 'Sangat panas' END AS comfort_category,
  LEAST(GREATEST((temp_c+10)/70.0,0),1) AS temp_c_norm,
  LEAST(GREATEST(humidity_pct/100.0,0),1) AS humidity_norm,
  LEAST(GREATEST(wind_speed_kmph/150.0,0),1) AS wind_speed_norm
FROM staging.weather_joined j;
ALTER TABLE elt_mart.weather_hourly ADD PRIMARY KEY (city_name, date_time);
CREATE INDEX ON elt_mart.weather_hourly (full_date);
DROP TABLE staging.weather_joined;
ANALYZE elt_mart.weather_hourly;
