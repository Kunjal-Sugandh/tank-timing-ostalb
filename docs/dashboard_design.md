# Tableau Public dashboard: design

**Live version:** [Tank-TimingOstalb-WhentorefuelinBaden-Wuerttemberg/Dashboard1](https://public.tableau.com/app/profile/kunjal.sugandh/viz/Tank-TimingOstalb-WhentorefuelinBaden-Wuerttemberg/Dashboard1)

What was published (one dashboard, 1200 x 1150 px, built in Tableau Public web authoring):

| Sheet | Data | Chart |
|---|---|---|
| When is fuel cheap? | `heatmap_hour_weekday` | heatmap, columns = hour, rows = fuel x weekday, colour = ct/L vs. the day's average (red = expensive) |
| Where? Diesel stations Aalen – Ulm | `route_map` (fuel = Diesel) | map, colour = average price 2025, tooltip = station, city, brand, Autobahn, cheapest hour |
| Which strategy wins? | `model_results` | bars = ct/L vs. the day's average per refuel strategy, colour = hit rate % |

The plan below was the first, bigger design. The published version keeps the three questions
(when, where, which rule) and leaves out the Brent and holiday views, which are in the README charts instead.

**Title:** Tank-Timing Ostalb: When to refuel in Baden-Württemberg
**Data:** the CSVs in `exports/` (download with
`databricks fs cp -r --overwrite dbfs:/Volumes/workspace/tank_timing/raw/exports exports`).
**Tool:** [Tableau Public](https://public.tableau.com) (free; everything you save is **public**, which is fine because
the exports are aggregated and CC BY-NC-SA, put the licence line in the footer).

One **Story** with three dashboards, 1200 x 800 px, one fuel filter (E10 / Diesel) on every dashboard.

## Dashboard 1: When to refuel

| Position | Sheet | Data | Chart |
|---|---|---|---|
| top row | 3 KPI tiles | `model_savings`, `price_by_hour`, `autobahn_premium` | "€ saved per year", "cheapest hour", "Autobahn costs +X ct" |
| left, big | Hour x weekday heatmap | `heatmap_hour_weekday` | square marks, rows = weekday, columns = hour, colour = `cent_vs_daily_avg` (diverging, 0 = white) |
| right | Price by hour | `price_by_hour` | line, x = hour, y = `cent_above_cheapest_hour`, one line per fuel |

## Dashboard 2: Where on the Aalen – Ulm route

| Position | Sheet | Data | Chart |
|---|---|---|---|
| left, big | Route map | `route_map` | map with lat / lon, colour = `avg_price_2025` (cheap = light, expensive = dark), shape = Autobahn yes / no, tooltip = name, cheapest hour |
| right top | Station ranking | `route_map` | horizontal bar, sorted by price, label in €/L |
| right bottom | Station x hour | `route_station_hour` | highlight table, rows = station (sorted by `km_from_aalen`), columns = hour 6–21 |

## Dashboard 3: Why prices move

| Position | Sheet | Data | Chart |
|---|---|---|---|
| top | Pump price vs. Brent | `rockets_daily` | dual-axis line: `pump_price` and `brent_eur_per_litre` |
| bottom left | Rockets and feathers | `rockets_cumulative` (model = ecm) | two lines: cumulative pass-through of rises vs. falls over 0–5 days |
| bottom right | School holidays | `holiday_event_study` | line, x = day −14…+14, y = `avg_change_cent`, band = ± 2 x `std_error`, reference line at day 0 |

Optional 4th tab "Data quality": `data_quality` as a text table and `station_churn` as bars.

## Design rules

- One colour per fuel, the same on every sheet (E10 = blue, Diesel = orange). Prices: one sequential palette.
- Write the takeaway into each title, e.g. "Diesel is 9 ct cheaper at 20:00 than at 07:00", not "Price by hour".
- Units always in the axis title (€/L or cent).
- Footer on every dashboard: *"Data: Tankerkönig (CC BY-NC-SA 4.0), EIA via FRED. Non-commercial student project."*

## Publishing

*File → Save to Tableau Public* → copy the link into the README, and take 3 screenshots (one per dashboard) into
`reports/figures/dashboard_1.png` … for the README.
