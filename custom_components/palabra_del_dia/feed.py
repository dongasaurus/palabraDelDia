"""A word feed: the rotating word of the day for one tile (config entry)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
import random
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_track_point_in_time
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    ATTR_WORD_LIST,
    CONF_CUSTOM_SOURCE,
    CONF_INCLUDE_CUSTOM,
    CONF_MODE,
    F_ID,
    F_SPANISH,
    FEED_STORAGE_KEY,
    MODE_ADULT,
    MODE_CUSTOM,
    SIGNAL_CUSTOM_UPDATED,
    SOURCE_BOTH,
    STORAGE_VERSION,
    WORD_LISTS,
)
from .words import CustomWordStore


def entry_config(entry: ConfigEntry) -> dict[str, Any]:
    """Settings for an entry: options override the original data."""
    return {**entry.data, **entry.options}


class WordFeed:
    """Shuffled, non-repeating word rotation that advances at midnight."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        builtin: dict[str, list[dict[str, Any]]],
        custom: CustomWordStore,
    ) -> None:
        """Initialize."""
        self.hass = hass
        self.entry = entry
        self._builtin = builtin
        self._custom = custom
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, FEED_STORAGE_KEY.format(entry.entry_id)
        )
        self._pool: dict[str, dict[str, Any]] = {}
        self._order: list[str] = []
        self._position = 0
        self._date: str | None = None
        self._listeners: list[CALLBACK_TYPE] = []
        self._unsubs: list[CALLBACK_TYPE] = []
        self._unsub_midnight: CALLBACK_TYPE | None = None

    # ----- settings -------------------------------------------------------

    @property
    def mode(self) -> str:
        """Adult, kids or custom."""
        return entry_config(self.entry).get(CONF_MODE, MODE_ADULT)

    def _custom_lists(self) -> list[str]:
        cfg = entry_config(self.entry)
        if self.mode == MODE_CUSTOM:
            source = cfg.get(CONF_CUSTOM_SOURCE, SOURCE_BOTH)
            return list(WORD_LISTS) if source == SOURCE_BOTH else [source]
        return [self.mode] if cfg.get(CONF_INCLUDE_CUSTOM, True) else []

    # ----- public state ---------------------------------------------------

    @property
    def current(self) -> dict[str, Any] | None:
        """The current word, or None if there are no words."""
        key = self._current_key()
        return self._pool.get(key) if key else None

    @property
    def position(self) -> int:
        """1-based number of the current word in this cycle."""
        return self._position + 1 if self._order else 0

    @property
    def count(self) -> int:
        """Number of words in the rotation."""
        return len(self._order)

    @property
    def date(self) -> str | None:
        """The date (ISO) the current word belongs to."""
        return self._date

    @callback
    def async_add_listener(self, update: CALLBACK_TYPE) -> Callable[[], None]:
        """Listen for word changes."""
        self._listeners.append(update)
        return lambda: self._listeners.remove(update)

    # ----- lifecycle ------------------------------------------------------

    async def async_start(self) -> None:
        """Load saved state, catch up on missed days and schedule midnight."""
        data = await self._store.async_load() or {}
        self._order = [k for k in data.get("order", []) if isinstance(k, str)]
        self._position = int(data.get("position", 0))
        self._date = data.get("date")
        self._pool = self._build_pool()
        self._reconcile()

        today = self._today()
        if self._date is not None and self._date != today:
            self._step(1)
        self._date = today
        await self._async_save()

        self._unsubs.append(
            async_dispatcher_connect(
                self.hass, SIGNAL_CUSTOM_UPDATED, self._handle_custom_updated
            )
        )
        self._schedule_midnight()

    @callback
    def async_stop(self) -> None:
        """Stop timers and listeners."""
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        if self._unsub_midnight:
            self._unsub_midnight()
            self._unsub_midnight = None

    @staticmethod
    async def async_remove_storage(hass: HomeAssistant, entry_id: str) -> None:
        """Delete saved state for a removed entry."""
        await Store(hass, STORAGE_VERSION, FEED_STORAGE_KEY.format(entry_id)).async_remove()

    # ----- actions --------------------------------------------------------

    async def async_next(self) -> None:
        """Skip to the next word."""
        self._step(1)
        await self._async_changed()

    async def async_previous(self) -> None:
        """Go back to the previous word."""
        self._step(-1)
        await self._async_changed()

    # ----- internals ------------------------------------------------------

    @staticmethod
    def _today() -> str:
        return dt_util.now().date().isoformat()

    def _current_key(self) -> str | None:
        if 0 <= self._position < len(self._order):
            return self._order[self._position]
        return None

    def _build_pool(self) -> dict[str, dict[str, Any]]:
        pool: dict[str, dict[str, Any]] = {}
        if self.mode != MODE_CUSTOM:
            for word in self._builtin.get(self.mode, []):
                pool[f"b:{self.mode}:{word[F_SPANISH]}"] = {
                    **word,
                    "source": "built-in",
                    ATTR_WORD_LIST: self.mode,
                }
        for list_name in self._custom_lists():
            for word in self._custom.words[list_name]:
                pool[f"c:{list_name}:{word[F_ID]}"] = {
                    **word,
                    "source": "custom",
                    ATTR_WORD_LIST: list_name,
                }
        return pool

    def _reconcile(self) -> None:
        """Fit the saved order to the current pool, keeping the current word."""
        current = self._current_key()
        kept_before = sum(1 for k in self._order[: self._position] if k in self._pool)
        order: list[str] = []
        seen: set[str] = set()
        for key in self._order:
            if key in self._pool and key not in seen:
                order.append(key)
                seen.add(key)

        if current in seen:
            position = order.index(current)
        else:
            position = kept_before if kept_before < len(order) else 0

        new = [k for k in self._pool if k not in seen]
        random.shuffle(new)
        if not order:
            order, position = new, 0
        else:
            # New words go somewhere later in this cycle, so they show up soon.
            for key in new:
                order.insert(random.randint(position + 1, len(order)), key)

        self._order, self._position = order, position

    def _step(self, step: int) -> None:
        if not self._order:
            self._position = 0
            return
        last = self._current_key()
        self._position += step
        if self._position >= len(self._order):
            # Finished the cycle: reshuffle, never repeating the last word.
            order = list(self._pool)
            random.shuffle(order)
            if len(order) > 1 and order[0] == last:
                order[0], order[1] = order[1], order[0]
            self._order, self._position = order, 0
        elif self._position < 0:
            self._position = len(self._order) - 1

    def _schedule_midnight(self) -> None:
        tomorrow = dt_util.now().date() + timedelta(days=1)
        self._unsub_midnight = async_track_point_in_time(
            self.hass, self._handle_midnight, dt_util.start_of_local_day(tomorrow)
        )

    async def _handle_midnight(self, _now: datetime) -> None:
        self._unsub_midnight = None
        today = self._today()
        if self._date != today:
            self._step(1)
            self._date = today
            await self._async_changed()
        self._schedule_midnight()

    @callback
    def _handle_custom_updated(self) -> None:
        self._pool = self._build_pool()
        self._reconcile()
        self.hass.async_create_task(self._async_changed())

    async def _async_changed(self) -> None:
        await self._async_save()
        for update in list(self._listeners):
            update()

    async def _async_save(self) -> None:
        await self._store.async_save(
            {"order": self._order, "position": self._position, "date": self._date}
        )
