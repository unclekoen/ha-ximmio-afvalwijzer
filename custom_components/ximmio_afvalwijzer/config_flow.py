"""Config flow voor Ximmio Afvalwijzer."""
from __future__ import annotations

import logging
from typing import Any

import requests
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult
import homeassistant.helpers.config_validation as cv

from .const import (
    DOMAIN,
    CONF_POSTAL_CODE,
    CONF_HOUSE_NUMBER,
    CONF_SUFFIX,
    CONF_ENABLED_WASTE_TYPES,
    CONF_CUSTOM_PAPER,
    CONF_CUSTOM_PAPER_WEEKDAY,
    CONF_CUSTOM_PAPER_OCCURRENCES,
    XIMMIO_API_URL,
    XIMMIO_COMPANY_CODE,
    SELECTABLE_WASTE_TYPES,
    WEEKDAY_KEYS,
    OCCURRENCE_KEYS,
)

_LOGGER = logging.getLogger(__name__)

TIMEOUT = (5.0, 30.0)


def _fetch_available_types(postal_code: str, house_number: str, suffix: str) -> list[str]:
    """Haal op welke afvaltypes beschikbaar zijn voor dit adres via de Ximmio API."""
    # Stap 1: adres opzoeken
    payload: dict[str, str] = {
        "postCode": postal_code,
        "houseNumber": house_number,
        "companyCode": XIMMIO_COMPANY_CODE,
    }
    if suffix:
        payload["HouseLetter"] = suffix

    resp = requests.post(f"{XIMMIO_API_URL}/api/FetchAdress", data=payload, timeout=TIMEOUT)
    resp.raise_for_status()
    data = resp.json()

    data_list = data.get("dataList") or data.get("datalist") or []
    if not data_list:
        return []

    unique_id = data_list[0].get("UniqueId")
    community = data_list[0].get("Community", "")
    if not unique_id:
        return []

    # Stap 2: kalender ophalen voor de komende 365 dagen
    from datetime import datetime, timedelta
    now = datetime.now()
    end_date = (now.date() + timedelta(days=365)).strftime("%Y-%m-%d")

    cal_payload = {
        "companyCode": XIMMIO_COMPANY_CODE,
        "uniqueAddressID": unique_id,
        "startDate": now.strftime("%Y-%m-%d"),
        "endDate": end_date,
        "community": community,
    }
    cal_resp = requests.post(f"{XIMMIO_API_URL}/api/GetCalendar", data=cal_payload, timeout=TIMEOUT)
    cal_resp.raise_for_status()
    cal_data = cal_resp.json()

    from .const import WASTE_TYPE_MAP
    cal_list = cal_data.get("dataList") or cal_data.get("datalist") or []
    found: set[str] = set()
    for item in cal_list:
        if not isinstance(item, dict):
            continue
        raw_type = (item.get("_pickupTypeText") or "").strip().lower()
        waste_key = WASTE_TYPE_MAP.get(raw_type)
        if waste_key:
            found.add(waste_key)

    return list(found)


class XimmioAfvalwijzerConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Config flow voor Ximmio Afvalwijzer."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialiseer de flow."""
        self._address_data: dict[str, Any] = {}
        self._available_types: list[str] = []
        self._chosen_types: list[str] = []

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Stap 1: postcode, huisnummer en suffix."""
        errors: dict[str, str] = {}

        if user_input is not None:
            postal_code = user_input[CONF_POSTAL_CODE].upper().replace(" ", "")
            house_number = user_input[CONF_HOUSE_NUMBER]
            suffix = user_input.get(CONF_SUFFIX, "").strip().upper()

            await self.async_set_unique_id(f"{postal_code}_{house_number}_{suffix}".rstrip("_"))
            self._abort_if_unique_id_configured()

            # API aanspreken om beschikbare types op te halen
            try:
                self._available_types = await self.hass.async_add_executor_job(
                    _fetch_available_types, postal_code, house_number, suffix
                )
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Fout bij ophalen beschikbare afvaltypes")
                errors["base"] = "cannot_connect"
            else:
                if not self._available_types:
                    errors["base"] = "address_not_found"

            if not errors:
                self._address_data = {
                    CONF_POSTAL_CODE: postal_code,
                    CONF_HOUSE_NUMBER: house_number,
                    CONF_SUFFIX: suffix,
                }
                return await self.async_step_waste_types()

        schema = vol.Schema(
            {
                vol.Required(CONF_POSTAL_CODE): cv.string,
                vol.Required(CONF_HOUSE_NUMBER): cv.string,
                vol.Optional(CONF_SUFFIX, default=""): cv.string,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_waste_types(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Stap 2: kies welke afvaltypes je wilt gebruiken."""
        errors: dict[str, str] = {}

        # Bouw de selectielijst op van types die de API levert
        available_selectable = {
            key: label
            for key, label in SELECTABLE_WASTE_TYPES.items()
            if key in self._available_types
        }

        if user_input is not None:
            chosen = [
                key for key, _ in available_selectable.items()
                if user_input.get(f"use_{key}", False)
            ]
            if not chosen:
                errors["base"] = "no_types_selected"
            else:
                self._chosen_types = chosen
                # Als papier gekozen én custom papier aangevinkt → stap 3
                if user_input.get(CONF_CUSTOM_PAPER, False):
                    # Papier via Ximmio uitzetten als de gebruiker custom kiest
                    if "paper" in self._chosen_types:
                        self._chosen_types.remove("paper")
                    return await self.async_step_custom_paper()
                return self._create_entry(custom_paper=False)

        # Bouw het formulier dynamisch op
        fields: dict[vol.Marker, Any] = {}
        for key, label in available_selectable.items():
            fields[vol.Optional(f"use_{key}", default=True)] = cv.boolean

        # Optie custom papier tonen als papier NIET via Ximmio komt,
        # of als aanvulling op Ximmio-papier
        fields[vol.Optional(CONF_CUSTOM_PAPER, default=False)] = cv.boolean

        schema = vol.Schema(fields)
        return self.async_show_form(
            step_id="waste_types",
            data_schema=schema,
            errors=errors,
            description_placeholders={
                "available": ", ".join(available_selectable.values()) or "geen",
            },
        )

    async def async_step_custom_paper(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Stap 3: configureer de custom papier ophaling."""
        errors: dict[str, str] = {}

        if user_input is not None:
            occurrences = [
                occ for occ in OCCURRENCE_KEYS
                if user_input.get(f"occurrence_{occ}", False)
            ]
            if not occurrences:
                errors["base"] = "no_occurrence_selected"
            else:
                return self._create_entry(
                    custom_paper=True,
                    custom_paper_weekday=user_input[CONF_CUSTOM_PAPER_WEEKDAY],
                    custom_paper_occurrences=occurrences,
                )

        # Dag van de week selector — labels komen uit translations
        from homeassistant.helpers.selector import SelectSelector, SelectSelectorConfig, SelectSelectorMode
        weekday_selector = SelectSelector(
            SelectSelectorConfig(
                options=WEEKDAY_KEYS,
                mode=SelectSelectorMode.DROPDOWN,
                translation_key="weekday",
            )
        )

        fields: dict[vol.Marker, Any] = {
            vol.Required(CONF_CUSTOM_PAPER_WEEKDAY, default="2"): weekday_selector,
        }
        # Checkboxes voor 1e t/m 4e week — labels komen uit translations
        for occ in OCCURRENCE_KEYS:
            fields[vol.Optional(f"occurrence_{occ}", default=(occ == 1))] = cv.boolean

        schema = vol.Schema(fields)
        return self.async_show_form(
            step_id="custom_paper",
            data_schema=schema,
            errors=errors,
        )

    def _create_entry(
        self,
        custom_paper: bool,
        custom_paper_weekday: str | None = None,
        custom_paper_occurrences: list[int] | None = None,
    ) -> FlowResult:
        """Maak de config entry aan."""
        postal_code = self._address_data[CONF_POSTAL_CODE]
        house_number = self._address_data[CONF_HOUSE_NUMBER]

        data: dict[str, Any] = {
            **self._address_data,
            CONF_ENABLED_WASTE_TYPES: self._chosen_types,
            CONF_CUSTOM_PAPER: custom_paper,
        }
        if custom_paper and custom_paper_weekday is not None:
            data[CONF_CUSTOM_PAPER_WEEKDAY] = int(custom_paper_weekday)
            data[CONF_CUSTOM_PAPER_OCCURRENCES] = custom_paper_occurrences or [1]

        return self.async_create_entry(
            title=f"Ximmio Afvalwijzer {postal_code} {house_number}",
            data=data,
        )
