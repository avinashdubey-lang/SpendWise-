from unittest.mock import Mock

import pytest

from fastapi.testclient import TestClient

from app.factory import create_app, wrap_application
from app.core.config import get_settings


@pytest.fixture
def resources(monkeypatch):

    engine = Mock()
    session_factory = Mock()
    ai_client = Mock()

    engine_factory = Mock(return_value=engine)

    session_factory_builder = Mock(
        return_value=session_factory
    )

    ai_factory = Mock(return_value=ai_client)

    database_check = Mock()

    monkeypatch.setattr(
        "app.core.lifespan.create_database_engine",
        engine_factory,
    )

    monkeypatch.setattr(
        "app.core.lifespan.create_session_factory",
        session_factory_builder,
    )

    monkeypatch.setattr(
        "app.core.lifespan.create_ai_client",
        ai_factory,
    )

    monkeypatch.setattr(
        "app.core.lifespan.verify_database_connection",
        database_check,
    )

    return {
        "engine": engine,
        "session_factory": session_factory,
        "ai_client": ai_client,
        "engine_factory": engine_factory,
        "session_factory_builder": session_factory_builder,
        "ai_factory": ai_factory,
        "database_check": database_check,
    }


@pytest.mark.unit
def test_successful_startup(resources):

    settings = get_settings()
    app = create_app(settings)

    with TestClient(wrap_application(app)):

        assert app.state.engine is resources["engine"]

        assert (
            app.state.session_factory
            is resources["session_factory"]
        )

        assert (
            app.state.ai_client
            is resources["ai_client"]
        )

        resources["engine_factory"].assert_called_once_with(
            settings
        )

        resources["database_check"].assert_called_once_with(
            resources["engine"]
        )

        resources[
            "session_factory_builder"
        ].assert_called_once_with(
            resources["engine"]
        )

        resources["ai_factory"].assert_called_once_with(
            settings
        )

        resources["engine"].dispose.assert_not_called()
        resources["ai_client"].close.assert_not_called()


@pytest.mark.unit
def test_successful_shutdown(resources):

    app = create_app(get_settings())

    with TestClient(wrap_application(app)):
        pass

    resources["engine"].dispose.assert_called_once()
    resources["ai_client"].close.assert_called_once()

    assert app.state.engine is None
    assert app.state.session_factory is None
    assert app.state.ai_client is None


@pytest.mark.unit
def test_cleanup_order(resources):

    cleanup_order = []

    resources["engine"].dispose.side_effect = (
        lambda: cleanup_order.append("database")
    )

    resources["ai_client"].close.side_effect = (
        lambda: cleanup_order.append("ai_client")
    )

    app = create_app(get_settings())

    with TestClient(wrap_application(app)):
        pass

    assert cleanup_order == [
        "ai_client",
        "database",
    ]


@pytest.mark.unit
def test_database_startup_failure(resources):

    resources["database_check"].side_effect = (
        RuntimeError("Database unavailable")
    )

    app = create_app(get_settings())

    with pytest.raises(
        RuntimeError,
        match="Database unavailable",
    ):
        with TestClient(wrap_application(app)):
            pytest.fail("Application must not start")

    resources["engine"].dispose.assert_called_once()

    resources["ai_factory"].assert_not_called()

    assert app.state.engine is None
    assert app.state.session_factory is None
    assert app.state.ai_client is None


@pytest.mark.unit
def test_ai_initialization_failure(resources):

    resources["ai_factory"].side_effect = (
        RuntimeError("AI initialization failed")
    )

    app = create_app(get_settings())

    with pytest.raises(
        RuntimeError,
        match="AI initialization failed",
    ):
        with TestClient(wrap_application(app)):
            pytest.fail("Application must not start")

    resources["engine"].dispose.assert_called_once()

    assert app.state.engine is None
    assert app.state.session_factory is None
    assert app.state.ai_client is None


@pytest.mark.unit
def test_cleanup_failure(resources):

    resources["ai_client"].close.side_effect = (
        RuntimeError("AI cleanup failed")
    )

    app = create_app(get_settings())

    with pytest.raises(
        RuntimeError,
        match="AI cleanup failed",
    ):
        with TestClient(wrap_application(app)):
            pass

    resources["ai_client"].close.assert_called_once()

    resources["engine"].dispose.assert_called_once()

    assert app.state.engine is None
    assert app.state.session_factory is None
    assert app.state.ai_client is None


@pytest.mark.unit
def test_application_resource_isolation(resources):

    engine_a = Mock()
    engine_b = Mock()

    client_a = Mock()
    client_b = Mock()

    factory_a = Mock()
    factory_b = Mock()

    resources["engine_factory"].side_effect = [
        engine_a,
        engine_b,
    ]

    resources["ai_factory"].side_effect = [
        client_a,
        client_b,
    ]

    resources["session_factory_builder"].side_effect = [
        factory_a,
        factory_b,
    ]

    app_a = create_app(get_settings())
    app_b = create_app(get_settings())

    with TestClient(wrap_application(app_a)):

        with TestClient(wrap_application(app_b)):

            assert app_a.state.engine is engine_a
            assert app_b.state.engine is engine_b

            assert (
                app_a.state.session_factory is factory_a
            )

            assert (
                app_b.state.session_factory is factory_b
            )

            assert app_a.state.ai_client is client_a
            assert app_b.state.ai_client is client_b

        engine_b.dispose.assert_called_once()
        client_b.close.assert_called_once()

        engine_a.dispose.assert_not_called()
        client_a.close.assert_not_called()

    engine_a.dispose.assert_called_once()
    client_a.close.assert_called_once()


@pytest.mark.unit
def test_repeated_application_lifecycle(resources):

    first_engine = Mock()
    second_engine = Mock()

    first_client = Mock()
    second_client = Mock()

    resources["engine_factory"].side_effect = [
        first_engine,
        second_engine,
    ]

    resources["ai_factory"].side_effect = [
        first_client,
        second_client,
    ]

    app = create_app(get_settings())

    with TestClient(wrap_application(app)):

        assert app.state.engine is first_engine
        assert app.state.ai_client is first_client

    first_engine.dispose.assert_called_once()
    first_client.close.assert_called_once()

    with TestClient(wrap_application(app)):

        assert app.state.engine is second_engine
        assert app.state.ai_client is second_client

    second_engine.dispose.assert_called_once()
    second_client.close.assert_called_once()