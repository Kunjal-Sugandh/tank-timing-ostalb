-- Step 5: Spark SQL analysis on prices_hourly (price at hh:30, one row per station, fuel and hour).
-- Every query starts with "-- name: <table>". notebooks/05_sql_analysis.py runs them one by one
-- and saves each result as a table sql_<name>. Prices are in EUR per litre, differences in cent.

-- name: by_hour
-- Average price by hour of day in Baden-Wuerttemberg, and the difference to the cheapest hour (in cent).
WITH h AS (
    SELECT fuel, hour, AVG(price) AS avg_price
    FROM prices_hourly
    WHERE region IN ('Aalen area', 'rest of BW')
    GROUP BY fuel, hour
)
SELECT fuel, hour, ROUND(avg_price, 4) AS avg_price,
       ROUND(100 * (avg_price - MIN(avg_price) OVER (PARTITION BY fuel)), 1) AS cent_above_cheapest_hour
FROM h
ORDER BY fuel, hour;

-- name: by_weekday
-- Average price by weekday (1 = Sunday ... 7 = Saturday).
SELECT fuel, weekday, date_format(MIN(date), 'EEEE') AS weekday_name, ROUND(AVG(price), 4) AS avg_price
FROM prices_hourly
WHERE region IN ('Aalen area', 'rest of BW')
GROUP BY fuel, weekday
ORDER BY fuel, weekday;

-- name: hour_weekday
-- Heatmap: how far is each hour from the same station's daily average (cent)?
-- Comparing with the station's own daily average removes the effect of oil price changes over the 3 years.
WITH d AS (
    SELECT fuel, weekday, hour,
           price - AVG(price) OVER (PARTITION BY station_uuid, fuel, date) AS diff_to_day_avg
    FROM prices_hourly
    WHERE region IN ('Aalen area', 'rest of BW')
)
SELECT fuel, weekday, hour, ROUND(100 * AVG(diff_to_day_avg), 2) AS cent_vs_daily_avg
FROM d
GROUP BY fuel, weekday, hour
ORDER BY fuel, weekday, hour;

-- name: aalen_vs_bw
-- Aalen area (15 km around Aalen) vs. the rest of BW, Autobahn stations left out to keep it fair.
SELECT fuel, region,
       COUNT(DISTINCT station_uuid) AS stations,
       ROUND(AVG(price), 4) AS avg_price
FROM prices_hourly
WHERE region IN ('Aalen area', 'rest of BW') AND NOT is_autobahn
GROUP BY fuel, region
ORDER BY fuel, region;

-- name: aalen_vs_bw_monthly
-- The same, month by month, as the difference in cent (positive = Aalen is more expensive).
WITH m AS (
    SELECT fuel, month,
           AVG(CASE WHEN region = 'Aalen area' THEN price END) AS aalen,
           AVG(CASE WHEN region = 'rest of BW' THEN price END) AS rest_bw
    FROM prices_hourly
    WHERE region IN ('Aalen area', 'rest of BW') AND NOT is_autobahn
    GROUP BY fuel, month
)
SELECT fuel, month, ROUND(aalen, 4) AS aalen, ROUND(rest_bw, 4) AS rest_bw,
       ROUND(100 * (aalen - rest_bw), 2) AS aalen_minus_rest_cent
FROM m
ORDER BY fuel, month;

-- name: autobahn
-- Autobahn vs. other stations in BW, overall and by hour.
SELECT fuel,
       CASE WHEN is_autobahn THEN 'Autobahn' ELSE 'not Autobahn' END AS station_type,
       hour,
       COUNT(DISTINCT station_uuid) AS stations,
       ROUND(AVG(price), 4) AS avg_price
FROM prices_hourly
WHERE region IN ('Aalen area', 'rest of BW')
GROUP BY fuel, is_autobahn, hour
ORDER BY fuel, station_type, hour;

-- name: autobahn_premium
-- One number per fuel: how many cent more does a litre cost at the Autobahn?
SELECT fuel,
       ROUND(100 * (AVG(CASE WHEN is_autobahn THEN price END) - AVG(CASE WHEN NOT is_autobahn THEN price END)), 1)
           AS autobahn_premium_cent
FROM prices_hourly
WHERE region IN ('Aalen area', 'rest of BW')
GROUP BY fuel;

-- name: brands
-- Cheapest and most expensive brands in BW (at least 20 stations).
-- UPPER() so that "Esso" and "ESSO" count as one brand.
SELECT fuel, UPPER(TRIM(brand)) AS brand, COUNT(DISTINCT station_uuid) AS stations, ROUND(AVG(price), 4) AS avg_price
FROM prices_hourly
WHERE region IN ('Aalen area', 'rest of BW') AND NOT is_autobahn
GROUP BY fuel, UPPER(TRIM(brand))
HAVING COUNT(DISTINCT station_uuid) >= 20
ORDER BY fuel, avg_price
