"""Rebuild the KAMP live stream report from the original order export."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
ZONE = timezone(timedelta(hours=-5))
START = datetime(2026, 11, 14, 19, tzinfo=ZONE)
STEP = timedelta(minutes=10)
BLOCKS = 18
CENT = Decimal("0.01")
FIELDS = ("orders", "units", "gross", "discount", "gmv")
STATUSES = ("completed", "refunded", "cancelled")


def money(text):
    value = Decimal(text.strip().removeprefix("$"))
    if not value.is_finite() or value != value.quantize(CENT):
        raise ValueError(f"Invalid money amount {text!r}")
    return value


def block_index(order_id, text):
    if order_id == "KO-11300" and text == "11/14/2026 08:47 PM":
        # The surrounding IDs both fall in the same minute at UTC-05:00.
        stamp = datetime.strptime(text, "%m/%d/%Y %I:%M %p").replace(tzinfo=ZONE)
    else:
        stamp = datetime.fromisoformat(text)
        if stamp.tzinfo is None:
            raise ValueError(f"Missing offset for {order_id}")
    index = (stamp - START) // STEP
    if not 0 <= index < BLOCKS:
        raise ValueError(f"Outside the stream window: {order_id}")
    return index


def metrics(values):
    return {key: values[key] if key in ("orders", "units")
            else Decimal(values[key]).quantize(CENT) for key in FIELDS}


def analyze(path):
    seen, names = {}, {}
    audit = Counter()
    totals = {status: Counter() for status in STATUSES}
    blocks = [Counter() for _ in range(BLOCKS)]
    products = defaultdict(Counter)
    marker = [Counter() for _ in blocks]

    with path.open(encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            audit["input_rows"] += 1
            oid = row["order_id"]
            if oid == "KO-TEST1":
                audit["test_rows_removed"] += 1
                continue
            if oid in seen:
                if seen[oid] != row:
                    raise ValueError(f"Conflicting records for {oid}")
                audit["duplicate_rows_removed"] += 1
                continue
            seen[oid] = row
            status = row["status"].strip().lower()
            pid = row["product_id"]
            if names.setdefault(pid, row["product_name"]) != row["product_name"]:
                raise ValueError(f"Inconsistent product name for {pid}")
            quantity = row["qty"].strip()
            if not quantity and oid == "KO-11100":
                quantity = "1"  # Most frequent observed quantity for this product.
                audit["quantities_imputed"] += 1
            units = int(quantity)
            price, discount = money(row["unit_price"]), money(row["discount"])
            gross = units * price
            if units <= 0 or price <= 0 or not 0 <= discount <= gross:
                raise ValueError(f"Invalid quantity, price or discount for {oid}")
            i = block_index(oid, row["timestamp"])
            values = dict(orders=1, units=units, gross=gross, discount=discount,
                          gmv=gross - discount)
            totals[status].update(values)
            if status == "completed":
                blocks[i].update(values)
                products[pid].update(values)
                if pid == "P107":
                    marker[i].update(orders=1, discounted=int(discount > 0),
                                     gmv=gross - discount)

    sales = totals["completed"]
    for group in (blocks, products.values()):
        for key in FIELDS:
            if sum(item[key] for item in group) != sales[key]:
                raise ValueError(f"Failed to reconcile {key}")
    if not sales["orders"] or len(products) < 3:
        raise ValueError("Expected completed orders for at least three products")

    times = [(START + STEP * i).strftime("%H:%M") for i in range(BLOCKS + 1)]
    rows = [dict(start=times[i], end=times[i + 1], **metrics(b))
            for i, b in enumerate(blocks)]
    ranked = sorted(products, key=lambda p: (-products[p]["gmv"], p))
    items = [dict(rank=n, product_id=p, product_name=names[p], **metrics(products[p]))
             for n, p in enumerate(ranked, 1)]
    hourly = {times[i]: sum(row["gmv"] for row in rows[i:i + 6])
              for i in range(0, BLOCKS, 6)}
    summary = {
        "stream_start": START.isoformat(),
        "stream_end_exclusive": (START + BLOCKS * STEP).isoformat(),
        "currency": "USD",
        "basis": "Completed orders only. GMV equals gross less line discounts.",
        "audit": dict(audit, unique_orders=len(seen)),
        **{status: metrics(total) for status, total in totals.items()},
        "aov": (sales["gmv"] / sales["orders"]).quantize(CENT, ROUND_HALF_UP),
        "hourly_gmv": hourly,
        "peak": max(rows, key=lambda r: r["gmv"]),
        "low": min(rows, key=lambda r: r["gmv"]),
        "top_three": items[:3],
        "p107": {
            label: {k: sum(b[k] for b in subset) for k in ("orders", "discounted", "gmv")}
            for label, subset in [("20:30-20:50", marker[9:11]),
                                  ("other_blocks", marker[:9] + marker[11:])]
        },
    }
    return rows, items, summary


def font(size, bold):
    for family in (("arial.ttf", "arialbd.ttf"), ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf"),
                   ("LiberationSans-Regular.ttf", "LiberationSans-Bold.ttf")):
        try:
            return ImageFont.truetype(family[bold], size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def usd(value):
    return f"${value:,.2f}"


def dashboard(rows, products, summary, dest):
    image = Image.new("RGB", (1600, 1040), "#FAF9F4")
    draw = ImageDraw.Draw(image)
    ink, muted, rule = "#102F33", "#446365", "#CAD7D2"
    green, gold, teal = "#00654F", "#F5BB54", "#408B84"

    def label(x, y, text, size=22, color=ink, bold=False, anchor="lm", width=None):
        face = font(size, bold)
        while width and draw.textlength(text, font=face) > width:
            size -= 1
            face = font(size, bold)
        draw.text((x, y), text, font=face, fill=color, anchor=anchor)

    draw.rectangle((0, 0, 1600, 226), fill=ink)
    label(64, 47, "KAMP   /   LIVE SHOPPING", 23, "#95DFC7", True)
    label(1536, 47, "14 NOV 2026     /     19:00 - 22:00   UTC-05:00", 20, "white", anchor="rm")
    sales = summary["completed"]
    stats = [(64, "GMV AFTER DISCOUNTS", usd(sales["gmv"])),
             (550, "COMPLETED ORDERS", f"{sales['orders']:,}"),
             (950, "UNITS SOLD", f"{sales['units']:,}"),
             (1260, "AVG. ORDER VALUE", usd(summary["aov"]))]
    for x, name, value in stats:
        label(x, 112, name, 19, "#B7D8D5", True)
        label(x, 168, value, 52, "white", True)

    peak = summary["peak"]
    label(64, 284, "GMV per 10 minutes", 35, ink, True)
    note = f"Peak   {peak['start']} - {peak['end']}     /     {usd(peak['gmv'])}"
    label(1536, 284, note, 25, green, True, "rm")
    bottom, left, step = 619, 136, 78
    scale = 270 / max(1, (int(peak["gmv"]) // 1000 + 1) * 1000)
    for amount in range(0, int(peak["gmv"]) + 1, 1000):
        y = bottom - amount * scale
        draw.line((left, y, 1540, y), rule, 2)
        label(115, y, "$" + format(amount, ","), 19, muted, anchor="rm")
    for i, row in enumerate(rows):
        x = left + step * i + step // 2
        y = bottom - float(row["gmv"]) * scale
        if row["gmv"]:
            draw.rectangle((x - 27, y, x + 27, bottom), gold if row == peak else teal)
        label(x, 647, row["start"], 18, muted, anchor="mm")
    draw.line((64, 692, 1536, 692), rule, 2)
    label(64, 742, "Top products by GMV", 32, ink, True)
    for i, product in enumerate(products[:3]):
        y = 813 + i * 76
        label(64, y, f"0{i + 1}", 22, green, True)
        label(119, y, product["product_name"], 25, ink, True, width=510)
        label(931, y, usd(product["gmv"]), 26, ink, True, "rm")
        draw.rectangle((119, y + 26, 931, y + 34), "#DCE6E0")
        length = 812 * float(product["gmv"] / (products[0]["gmv"] or 1))
        draw.rectangle((119, y + 26, 119 + length, y + 34), green)
    draw.rectangle((995, 732, 1536, 1002), "#E1EFE7")
    label(1030, 773, "FINAL HOUR", 20, green, True)
    _, prev, last = summary["hourly_gmv"].values()
    change = f"{(last / prev - 1):+.1%}" if prev else "N/A"
    label(1030, 842, change, 57, ink, True)
    label(1030, 909, "GMV vs. the previous hour", 25, ink, True)
    label(1030, 958, f"{usd(prev)}   to   {usd(last)}", 24, muted)
    image.save(dest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", type=Path,
                        default=ROOT / "data" / "kamp-live-orders-sample.csv")
    parser.add_argument("--out", type=Path, default=ROOT / "outputs")
    args = parser.parse_args()
    rows, items, summary = analyze(args.csv)
    args.out.mkdir(exist_ok=True, parents=True)
    for name, records in [("sales_10min_blocks", rows), ("top_products", items)]:
        with (args.out / (name + ".csv")).open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=records[0].keys(), lineterminator="\n")
            writer.writeheader()
            writer.writerows(records)
    with (args.out / "summary.json").open("w", encoding="utf-8", newline="\n") as f:
        json.dump(summary, f, indent=2, default=float)
        f.write("\n")
    dashboard(rows, items, summary, args.out / "kamp_live_dashboard.png")
    print("Reconciled orders, units, gross, discounts and GMV across all three views.")


if __name__ == "__main__":
    main()
