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
