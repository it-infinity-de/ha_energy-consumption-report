"""Aktion zaehlerstand_report.send_report."""

from __future__ import annotations

from typing import TYPE_CHECKING

import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv

from .const import ATTR_CONFIG_ENTRY_ID, ATTR_TEST, DOMAIN, SERVICE_SEND_REPORT

if TYPE_CHECKING:
    from . import ReportConfigEntry

SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(ATTR_TEST, default=True): cv.boolean,
    }
)


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Aktion registrieren."""

    async def _send(call: ServiceCall) -> ServiceResponse:
        entry_id = call.data[ATTR_CONFIG_ENTRY_ID]
        entry: ReportConfigEntry | None = hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.domain != DOMAIN:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="entry_not_found",
                translation_placeholders={"entry_id": entry_id},
            )
        if entry.state is not ConfigEntryState.LOADED:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="entry_not_loaded",
                translation_placeholders={"title": entry.title},
            )
        report = await entry.runtime_data.async_run(test=call.data[ATTR_TEST])
        if not call.return_response:
            return None
        return {
            "title": report.title,
            "message": report.message,
            "html": report.html,
            "data": report.data,
        }

    hass.services.async_register(
        DOMAIN,
        SERVICE_SEND_REPORT,
        _send,
        schema=SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
