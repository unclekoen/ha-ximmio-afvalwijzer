"""DataUpdateCoordinator voor Ximmio Afvalwijzer."""

from __future__ import annotations

import logging
from datetime import timedelta, datetime, date

import requests
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    DOMAIN,
    XIMMIO_API_URL,
    XIMMIO_COMPANY_CODE,
    UPDATE_INTERVAL,
    WASTE_TYPE_MAP,
    CUSTOM_PAPER_KEY,
)

_LOGGER = logging.getLogger(__name__)

TIMEOUT = (5.0, 30.0)


def _next_custom_paper_date(
    weekday: int,
    occurrences: list[int],
    reference: date | None = None,
) -> date | None:
    """Bereken de eerstvolgende custom papier ophaaldag.

    Args:
        weekday:     Python weekday (0=maandag, 6=zondag)
        occurrences: lijst van occurrence-nummers, bijv. [1, 3] = 1e én 3e dag van die week
        reference:   startdatum voor de berekening (standaard: vandaag)

    Returns:
        De eerstvolgende datum die voldoet aan het schema, of None als niet bepaalbaar.
    """
    if reference is None:
        reference = date.today()

    def nth_weekday_of_month(year: int, month: int, weekday: int, n: int) -> date | None:
        """Geef de n-de occurrence van een weekdag in een maand terug."""
        # Eerste dag van de maand
        first = date(year, month, 1)
        # Verschil in dagen tot de gevraagde weekdag
        delta = (weekday - first.weekday()) % 7
        first_occurrence = first + timedelta(days=delta)
        target = first_occurrence + timedelta(weeks=n - 1)
        # Controleer of de datum nog in dezelfde maand valt
        if target.month != month:
            return None
        return target

    # Zoek maximaal 2 maanden vooruit
    candidates: list[date] = []
    for month_offset in range(3):
        year = reference.year + ((reference.month - 1 + month_offset) // 12)
        month = ((reference.month - 1 + month_offset) % 12) + 1
        for occ in occurrences:
            d = nth_weekday_of_month(year, month, weekday, occ)
            if d and d >= reference:
                candidates.append(d)

    if not candidates:
        return None
    return min(candidates)


class XimmioAfvalwijzerCoordinator(DataUpdateCoordinator):
    """Haalt ophaaldata op via de Ximmio API en berekent custom papier data."""

    def __init__(
        self,
        hass: HomeAssistant,
        postal_code: str,
        house_number: str,
        suffix: str,
        enabled_waste_types: list[str],
        custom_paper: bool,
        custom_paper_weekday: int | None,
        custom_paper_occurrences: list[int] | None,
    ) -> None:
        """Initialiseer de coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(minutes=UPDATE_INTERVAL),
        )
        self._postal_code = postal_code.upper().replace(" ", "")
        self._house_number = house_number
        self._suffix = suffix.strip().upper()
        self._enabled_waste_types = enabled_waste_types
        self._custom_paper = custom_paper
        self._custom_paper_weekday = custom_paper_weekday
        self._custom_paper_occurrences = custom_paper_occurrences or []
        self._unique_id: str | None = None
        self._community: str | None = None

    def _fetch_address(self) -> None:
        """Haal het unieke adres-ID op via de Ximmio API."""
        payload: dict[str, str] = {
            "postCode": self._postal_code,
            "houseNumber": self._house_number,
            "companyCode": XIMMIO_COMPANY_CODE,
        }
        if self._suffix:
            payload["HouseLetter"] = self._suffix

        response = requests.post(
            f"{XIMMIO_API_URL}/api/FetchAdress",
            data=payload,
            timeout=TIMEOUT,
        )
        response.raise_for_status()
        data = response.json()

        data_list = data.get("dataList") or data.get("datalist") or []
        if not data_list:
            raise UpdateFailed("Adres niet gevonden via Ximmio API")

        first = data_list[0]
        self._unique_id = first.get("UniqueId")
        self._community = first.get("Community", "")

        if not self._unique_id:
            raise UpdateFailed("Geen UniqueId ontvangen van Ximmio API")

    def _fetch_calendar(self) -> list[dict]:
        """Haal de ophaalkalender op."""
        now = datetime.now()
        end_date = (now.date() + timedelta(days=365)).strftime("%Y-%m-%d")

        payload = {
            "companyCode": XIMMIO_COMPANY_CODE,
            "uniqueAddressID": self._unique_id,
            "startDate": now.strftime("%Y-%m-%d"),
            "endDate": end_date,
            "community": self._community or "",
        }

        response = requests.post(
            f"{XIMMIO_API_URL}/api/GetCalendar",
            data=payload,
            timeout=TIMEOUT,
        )
        response.raise_for_status()
        data = response.json()

        data_list = data.get("dataList") or data.get("datalist") or []
        results = []

        for item in data_list:
            if not isinstance(item, dict):
                continue
            pickup_dates = item.get("pickupDates") or []
            if not pickup_dates:
                continue

            raw_type = (item.get("_pickupTypeText") or "").strip().lower()
            waste_key = WASTE_TYPE_MAP.get(raw_type)
            if not waste_key:
                _LOGGER.debug("Onbekend afvaltype: %s", raw_type)
                continue

            # Sla types over die de gebruiker heeft uitgeschakeld
            if waste_key not in self._enabled_waste_types:
                continue

            for raw_date in pickup_dates:
                parsed = self._parse_date(raw_date)
                if parsed:
                    results.append({"type": waste_key, "date": parsed})

        return sorted(results, key=lambda x: x["date"])

    @staticmethod
    def _parse_date(value: str) -> str | None:
        """Converteer ximmio datumformaat naar yyyy-mm-dd."""
        if not value:
            return None
        for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
            try:
                return datetime.strptime(value, fmt).strftime("%Y-%m-%d")
            except ValueError:
                continue
        try:
            return datetime.fromisoformat(value.replace("Z", "")).strftime("%Y-%m-%d")
        except ValueError:
            return None

    async def _async_update_data(self) -> dict[str, str]:
        """Update data — geeft dict terug met {waste_key: volgende_datum}."""
        try:
            if not self._unique_id:
                await self.hass.async_add_executor_job(self._fetch_address)

            all_pickups = await self.hass.async_add_executor_job(self._fetch_calendar)
        except requests.RequestException as err:
            raise UpdateFailed(f"API fout: {err}") from err

        today = datetime.now().date()
        next_dates: dict[str, str] = {}

        for pickup in all_pickups:
            waste_type = pickup["type"]
            pickup_date = datetime.strptime(pickup["date"], "%Y-%m-%d").date()
            if pickup_date >= today and waste_type not in next_dates:
                next_dates[waste_type] = pickup["date"]

        # Custom papier berekening
        if self._custom_paper and self._custom_paper_weekday is not None:
            next_paper = _next_custom_paper_date(
                self._custom_paper_weekday,
                self._custom_paper_occurrences,
                reference=today,
            )
            if next_paper:
                next_dates[CUSTOM_PAPER_KEY] = next_paper.strftime("%Y-%m-%d")

        return next_dates
