import numpy as np
import pandas as pd


def user_metrics(events, start, end):
    window = events[
        (events["event_timestamp"] >= start) & (events["event_timestamp"] < end)
    ]
    flags = pd.DataFrame(
        {
            "visitorid": window["visitorid"].to_numpy(),
            "cart": (window["event"] == "addtocart").to_numpy(),
            "buy": (window["event"] == "transaction").to_numpy(),
        }
    )
    return flags.groupby("visitorid").agg(
        n_events=("cart", "size"),
        has_cart=("cart", "max"),
        has_purchase=("buy", "max"),
    )


def window_baseline(events, window_days):
    first_day = events["event_timestamp"].min().normalize()
    last_ts = events["event_timestamp"].max()
    step = pd.Timedelta(days=window_days)
    rows = []
    start = first_day
    while start + step <= last_ts:
        metrics = user_metrics(events, start, start + step)
        rows.append(
            {
                "window_start": start,
                "visitors": len(metrics),
                "cart_rate": metrics["has_cart"].mean(),
                "purchase_rate": metrics["has_purchase"].mean(),
            }
        )
        start += step
    return pd.DataFrame(rows)


def assign_groups(visitor_ids, salt):
    mask = (1 << 64) - 1
    ids = np.asarray(visitor_ids).astype(np.uint64)
    offset = np.uint64((salt * 0x9E3779B97F4A7C15) & mask)
    x = ids + offset
    x ^= x >> np.uint64(30)
    x *= np.uint64(0xBF58476D1CE4E5B9)
    x ^= x >> np.uint64(27)
    x *= np.uint64(0x94D049BB133111EB)
    x ^= x >> np.uint64(31)
    return (x & np.uint64(1)).astype(int)
