# Findings

_Filled in after running the notebooks on the real data. One section per step, with the key numbers and charts._

## Data (step 1 – 4)

**Loading (step 3, notebook `03_load`):** 1,096 daily price files (2023 – 2025) became one Delta table
`prices_raw` with **439,720,427 price changes**, partitioned by month.

| Format | Size | Files |
|---|---|---|
| CSV (unpacked, estimated from May 2024 x 36) | about 38 GB | 1,096 |
| CSV.gz in the Databricks Volume | 10.7 GB | 1,096 |
| **Delta table** `prices_raw` | **1.96 GB** | 38 |

Delta (Parquet, columnar + compressed) is about **19x smaller than the CSV** and 5.5x smaller than the gzipped files,
and 1,096 small files became 38 larger ones. Later queries only read the columns and months they need.

**Cleaning (step 4, notebook `04_clean`):** each row holds up to two fuels, so the 439.7M rows became
about 663M single fuel prices (E10 + Diesel). Results from the `data_quality` table:

| Check | E10 | Diesel |
|---|---|---|
| Prices OK (1.00 – 3.00 EUR) | 323,991,493 | 338,975,735 |
| Prices above 3.00 EUR (removed) | 210 | 321 |
| Prices zero or negative (removed) | 266 | 590 |
| Short spikes removed (jump of more than 30 cents that goes back within 2 h) | 2,115 | 3,732 |
| Gaps longer than 72 h without a price (station closed or not reporting) | 83,687 | 108,747 |

- Duplicate rows removed: 649 (both fuels).
- Price changes from stations missing in the station lists: 59,680 (0.01 %), dropped by the join.
- **Clean price changes: 662,960,732.** Only about 7,200 rows (0.001 %) were removed as invalid: the data is very clean.
- **Hourly price table:** 161,889,626 rows (price at hh:30 for every BW station, plus a 10 % sample of the other states).
  Gaps over 72 h are not filled, so a closed station does not show an old price.

## Price patterns (step 5)

All numbers: BW stations, hourly prices 2023 – 2025 (notebook `05_sql_analysis`, queries in `sql/price_patterns.sql`).

| Question | Diesel | E10 |
|---|---|---|
| Cheapest hour | 21:00 | 21:00 |
| Most expensive hour | 7:00 | 7:00 |
| Difference cheapest vs. most expensive hour | **9.9 ct/L** | **9.0 ct/L** |
| Aalen area (48 / 43 stations, without Autobahn) | 1.648 € | 1.731 € |
| Rest of BW (1,949 / 1,876 stations, without Autobahn) | 1.648 € | 1.722 € |
| Autobahn premium (52 / 50 motorway stations with prices; 64 flagged in BW) | **+45.8 ct/L** | **+48.4 ct/L** |

- **When** you refuel matters far more than **where** in BW: the Aalen area costs the same as the rest of BW for Diesel
  (+0.1 ct) and 1.0 ct more for E10. (Before the Autobahn fix, motorway stations made the rest of BW look 0.8 ct more expensive.)
- Motorway stations don't follow the 7:00 / 21:00 pattern: their price is flat all day (see `figures/autobahn_by_hour.png`).
- Filling 50 L at 21:00 instead of 7:00 saves about 5 €.
- Motorway service stations cost about 46 – 48 ct more per litre (Diesel 2.11 € vs 1.65 €).
- Brands (Diesel, at least 20 stations, without motorway stations): supermarket stations 1.609 €, JET 1.628 €,
  ESSO 1.661 €, SHELL 1.663 €: the big brands are about 5 ct more expensive than the cheapest.

**A bug I found:** the first Autobahn rule only looked at station name + brand and found a single BW station
("Shell Kronau Am Autobahnzubringer", which is not on the motorway), so the "premium" came out as −0.9 ct.
Sorting BW stations by price showed that the 60 most expensive were all motorway stations, and that the motorway
is mostly written in the **street** ("A5 Bruchsal West", "BAB A81 Wunnenstein Ost", Aral: street "A").
The new rule also checks the street and excludes stations that are only near the motorway ("Autohof",
"Autobahnzubringer", "An der BAB"). Known misses: 2 ENI stations with unusual addresses (e.g. "Jagsttal-Ost").
## Aalen – Ulm route (step 6)

Stations within 3 km of the route Aalen – Oberkochen – Heidenheim – Herbrechtingen – Langenau – Ulm,
average prices in 2025, hours 6:00 – 21:00 (notebook `06_route`).

| | Diesel | E10 |
|---|---|---|
| Stations on the route (2 of them on the A7, Lonetal) | 36 | 33 |
| Morning trip 6 – 8 h (without Autobahn) | 1.643 € | 1.712 € |
| Evening trip 17 – 19 h (without Autobahn) | 1.574 € | 1.643 € |
| **Saving evening vs. morning** | **6.9 ct/L** | **6.9 ct/L** |
| Cheapest station (on average) | 1.561 € (BayWa, Langenau) | 1.619 € (PIN, Langenau) |
| Middle station (median) | 1.593 € | 1.670 € |
| Most expensive (Autobahn A7 Lonetal) | 2.123 € | 2.200 € |

- **The hour matters more than the station:** evening vs. morning saves 6.9 ct/L, the cheapest station vs. the
  median station only about 3 – 5 ct/L.
- For a commuter who tanks about 1,850 L per year, refuelling on the way home saves about **127 € per year**.
- Almost every station is most expensive at 7:00, exactly when commuters drive to work.
- Never refuel at the A7 service station: about 50 ct/L more than the stations in Langenau or Heidenheim.
## School holidays (step 7)

15 BW school holidays starting 2023 – 2025. Change = average price in the first holiday week minus the week
before. "vs. other states" = BW minus the other states (difference-in-differences), which removes oil and euro moves
(notebook `07_holidays`, ± = standard error over holidays).

| | Holidays | BW price change (plain) | Change vs. other states |
|---|---|---|---|
| Diesel, all holidays | 15 | +0.50 ct | **−0.01 ± 0.09 ct** |
| Diesel, summer | 3 | +1.73 ct | +0.33 ± 0.24 ct |
| E10, all holidays | 15 | +0.42 ct | **−0.07 ± 0.13 ct** |
| E10, summer | 3 | +0.90 ct | −0.26 ± 0.29 ct |

- **No holiday effect.** BW prices do rise a little in the first holiday week (+0.4 to +1.7 ct), but they rise
  just as much in the other states, so it is the general market (oil price, summer demand), not the BW holiday.
- The largest single effect was 1.3 ct (E10); most are well below 1 ct, much smaller than the 9 – 10 ct between
  7:00 and 21:00 on any normal day.
- Caveat: only 3 summer holidays, and some other states are on holiday at the same time, which makes the
  comparison weaker.
## Rockets and feathers (step 8)

Daily BW average price vs. Brent crude in € per litre, 2023 – 2025, 728 days. Asymmetric error-correction model
(Engle-Granger), Newey-West standard errors (notebook `08_rockets_feathers`).
"Passed on" = how many cent of a 1 cent change of the oil price have reached the pump after k days.

| Days after the oil price change | Diesel: rise | Diesel: fall | E10: rise | E10: fall |
|---|---|---|---|---|
| 0 (same day) | 0.00 | 0.00 | 0.02 | −0.02 |
| 1 | 0.31 | 0.26 | 0.19 | 0.24 |
| 2 | 0.58 | 0.47 | 0.40 | 0.43 |
| 5 | **0.65** | **0.67** | **0.42** | **0.58** |

| Model | Fuel | Sum rises | Sum falls | p-value (rises = falls) | Error correction γ | R² |
|---|---|---|---|---|---|---|
| ECM | Diesel | 0.649 | 0.673 | 0.89 | −0.013 | 0.32 |
| ECM | E10 | 0.424 | 0.580 | 0.37 | −0.015 | 0.27 |
| Simple | Diesel | 0.838 | 0.784 | 0.80 | – | 0.30 |
| Simple | E10 | 0.545 | 0.659 | 0.56 | – | 0.25 |

- **No rockets and feathers in BW 2023 – 2025.** Oil price rises and falls reach the pump at the same speed:
  the difference is small and far from significant in both models (p = 0.37 to 0.89).
- Diesel reacts faster than E10: about 2/3 of an oil price change is at the pump after 5 days, for E10 about half.
- Day 0 is about zero, probably because Brent is priced through the day and stations react the next day.
- γ ≈ −0.013: about 1.3 % of the gap to the long-run price is closed per day, so the rest comes slowly.
- Caveat: daily averages over all stations. Studies that found rockets and feathers often used weekly data,
  older periods or single stations, so this does not prove there is never any asymmetry.
## Cheapest hour model (step 9)

Stations on the Aalen – Ulm route, hours 6:00 – 21:00. HistGradientBoosting predicts every hour's price relative to
the day's average; the model picks the hour with the lowest prediction. Train 2023 – 2024, **test 2025** (29,976
station-days, never seen in training). "Hit" = the chosen hour is within 0.5 ct of the day's cheapest hour.

| Strategy | Hit rate | ct/L vs. day average | ct/L more than the cheapest hour |
|---|---|---|---|
| **Model** | **64 %** | **−3.29** | **0.75** |
| Station's usual cheapest hour | 47 % | −2.86 | 1.18 |
| Yesterday's cheapest hour | 50 % | −2.52 | 1.52 |
| Best fixed hour (21:00, learned on 2023 – 24) | 39 % | −2.49 | 1.55 |
| Morning commute 7:00 | 7 % | +8.46 | 12.50 |

**€ per year for the commuter (1,848 L/year):**

| Comparison | € per year |
|---|---|
| Model vs. refuelling at 7:00 on the way to work | **217 €** |
| Best fixed hour 21:00 vs. 7:00 | 202 € |
| Model vs. a random hour | 61 € |
| Perfect knowledge vs. a random hour (upper limit) | 75 € |
| Model vs. best fixed hour 21:00 | 15 € |
| Cheapest station vs. average route station (Diesel / E10) | 140 € / 149 € |

- **The big win is avoiding the morning:** 7:00 is the most expensive hour on almost every day.
- The model gets 61 of the 75 € that perfect knowledge would give (81 %), but the simple rule "refuel at 21:00"
  already gets 46 €. **The ML model adds only about 15 € per year**: an honest result, a simple rule is almost as good.
- The model mostly picks 21:00, but also 11:00 (Diesel) and 19:00 – 20:00 on some days.
- Station choice (about 8 ct/L, 140 € per year) is worth more than hour choice compared with a random hour (61 €);
  only compared with the 7:00 habit is the hour the bigger lever.
