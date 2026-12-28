-- Agregat untuk dashboard
DROP TABLE IF EXISTS elt_mart.agg_daily_city, elt_mart.agg_monthly_city;
CREATE TABLE elt_mart.agg_daily_city AS
SELECT city_name, state_name, full_date, avg(temp_c) AS avg_temp_c, min(temp_c) AS min_temp_c,
       max(temp_c) AS max_temp_c, avg(humidity_pct) AS avg_humidity_pct, sum(precip_mm) AS total_precip_mm,
       count(*) FILTER (WHERE is_rainy) AS rainy_hours,
       count(*) FILTER (WHERE is_extreme_heat) AS extreme_heat_hours, count(*) AS hours
FROM elt_mart.weather_hourly GROUP BY 1,2,3;
ALTER TABLE elt_mart.agg_daily_city ADD PRIMARY KEY (city_name, full_date);

CREATE TABLE elt_mart.agg_monthly_city AS
SELECT city_name, date_trunc('month', full_date)::date AS month_start, avg(avg_temp_c) AS avg_temp_c,
       sum(total_precip_mm) AS total_precip_mm,
       avg(avg(avg_temp_c)) OVER (PARTITION BY city_name ORDER BY date_trunc('month', full_date)
                                  ROWS BETWEEN 11 PRECEDING AND CURRENT ROW) AS temp_moving_avg_12m
FROM elt_mart.agg_daily_city GROUP BY 1, date_trunc('month', full_date);

CREATE OR REPLACE VIEW elt_mart.v_dashboard AS
SELECT city_name, state_name, latitude, longitude, date_time, full_date, year, month, season, hour,
       day_part, rain_category, comfort_category, temp_c, feels_like_c, humidity_pct, pressure_mb,
       precip_mm, wind_speed_kmph, is_rainy, is_extreme_heat, is_daytime
FROM elt_mart.weather_hourly;
