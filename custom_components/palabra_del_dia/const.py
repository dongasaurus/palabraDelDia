"""Constants for Palabra del Día."""

from __future__ import annotations

DOMAIN = "palabra_del_dia"
VERSION = "1.2.0"

CONF_NAME = "name"
CONF_MODE = "mode"
CONF_CUSTOM_SOURCE = "custom_source"
CONF_INCLUDE_CUSTOM = "include_custom"

MODE_ADULT = "adult"
MODE_KIDS = "kids"
MODE_CUSTOM = "custom"
MODES = [MODE_ADULT, MODE_KIDS, MODE_CUSTOM]

# The two shared custom word lists.
LIST_ADULT = "adult"
LIST_KIDS = "kids"
WORD_LISTS = [LIST_ADULT, LIST_KIDS]

SOURCE_BOTH = "both"
CUSTOM_SOURCES = [LIST_ADULT, LIST_KIDS, SOURCE_BOTH]

ARTICLES = ["el", "la", "los", "las"]
ARTICLE_NONE = "none"

DEFAULT_TITLES = {
    MODE_ADULT: "Palabra del día (Adults)",
    MODE_KIDS: "Palabra del día (Kids)",
    MODE_CUSTOM: "Palabra del día (Custom)",
}
MODE_LABELS = {
    MODE_ADULT: "Adults",
    MODE_KIDS: "Kids",
    MODE_CUSTOM: "Custom words",
}

# Word fields
F_SPANISH = "spanish"
F_ENGLISH = "english"
F_ARTICLE = "article"
F_EXAMPLE = "example"
F_EXAMPLE_ENGLISH = "example_english"
F_EMOJI = "emoji"
F_ID = "id"
OPTIONAL_FIELDS = [F_EXAMPLE, F_EXAMPLE_ENGLISH, F_EMOJI]

ATTR_WORD_LIST = "word_list"

SERVICE_NEXT_WORD = "next_word"
SERVICE_PREVIOUS_WORD = "previous_word"
SERVICE_ADD_WORD = "add_word"
SERVICE_REMOVE_WORD = "remove_word"

SIGNAL_CUSTOM_UPDATED = f"{DOMAIN}_custom_updated"

STORAGE_VERSION = 1
CUSTOM_STORAGE_KEY = f"{DOMAIN}.custom_words"
FEED_STORAGE_KEY = f"{DOMAIN}.feed_{{}}"

FRONTEND_URL_BASE = "/palabra_del_dia_static"
CARD_FILENAME = "palabra-del-dia-card.js"

DATA_BUILTIN = "builtin"
DATA_CUSTOM = "custom"
