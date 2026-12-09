# Reference data

## `bw_school_holidays.csv`

School holidays in Baden-Württemberg that **start** between 01.01.2023 and 31.12.2025 (15 periods).

Source: the official holiday calendars of the Kultusministerkonferenz (KMK), which list the dates set by each state's
ministry of education: [FER2022_23-neu.pdf](https://www.kmk.org/fileadmin/Dateien/pdf/Ferienkalender/FER2022_23-neu.pdf),
[FER2023_24-neu.pdf](https://www.kmk.org/fileadmin/Dateien/pdf/Ferienkalender/FER2023_24-neu.pdf),
[FER2024_25.pdf](https://www.kmk.org/fileadmin/Dateien/pdf/Ferienkalender/FER2024_25.pdf),
[FER2025_26.pdf](https://www.kmk.org/fileadmin/Dateien/pdf/Ferienkalender/FER2025_26.pdf).
The [Kultusministerium BW page](https://km.baden-wuerttemberg.de/de/service/ferien) now only shows 2026/27 onwards,
but confirms summer 2025 (31.07. – 13.09.2025). Checked December 2026.

Notes:
- `start_date` / `end_date` are the first and last day without school (weekends around them are also free).
- Christmas 2022/23 (21.12.2022 – 07.01.2023) is left out because it starts before the price data.
- Autumn 2024 and 2025 end on 30.10., but 31.10. (Reformation Day, school-free in those years) and 01.11.
  (All Saints, public holiday) are free too, so in practice the whole week is off.
- BW has no winter holidays. Schools also have a few "bewegliche Ferientage" (movable days) chosen locally; they are ignored.

## Brent crude (`data/raw/brent_daily.csv`, not in git)

Daily Europe Brent spot price FOB in US dollars per barrel, from the U.S. Energy Information Administration,
via FRED series [DCOILBRENTEU](https://fred.stlouisfed.org/series/DCOILBRENTEU). No values on weekends and US holidays.
