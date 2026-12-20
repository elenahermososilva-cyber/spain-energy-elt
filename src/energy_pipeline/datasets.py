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
    widget: str
    time_trunc: str
    geo_params: Mapping[str, str] = field(default_factory=dict)

    @property
    def raw_table(self) -> str:
        """Table name inside the ``raw`` schema."""
        return f"{self.source}_{self.name}"


REE_DATASETS: Mapping[str, Dataset] = MappingProxyType(
    {
        dataset.name: dataset
        for dataset in (
            Dataset("ree", "demand", "demanda/evolucion", "hour", PENINSULAR),
            # No geo filter: the peninsular scope would drop the spot market price.
            Dataset("ree", "prices", "mercados/precios-mercados-tiempo-real", "hour"),
            Dataset("ree", "balance", "balance/balance-electrico", "day", PENINSULAR),
        )
    }
)
