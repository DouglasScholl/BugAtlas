"""Smoke test for the installed package."""

from importlib.metadata import version

import bugatlas


def test_package_version_matches_distribution() -> None:
    assert bugatlas.__version__ == version("bugatlas")
