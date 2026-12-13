from app.main import app


def test_health_route_exists():
    assert any(route.path == "/wrong-health" for route in app.routes)
