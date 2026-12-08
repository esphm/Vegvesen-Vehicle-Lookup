"""Button entity to trigger an immediate vehicle lookup."""

from __future__ import annotations

import logging

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import VegvesenConfigEntry
from .const import DOMAIN
from .coordinator import VegvesenCoordinator
from .entity import (
    build_device_info,
    build_vehicle_device_info,
    lookup_device_enabled,
    vehicle_unique_prefix,
)

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VegvesenConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the button entities."""
    if lookup_device_enabled(entry):
        async_add_entities([VegvesenLookupButton(entry)])

    for subentry_id, coordinator in entry.runtime_data.vehicles.items():
        async_add_entities(
            [
                VegvesenVehicleRefreshButton(
                    coordinator, entry, entry.subentries[subentry_id]
                )
            ],
            config_subentry_id=subentry_id,
        )


class VegvesenLookupButton(ButtonEntity):
    """Button that triggers an immediate vehicle data lookup."""

    _attr_has_entity_name = True
    _attr_name = "Lookup Now"
    _attr_icon = "mdi:magnify"

    def __init__(self, entry: VegvesenConfigEntry) -> None:
        self._entry = entry
        self.coordinator = entry.runtime_data.coordinator
        self._attr_unique_id = f"{entry.entry_id}_lookup_now"
        self._attr_device_info = build_device_info(entry.entry_id)

    async def async_press(self) -> None:
        """Handle the button press – trigger immediate lookup."""
        if not self.coordinator.regnr:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="no_regnr",
            )
        if (text_entity := self._entry.runtime_data.text_entity) is not None:
            text_entity.cancel_pending_lookup()
        _LOGGER.debug("Lookup button pressed – refreshing data")
        await self.coordinator.async_request_refresh()


class VegvesenVehicleRefreshButton(ButtonEntity):
    """Button that refreshes the data of one tracked vehicle now."""

    _attr_has_entity_name = True
    _attr_name = "Lookup Now"
    _attr_icon = "mdi:refresh"

    def __init__(
        self,
        coordinator: VegvesenCoordinator,
        entry: VegvesenConfigEntry,
        subentry: ConfigSubentry,
    ) -> None:
        self.coordinator = coordinator
        self._attr_unique_id = f"{vehicle_unique_prefix(entry, subentry)}_lookup_now"
        self._attr_device_info = build_vehicle_device_info(entry, subentry)

    async def async_press(self) -> None:
        """Handle the button press – refresh this vehicle."""
        await self.coordinator.async_request_refresh()
