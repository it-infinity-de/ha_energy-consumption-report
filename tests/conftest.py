"""Gemeinsame Fixtures."""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(recorder_mock, enable_custom_integrations):
    """Recorder (Abhängigkeit) vor hass starten und Custom Integrations erlauben."""
    return
