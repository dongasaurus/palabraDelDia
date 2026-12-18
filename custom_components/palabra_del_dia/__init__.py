"""Palabra del Día: a Spanish word of the day for Home Assistant."""

from __future__ import annotations

import logging
from pathlib import Path

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import (
    ARTICLE_NONE,
    ARTICLES,
    CARD_FILENAME,
    DATA_BUILTIN,
    DATA_CUSTOM,
    DOMAIN,
    F_ARTICLE,
    F_EMOJI,
    F_ENGLISH,
    F_EXAMPLE,
    F_EXAMPLE_ENGLISH,
    F_SPANISH,
    FRONTEND_URL_BASE,
    SERVICE_ADD_WORD,
    SERVICE_REMOVE_WORD,
    VERSION,
    WORD_LISTS,
)
from .feed import WordFeed
from .words import CustomWordStore, load_builtin_words, normalize_word

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type PalabraConfigEntry = ConfigEntry[WordFeed]

ADD_WORD_SCHEMA = vol.Schema(
    {
        vol.Required("word_list"): vol.In(WORD_LISTS),
        vol.Required(F_SPANISH): cv.string,
        vol.Required(F_ENGLISH): cv.string,
        vol.Optional(F_ARTICLE, default=ARTICLE_NONE): vol.In([ARTICLE_NONE, *ARTICLES]),
        vol.Optional(F_EXAMPLE): cv.string,
        vol.Optional(F_EXAMPLE_ENGLISH): cv.string,
        vol.Optional(F_EMOJI): cv.string,
    }
)
REMOVE_WORD_SCHEMA = vol.Schema(
    {
        vol.Required("word_list"): vol.In(WORD_LISTS),
        vol.Required(F_SPANISH): cv.string,
    }
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Load word lists, register the dashboard card and services."""
    data = hass.data.setdefault(DOMAIN, {})
    data[DATA_BUILTIN] = await hass.async_add_executor_job(load_builtin_words)
    custom = CustomWordStore(hass)
    await custom.async_load()
    data[DATA_CUSTOM] = custom

    await _async_register_card(hass)

    async def add_word(call: ServiceCall) -> None:
        word = normalize_word(dict(call.data))
        if word is None:
            raise ServiceValidationError("Both the Spanish word and English translation are required.")
        await custom.async_add(call.data["word_list"], [word])

    async def remove_word(call: ServiceCall) -> None:
        removed = await custom.async_remove_spanish(call.data["word_list"], call.data[F_SPANISH])
        if not removed:
            raise ServiceValidationError(
                f"'{call.data[F_SPANISH]}' is not in the {call.data['word_list']} custom list."
            )

    hass.services.async_register(DOMAIN, SERVICE_ADD_WORD, add_word, ADD_WORD_SCHEMA)
    hass.services.async_register(DOMAIN, SERVICE_REMOVE_WORD, remove_word, REMOVE_WORD_SCHEMA)
    return True


async def _async_register_card(hass: HomeAssistant) -> None:
    """Serve the card JS and load it on every dashboard automatically."""
    if getattr(hass, "http", None) is None:
        return
    try:
        from homeassistant.components.frontend import add_extra_js_url  # noqa: PLC0415
        from homeassistant.components.http import StaticPathConfig  # noqa: PLC0415

        await hass.http.async_register_static_paths(
            [StaticPathConfig(FRONTEND_URL_BASE, str(Path(__file__).parent / "frontend"), False)]
        )
        add_extra_js_url(hass, f"{FRONTEND_URL_BASE}/{CARD_FILENAME}?v={VERSION}")
    except Exception:  # noqa: BLE001
        _LOGGER.warning(
            "Could not auto-register the Palabra del Día card. Add %s/%s as a "
            "dashboard resource (JavaScript module) instead",
            FRONTEND_URL_BASE,
            CARD_FILENAME,
            exc_info=True,
        )


async def async_setup_entry(hass: HomeAssistant, entry: PalabraConfigEntry) -> bool:
    """Set up one word feed (one tile)."""
    data = hass.data[DOMAIN]
    feed = WordFeed(hass, entry, data[DATA_BUILTIN], data[DATA_CUSTOM])
    await feed.async_start()
    entry.runtime_data = feed
    entry.async_on_unload(feed.async_stop)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: PalabraConfigEntry) -> bool:
    """Unload a word feed."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: PalabraConfigEntry) -> None:
    """Forget a removed feed's rotation (custom words are kept)."""
    await WordFeed.async_remove_storage(hass, entry.entry_id)


async def _async_update_listener(hass: HomeAssistant, entry: PalabraConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
