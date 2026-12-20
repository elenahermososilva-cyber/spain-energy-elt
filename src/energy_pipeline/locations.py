"""Cities whose weather represents Spain: peninsular capitals spread across climate zones.

The order matters: Open-Meteo answers a multi-location request in request order, without
city names. The order is stored next to each raw payload (``_locations``).
The population weights used to combine them live in a dbt seed (``weather_locations``).
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Location:
    key: str
    latitude: float
    longitude: float


LOCATIONS: tuple[Location, ...] = (
    Location("madrid", 40.4168, -3.7038),
    Location("barcelona", 41.3874, 2.1686),
    Location("valencia", 39.4699, -0.3763),
    Location("sevilla", 37.3891, -5.9845),
    Location("zaragoza", 41.6488, -0.8891),
    Location("malaga", 36.7213, -4.4214),
    Location("bilbao", 43.2630, -2.9350),
    Location("a_coruna", 43.3623, -8.4115),
)
