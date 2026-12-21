"""Which days each run ingests."""

from datetime import UTC, date, datetime

import pytest

from energy_pipeline.pipeline import IngestionResult
from energy_pipeline.scheduling import (
    ingestion_window,
    moment_of_run,
    require_data,
    window_for_run,
)


def test_a_run_targets_two_days_before_and_looks_back() -> None:
    run_at = datetime(2024, 3, 3, 11, 0, tzinfo=UTC)

    assert ingestion_window(run_at, lookback_days=0) == (date(2024, 3, 1), date(2024, 3, 1))
    assert ingestion_window(run_at, lookback_days=7) == (date(2024, 2, 23), date(2024, 3, 1))


def test_the_day_is_taken_in_spanish_local_time() -> None:
    late_evening_utc = datetime(2024, 1, 15, 23, 30, tzinfo=UTC)  # already the 16th in Madrid

    assert ingestion_window(late_evening_utc, lookback_days=0)[1] == date(2024, 1, 14)


def test_naive_datetimes_are_rejected() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        ingestion_window(datetime(2024, 1, 15, 12, 0), lookback_days=0)


def test_missing_target_day_fails_the_run_but_older_gaps_do_not() -> None:
    result = IngestionResult(no_data=[date(2024, 1, 10)])

    require_data(result, date(2024, 1, 15))
    with pytest.raises(RuntimeError, match="2024-01-10"):
        require_data(result, date(2024, 1, 10))


def test_a_backfill_run_ingests_only_its_own_day() -> None:
    run_at = datetime(2024, 3, 3, 11, 0, tzinfo=UTC)

    assert window_for_run(run_at, "scheduled") == (date(2024, 2, 23), date(2024, 3, 1))
    assert window_for_run(run_at, "backfill") == (date(2024, 3, 1), date(2024, 3, 1))


def test_a_manual_run_without_logical_date_uses_the_moment_it_was_triggered() -> None:
    triggered = datetime(2024, 3, 3, 9, 0, tzinfo=UTC)
    logical = datetime(2024, 3, 3, 12, 0, tzinfo=UTC)

    assert moment_of_run(None, triggered) == triggered
    assert moment_of_run(logical, triggered) == logical
