-- STAGING: casting aman, dedup ROW_NUMBER, imputasi rata-rata kota x bulan x jam, IQR capping
SET LOCAL work_mem = '128MB';
DROP TABLE IF EXISTS staging.weather_typed, staging.weather_clean CASCADE;

CREATE OR REPLACE FUNCTION staging.num(v text) RETURNS double precision
LANGUAGE sql IMMUTABLE AS
$$ SELECT CASE WHEN v ~ '^\s*-?[0-9]+(\.[0-9]+)?\s*$' THEN v::double precision END $$;

CREATE UNLOGGED TABLE staging.weather_typed AS
SELECT city_name, date_time, max_temp_c, min_temp_c, total_snow_cm, sun_hour, uv_index_daily,
       uv_index_hourly, moon_illumination, sunrise, sunset, dew_point_c, feels_like_c, heat_index_c,
       wind_chill_c, wind_gust_kmph, cloud_cover_pct, humidity_pct, precip_mm, pressure_mb, temp_c,
       visibility_km, wind_dir_degree, wind_speed_kmph
FROM (
  SELECT x.*, ROW_NUMBER() OVER (PARTITION BY city_name, date_time
                                 ORDER BY _loaded_at DESC, _row_num DESC) AS rn
  FROM (
    SELECT CASE split_part(lower(regexp_replace(_source_file,'\.[^.]*$','')),'_',1)
             WHEN 'bombay' THEN 'Mumbai' WHEN 'bangalore' THEN 'Bengaluru'
             ELSE initcap(split_part(lower(regexp_replace(_source_file,'\.[^.]*$','')),'_',1)) END AS city_name,
           CASE WHEN "date_time" ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}$'
                THEN "date_time"::timestamp END AS date_time,
           staging.num("maxtempC") AS max_temp_c, staging.num("mintempC") AS min_temp_c,
           staging.num("totalSnow_cm") AS total_snow_cm, staging.num("sunHour") AS sun_hour,
           staging.num("uvIndex") AS uv_index_daily, staging.num("uvIndex_1") AS uv_index_hourly,
           staging.num("moon_illumination") AS moon_illumination,
           COALESCE("sunrise",'unknown') AS sunrise, COALESCE("sunset",'unknown') AS sunset,
           staging.num("DewPointC") AS dew_point_c, staging.num("FeelsLikeC") AS feels_like_c,
           staging.num("HeatIndexC") AS heat_index_c, staging.num("WindChillC") AS wind_chill_c,
           staging.num("WindGustKmph") AS wind_gust_kmph, staging.num("cloudcover") AS cloud_cover_pct,
           staging.num("humidity") AS humidity_pct, staging.num("precipMM") AS precip_mm,
           staging.num("pressure") AS pressure_mb, staging.num("tempC") AS temp_c,
           staging.num("visibility") AS visibility_km, staging.num("winddirDegree") AS wind_dir_degree,
           staging.num("windspeedKmph") AS wind_speed_kmph, _loaded_at, _row_num
    FROM raw.source1_weather
  ) x
  WHERE date_time IS NOT NULL
) y
WHERE rn = 1;
ANALYZE staging.weather_typed;

CREATE TABLE staging.weather_clean AS
WITH grp AS (  -- rata-rata pengganti per kota, bulan, jam
  SELECT city_name, EXTRACT(month FROM date_time) AS m, EXTRACT(hour FROM date_time) AS h,
         avg(temp_c) t, avg(humidity_pct) hu, avg(pressure_mb) p, avg(precip_mm) r,
         avg(wind_speed_kmph) w, avg(visibility_km) v
  FROM staging.weather_typed GROUP BY 1,2,3
), cty AS (  -- cadangan bila satu kelompok bulan-jam kosong seluruhnya
  SELECT city_name, avg(temp_c) t, avg(humidity_pct) hu, avg(pressure_mb) p, avg(precip_mm) r,
         avg(wind_speed_kmph) w, avg(visibility_km) v
  FROM staging.weather_typed GROUP BY 1
), filled AS (
  SELECT s.city_name, s.date_time, s.max_temp_c, s.min_temp_c, s.total_snow_cm, s.sun_hour,
         s.uv_index_daily, s.uv_index_hourly, s.moon_illumination, s.sunrise, s.sunset, s.dew_point_c,
         s.feels_like_c, s.heat_index_c, s.wind_chill_c, s.wind_gust_kmph, s.cloud_cover_pct,
         COALESCE(s.humidity_pct, g.hu, c.hu) AS humidity_pct, COALESCE(s.precip_mm, g.r, c.r) AS precip_mm,
         COALESCE(s.pressure_mb, g.p, c.p) AS pressure_mb, COALESCE(s.temp_c, g.t, c.t) AS temp_c,
         COALESCE(s.visibility_km, g.v, c.v) AS visibility_km, s.wind_dir_degree,
         COALESCE(s.wind_speed_kmph, g.w, c.w) AS wind_speed_kmph,
         (s.temp_c IS NULL OR s.humidity_pct IS NULL OR s.pressure_mb IS NULL OR s.precip_mm IS NULL
          OR s.wind_speed_kmph IS NULL OR s.visibility_km IS NULL) AS is_imputed
  FROM staging.weather_typed s
  JOIN grp g ON g.city_name=s.city_name AND g.m=EXTRACT(month FROM s.date_time)
            AND g.h=EXTRACT(hour FROM s.date_time)
  JOIN cty c ON c.city_name=s.city_name
), q AS (
  SELECT city_name,
    percentile_cont(ARRAY[0.25,0.75]) WITHIN GROUP (ORDER BY temp_c) t,
    percentile_cont(ARRAY[0.25,0.75]) WITHIN GROUP (ORDER BY pressure_mb) p,
    percentile_cont(ARRAY[0.25,0.75]) WITHIN GROUP (ORDER BY wind_speed_kmph) w,
    percentile_cont(ARRAY[0.25,0.75]) WITHIN GROUP (ORDER BY wind_gust_kmph) g
  FROM filled GROUP BY city_name
), b AS (
  SELECT city_name,
    t[1]-1.5*(t[2]-t[1]) tlo, t[2]+1.5*(t[2]-t[1]) thi, p[1]-1.5*(p[2]-p[1]) plo, p[2]+1.5*(p[2]-p[1]) phi,
    w[1]-1.5*(w[2]-w[1]) wlo, w[2]+1.5*(w[2]-w[1]) whi, g[1]-1.5*(g[2]-g[1]) glo, g[2]+1.5*(g[2]-g[1]) ghi
  FROM q
)
SELECT f.city_name, f.date_time, f.max_temp_c, f.min_temp_c, f.total_snow_cm, f.sun_hour, f.uv_index_daily,
  f.uv_index_hourly, f.moon_illumination, f.sunrise, f.sunset, f.dew_point_c, f.feels_like_c,
  f.heat_index_c, f.wind_chill_c, f.cloud_cover_pct, f.humidity_pct, f.precip_mm, f.visibility_km,
  f.wind_dir_degree, f.is_imputed,
  CASE WHEN f.temp_c<b.tlo THEN b.tlo WHEN f.temp_c>b.thi THEN b.thi ELSE f.temp_c END AS temp_c,
  CASE WHEN f.pressure_mb<b.plo THEN b.plo WHEN f.pressure_mb>b.phi THEN b.phi ELSE f.pressure_mb END AS pressure_mb,
  CASE WHEN f.wind_speed_kmph<b.wlo THEN b.wlo WHEN f.wind_speed_kmph>b.whi THEN b.whi ELSE f.wind_speed_kmph END AS wind_speed_kmph,
  CASE WHEN f.wind_gust_kmph<b.glo THEN b.glo WHEN f.wind_gust_kmph>b.ghi THEN b.ghi ELSE f.wind_gust_kmph END AS wind_gust_kmph,
  (f.temp_c NOT BETWEEN b.tlo AND b.thi OR f.pressure_mb NOT BETWEEN b.plo AND b.phi
   OR f.wind_speed_kmph NOT BETWEEN b.wlo AND b.whi
   OR COALESCE(f.wind_gust_kmph NOT BETWEEN b.glo AND b.ghi, false)) AS is_outlier
FROM filled f JOIN b USING (city_name);
DROP TABLE staging.weather_typed;
ANALYZE staging.weather_clean;
