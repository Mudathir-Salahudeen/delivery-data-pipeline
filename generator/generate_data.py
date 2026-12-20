"""Generate synthetic daily batches for an on-demand delivery marketplace in Lagos.

Each day is written to data/landing/<YYYY-MM-DD>/ as CSV files, the way an
upstream export or a nightly extract would land them. The data is fictional and
includes the problems real pipelines have to handle:

- duplicate events (the same event_id sent twice by a mobile client)
- late-arriving events (a "delivered" event that lands in the next day's batch)
- vendor attribute changes over time (commission rate, active status)
- failed and refunded payments

Usage:
    python generator/generate_data.py --start 2026-09-01 --days 60
"""

from __future__ import annotations

import argparse
import csv
import random
from datetime import date, datetime, timedelta
from pathlib import Path

AREAS = {
    # area: (relative demand, typical delivery minutes)
    "Ikeja": (1.0, 32), "Lekki": (1.2, 38), "Yaba": (0.9, 28), "Surulere": (0.8, 30),
    "Victoria Island": (1.1, 35), "Ikoyi": (0.7, 30), "Ajah": (0.6, 44), "Gbagada": (0.6, 33),
}
CATEGORIES = {"restaurant": 0.75, "grocery": 0.15, "pharmacy": 0.10}
MENU = {
    "restaurant": [("Jollof Rice & Chicken", 4500), ("Fried Rice & Turkey", 5200), ("Shawarma", 3500),
                   ("Pounded Yam & Egusi", 4800), ("Suya Platter", 6000), ("Small Chops", 3000), ("Pizza", 9500)],
    "grocery": [("Bread", 1500), ("Eggs (crate)", 5500), ("Rice 5kg", 12000), ("Milk", 2200), ("Indomie (carton)", 11000)],
    "pharmacy": [("Paracetamol", 800), ("Vitamin C", 2500), ("Malaria test kit", 3500), ("Hand sanitizer", 1800)],
}
PAYMENT_METHODS = {"card": 0.55, "transfer": 0.30, "wallet": 0.15}


def weighted(rng: random.Random, options: dict) -> str:
    return rng.choices(list(options), weights=list(options.values()))[0]


def write(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        if not rows:
            return
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


class Marketplace:
    def __init__(self, seed: int, n_vendors: int = 120, n_riders: int = 220):
        self.rng = random.Random(seed)
        self.vendors = []
        for i in range(1, n_vendors + 1):
            cat = weighted(self.rng, CATEGORIES)
            self.vendors.append({
                "vendor_id": f"V{i:04d}", "vendor_name": f"{cat.title()} {i:03d}", "category": cat,
                "area": weighted(self.rng, {a: d for a, (d, _) in AREAS.items()}),
                "commission_rate": round(self.rng.choice([0.10, 0.12, 0.15, 0.18]), 2),
                "is_active": "true", "updated_at": None,
                "popularity": self.rng.lognormvariate(0, 0.8),
            })
        self.riders = [{"rider_id": f"R{i:04d}", "area": self.rng.choice(list(AREAS)),
                        "vehicle": "bike" if self.rng.random() < 0.9 else "car"} for i in range(1, n_riders + 1)]
        self.customers: list[dict] = []
        self.next_customer = 1
        self.next_order = 1
        self.next_event = 1
        self.pending_late_events: list[dict] = []

    # ------------------------------------------------------------------
    def _new_customers(self, day: date, n: int) -> list[dict]:
        rows = []
        for _ in range(n):
            rows.append({"customer_id": f"C{self.next_customer:06d}", "signup_date": day.isoformat(),
                         "area": weighted(self.rng, {a: d for a, (d, _) in AREAS.items()})})
            self.next_customer += 1
        self.customers += rows
        return rows

    def _vendor_changes(self, day: date) -> None:
        for v in self.rng.sample(self.vendors, k=2):
            if self.rng.random() < 0.7:
                v["commission_rate"] = round(min(0.25, v["commission_rate"] + 0.02), 2)
            else:
                v["is_active"] = "false" if v["is_active"] == "true" else "true"
            v["updated_at"] = f"{day.isoformat()} 06:00:00"

    def _event(self, order_id, event_type, at: datetime, batch_day: date, rider_id="") -> dict:
        ev = {"event_id": f"E{self.next_event:08d}", "order_id": order_id, "event_type": event_type,
              "event_at": at.strftime("%Y-%m-%d %H:%M:%S"), "rider_id": rider_id,
              "sent_at": at.strftime("%Y-%m-%d %H:%M:%S")}
        self.next_event += 1
        return ev

    # ------------------------------------------------------------------
    def day(self, day: date) -> dict[str, list[dict]]:
        rng = self.rng
        new_customers = self._new_customers(day, rng.randint(40, 90) if self.customers else 3000)
        self._vendor_changes(day)

        weekend = day.weekday() >= 5
        n_orders = int(rng.gauss(620, 60) * (1.25 if weekend else 1.0) * (1 + 0.004 * (day.toordinal() % 60)))
        active_vendors = [v for v in self.vendors if v["is_active"] == "true"]
        weights = [v["popularity"] for v in active_vendors]
        orders, items, events, payments = [], [], [], []
        next_day_events = []
        events += self.pending_late_events
        self.pending_late_events = []

        for _ in range(n_orders):
            vendor = rng.choices(active_vendors, weights=weights)[0]
            customer = rng.choice(self.customers)
            hour = rng.choices(range(8, 23), weights=[2, 3, 4, 6, 9, 8, 5, 4, 5, 8, 10, 9, 6, 4, 2])[0]
            created = datetime.combine(day, datetime.min.time()) + timedelta(hours=hour, minutes=rng.randint(0, 59), seconds=rng.randint(0, 59))
            order_id = f"O{self.next_order:08d}"
            self.next_order += 1
            base = AREAS[vendor["area"]][1]
            promised = int(round((base + 10) / 5) * 5)
            fee = rng.choice([800, 1000, 1200, 1500, 2000, 2500])

            basket = rng.sample(MENU[vendor["category"]], k=rng.randint(1, 3))
            subtotal = 0
            for k, (name, price) in enumerate(basket, start=1):
                qty = rng.randint(1, 3)
                subtotal += qty * price
                items.append({"order_item_id": f"{order_id}-{k}", "order_id": order_id, "item_name": name,
                              "quantity": qty, "unit_price": price})
            orders.append({"order_id": order_id, "customer_id": customer["customer_id"], "vendor_id": vendor["vendor_id"],
                           "delivery_area": customer["area"], "created_at": created.strftime("%Y-%m-%d %H:%M:%S"),
                           "promised_minutes": promised, "delivery_fee": fee,
                           "payment_method": weighted(rng, PAYMENT_METHODS)})

            # payment
            pay_status = "successful" if rng.random() > 0.03 else "failed"
            payments.append({"payment_id": f"P{order_id[1:]}", "order_id": order_id, "amount": subtotal + fee,
                             "status": pay_status, "paid_at": (created + timedelta(seconds=40)).strftime("%Y-%m-%d %H:%M:%S")})

            # lifecycle events
            evs = [self._event(order_id, "placed", created, day)]
            if pay_status == "failed" or rng.random() < 0.05:
                evs.append(self._event(order_id, "cancelled", created + timedelta(minutes=rng.randint(2, 15)), day))
                if pay_status == "successful":
                    payments.append({"payment_id": f"P{order_id[1:]}-R", "order_id": order_id, "amount": -(subtotal + fee),
                                     "status": "refunded", "paid_at": (created + timedelta(minutes=20)).strftime("%Y-%m-%d %H:%M:%S")})
            else:
                rider = rng.choice(self.riders)["rider_id"]
                accepted = created + timedelta(minutes=rng.randint(1, 5))
                prep = rng.randint(8, 25) if vendor["category"] == "restaurant" else rng.randint(4, 10)
                picked = accepted + timedelta(minutes=prep)
                travel = max(6, rng.gauss(base - 12, 7) * (1.3 if hour in (12, 13, 18, 19) else 1.0))
                delivered = picked + timedelta(minutes=travel)
                evs += [self._event(order_id, "accepted", accepted, day),
                        self._event(order_id, "picked_up", picked, day, rider),
                        self._event(order_id, "delivered", delivered, day, rider)]
                # late arrival: the delivered event syncs in tomorrow's batch
                if delivered.date() > day or rng.random() < 0.02:
                    next_day_events.append(evs.pop())
            # duplicate events from flaky mobile connections
            if rng.random() < 0.01:
                evs.append(dict(evs[-1]))
            events += evs

        self.pending_late_events = next_day_events
        vendors = [{k: v[k] for k in ("vendor_id", "vendor_name", "category", "area", "commission_rate", "is_active", "updated_at")}
                   for v in self.vendors]
        for v in vendors:
            v["updated_at"] = v["updated_at"] or "2026-01-01 00:00:00"
        return {"orders": orders, "order_items": items, "order_events": events, "payments": payments,
                "vendors": vendors, "customers": new_customers, "riders": self.riders}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--start", default="2026-09-01")
    p.add_argument("--days", type=int, default=60)
    p.add_argument("--out", default="data/landing")
    p.add_argument("--seed", type=int, default=7)
    a = p.parse_args(argv)
    m = Marketplace(a.seed)
    start = date.fromisoformat(a.start)
    total = 0
    for i in range(a.days):
        d = start + timedelta(days=i)
        for name, rows in m.day(d).items():
            write(Path(a.out) / d.isoformat() / f"{name}.csv", rows)
            if name == "orders":
                total += len(rows)
    print(f"Wrote {a.days} daily batches ({total:,} orders) to {a.out}/")


if __name__ == "__main__":
    main()
