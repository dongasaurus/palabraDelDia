"""Config and options flows for Palabra del Día."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
)

from .const import (
    ARTICLE_NONE,
    ARTICLES,
    CONF_CUSTOM_SOURCE,
    CONF_INCLUDE_CUSTOM,
    CONF_MODE,
    CONF_NAME,
    CUSTOM_SOURCES,
    DATA_CUSTOM,
    DEFAULT_TITLES,
    DOMAIN,
    F_ARTICLE,
    F_EMOJI,
    F_ENGLISH,
    F_EXAMPLE,
    F_EXAMPLE_ENGLISH,
    F_ID,
    F_SPANISH,
    LIST_ADULT,
    MODE_ADULT,
    MODE_LABELS,
    MODES,
    SOURCE_BOTH,
    WORD_LISTS,
)
from .feed import entry_config
from .words import CustomWordStore, normalize_word, parse_bulk


def _select(options: list[str], key: str) -> SelectSelector:
    return SelectSelector(
        SelectSelectorConfig(
            options=options, translation_key=key, mode=SelectSelectorMode.DROPDOWN
        )
    )


def _settings_schema(defaults: dict[str, Any]) -> dict[Any, Any]:
    return {
        vol.Required(CONF_MODE, default=defaults.get(CONF_MODE, MODE_ADULT)): _select(MODES, "mode"),
        vol.Required(
            CONF_INCLUDE_CUSTOM, default=defaults.get(CONF_INCLUDE_CUSTOM, True)
        ): BooleanSelector(),
        vol.Required(
            CONF_CUSTOM_SOURCE, default=defaults.get(CONF_CUSTOM_SOURCE, SOURCE_BOTH)
        ): _select(CUSTOM_SOURCES, "custom_source"),
    }


class PalabraConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a word feed. Add the integration again for another tile."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose the word list for this tile."""
        if user_input is not None:
            settings = {k: user_input[k] for k in (CONF_MODE, CONF_INCLUDE_CUSTOM, CONF_CUSTOM_SOURCE)}
            title = (user_input.get(CONF_NAME) or "").strip() or DEFAULT_TITLES[settings[CONF_MODE]]
            return self.async_create_entry(title=title, data=settings)

        schema = {vol.Optional(CONF_NAME): TextSelector(), **_settings_schema({})}
        return self.async_show_form(step_id="user", data_schema=vol.Schema(schema))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Options: tile settings and custom words."""
        return PalabraOptionsFlow()


class PalabraOptionsFlow(OptionsFlow):
    """Change tile settings and manage the shared custom word lists."""

    @property
    def _custom(self) -> CustomWordStore:
        return self.hass.data[DOMAIN][DATA_CUSTOM]

    def _done(self) -> ConfigFlowResult:
        """Finish without changing tile settings (avoids a reload)."""
        return self.async_create_entry(data=dict(self.config_entry.options))

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Main menu."""
        return self.async_show_menu(
            step_id="init",
            menu_options=["add_word", "bulk_add", "remove_words", "settings"],
        )

    async def async_step_settings(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Word list for this tile."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="settings",
            data_schema=vol.Schema(_settings_schema(entry_config(self.config_entry))),
        )

    async def async_step_add_word(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Add one custom word."""
        errors: dict[str, str] = {}
        if user_input is not None:
            word = normalize_word(user_input)
            if word is None:
                errors["base"] = "missing_fields"
            else:
                await self._custom.async_add(user_input["word_list"], [word])
                return self._done()

        default_list = self._default_list()
        schema = vol.Schema(
            {
                vol.Required("word_list", default=default_list): _select(WORD_LISTS, "word_list"),
                vol.Required(F_ARTICLE, default=ARTICLE_NONE): _select([ARTICLE_NONE, *ARTICLES], "article"),
                vol.Required(F_SPANISH): TextSelector(),
                vol.Required(F_ENGLISH): TextSelector(),
                vol.Optional(F_EXAMPLE): TextSelector(),
                vol.Optional(F_EXAMPLE_ENGLISH): TextSelector(),
                vol.Optional(F_EMOJI): TextSelector(),
            }
        )
        if user_input is not None:
            schema = self.add_suggested_values_to_schema(schema, user_input)
        return self.async_show_form(step_id="add_word", data_schema=schema, errors=errors)

    async def async_step_bulk_add(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Paste many 'spanish = english' lines."""
        errors: dict[str, str] = {}
        placeholders = {"bad": ""}
        if user_input is not None:
            words, bad = parse_bulk(user_input.get("words", ""))
            if bad:
                errors["base"] = "bad_lines"
                placeholders["bad"] = ", ".join(bad[:5])
            elif not words:
                errors["base"] = "no_words"
            else:
                await self._custom.async_add(user_input["word_list"], words)
                return self._done()

        schema = vol.Schema(
            {
                vol.Required("word_list", default=self._default_list()): _select(WORD_LISTS, "word_list"),
                vol.Required("words"): TextSelector(TextSelectorConfig(multiline=True)),
            }
        )
        if user_input is not None:
            schema = self.add_suggested_values_to_schema(schema, user_input)
        return self.async_show_form(
            step_id="bulk_add",
            data_schema=schema,
            errors=errors,
            description_placeholders=placeholders,
        )

    async def async_step_remove_words(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Tick custom words to delete."""
        if user_input is not None:
            chosen: dict[str, set[str]] = {name: set() for name in WORD_LISTS}
            for value in user_input.get("words", []):
                list_name, _, word_id = value.partition(":")
                if list_name in chosen:
                    chosen[list_name].add(word_id)
            for list_name, ids in chosen.items():
                if ids:
                    await self._custom.async_remove_ids(list_name, ids)
            return self._done()

        options: list[SelectOptionDict] = []
        for list_name in WORD_LISTS:
            for word in self._custom.words[list_name]:
                spanish = f"{word[F_ARTICLE]} {word[F_SPANISH]}" if word.get(F_ARTICLE) else word[F_SPANISH]
                options.append(
                    SelectOptionDict(
                        value=f"{list_name}:{word[F_ID]}",
                        label=f"[{MODE_LABELS[list_name]}] {spanish} = {word[F_ENGLISH]}",
                    )
                )
        if not options:
            return self.async_abort(reason="no_custom_words")

        schema = vol.Schema(
            {
                vol.Optional("words", default=[]): SelectSelector(
                    SelectSelectorConfig(options=options, multiple=True, mode=SelectSelectorMode.LIST)
                )
            }
        )
        return self.async_show_form(step_id="remove_words", data_schema=schema)

    def _default_list(self) -> str:
        """Suggest the list matching this tile's mode."""
        cfg = entry_config(self.config_entry)
        mode = cfg.get(CONF_MODE, MODE_ADULT)
        if mode in WORD_LISTS:
            return mode
        source = cfg.get(CONF_CUSTOM_SOURCE, SOURCE_BOTH)
        return source if source in WORD_LISTS else LIST_ADULT
