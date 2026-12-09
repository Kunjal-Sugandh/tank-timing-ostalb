"""Create FAKE Tankerkoenig-style data (46 stations, 2023 - 2025) to test the notebooks end to end.

The prices are invented: a daily pattern (expensive in the morning, cheap around 20:00) on top of a random Brent
price. Only useful to check that the code runs, never for results.

    python tests/make_fake_data.py /tmp/fake/raw
"""
import csv, gzip, os, random, datetime as dt, math, shutil, sys
random.seed(1)
OUT = sys.argv[1]
places = [  # name, lat, lon, n, autobahn
    ("Aalen", 48.8378, 10.0933, 4, False), ("Oberkochen", 48.785, 10.104, 1, False),
    ("Heidenheim", 48.677, 10.152, 3, False), ("Langenau", 48.497, 10.12, 1, False),
    ("Ulm", 48.40, 9.99, 3, False), ("Neu-Ulm", 48.392, 10.011, 2, False),
    ("Stuttgart", 48.78, 9.18, 5, False), ("Karlsruhe", 49.01, 8.40, 3, False),
    ("Muenchen", 48.14, 11.58, 5, False), ("Berlin", 52.52, 13.40, 6, False),
    ("Koeln", 50.94, 6.96, 6, False), ("Giengen", 48.63, 10.20, 1, True),
    ("Gruibingen", 48.59, 9.64, 1, True), ("Hamburg", 53.55, 10.0, 5, False),
]
stations = []
for name, lat, lon, n, ab in places:
    for i in range(n):
        uid = "%08x-0000-0000-0000-%012x" % (random.getrandbits(32), len(stations))
        sname = f"Aral Tankstelle BAB Raststätte {name}" if ab else f"{random.choice(['ARAL','Shell','JET','ESSO'])} {name} {i}"
        brand = "ARAL" if ab else sname.split()[0]
        stations.append(dict(uuid=uid, name=sname, brand=brand, street="Hauptstr.", house_number=str(i+1),
            post_code="73430", city=name, latitude=lat + random.uniform(-.01,.01), longitude=lon + random.uniform(-.01,.01),
            first_active="2014-06-08 00:00:00+00", openingtimes_json='{"openingTimes":[{"applicable_days":63,"periods":[{"startp":"06:00","endp":"22:00"}]}]}',
            ab=ab, base=random.uniform(-0.03, 0.03) + (0.12 if ab else 0)))
start, end = dt.date(2023,1,1), dt.date(2025,12,31)
day = start; n = 0
brent = 80.0
fred_b, fred_e = [], []
while day <= end:
    brent = max(50, brent + random.gauss(0, 1.2))
    if day.weekday() < 5:
        fred_b.append((day.isoformat(), "" if random.random() < 0.02 else f"{brent:.2f}"))
        fred_e.append((day.isoformat(), f"{1.08 + random.gauss(0,0.01):.4f}"))
    level_e10 = 1.20 + brent / 1.08 / 158.987 * 1.19 + (0.02 if day.year >= 2024 else 0)
    level_d = level_e10 - 0.06
    tz = "+02" if 4 <= day.month <= 10 else "+01"
    rows = []
    for s in stations:
        # pattern: high in the morning, cheap ~ 20:00
        for h, m in [(5,0),(7,30),(10,0),(12,15),(15,0),(18,0),(19,45),(22,0)]:
            sh = {5:0.10,7:0.08,10:0.04,12:0.06,15:0.03,18:0.02,19:-0.02,22:0.09}[h]
            e10 = round(level_e10 + s["base"] + sh + random.gauss(0,0.005), 3)
            dsl = round(level_d + s["base"] + sh + random.gauss(0,0.005), 3)
            r = random.random()
            if r < 0.002: e10 = 0
            elif r < 0.003: e10 = e10 + 1.0   # spike
            sec = random.randint(0,59)
            rows.append([f"{day} {h:02d}:{m:02d}:{sec:02d}{tz}", s["uuid"], dsl, e10 + 0.06, e10, 1, 1, 1])
            if random.random() < 0.002: rows.append(rows[-1])   # duplicate
    for kind in ["prices", "stations"]:
        d = f"{OUT}/{kind}/{day.year}/{day.month:02d}"; os.makedirs(d, exist_ok=True)
    with gzip.open(f"{OUT}/prices/{day.year}/{day.month:02d}/{day}-prices.csv.gz", "wt", newline="") as f:
        w = csv.writer(f); w.writerow(["date","station_uuid","diesel","e5","e10","dieselchange","e5change","e10change"]); w.writerows(rows)
    nxt = day + dt.timedelta(days=1)
    if nxt.month != day.month:   # last day of month: stations snapshot
        with gzip.open(f"{OUT}/stations/{day.year}/{day.month:02d}/{day}-stations.csv.gz", "wt", newline="") as f:
            cols = ["uuid","name","brand","street","house_number","post_code","city","latitude","longitude","first_active","openingtimes_json"]
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore"); w.writeheader(); w.writerows(stations)
    day = nxt
os.makedirs(f"{OUT}/reference", exist_ok=True)
for fn, hdr, data in [("brent_daily.csv","DCOILBRENTEU",fred_b),("eurusd_daily.csv","DEXUSEU",fred_e)]:
    with open(f"{OUT}/reference/{fn}","w") as f:
        f.write(f"observation_date,{hdr}\n"); f.writelines(f"{a},{b}\n" for a,b in data)
print(len(stations), "stations")
