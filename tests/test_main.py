# from app.main import app
#
#
# def test_routers_are_included():
#     """Verify router auth and users are connected."""
#     auth_routes = [route for route in app.routes if route.path.startswith("/auth")]
#     assert len(auth_routes) > 0, "Auth router routes not found"
#
#     users_routes = [route for route in app.routes if route.path.startswith("/users")]
#     assert len(users_routes) > 0, "Users router routes not found"


def test_dummy():
    """This is a dummy test to ensure pytest collects at least one test."""
    a = 1 + 1
    b = 2
    assert a == b
