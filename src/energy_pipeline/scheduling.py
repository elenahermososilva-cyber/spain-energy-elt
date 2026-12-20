"""Which days a scheduled run must ingest (see ``docs/adr/0002``)."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from energy_pipeline.pipeline import IngestionResult

MARKET_TIMEZONE = ZoneInfo("Europe/Madrid")
PUBLICATION_LAG_DAYS = 2  # demand and balance are published two days later
LOOKBACK_DAYS = 7  # recent days re-ingested to pick up REE revisions


def ingestion_window(run_at: datetime, *, lookback_days: int) -> tuple[date, date]:
    """First and last day (both included) to ingest for a run happening at ``run_at``."""
    if run_at.tzinfo is None:
        raise ValueError("run_at must be timezone-aware")
    target = run_at.astimezone(MARKET_TIMEZONE).date() - timedelta(days=PUBLICATION_LAG_DAYS)
    return target - timedelta(days=lookback_days), target


def require_data(result: IngestionResult, day: date) -> None:
    """Fail if ``day`` had no data, so that the orchestrator retries later."""
    if day in result.no_data:
        raise RuntimeError(f"No data published yet for {day}")
