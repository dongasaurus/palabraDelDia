"""Tests for Palabra del Día running inside a real Home Assistant core."""

from __future__ import annotations

from datetime import timedelta
import json
from pathlib import Path

from freezegun.api import FrozenDateTimeFactory
import pytest

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.palabra_del_dia.const import DOMAIN

DATA = Path(__file__).parent.parent / "custom_components" / "palabra_del_dia" / "data"
ROOT = Path(__file__).parent.parent


async def _add(hass: HomeAssistant, title: str, **data) -> tuple[MockConfigEntry, str]:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=title,
        data={"mode": "adult", "include_custom": True, "custom_source": "both", **data},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, entry.entry_id)
    assert entity_id
    return entry, entity_id


async def _next(hass: HomeAssistant, entity_id: str, service: str = "next_word") -> None:
    await hass.services.async_call(DOMAIN, service, {"entity_id": entity_id}, blocking=True)
    await hass.async_block_till_done()


def test_word_lists() -> None:
    """1000 adult and 1000 kids words, complete and clean."""
    for name in ("adult", "kids"):
        words = json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))
        assert len(words) == 1000, name
        assert len({w["spanish"] for w in words}) == 1000, name
        for w in words:
            for field in ("spanish", "english", "example", "example_english"):
                assert w.get(field), (name, w)
            assert w.get("article") in (None, "el", "la", "los", "las")
            if name == "kids":
                assert w.get("emoji"), w


def test_no_em_dashes() -> None:
    """House style: no em dashes anywhere in the project."""
    for path in ROOT.rglob("*"):
        if path.is_file() and path.suffix in {".py", ".json", ".js", ".md", ".yaml"}:
            assert "\u2014" not in path.read_text(encoding="utf-8"), path


async def test_config_flow_kids(hass: HomeAssistant) -> None:
    """The UI flow creates a Kids tile with an automatic name."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"mode": "kids", "include_custom": True, "custom_source": "both"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Palabra del día (Kids)"
    await hass.async_block_till_done()

    state = hass.states.get("sensor.palabra_del_dia_kids")
    assert state is not None
    assert state.attributes["mode"] == "kids"
    assert state.attributes["emoji"]
    assert state.attributes["word_count"] == 1000


async def test_adult_and_kids_side_by_side(hass: HomeAssistant) -> None:
    """Two tiles run independently from their own lists."""
    adult_words = {w["spanish"] for w in json.loads((DATA / "adult.json").read_text("utf-8"))}
    kids_words = {w["spanish"] for w in json.loads((DATA / "kids.json").read_text("utf-8"))}
    _, adult = await _add(hass, "Adults", mode="adult")
    _, kids = await _add(hass, "Kids", mode="kids")

    assert hass.states.get(adult).attributes["spanish"] in adult_words
    assert hass.states.get(kids).attributes["spanish"] in kids_words

    before_kids = hass.states.get(kids).state
    await _next(hass, adult)
    assert hass.states.get(kids).state == before_kids


async def test_next_and_previous(hass: HomeAssistant) -> None:
    """Long-press service moves forward; previous goes back."""
    _, eid = await _add(hass, "Adults")
    first = hass.states.get(eid)
    assert first.attributes["word_number"] == 1
    assert first.state == (
        f"{first.attributes['article']} {first.attributes['spanish']}"
        if first.attributes["article"]
        else first.attributes["spanish"]
    )

    await _next(hass, eid)
    second = hass.states.get(eid)
    assert second.state != first.state
    assert second.attributes["word_number"] == 2

    await _next(hass, eid, "previous_word")
    assert hass.states.get(eid).state == first.state


async def test_full_cycle_has_no_repeats(hass: HomeAssistant) -> None:
    """All 1000 words appear once before any repeats, and cycles join cleanly."""
    _, eid = await _add(hass, "Adults")
    seen = [hass.states.get(eid).attributes["spanish"]]
    for _ in range(999):
        await _next(hass, eid)
        seen.append(hass.states.get(eid).attributes["spanish"])
    assert len(set(seen)) == 1000

    await _next(hass, eid)
    state = hass.states.get(eid)
    assert state.attributes["word_number"] == 1
    assert state.attributes["spanish"] != seen[-1]


async def test_midnight_rotation(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """The word changes by itself at local midnight."""
    noon = dt_util.start_of_local_day(dt_util.now().date()) + timedelta(hours=12)
    freezer.move_to(noon)
    _, eid = await _add(hass, "Adults")
    before = hass.states.get(eid)

    freezer.move_to(noon + timedelta(hours=11, minutes=59))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(eid).state == before.state

    tomorrow = (noon + timedelta(days=1)).date()
    freezer.move_to(dt_util.start_of_local_day(tomorrow) + timedelta(seconds=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    after = hass.states.get(eid)
    assert after.state != before.state
    assert after.attributes["date"] == tomorrow.isoformat()


async def test_restart_keeps_word_and_catches_up(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """A restart keeps today's word; a restart on a later day moves on."""
    entry, eid = await _add(hass, "Adults")
    word = hass.states.get(eid).state

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(eid).state == word

    assert await hass.config_entries.async_unload(entry.entry_id)
    freezer.tick(timedelta(days=2))
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(eid).state != word


async def test_custom_words_shared_lists(hass: HomeAssistant) -> None:
    """Custom words mix into their list and show alone in custom mode."""
    _, adult = await _add(hass, "Adults", mode="adult")
    _, kids = await _add(hass, "Kids", mode="kids")
    _, custom = await _add(hass, "Custom", mode="custom", custom_source="adult")
    _, no_mix = await _add(hass, "Adults plain", mode="adult", include_custom=False)

    state = hass.states.get(custom)
    assert state.state == "unknown"
    assert state.attributes["word_count"] == 0

    await hass.services.async_call(
        DOMAIN,
        "add_word",
        {
            "word_list": "adult",
            "spanish": "playa",
            "article": "la",
            "english": "beach",
            "example": "Vamos a la playa.",
            "example_english": "Let's go to the beach.",
        },
        blocking=True,
    )
    await hass.async_block_till_done()

    state = hass.states.get(custom)
    assert state.state == "la playa"
    assert state.attributes["english"] == "beach"
    assert state.attributes["source"] == "custom"
    assert hass.states.get(adult).attributes["word_count"] == 1001
    assert hass.states.get(kids).attributes["word_count"] == 1000
    assert hass.states.get(no_mix).attributes["word_count"] == 1000

    # Re-adding the same word replaces it (edit).
    await hass.services.async_call(
        DOMAIN, "add_word", {"word_list": "adult", "spanish": "playa", "english": "the beach"}, blocking=True
    )
    await hass.async_block_till_done()
    assert hass.states.get(custom).attributes["english"] == "the beach"
    assert hass.states.get(adult).attributes["word_count"] == 1001

    await hass.services.async_call(
        DOMAIN, "remove_word", {"word_list": "adult", "spanish": "playa"}, blocking=True
    )
    await hass.async_block_till_done()
    assert hass.states.get(custom).state == "unknown"
    assert hass.states.get(adult).attributes["word_count"] == 1000

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "remove_word", {"word_list": "adult", "spanish": "nada"}, blocking=True
        )


async def test_options_flow(hass: HomeAssistant) -> None:
    """Add, bulk add, remove custom words and change the word list from the UI."""
    entry, eid = await _add(hass, "Mine", mode="custom", custom_source="both")

    async def open_menu(step: str):
        result = await hass.config_entries.options.async_init(entry.entry_id)
        assert result["type"] is FlowResultType.MENU
        return await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": step})

    # Remove with nothing there aborts nicely.
    result = await open_menu("remove_words")
    assert result["type"] is FlowResultType.ABORT

    # Single word, kids list, with emoji.
    result = await open_menu("add_word")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"word_list": "kids", "article": "el", "spanish": "dinosaurio", "english": "dinosaur", "emoji": "🦖"},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    state = hass.states.get(eid)
    assert state.state == "el dinosaurio"
    assert state.attributes["emoji"] == "🦖"

    # Bulk add: a bad line is reported, then a good paste works.
    result = await open_menu("bulk_add")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"word_list": "adult", "words": "la playa = beach\nno equals sign"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "bad_lines"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"word_list": "adult", "words": "la playa = beach\n\nviajar = to travel"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert hass.states.get(eid).attributes["word_count"] == 3

    # Remove two words.
    result = await open_menu("remove_words")
    assert result["type"] is FlowResultType.FORM
    options = result["data_schema"].schema["words"].config["options"]
    labels = {o["label"]: o["value"] for o in options}
    assert "[Adults] la playa = beach" in labels
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"words": [labels["[Adults] la playa = beach"], labels["[Kids] el dinosaurio = dinosaur"]]},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    state = hass.states.get(eid)
    assert state.attributes["word_count"] == 1
    assert state.state == "viajar"

    # Switch this tile to Kids mode.
    result = await open_menu("settings")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"mode": "kids", "include_custom": True, "custom_source": "both"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    state = hass.states.get(eid)
    assert state.attributes["mode"] == "kids"
    assert state.attributes["word_count"] == 1000


async def test_remove_entry_keeps_custom_words(hass: HomeAssistant) -> None:
    """Deleting a tile keeps the shared custom words for the others."""
    entry, _ = await _add(hass, "Custom A", mode="custom")
    await hass.services.async_call(
        DOMAIN, "add_word", {"word_list": "kids", "spanish": "gracias", "english": "thanks"}, blocking=True
    )
    await hass.async_block_till_done()
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()

    _, eid = await _add(hass, "Custom B", mode="custom", custom_source="kids")
    assert hass.states.get(eid).state == "gracias"


async def test_card_is_registered(hass: HomeAssistant) -> None:
    """The card JS is served and added to every dashboard automatically."""
    from unittest.mock import AsyncMock, MagicMock  # noqa: PLC0415

    from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL, UrlManager  # noqa: PLC0415

    hass.data[DATA_EXTRA_MODULE_URL] = UrlManager(lambda *_: None, [])
    hass.http = MagicMock(async_register_static_paths=AsyncMock())

    await _add(hass, "Adults")

    (paths,) = hass.http.async_register_static_paths.call_args.args
    assert paths[0].url_path == "/palabra_del_dia_static"
    assert Path(paths[0].path, "palabra-del-dia-card.js").is_file()
    assert any("palabra-del-dia-card.js?v=" in u for u in hass.data[DATA_EXTRA_MODULE_URL].urls)


def test_brand_icons() -> None:
    """The integration ships its own square PNG icon (Home Assistant 2026.3+)."""
    import struct  # noqa: PLC0415

    brand = ROOT / "custom_components" / "palabra_del_dia" / "brand"
    for name, size in (("icon.png", 256), ("icon@2x.png", 512)):
        head = (brand / name).read_bytes()[:24]
        assert head[:8] == b"\x89PNG\r\n\x1a\n", name
        assert struct.unpack(">II", head[16:24]) == (size, size), name


def test_cyberpunk_tokens_contrast() -> None:
    """Subtle Cyberpunk text is readable and accents reach 3:1, in dark and light."""
    import re  # noqa: PLC0415

    card = (ROOT / "custom_components" / "palabra_del_dia" / "frontend" / "palabra-del-dia-card.js").read_text(
        encoding="utf-8"
    )
    block = card[card.index("const CYBERPUNK = {") :]
    block = block[: block.index("\n};")]

    def luminance(hex_colour: str) -> float:
        channels = [int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]

    def contrast(a: str, b: str) -> float:
        hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
        return (hi + 0.05) / (lo + 0.05)

    for scheme in ("dark", "light"):
        body = re.search(rf"{scheme}: \{{([^}}]*)\}}", block).group(1)
        palette = dict(re.findall(r"(\w+): \"(#[0-9a-fA-F]{6})\"", body))
        tile = palette["tile"]
        for name in ("text", "muted"):
            assert contrast(palette[name], tile) >= 4.5, (scheme, name)
        for name in ("cyan", "pink", "orange", "blue", "green", "red"):
            assert contrast(palette[name], tile) >= 3, (scheme, name)
    # Fonts are served by the integration, never from the internet.
    assert "googleapis" not in card
    assert "gstatic" not in card
    assert 'FONT_BASE = "/palabra_del_dia_static/fonts/"' in card


def test_bundled_fonts_exist_with_licences() -> None:
    """Every font file the card references is shipped, with its OFL licence."""
    import re  # noqa: PLC0415

    frontend = ROOT / "custom_components" / "palabra_del_dia" / "frontend"
    card = (frontend / "palabra-del-dia-card.js").read_text(encoding="utf-8")
    files = set(re.findall(r'"([\w-]+\.woff2)"', card))
    assert len(files) >= 7
    for name in files:
        path = frontend / "fonts" / name
        assert path.read_bytes()[:4] == b"wOF2", name
        key = name.rsplit("-", 1)[0].split("-")[0]
        assert (frontend / "fonts" / "licenses" / f"{key}-OFL.txt").is_file(), key
    shipped = {p.name for p in (frontend / "fonts").glob("*.woff2")}
    assert shipped == files, "unused or missing font files"


def test_version_numbers_match() -> None:
    """manifest.json, const.py and the card all carry the same version."""
    import re  # noqa: PLC0415

    from custom_components.palabra_del_dia.const import VERSION  # noqa: PLC0415

    base = ROOT / "custom_components" / "palabra_del_dia"
    manifest = json.loads((base / "manifest.json").read_text(encoding="utf-8"))
    card = (base / "frontend" / "palabra-del-dia-card.js").read_text(encoding="utf-8")
    card_version = re.search(r'CARD_VERSION = "([^"]+)"', card).group(1)
    assert manifest["version"] == VERSION == card_version
    assert re.fullmatch(r"\d+\.\d+\.\d+", VERSION)
