"""Sensor showing the current Spanish word of the day."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_platform
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import PalabraConfigEntry
from .const import (
    ATTR_WORD_LIST,
    DOMAIN,
    F_ARTICLE,
    F_EMOJI,
    F_ENGLISH,
    F_EXAMPLE,
    F_EXAMPLE_ENGLISH,
    F_SPANISH,
    MODE_LABELS,
    SERVICE_NEXT_WORD,
    SERVICE_PREVIOUS_WORD,
    VERSION,
)
from .feed import WordFeed


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PalabraConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the word sensor for this feed."""
    async_add_entities([PalabraSensor(entry, entry.runtime_data)])

    platform = entity_platform.async_get_current_platform()
    platform.async_register_entity_service(SERVICE_NEXT_WORD, None, "async_next_word")
    platform.async_register_entity_service(SERVICE_PREVIOUS_WORD, None, "async_previous_word")


class PalabraSensor(SensorEntity):
    """State is the Spanish word (with its article); attributes hold the rest."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_should_poll = False
    _attr_icon = "mdi:translate"

    def __init__(self, entry: PalabraConfigEntry, feed: WordFeed) -> None:
        """Initialize."""
        self._feed = feed
        self._attr_unique_id = entry.entry_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Palabra del Día",
            model=MODE_LABELS.get(feed.mode, feed.mode),
            sw_version=VERSION,
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        """Update whenever the word changes."""
        self.async_on_remove(self._feed.async_add_listener(self.async_write_ha_state))

    @property
    def native_value(self) -> str | None:
        """The Spanish word, e.g. 'el perro'."""
        word = self._feed.current
        if word is None:
            return None
        text = f"{word[F_ARTICLE]} {word[F_SPANISH]}" if word.get(F_ARTICLE) else word[F_SPANISH]
        return text[:255]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Everything the card needs."""
        word = self._feed.current or {}
        return {
            "spanish": word.get(F_SPANISH),
            "article": word.get(F_ARTICLE),
            "english": word.get(F_ENGLISH),
            "example": word.get(F_EXAMPLE),
            "example_english": word.get(F_EXAMPLE_ENGLISH),
            "emoji": word.get(F_EMOJI),
            "source": word.get("source"),
            ATTR_WORD_LIST: word.get(ATTR_WORD_LIST),
            "mode": self._feed.mode,
            "word_number": self._feed.position,
            "word_count": self._feed.count,
            "date": self._feed.date,
        }

    async def async_next_word(self) -> None:
        """Service: next word."""
        await self._feed.async_next()

    async def async_previous_word(self) -> None:
        """Service: previous word."""
        await self._feed.async_previous()
