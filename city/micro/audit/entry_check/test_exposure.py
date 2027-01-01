"""ASSUMED hand-counted windows; no simulator or supplied data."""

import pytest

from entry_summary import compact_run, compare_entries


def row(entries, by_edge=None, seed=42, end=600):
    return dict(fingerprint=dict(job=dict(seed=seed, end=end)), entered=sum(entries), entries_5min=entries,
                by_entrance=by_edge or {"road": {"entries_5min": dict(enumerate(entries))}})


def test_equal_totals_can_hide_less_traffic_in_one_window():
    result = compare_entries(row([2, 0]), row([1, 1]))
    assert result["total_delta"] == 0
    assert result["delta_5min"] == [-1, 1]
    assert result["windows_with_fewer"] == 1
    assert not result["equal_overall"]


def test_equal_overall_can_hide_a_starved_entrance():
    first = row([2, 1], {"a": {"entries_5min": {0: 2}}, "b": {"entries_5min": {1: 1}}})
    second = row([2, 1], {"a": {"entries_5min": {0: 1}}, "b": {"entries_5min": {0: 1, 1: 1}}})
    result = compare_entries(first, second)
    assert result["equal_overall"]
    assert not result["equal_by_entrance"]
    assert len(result["per_entrance"]) == 2


def test_zero_windows_and_json_keys():
    first = row([0, 3])
    second = row([0, 3], {"road": {"entries_5min": {"1": 3}}})
    assert compare_entries(first, second)["equal_by_entrance"]


def test_renamed_start_is_not_silently_treated_as_a_physical_mapping():
    first = row([1, 0], {"old": {"entries_5min": {0: 1}}})
    second = row([1, 0], {"new": {"entries_5min": {0: 1}}})
    result = compare_entries(first, second)
    assert result["equal_overall"]
    assert not result["same_entrance_ids"]
    assert not result["equal_by_entrance"]


@pytest.mark.parametrize("other", [row([1, 2], seed=43), row([1, 2], end=601), row([1, 2, 0])])
def test_unmatched_coverage_is_refused(other):
    with pytest.raises(ValueError):
        compare_entries(row([1, 2]), other)


def test_small_kept_record_preserves_requested_measures_and_input():
    data = row([2, 1], {"worst": {"warning": "flag", "mean_wait_s": 1},
                        "other": {"warning": "flag", "mean_wait_s": 2},
                        "1447107709#1": {"warning": None, "mean_wait_s": .5},
                        "quiet": {"warning": None, "mean_wait_s": 0}})
    data["worst_entrance"] = "worst"
    data["waiting_to_enter_s"] = 100
    data["delay_on_road_s"] = 20
    data["never_entered"] = 1
    data["fingerprint"]["job"]["source_code_sha256"] = {"original.py": "source"}
    kept = compact_run(data)
    assert kept["entries_5min"] == [2, 1]
    assert (kept["waiting_to_enter_s"], kept["delay_on_road_s"], kept["never_entered"]) == (100, 20, 1)
    assert set(kept["by_entrance"]) == {"worst", "other", "1447107709#1"}
    assert kept["highest_mean_entrance"] == "other"
    assert kept["entrance_count"] == 4 and kept["entrances_warned"] == 2
    kept["fingerprint"]["job"].pop("source_code_sha256")
    assert data["fingerprint"]["job"]["source_code_sha256"] == {"original.py": "source"}
