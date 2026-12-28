-- Q1 | Verifikasi jumlah baris setiap tabel
SELECT 'fact_weather' AS tabel, count(*) AS baris FROM etl.fact_weather
UNION ALL SELECT 'dim_city', count(*) FROM etl.dim_city
UNION ALL SELECT 'dim_date', count(*) FROM etl.dim_date
UNION ALL SELECT 'dim_time', count(*) FROM etl.dim_time
UNION ALL SELECT 'dim_rain', count(*) FROM etl.dim_rain;

-- Q2 | Pengecekan orphan foreign key
SELECT count(*) FILTER (WHERE c.city_id IS NULL) AS orphan_city,
       count(*) FILTER (WHERE d.date_id IS NULL) AS orphan_date,
       count(*) FILTER (WHERE t.time_id IS NULL) AS orphan_time,
       count(*) FILTER (WHERE r.rain_id IS NULL) AS orphan_rain
FROM etl.fact_weather f
LEFT JOIN etl.dim_city c USING (city_id) LEFT JOIN etl.dim_date d USING (date_id)
LEFT JOIN etl.dim_time t USING (time_id) LEFT JOIN etl.dim_rain r USING (rain_id);

-- Q3 | KPI utama per bulan
SELECT d.year, d.month, round(avg(f.temp_c)::numeric,2) AS avg_temp_c,
       round(avg(f.humidity_pct)::numeric,2) AS avg_humidity,
       round((sum(f.precip_mm)/count(DISTINCT f.city_id))::numeric,1) AS rain_mm_per_city,
       round(100.0*avg(f.is_rainy::int),2) AS rainy_hour_pct
FROM etl.fact_weather f JOIN etl.dim_date d USING (date_id)
GROUP BY 1,2 ORDER BY 1,2;

-- Q4 | Top-N kota berdasarkan jam panas ekstrem (>= 40 C)
SELECT c.city_name, c.state_name, count(*) FILTER (WHERE f.is_extreme_heat) AS extreme_heat_hours,
       round(max(f.temp_c)::numeric,1) AS max_temp_c
FROM etl.fact_weather f JOIN etl.dim_city c USING (city_id)
GROUP BY 1,2 ORDER BY 3 DESC LIMIT 10;

-- Q5 | Pertumbuhan curah hujan month-over-month (LAG)
WITH m AS (
  SELECT d.year, d.month, sum(f.precip_mm) AS rain_mm
  FROM etl.fact_weather f JOIN etl.dim_date d USING (date_id) GROUP BY 1,2)
SELECT year, month, round(rain_mm::numeric,1) AS rain_mm,
       round((rain_mm - LAG(rain_mm) OVER w)::numeric,1) AS diff_mm,
       round((100*(rain_mm - LAG(rain_mm) OVER w)/NULLIF(LAG(rain_mm) OVER w,0))::numeric,1) AS mom_pct
FROM m WINDOW w AS (ORDER BY year, month) ORDER BY year, month;

-- Q6 | Ranking 3 bulan terpanas pada setiap kota (RANK)
SELECT * FROM (
  SELECT c.city_name, d.year, d.month, round(avg(f.temp_c)::numeric,2) AS avg_temp_c,
         RANK() OVER (PARTITION BY c.city_name ORDER BY avg(f.temp_c) DESC) AS peringkat
  FROM etl.fact_weather f JOIN etl.dim_city c USING (city_id) JOIN etl.dim_date d USING (date_id)
  GROUP BY 1,2,3) x
WHERE peringkat <= 3 ORDER BY city_name, peringkat;

-- Q7 | Moving average 12 bulan suhu per kota
WITH m AS (
  SELECT c.city_name, d.year, d.month, avg(f.temp_c) AS t
  FROM etl.fact_weather f JOIN etl.dim_city c USING (city_id) JOIN etl.dim_date d USING (date_id)
  WHERE d.year < 2020 GROUP BY 1,2,3)
SELECT city_name, year, month, round(t::numeric,2) AS avg_temp_c,
       round(avg(t) OVER (PARTITION BY city_name ORDER BY year, month
                          ROWS BETWEEN 11 PRECEDING AND CURRENT ROW)::numeric,2) AS ma_12m
FROM m ORDER BY city_name, year, month;

-- Q8 | Lintas dimensi: kota x musim
SELECT c.city_name, d.season, round(avg(f.temp_c)::numeric,2) AS avg_temp_c,
       round(avg(f.humidity_pct)::numeric,1) AS avg_humidity,
       round((sum(f.precip_mm)/count(DISTINCT d.year))::numeric,1) AS rain_mm_per_year
FROM etl.fact_weather f JOIN etl.dim_city c USING (city_id) JOIN etl.dim_date d USING (date_id)
WHERE d.year < 2020
GROUP BY 1,2 ORDER BY 1,2;
