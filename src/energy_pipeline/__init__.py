"""Ingestion package for the spain-energy-elt pipeline.

Downloads Spanish electricity data (REE REData API) and weather data (Open-Meteo),
writes the raw responses to a date-partitioned landing zone and loads them into
the Postgres ``raw`` schema. Orchestration lives in Airflow (``airflow/dags``);
this package holds the business logic so it can be tested without Airflow.
"""

from importlib.metadata import version

__version__ = version("energy-pipeline")
