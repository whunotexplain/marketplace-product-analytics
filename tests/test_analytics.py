import numpy as np
import pandas as pd

from src.analytics.experiments import assign_groups
from src.analytics.sessions import assign_sessions, sequential_flags
from src.analytics.stats import (
    benjamini_hochberg,
    power_two_proportions,
    sample_size_per_group,
    two_proportion_test,
    wilson_interval,
)


def make_events(rows):
    frame = pd.DataFrame(rows, columns=["visitorid", "itemid", "event", "minute"])
    frame["event_timestamp"] = pd.Timestamp("2015-06-01") + pd.to_timedelta(
        frame["minute"], unit="m"
    )
    frame["transactionid"] = np.nan
    return frame.drop(columns="minute")


def test_wilson_interval_reference_values():
    low, high = wilson_interval(10, 100)
    assert round(low, 4) == 0.0552
    assert round(high, 4) == 0.1744


def test_sample_size_reference_value():
    n = sample_size_per_group(0.05, 0.06)
    assert 8100 <= n <= 8200
    assert power_two_proportions(0.05, 0.06, n) >= 0.8


def test_two_proportion_test_symmetry():
    result = two_proportion_test(100, 1000, 100, 1000)
    assert result["p_value"] == 1.0
    assert result["diff"] == 0


def test_benjamini_hochberg_monotonic():
    adjusted, reject = benjamini_hochberg([0.001, 0.04, 0.03, 0.5])
    assert adjusted[0] <= adjusted[2] <= adjusted[3]
    assert reject[0] and not reject[3]


def test_sessions_split_on_gap():
    events = make_events(
        [
            (1, 10, "view", 0),
            (1, 10, "view", 10),
            (1, 11, "view", 100),
            (2, 10, "view", 5),
        ]
    )
    sessions = assign_sessions(events, gap_minutes=30)
    per_visitor = sessions.groupby("visitorid")["session_id"].nunique()
    assert per_visitor[1] == 2
    assert per_visitor[2] == 1
    assert sessions.loc[sessions["visitorid"] == 1, "session_number"].max() == 2


def test_sequential_flags_respect_order():
    events = make_events(
        [
            (1, 10, "view", 0),
            (1, 10, "addtocart", 5),
            (1, 10, "transaction", 9),
            (2, 10, "addtocart", 0),
            (2, 10, "view", 5),
            (3, 10, "view", 0),
            (3, 10, "transaction", 4),
        ]
    )
    flags = sequential_flags(events, ["visitorid", "itemid"]).reset_index()
    flags = flags.set_index("visitorid")
    assert flags.loc[1, ["viewed", "carted", "purchased"]].tolist() == [True] * 3
    assert flags.loc[2, ["viewed", "carted", "purchased"]].tolist() == [True, False, False]
    assert flags.loc[3, ["viewed", "carted", "purchased"]].tolist() == [True, False, False]


def test_assign_groups_balanced_and_salt_dependent():
    ids = np.arange(1, 200001)
    first = assign_groups(ids, 1)
    second = assign_groups(ids, 2)
    assert abs(first.mean() - 0.5) < 0.01
    assert (first != second).mean() > 0.4
    assert (assign_groups(ids, 1) == first).all()


def test_vectorized_pvalues_match_scalar():
    from src.analytics.stats import two_proportion_pvalues

    scalar = two_proportion_test(120, 1000, 150, 1000)["p_value"]
    vector = two_proportion_pvalues([120], [1000], [150], [1000])[0]
    assert abs(scalar - vector) < 1e-12
