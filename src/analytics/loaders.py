import os

import pandas as pd

EVENT_COLUMNS = ["visitorid", "itemid", "transactionid", "event", "event_timestamp"]


def load_events():
    csv_path = os.getenv("EVENTS_CSV_PATH")
    if csv_path:
        events = pd.read_csv(csv_path)
        events["event_timestamp"] = pd.to_datetime(events["timestamp"], unit="ms")
    else:
        from sqlalchemy import text

        from src.database import engine

        query = text(
            "SELECT visitorid, itemid, transactionid, event, event_timestamp "
            "FROM staging.stg_events"
        )
        with engine.connect() as connection:
            events = pd.read_sql(query, connection)

    events = events[EVENT_COLUMNS]
    rows_before = len(events)
    events = events.drop_duplicates().reset_index(drop=True)
    return events, rows_before - len(events)
