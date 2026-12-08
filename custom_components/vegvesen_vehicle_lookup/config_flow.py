"""Config flow and options flow for Vegvesen Vehicle Lookup."""

from __future__ import annotations

import hashlib
import logging
import re
from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import (
    VegvesenApi,
    VegvesenApiError,
    VegvesenAuthError,
    VegvesenConnectionError,
    VegvesenNotFoundError,
)
from .const import (
    API_KEY_URL,
    CONF_API_KEY,
    CONF_DEBOUNCE_SECONDS,
    CONF_FALLBACK_LOOKUP_SECONDS,
    CONF_LOOKUP_DEVICE,
    CONF_NAME,
    CONF_REGNR,
    CONF_VEHICLE_UPDATE_HOURS,
    DEFAULT_DEBOUNCE_SECONDS,
    DEFAULT_FALLBACK_LOOKUP_SECONDS,
    DEFAULT_VEHICLE_UPDATE_HOURS,
    DOMAIN,
    REGNR_PATTERN,
    SUBENTRY_TYPE_VEHICLE,
    format_regnr,
)
from .entity import lookup_device_enabled

_LOGGER = logging.getLogger(__name__)

USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_API_KEY): str,
    }
)


class VegvesenConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Vegvesen Vehicle Lookup."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle the initial step – API key entry."""
        errors: dict[str, str] = {}

        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()

            # Unique ID = truncated hash of the key (prevents duplicates)
            unique_id = hashlib.sha256(api_key.encode()).hexdigest()[:16]
            await self.async_set_unique_id(unique_id)
            self._abort_if_unique_id_configured()

            # Validate the key against the API
            session = async_get_clientsession(self.hass)
            api = VegvesenApi(session, api_key)

            try:
                valid = await api.async_validate_api_key()
                if not valid:
                    errors["base"] = "invalid_auth"
            except VegvesenAuthError:
                errors["base"] = "invalid_auth"
            except VegvesenConnectionError:
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected error during API key validation")
                errors["base"] = "unknown"

            if not errors:
                return self.async_create_entry(
                    title="Vegvesen Vehicle Lookup",
                    data={CONF_API_KEY: api_key},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=USER_SCHEMA,
            errors=errors,
            description_placeholders={"api_key_url": API_KEY_URL},
        )

    async def async_step_reauth(
        self, entry_data: dict[str, str]
    ) -> config_entries.ConfigFlowResult:
        """Start reauthentication after the API rejects a saved key."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict | None = None
    ) -> config_entries.ConfigFlowResult:
        """Validate and save a replacement API key."""
        errors: dict[str, str] = {}

        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()
            api = VegvesenApi(async_get_clientsession(self.hass), api_key)

            try:
                valid = await api.async_validate_api_key()
                if not valid:
                    errors["base"] = "invalid_auth"
            except VegvesenConnectionError:
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected error during API key reauthentication")
                errors["base"] = "unknown"

            if not errors:
                return self.async_update_reload_and_abort(
                    self._get_reauth_entry(),
                    data_updates={CONF_API_KEY: api_key},
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=USER_SCHEMA,
            errors=errors,
            description_placeholders={"api_key_url": API_KEY_URL},
        )

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: config_entries.ConfigEntry
    ) -> dict[str, type[config_entries.ConfigSubentryFlow]]:
        """Vehicles are added as subentries under the API-key entry."""
        return {SUBENTRY_TYPE_VEHICLE: VehicleSubentryFlowHandler}

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> VegvesenOptionsFlowHandler:
        """Create the options flow."""
        return VegvesenOptionsFlowHandler()


class VegvesenOptionsFlowHandler(config_entries.OptionsFlow):
    """Handle options for Vegvesen Vehicle Lookup."""

    async def async_step_init(
        self, user_input: dict | None = None
    ) -> config_entries.ConfigFlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current = self.config_entry.options

        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_DEBOUNCE_SECONDS,
                    default=current.get(
                        CONF_DEBOUNCE_SECONDS, DEFAULT_DEBOUNCE_SECONDS
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=0, max=300)),
                vol.Optional(
                    CONF_FALLBACK_LOOKUP_SECONDS,
                    default=current.get(
                        CONF_FALLBACK_LOOKUP_SECONDS,
                        DEFAULT_FALLBACK_LOOKUP_SECONDS,
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=0, max=600)),
                vol.Optional(
                    CONF_VEHICLE_UPDATE_HOURS,
                    default=current.get(
                        CONF_VEHICLE_UPDATE_HOURS, DEFAULT_VEHICLE_UPDATE_HOURS
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=168)),
                vol.Optional(
                    CONF_LOOKUP_DEVICE,
                    default=lookup_device_enabled(self.config_entry),
                ): bool,
            }
        )

        return self.async_show_form(step_id="init", data_schema=schema)


VEHICLE_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_REGNR): str,
        vol.Optional(CONF_NAME): str,
    }
)


class VehicleSubentryFlowHandler(config_entries.ConfigSubentryFlow):
    """Add a vehicle that is looked up on a schedule."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.SubentryFlowResult:
        """Ask for the registration number and an optional name."""
        errors: dict[str, str] = {}

        if user_input is not None:
            regnr = user_input[CONF_REGNR].upper().replace(" ", "")
            name = (user_input.get(CONF_NAME) or "").strip()
            entry = self._get_entry()

            if not re.fullmatch(REGNR_PATTERN, regnr):
                errors[CONF_REGNR] = "invalid_regnr"
            elif any(sub.unique_id == regnr for sub in entry.subentries.values()):
                return self.async_abort(reason="already_configured")
            else:
                api = VegvesenApi(
                    async_get_clientsession(self.hass), entry.data[CONF_API_KEY]
                )
                try:
                    await api.async_lookup(regnr)
                except VegvesenNotFoundError:
                    errors[CONF_REGNR] = "not_found"
                except VegvesenAuthError:
                    errors["base"] = "invalid_auth"
                except VegvesenConnectionError:
                    errors["base"] = "cannot_connect"
                except VegvesenApiError:
                    errors["base"] = "unknown"

            if not errors:
                data = {CONF_REGNR: regnr}
                if name:
                    data[CONF_NAME] = name
                return self.async_create_entry(
                    title=name or format_regnr(regnr),
                    data=data,
                    unique_id=regnr,
                )

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(VEHICLE_SCHEMA, user_input),
            errors=errors,
        )
