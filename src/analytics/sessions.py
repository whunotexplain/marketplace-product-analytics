import pandas as pd


def assign_sessions(events, gap_minutes=30):
    ordered = events.sort_values(
        ["visitorid", "event_timestamp"], kind="stable"
    ).reset_index(drop=True)
    gap = ordered.groupby("visitorid")["event_timestamp"].diff()
    is_new = gap.isna() | (gap > pd.Timedelta(minutes=gap_minutes))
    ordered["session_id"] = is_new.cumsum()
    ordered["session_number"] = is_new.groupby(ordered["visitorid"]).cumsum()
    return ordered


def sequential_flags(events, keys):
    timestamps = events["event_timestamp"]
    groups = [events[key] for key in keys]

    view_ts = timestamps.where(events["event"] == "view")
    first_view = view_ts.groupby(groups).transform("min")

    cart_ts = timestamps.where(
        (events["event"] == "addtocart") & (timestamps >= first_view)
    )
    first_cart = cart_ts.groupby(groups).transform("min")

    buy_ts = timestamps.where(
        (events["event"] == "transaction") & (timestamps >= first_cart)
    )

    frame = events[list(keys)].copy()
    frame["view_ts"] = view_ts
    frame["cart_ts"] = cart_ts
    frame["buy_ts"] = buy_ts

    flags = frame.groupby(list(keys)).agg(
        first_view=("view_ts", "min"),
        first_cart=("cart_ts", "min"),
        first_buy=("buy_ts", "min"),
    )
    flags["viewed"] = flags["first_view"].notna()
    flags["carted"] = flags["first_cart"].notna()
    flags["purchased"] = flags["first_buy"].notna()
    return flags


def session_table(events):
    grouped = events.groupby("session_id")
    sessions = grouped.agg(
        visitorid=("visitorid", "first"),
        session_number=("session_number", "first"),
        started_at=("event_timestamp", "min"),
        ended_at=("event_timestamp", "max"),
        n_events=("event", "size"),
        n_items=("itemid", "nunique"),
    )
    flags = sequential_flags(events, ["session_id"])
    return sessions.join(flags)
