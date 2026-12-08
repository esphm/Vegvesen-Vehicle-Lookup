"""DataUpdateCoordinator for Vegvesen Vehicle Lookup."""

from __future__ import annotations

import json
import logging
from datetime import timedelta

import homeassistant.util.dt as dt_util
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .api import (
    VegvesenApi,
    VegvesenApiError,
    VegvesenAuthError,
    VegvesenConnectionError,
    VegvesenNotFoundError,
)
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

MAX_RAW_JSON_SIZE = 16384  # 16 KB


class VegvesenCoordinator(DataUpdateCoordinator[dict]):
    """Coordinator that fetches vehicle data.

    The entry's own coordinator (driven by the text entity, button and action)
    has no regnr and no polling. Each vehicle subentry gets its own coordinator
    with a fixed regnr and a polling interval.
    """

    config_entry: ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        api: VegvesenApi,
        entry: ConfigEntry,
        regnr: str | None = None,
        update_interval: timedelta | None = None,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{regnr}" if regnr else DOMAIN,
            update_interval=update_interval,  # None = manual refresh only
        )
        self.api = api

        # Runtime state
        self.regnr: str | None = regnr
        self.last_status: str = "idle"
        self.last_updated_ts: str | None = None
        self.raw_json: str | None = None

    # ------------------------------------------------------------------
    # Core update
    # ------------------------------------------------------------------

    async def _async_update_data(self) -> dict:
        """Fetch vehicle data from the API.

        Called by async_request_refresh().
        """
        if not self.regnr:
            _LOGGER.debug("No registration number set – skipping lookup")
            return self.data or {}

        _LOGGER.debug("Looking up vehicle: %s", self.regnr)
        self.last_updated_ts = dt_util.utcnow().isoformat()
        self.raw_json = None

        try:
            data = await self.api.async_lookup(self.regnr)
        except VegvesenAuthError as err:
            self.last_status = "auth_error"
            raise ConfigEntryAuthFailed("The API key was rejected") from err
        except VegvesenNotFoundError:
            self.last_status = "not_found"
            _LOGGER.info("Vehicle not found for registration number: %s", self.regnr)
            # Return empty dict – not an UpdateFailed (user mistake, not infra)
            return {}
        except VegvesenConnectionError as err:
            self.last_status = "connection_error"
            _LOGGER.warning("Connection error during lookup: %s", err)
            raise UpdateFailed(f"Connection error: {err}") from err
        except VegvesenApiError as err:
            self.last_status = "error"
            _LOGGER.error("API error during lookup: %s", err)
            raise UpdateFailed(str(err)) from err

        self.last_status = "success"
        # Store truncated raw JSON for the diagnostic entity
        try:
            raw = json.dumps(data, ensure_ascii=False)
            self.raw_json = raw[:MAX_RAW_JSON_SIZE]
        except (TypeError, ValueError):
            self.raw_json = None

        _LOGGER.debug("Lookup successful for %s", self.regnr)
        return data
