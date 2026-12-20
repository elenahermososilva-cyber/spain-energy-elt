"""Catalogue of the datasets to ingest, as defined in ``docs/data-contract.md``."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

PENINSULAR: Mapping[str, str] = MappingProxyType(
    {"geo_trunc": "electric_system", "geo_limit": "peninsular", "geo_ids": "8741"}
)


@dataclass(frozen=True)
class Dataset:
    source: str
    name: str

    @property
    def raw_table(self) -> str:
        """Table name inside the ``raw`` schema."""
        return f"{self.source}_{self.name}"


@dataclass(frozen=True)
class ReeDataset(Dataset):
    widget: str
    time_trunc: str
    geo_params: Mapping[str, str] = field(default_factory=dict)


REE_DATASETS: Mapping[str, ReeDataset] = MappingProxyType(
    {
        dataset.name: dataset
        for dataset in (
            ReeDataset("ree", "demand", "demanda/evolucion", "hour", PENINSULAR),
            # No geo filter: the peninsular scope would drop the spot market price.
            ReeDataset("ree", "prices", "mercados/precios-mercados-tiempo-real", "hour"),
            ReeDataset("ree", "balance", "balance/balance-electrico", "day", PENINSULAR),
        )
    }
)

OPEN_METEO_WEATHER = Dataset("open_meteo", "weather")
