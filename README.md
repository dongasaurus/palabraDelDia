# Palabra del Día

A Spanish word of the day for Home Assistant. Big Spanish word, smaller English translation underneath, on a normal dashboard tile you can add, move and resize.

- **Adults**: 1000 everyday words and phrases (Latin American Spanish)
- **Kids**: 1000 words for children, with emoji
- **Custom words only**: just the words you add yourself
- Add your own words to the Adults list, the Kids list, or both
- Run as many tiles as you like, e.g. one Adults and one Kids side by side
- **Long press** the tile for the next word. **Tap** for details
- New word automatically every night at midnight, no repeats until every word has been shown
- Optional extras, switched on or off per tile: example sentence, el / la, emoji, title, list badge
- Pick a font, text size and bold on or off per tile
- Optional **Subtle Cyberpunk** tile theme: angled corners, quiet dark tiles, one small neon accent

## Install

### HACS (recommended)

1. HACS > three dots menu > **Custom repositories**
2. Add `https://github.com/dongasaurus/palabradeldia`, type **Integration**
3. Install **Palabra del Día**, then restart Home Assistant

### Manual

Copy `custom_components/palabra_del_dia` into your Home Assistant `config/custom_components/` folder and restart.

The dashboard card is loaded automatically. No resource setup needed.

## Set up a word feed

1. **Settings > Devices & services > Add integration > Palabra del Día**
2. Pick a word list: **Adults**, **Kids** or **Custom words only**
3. Want a second tile? Add the integration again and pick another list

Each feed creates a sensor, e.g. `sensor.palabra_del_dia_adults`, `sensor.palabra_del_dia_kids`.

## Add the tile to a dashboard

Edit dashboard > **Add card** > search **Palabra del Día**. Pick the feed and flip the switches you want.

YAML version:

```yaml
type: custom:palabra-del-dia-card
entity: sensor.palabra_del_dia_kids
design: default       # or cyberpunk, see Tile theme below
font: andika          # see Fonts below
font_size: 100        # text size in %, 70 to 200
bold: true            # bold Spanish word
show_title: true      # "Palabra del día" title, top left
show_badge: true      # Adultos / Niños / Mis palabras badge, top right
show_article: true    # el / la before nouns
show_example: true    # example sentence + translation
show_emoji: true      # emoji (Kids words and any custom words with one)
```

## Tile theme

Pick **Tile theme** in the card settings (`design:` in YAML).

| `design:` | Look |
| --- | --- |
| `default` | Follows your Home Assistant theme |
| `cyberpunk` | **Subtle Cyberpunk**: quiet tiles with two corners cut at 45 degrees, the Chakra Petch font and one small cyan accent |

Subtle Cyberpunk switches between dark and light with Home Assistant's dark mode. Its font is bundled, so nothing loads from the internet. If you pick a font as well, your font is used.

## Fonts

Choose a font for each tile in the card settings. Bundled fonts work offline and nothing is loaded from the internet.

| `font:` | Style |
| --- | --- |
| `default` | Your Home Assistant theme font |
| `lexend` | Lexend, designed to be easy to read |
| `atkinson` | Atkinson Hyperlegible, extra clear letters |
| `andika` | Andika, made for people learning to read (great for Kids) |
| `nunito` | Nunito, soft and rounded |
| `fredoka` | Fredoka, playful |
| `lora` | Lora, elegant serif |
| `patrick_hand` | Patrick Hand, handwritten |
| `serif` | Your device's serif font |
| `mono` | Your device's monospace font |

Or type the name of any font installed on your devices, e.g. `font: Comic Sans MS`. If a device does not have it, the theme font is used.

## Text size and bold

- **Text size**: a slider from 70% to 200% (100% is normal). It scales all the words on the card evenly. If big text gets cut off, make the tile taller.
- **Long words** shrink to fit the tile instead of splitting across two lines. Only in very narrow tiles (3 or 4 columns wide) can a very long word still be split.
- **Bold word**: turn the bold Spanish word on or off.

## Using the tile

| Action | What it does |
| --- | --- |
| Long press (hold half a second) | Next word, synced to every screen |
| Tap | Details |
| Keyboard: Right arrow | Next word |

## Custom words

There are two shared custom lists: **Adults** and **Kids**. Every tile uses them:

- **Adults** / **Kids** tiles mix in the matching custom list (turn off with *Mix in my custom words*)
- **Custom words only** tiles show the Adults custom list, the Kids custom list, or both

To manage them: **Settings > Devices & services > Palabra del Día > Configure** on any feed.

- **Add a custom word**: Spanish, English, optional el / la, example sentence and emoji
- **Add several custom words**: paste one per line, `Spanish = English`

  ```
  la playa = beach
  el desayuno = breakfast
  viajar = to travel
  ```

- **Remove custom words**: tick and delete
- **Fix a translation**: add the same Spanish word again and it is replaced

## Actions (for automations and scripts)

| Action | Use |
| --- | --- |
| `palabra_del_dia.next_word` | Next word for a feed |
| `palabra_del_dia.previous_word` | Go back one word |
| `palabra_del_dia.add_word` | Add a custom word |
| `palabra_del_dia.remove_word` | Remove a custom word |

Example: send the word to your phone every morning.

```yaml
automation:
  - alias: Palabra del día notification
    triggers:
      - trigger: time
        at: "07:30:00"
    actions:
      - action: notify.mobile_app_your_phone
        data:
          title: "Palabra del día: {{ states('sensor.palabra_del_dia_adults') }}"
          message: >
            {{ state_attr('sensor.palabra_del_dia_adults', 'english') }}.
            {{ state_attr('sensor.palabra_del_dia_adults', 'example') }}
```

## Sensor attributes

`spanish`, `article`, `english`, `example`, `example_english`, `emoji`, `source` (built-in / custom), `word_list`, `mode`, `word_number`, `word_count`, `date`.

## Credits

Bundled fonts are from Google Fonts under the SIL Open Font License. Licences are in `custom_components/palabra_del_dia/frontend/fonts/licenses/`.

## Development

```bash
pip install -r requirements_test.txt
pytest
```

### Releasing

1. Bump the version in `manifest.json`, `const.py` and `frontend/palabra-del-dia-card.js` (a test checks they match)
2. Merge to `main`

A GitHub Action runs the tests and publishes release `vX.Y.Z`, which HACS then offers as an update.
