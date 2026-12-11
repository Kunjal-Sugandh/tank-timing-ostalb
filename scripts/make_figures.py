"""
Make the result charts for the README from the small CSVs in exports/.

Run from the project folder after downloading the exports:
    python scripts/make_figures.py
The charts are written to reports/figures/.
"""
import os

import matplotlib
matplotlib.use("Agg")                      # no window, just write PNG files
import matplotlib.pyplot as plt
import pandas as pd

EXPORTS = "exports"
OUT = "reports/figures"
os.makedirs(OUT, exist_ok=True)

# The same two colours in every chart, so Diesel and E10 are easy to recognise
COLORS = {"diesel": "#2a6f97", "e10": "#e07a1f"}
LABELS = {"diesel": "Diesel", "e10": "E10"}
WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]   # Spark dayofweek: 1 = Sunday

plt.rcParams.update({
    "figure.dpi": 120, "font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.alpha": 0.3, "axes.titleweight": "bold",
})


def save(fig, name):
    fig.tight_layout()
    fig.savefig(f"{OUT}/{name}.png", bbox_inches="tight")
    plt.close(fig)
    print("wrote", f"{OUT}/{name}.png")


# 1. Average price by hour of the day (BW, 2023-2025)
df = pd.read_csv(f"{EXPORTS}/price_by_hour.csv")
fig, ax = plt.subplots(figsize=(8, 4))
for fuel, g in df.groupby("fuel"):
    ax.plot(g["hour"], g["avg_price"], marker="o", ms=3, color=COLORS[fuel], label=LABELS[fuel])
for fuel, g in df.groupby("fuel"):
    low, high = g.loc[g["avg_price"].idxmin()], g.loc[g["avg_price"].idxmax()]
    spread = 100 * (high["avg_price"] - low["avg_price"])
    ax.text(14, high["avg_price"] - 0.03, f"{LABELS[fuel]}: 7:00 is {spread:.1f} ct more than 21:00",
            color=COLORS[fuel], fontsize=9)
ax.set_xticks(range(0, 24, 2))
ax.set_xlabel("Hour of the day")
ax.set_ylabel("Average price (EUR per litre)")
ax.set_title("Fuel is most expensive at 7:00 and cheapest at 21:00 (BW, 2023 - 2025)")
ax.legend(frameon=False)
save(fig, "price_by_hour")


# 2. Heatmap: hour x weekday, cent above or below the day's average (Diesel)
df = pd.read_csv(f"{EXPORTS}/heatmap_hour_weekday.csv")
fig, axes = plt.subplots(2, 1, figsize=(9, 5.5), sharex=True)
for ax, fuel in zip(axes, ["diesel", "e10"]):
    grid = df[df["fuel"] == fuel].pivot(index="weekday", columns="hour", values="cent_vs_daily_avg")
    limit = grid.abs().max().max()
    im = ax.imshow(grid, cmap="RdBu_r", vmin=-limit, vmax=limit, aspect="auto")   # red = expensive, blue = cheap
    ax.set_yticks(range(7))
    ax.set_yticklabels(WEEKDAYS)
    ax.set_title(f"{LABELS[fuel]}: cent per litre above (red) or below (blue) the day's average")
    ax.grid(False)
    fig.colorbar(im, ax=ax, shrink=0.8, label="ct/L")
axes[1].set_xticks(range(0, 24, 2))
axes[1].set_xlabel("Hour of the day")
save(fig, "heatmap_hour_weekday")


# 3. Daily price trend, Aalen area vs. rest of BW (7-day average to smooth the line)
df = pd.read_csv(f"{EXPORTS}/daily_by_region.csv", parse_dates=["date"])
df = df[df["region"].isin(["Aalen area", "rest of BW"])].sort_values("date")
fig, ax = plt.subplots(figsize=(9, 4))
for (fuel, region), g in df.groupby(["fuel", "region"]):
    smooth = g.set_index("date")["avg_price"].rolling(7, min_periods=1).mean()
    style = "-" if region == "rest of BW" else "--"
    ax.plot(smooth.index, smooth.values, style, color=COLORS[fuel], lw=1.3, label=f"{LABELS[fuel]}, {region}")
ax.set_ylabel("EUR per litre (7-day average)")
ax.set_title("Prices 2023 - 2025: the Aalen area moves with the rest of BW")
ax.legend(frameon=False, ncol=2, fontsize=9)
save(fig, "daily_trend")


# 4. Autobahn vs. other stations by hour (Diesel)
df = pd.read_csv(f"{EXPORTS}/autobahn_by_hour.csv")
fig, ax = plt.subplots(figsize=(8, 4))
for fuel in ["diesel", "e10"]:
    for station_type, style in [("Autobahn", "-"), ("not Autobahn", ":")]:
        g = df[(df["fuel"] == fuel) & (df["station_type"] == station_type)]
        ax.plot(g["hour"], g["avg_price"], style, color=COLORS[fuel], lw=1.8, label=f"{LABELS[fuel]}, {station_type}")
ax.set_xticks(range(0, 24, 2))
ax.set_xlabel("Hour of the day")
ax.set_ylabel("Average price (EUR per litre)")
ax.set_title("Autobahn stations cost about 46 - 48 ct more per litre, all day")
ax.legend(frameon=False, ncol=2, fontsize=9)
save(fig, "autobahn_by_hour")


# 5. Cheapest hour model vs. simple rules (test year 2025)
df = pd.read_csv(f"{EXPORTS}/model_results.csv").sort_values("cent_vs_day_avg", ascending=False)
fig, ax = plt.subplots(figsize=(8, 3.8))
colors = ["#2a6f97" if s == "model" else "#9aa5b1" for s in df["strategy"]]
bars = ax.barh(df["strategy"], df["cent_vs_day_avg"], color=colors)
for bar, value, hit in zip(bars, df["cent_vs_day_avg"], df["hit_rate"]):
    x = max(value, 0) + 0.3                # write the label just right of the bar (or of the zero line)
    ax.text(x, bar.get_y() + bar.get_height() / 2, f"{value:+.1f} ct, cheapest hour hit on {hit:.0%} of days",
            va="center", ha="left", fontsize=9)
ax.axvline(0, color="black", lw=0.8)
ax.set_xlim(-5, 19)
ax.set_xlabel("Cent per litre vs. the day's average price (negative = cheaper)")
ax.set_title("The model beats every simple rule, but 'refuel at 21:00' is almost as good")
ax.grid(axis="y", visible=False)
save(fig, "model_strategies")


# 6. Holiday event study: BW minus other states around the start of BW school holidays
df = pd.read_csv(f"{EXPORTS}/holiday_event_study.csv").sort_values("day")
fig, ax = plt.subplots(figsize=(8, 3.8))
for fuel, g in df.groupby("fuel"):
    ax.plot(g["day"], g["avg_change_cent"], color=COLORS[fuel], label=LABELS[fuel])
    ax.fill_between(g["day"], g["avg_change_cent"] - 1.96 * g["std_error"],
                    g["avg_change_cent"] + 1.96 * g["std_error"], color=COLORS[fuel], alpha=0.15)
ax.axvline(0, color="black", lw=0.8, ls="--")
ax.axhline(0, color="black", lw=0.8)
ax.set_xlabel("Days from the first holiday day")
ax.set_ylabel("BW minus other states (ct/L)")
ax.set_title("No price jump when the BW school holidays start (15 holidays, 95 % band)")
ax.legend(frameon=False)
save(fig, "holiday_event_study")


# 7. Rockets and feathers: share of an oil price change that has reached the pump after k days
df = pd.read_csv(f"{EXPORTS}/rockets_cumulative.csv")
df = df[df["model"] == "ecm"]
fig, axes = plt.subplots(1, 2, figsize=(9, 3.6), sharey=True)
for ax, fuel in zip(axes, ["diesel", "e10"]):
    g = df[df["fuel"] == fuel]
    ax.plot(g["days"], g["cum_up"], marker="o", color="#c0392b", label="oil price rises")
    ax.plot(g["days"], g["cum_down"], marker="o", color="#27ae60", label="oil price falls")
    ax.set_title(LABELS[fuel])
    ax.set_xlabel("Days after the oil price change")
axes[0].set_ylabel("Cent at the pump per 1 cent oil")
axes[0].legend(frameon=False)
fig.suptitle("Rises and falls reach the pump at the same speed: no rockets and feathers", fontweight="bold")
save(fig, "rockets_feathers_passthrough")


# 8. Stations on the Aalen - Ulm route, coloured by their average Diesel price in 2025
df = pd.read_csv(f"{EXPORTS}/route_map.csv")
df = df[df["fuel"] == "diesel"]
normal, autobahn = df[~df["is_autobahn"]], df[df["is_autobahn"]]
fig, ax = plt.subplots(figsize=(5.5, 6.5))
sc = ax.scatter(normal["lon"], normal["lat"], c=normal["avg_price_2025"], cmap="viridis_r", s=45, edgecolor="white")
ax.scatter(autobahn["lon"], autobahn["lat"], marker="x", color="#c0392b", s=60, label="Autobahn (about 2.12 EUR)")
for town, lat, lon in [("Aalen", 48.8378, 10.0933), ("Heidenheim", 48.6767, 10.1517),
                       ("Langenau", 48.4967, 10.1197), ("Ulm", 48.3984, 9.9916)]:
    ax.annotate(town, (lon, lat), xytext=(6, 0), textcoords="offset points", fontsize=9, fontweight="bold")
fig.colorbar(sc, ax=ax, shrink=0.7, label="Average Diesel price 2025 (EUR/L)")
ax.set_xlabel("Longitude")
ax.set_ylabel("Latitude")
ax.set_title("Stations within 3 km of the Aalen - Ulm route")
ax.legend(frameon=False, loc="lower right", fontsize=9)
save(fig, "route_stations")
