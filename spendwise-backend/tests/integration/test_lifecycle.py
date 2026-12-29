import pytest

from sqlalchemy import text
from fastapi.testclient import TestClient

from app.database import get_db
from app.factory import wrap_application


@pytest.mark.integration
def test_request_returns_database_connection(test_app):

    test_app.dependency_overrides.pop(
        get_db,
        None,
    )

    @test_app.get("/_test/database")
    def database_probe(
        db=__import__("fastapi").Depends(get_db),
    ):

        result = db.execute(
            text("SELECT 1")
        ).scalar_one()

        return {"result": result}

    with TestClient(
        wrap_application(test_app)
    ) as client:

        engine = test_app.state.engine

        assert engine.pool.checkedout() == 0

        response = client.get("/_test/database")

        assert response.status_code == 200

        assert response.json() == {"result": 1}

        assert engine.pool.checkedout() == 0