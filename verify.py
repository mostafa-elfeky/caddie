"""Completeness checks over the case catalogue.

Two questions, both answerable without a network: is every case executable, and
does every shipped entry point have one. Ported from the Kiwi installation's
`verify_traceability.py`, which this tool replaces.
"""

from __future__ import annotations

import re

from cases import FLOWS, REPO, load, duplicates

TRACE = FLOWS / "coverage-traceability.md"

WEB_DYNAMIC_ROUTES = {
    r"product\/(\d+)": "/product/:id",
    r"rentals\/(\d+)": "/rentals/:id",
    r"registry\/([a-zA-Z0-9]+)": "/registry/:slug",
    r"u\/(\d+)": "/u/:id",
    r"plans\/(\d+)": "/plans/:id",
    r"book\/(\d+)": "/book/:id?type=TRY|RENT",
    r"category\/(.+)": "/category/:id",
    r"guides\/([a-z0-9-]+)": "/guides/:slug",
    r"merchant\/stores\/([A-Za-z0-9_-]+)(\/design)?": "/merchant/stores/:code",
}
WEB_PREFIX_ROUTES = {"/compare/": "/compare/:slug", "/category/": "/category/:id"}
WEB_STATIC_OVERRIDES = {"/plans/invite/accept": "/plans/invite/accept?token"}
MOBILE_ROUTE_SOURCES = (
    ("apps", "mobile", "lib", "core", "router", "app_router.dart"),
    # Mounted from app_router but declared apart, so the inventory misses every
    # Store Hub screen unless this file is read too.
    ("apps", "mobile", "lib", "features", "store", "routing", "store_routes.dart"),
)


def _covered(trace: str, token: str) -> bool:
    escaped = token.replace("|", "\\|")
    needles = (f"`{token}`", f"`{escaped}`")
    return any(
        line.startswith("|") and any(n in line for n in needles) and "CASE" in line
        for line in trace.splitlines()
    )


def _web_routes() -> set[str]:
    source = (REPO / "apps" / "storefront" / "src" / "App.tsx").read_text()
    routes = {"/"}
    for route in re.findall(r'(?:===|!==)\s*["\'](/[^"\']*)["\']', source):
        if not route.startswith(("/api", "//")):
            routes.add(WEB_STATIC_OVERRIDES.get(route, route))
    for prefix in re.findall(r'\.startsWith\(["\'](/[^"\']+)["\']\)', source):
        if prefix.startswith(("/api", "//")):
            continue
        if prefix not in WEB_PREFIX_ROUTES:
            raise RuntimeError(f"Unrecognized Storefront route prefix in App.tsx: {prefix}")
        routes.add(WEB_PREFIX_ROUTES[prefix])
    patterns = set(re.findall(r'\.match\(/\^\\/(.+?)\$/\)', source))
    unknown = sorted(patterns - WEB_DYNAMIC_ROUTES.keys())
    if unknown:
        raise RuntimeError("Unrecognized Storefront dynamic route(s): " + ", ".join(unknown))
    routes.update(WEB_DYNAMIC_ROUTES[p] for p in patterns)
    return routes


def _mobile_routes() -> set[str]:
    routes: set[str] = set()
    for parts in MOBILE_ROUTE_SOURCES:
        source = REPO.joinpath(*parts).read_text()
        # `Uri(path: '/${host}${path}')` is a value being built, not a route.
        routes.update(r for r in re.findall(r"path:\s*'([^']+)'", source) if "$" not in r)
    return routes


def _backoffice_pages() -> set[str]:
    source = (REPO / "apps" / "backoffice" / "src" / "App.tsx").read_text()
    m = re.search(r"type ActivePage = (.*);", source)
    if not m:
        raise RuntimeError("Could not find Backoffice ActivePage inventory")
    return set(re.findall(r'"([^"]+)"', m.group(1)))


def _controllers() -> set[str]:
    root = REPO / "services" / "rafeeqy-service" / "src" / "main"
    return {p.stem for p in root.rglob("*Controller.java")}


def run() -> dict:
    """Every check, as data. The CLI prints it; the board renders it."""
    report: dict = {"ok": True, "counts": {}, "problems": []}

    def fail(message: str) -> None:
        report["ok"] = False
        report["problems"].append(message)

    catalogue = load()
    report["counts"]["cases"] = len(catalogue)
    for dupe in duplicates(catalogue):
        fail(f"Duplicate case id: {dupe}")
    for case in catalogue:
        if case.missing:
            fail(f"{case.id} is not executable — missing {', '.join(case.missing)}")
    report["counts"]["unlaned"] = sum(1 for c in catalogue if not c.lane)

    trace = TRACE.read_text(encoding="utf-8")
    for label, tokens in (
        ("Storefront route", _web_routes()),
        ("Mobile route", _mobile_routes()),
        ("Spring controller", _controllers()),
    ):
        report["counts"][label] = len(tokens)
        for token in sorted(tokens):
            if not _covered(trace, token):
                fail(f"{label} missing a CASE row: {token}")

    pages = _backoffice_pages()
    report["counts"]["Backoffice page"] = len(pages)
    for page in sorted(pages):
        if not _covered(trace, page) or not _covered(trace, f"/{page}"):
            fail(f"Backoffice page missing a CASE row: {page}")

    return report
