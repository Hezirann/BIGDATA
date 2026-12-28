-- Unnest JSONB sumber 2, lalu LEFT JOIN pada nama kota
DROP TABLE IF EXISTS staging.cities, staging.weather_joined CASCADE;
CREATE TABLE staging.cities AS
SELECT DISTINCT ON (c->>'name')
       c->>'name' AS city_name, s->>'name' AS state_name, s->>'iso2' AS state_code,
       (c->>'latitude')::double precision AS latitude, (c->>'longitude')::double precision AS longitude,
       COALESCE(c->>'timezone','Asia/Kolkata') AS timezone, (c->>'id')::int AS source2_city_id
FROM (SELECT payload, ROW_NUMBER() OVER (ORDER BY _loaded_at DESC) AS rn
      FROM raw.source2_cities WHERE payload->>'iso2'='IN') r,
     jsonb_array_elements(r.payload->'states') s,
     jsonb_array_elements(s->'cities') c
WHERE r.rn = 1
ORDER BY c->>'name', (c->>'id')::int;

CREATE TABLE staging.weather_joined AS
SELECT w.*, COALESCE(c.state_name,'Unknown') AS state_name, c.state_code, c.latitude, c.longitude,
       c.source2_city_id
FROM staging.weather_clean w LEFT JOIN staging.cities c USING (city_name);
ANALYZE staging.weather_joined;
