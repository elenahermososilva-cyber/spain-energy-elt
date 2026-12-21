from energy_pipeline.assets import ALL_DATASETS, asset_uri
from energy_pipeline.datasets import OPEN_METEO_WEATHER, REE_DATASETS


def test_the_uri_names_the_raw_table() -> None:
    assert asset_uri(REE_DATASETS["demand"]) == "postgres://warehouse/energy/raw/ree_demand"
    assert asset_uri(OPEN_METEO_WEATHER) == "postgres://warehouse/energy/raw/open_meteo_weather"


def test_every_dataset_has_its_own_asset() -> None:
    uris = [asset_uri(dataset) for dataset in ALL_DATASETS]

    assert len(ALL_DATASETS) == 4
    assert len(set(uris)) == len(uris)
