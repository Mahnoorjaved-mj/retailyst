"""Every API route needs a logged-in user, and no route takes the store ID from the request.

This test only looks at the routes and their dependencies. It needs no database.
"""

from dataclasses import dataclass

from fastapi import routing
from fastapi.dependencies.models import Dependant
from fastapi.routing import APIRoute

from core.backend.deps import get_current_user
from core.backend.main import API_PREFIX, app

# Routes that work without a logged-in user, on purpose.
PUBLIC_ROUTES = {
    f"{API_PREFIX}/health",
    f"{API_PREFIX}/auth/login",
    f"{API_PREFIX}/auth/refresh",
    f"{API_PREFIX}/auth/logout",
    f"{API_PREFIX}/auth/accept-invite",
    f"{API_PREFIX}/auth/forgot-password",
    f"{API_PREFIX}/auth/reset-password",
    f"{API_PREFIX}/ingest/sales",  # signed by the POS with HMAC instead (ADR 0013)
}

# Only Super Admin routes may name a store in the URL or query.
STORE_ID_ALLOWED_PREFIX = f"{API_PREFIX}/admin/"


@dataclass
class Route:
    path: str
    methods: set[str]
    dependant: Dependant


def _api_routes() -> list[Route]:
    """Every API route with its full path. OpenAPI and docs routes are not APIRoutes."""
    if not hasattr(routing, "iter_route_contexts"):  # FastAPI before 0.165
        return [
            Route(r.path, r.methods, r.dependant) for r in app.routes if isinstance(r, APIRoute)
        ]
    # FastAPI 0.165+ keeps included routers as one entry each; this flattens them with
    # the prefixes and router-level dependencies applied.
    return [
        Route(ctx.path, ctx.methods, ctx.dependant)
        for ctx in routing.iter_route_contexts(app.routes)
        if isinstance(ctx.original_route, APIRoute)
    ]


def _all_dependants(dependant: Dependant) -> list[Dependant]:
    found = [dependant]
    for sub in dependant.dependencies:
        found.extend(_all_dependants(sub))
    return found


def _needs_login(route: Route) -> bool:
    return any(d.call is get_current_user for d in _all_dependants(route.dependant))


def _request_param_names(route: Route) -> set[str]:
    names = set()
    for dependant in _all_dependants(route.dependant):
        for param in dependant.path_params + dependant.query_params:
            names.add(param.alias or param.name)
    return names


def _label(route: Route) -> str:
    return f"{','.join(sorted(route.methods))} {route.path}"


def test_app_has_routes_to_check():
    paths = {route.path for route in _api_routes()}
    assert f"{API_PREFIX}/auth/me" in paths
    assert paths >= PUBLIC_ROUTES, f"Public routes not found: {PUBLIC_ROUTES - paths}"


def test_every_route_needs_a_logged_in_user():
    missing = [
        _label(route)
        for route in _api_routes()
        if route.path not in PUBLIC_ROUTES and not _needs_login(route)
    ]
    assert not missing, (
        "These routes do not depend on get_current_user (use CurrentUser, ActiveStore, "
        f"require_access, ...) and are not in PUBLIC_ROUTES: {missing}"
    )


def test_no_route_takes_store_id_from_the_request():
    bad = [
        _label(route)
        for route in _api_routes()
        if "store_id" in _request_param_names(route)
        and not route.path.startswith(STORE_ID_ALLOWED_PREFIX)
    ]
    assert not bad, f"The store ID must come from the token, not the request: {bad}"


def test_admin_routes_are_super_admin_only():
    # SuperAdmin = Depends(require_roles(Role.SUPER_ADMIN)); its inner function is "check".
    for route in _api_routes():
        if route.path.startswith(STORE_ID_ALLOWED_PREFIX):
            calls = [d.call for d in _all_dependants(route.dependant)]
            names = [getattr(c, "__qualname__", "") for c in calls]
            assert any("require_roles" in n for n in names), _label(route)
