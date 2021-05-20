import pathlib
import pytest
import uuid


@pytest.fixture
def testdata():
    return pathlib.Path(__file__).parent / "testdata"


@pytest.fixture()
def schema_models(tmp_path, monkeypatch):
    monkeypatch.setenv("STARMAP_PROCESSED_DATA_PATH", str(tmp_path / "processed"))
    monkeypatch.setenv("STARMAP_VIZ_DATA_PATH", str(tmp_path / "viz"))
    monkeypatch.setenv("STARMAP_DB_PREFIX", "dev_test" + uuid.uuid4().hex[:16])
    from starmap import pipeline

    schema, models = pipeline.get_schema_and_models()
    yield schema, models
    schema.drop(force=True)


@pytest.fixture
def models(schema_models):
    return schema_models[1]
