-- Enam aturan kualitas data dalam SQL: fase 'before' (raw) dan 'after' (mart)
WITH raw_t AS (
  SELECT CASE split_part(lower(regexp_replace(_source_file,'\.[^.]*$','')),'_',1)
           WHEN 'bombay' THEN 'Mumbai' WHEN 'bangalore' THEN 'Bengaluru'
           ELSE initcap(split_part(lower(regexp_replace(_source_file,'\.[^.]*$','')),'_',1)) END AS city_name,
         "date_time" AS dt_text, staging.num("tempC") AS temp_c, staging.num("humidity") AS humidity_pct,
         staging.num("pressure") AS pressure_mb, staging.num("precipMM") AS precip_mm
  FROM raw.source1_weather
), base AS (
  SELECT avg(temp_c) mt, stddev_pop(temp_c) st, avg(humidity_pct) mh, stddev_pop(humidity_pct) sh,
         avg(pressure_mb) mp, stddev_pop(pressure_mb) sp FROM raw_t
), d AS (
  SELECT 'before' AS phase, city_name, dt_text, temp_c, humidity_pct, pressure_mb, precip_mm FROM raw_t
  UNION ALL
  SELECT 'after', city_name, to_char(date_time,'YYYY-MM-DD HH24:MI:SS'), temp_c, humidity_pct,
         pressure_mb, precip_mm FROM elt_mart.weather_hourly
), a AS (
  SELECT phase,
    count(*) - count(DISTINCT (city_name, dt_text)) AS uniq,
    sum((city_name IS NULL)::int + (dt_text IS NULL)::int + (temp_c IS NULL)::int
        + (humidity_pct IS NULL)::int + (pressure_mb IS NULL)::int + (precip_mm IS NULL)::int) AS nulls,
    count(*) FILTER (WHERE temp_c NOT BETWEEN -10 AND 60 OR humidity_pct NOT BETWEEN 0 AND 100
        OR pressure_mb NOT BETWEEN 870 AND 1085 OR precip_mm NOT BETWEEN 0 AND 500
        OR dt_text < '2000-01-01' OR dt_text > to_char(now(),'YYYY-MM-DD HH24:MI:SS')) AS rng,
    count(*) FILTER (WHERE dt_text !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}$') AS dtype,
    count(*) FILTER (WHERE city_name NOT IN (SELECT city_name FROM staging.cities)) AS ref,
    avg(temp_c) t, avg(humidity_pct) h, avg(pressure_mb) p
  FROM d GROUP BY phase
)
SELECT phase, r.rule, r.violations::bigint,
       CASE WHEN r.violations = 0 THEN 'PASS' ELSE 'FAIL' END AS status, r.detail
FROM a CROSS JOIN base b CROSS JOIN LATERAL (VALUES
  ('uniqueness', uniq, 'duplikat (kota, waktu)'),
  ('null_check', nulls, 'jumlah nilai null pada kolom wajib'),
  ('range_check', rng, 'baris di luar rentang'),
  ('datatype_consistency', dtype, 'format tanggal tidak sesuai'),
  ('referential_integrity', ref, 'kota tanpa referensi'),
  ('distribution_check',
     (COALESCE(abs(t-mt)/NULLIF(st,0),0)>0.05)::int + (COALESCE(abs(h-mh)/NULLIF(sh,0),0)>0.05)::int
     + (COALESCE(abs(p-mp)/NULLIF(sp,0),0)>0.05)::int,
     format('temp=%ssd, humidity=%ssd, pressure=%ssd',
       round((abs(t-mt)/NULLIF(st,0))::numeric,4), round((abs(h-mh)/NULLIF(sh,0))::numeric,4),
       round((abs(p-mp)/NULLIF(sp,0))::numeric,4)))
) AS r(rule, violations, detail)
ORDER BY phase DESC, r.rule;
