"""Built-in word lists and the shared custom word store."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from uuid import uuid4

from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.storage import Store

from .const import (
    ARTICLES,
    CUSTOM_STORAGE_KEY,
    F_ARTICLE,
    F_ENGLISH,
    F_ID,
    F_SPANISH,
    OPTIONAL_FIELDS,
    SIGNAL_CUSTOM_UPDATED,
    STORAGE_VERSION,
    WORD_LISTS,
)

DATA_DIR = Path(__file__).parent / "data"


def load_builtin_words() -> dict[str, list[dict[str, Any]]]:
    """Load the built-in word lists (blocking, run in executor)."""
    return {
        name: json.loads((DATA_DIR / f"{name}.json").read_text(encoding="utf-8"))
        for name in WORD_LISTS
    }


def normalize_word(raw: dict[str, Any]) -> dict[str, Any] | None:
    """Clean up a word entered by a user. Returns None if it is unusable."""
    spanish = str(raw.get(F_SPANISH) or "").strip()
    english = str(raw.get(F_ENGLISH) or "").strip()
    if not spanish or not english:
        return None
    word: dict[str, Any] = {F_SPANISH: spanish, F_ENGLISH: english}
    article = str(raw.get(F_ARTICLE) or "").strip().lower()
    if article in ARTICLES:
        word[F_ARTICLE] = article
    for field in OPTIONAL_FIELDS:
        value = str(raw.get(field) or "").strip()
        if value:
            word[field] = value
    return word


def split_article(text: str) -> tuple[str | None, str]:
    """Split a leading el/la/los/las off a Spanish word, if present."""
    parts = text.strip().split(None, 1)
    if len(parts) == 2 and parts[0].lower() in ARTICLES:
        return parts[0].lower(), parts[1]
    return None, text.strip()


def parse_bulk(text: str) -> tuple[list[dict[str, Any]], list[str]]:
    """Parse 'spanish = english' lines. Returns (words, bad_lines)."""
    words: list[dict[str, Any]] = []
    bad: list[str] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if "=" not in line:
            bad.append(line)
            continue
        spanish, english = (part.strip() for part in line.split("=", 1))
        article, spanish = split_article(spanish)
        word = normalize_word(
            {F_SPANISH: spanish, F_ENGLISH: english, F_ARTICLE: article}
        )
        if word is None:
            bad.append(line)
        else:
            words.append(word)
    return words, bad


class CustomWordStore:
    """The two shared custom word lists (adult and kids)."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize."""
        self.hass = hass
        self._store: Store[dict[str, list[dict[str, Any]]]] = Store(
            hass, STORAGE_VERSION, CUSTOM_STORAGE_KEY
        )
        self.words: dict[str, list[dict[str, Any]]] = {name: [] for name in WORD_LISTS}

    async def async_load(self) -> None:
        """Load the lists from disk."""
        data = await self._store.async_load() or {}
        for name in WORD_LISTS:
            self.words[name] = [w for w in data.get(name, []) if w.get(F_SPANISH)]

    async def async_add(self, list_name: str, words: list[dict[str, Any]]) -> int:
        """Add words. A word already in the list (same Spanish) is replaced."""
        current = self.words[list_name]
        added = 0
        for word in words:
            key = word[F_SPANISH].casefold()
            existing = next(
                (w for w in current if w[F_SPANISH].casefold() == key), None
            )
            new = {**word, F_ID: existing[F_ID] if existing else uuid4().hex}
            if existing:
                current[current.index(existing)] = new
            else:
                current.append(new)
            added += 1
        if added:
            await self._async_save()
        return added

    async def async_remove_ids(self, list_name: str, ids: set[str]) -> int:
        """Remove words by id."""
        before = len(self.words[list_name])
        self.words[list_name] = [w for w in self.words[list_name] if w[F_ID] not in ids]
        removed = before - len(self.words[list_name])
        if removed:
            await self._async_save()
        return removed

    async def async_remove_spanish(self, list_name: str, spanish: str) -> int:
        """Remove a word by its Spanish text (case-insensitive)."""
        _, bare = split_article(spanish)
        targets = {spanish.strip().casefold(), bare.casefold()}
        ids = {
            w[F_ID]
            for w in self.words[list_name]
            if w[F_SPANISH].casefold() in targets
        }
        return await self.async_remove_ids(list_name, ids)

    async def _async_save(self) -> None:
        await self._store.async_save(self.words)
        async_dispatcher_send(self.hass, SIGNAL_CUSTOM_UPDATED)
