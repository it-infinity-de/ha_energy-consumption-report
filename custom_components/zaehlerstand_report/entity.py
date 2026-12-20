"""Basisklasse der Entitäten."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.helpers.entity import Entity, EntityDescription

if TYPE_CHECKING:
    from . import ReportConfigEntry


class ReportEntity(Entity):
    """Entität am Gerät des Reports."""

    _attr_has_entity_name = True

    def __init__(
        self, entry: ReportConfigEntry, description: EntityDescription
    ) -> None:
        """Initialisieren."""
        self.entity_description = description
        self.runtime = entry.runtime_data
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = self.runtime.device_info
