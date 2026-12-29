# Paleoscope

Paleoscope is an open, interactive atlas of ancient sites and changing landscapes. Move through **24,000 years** of coastlines and ice cover, trace former rivers and lakes, and compare the dates of archaeological sites with the evidence behind them.

The public beta includes **442 sites**, **6,130 sourced research claims** and **five events** on the Earth timeline. You can explore the atlas without an account or API keys.

[Run locally](#run-it-locally) · [Explore ancient waters](#explore-ancient-waters) · [Atlas guide](docs/atlas.md) · [Host the beta](docs/hosting.md) · [Contribute](#contribute)

![Younger Dryas onset on the timeline, with the exposed North Sea shelf and ice over Scandinavia](docs/screenshots/ice-age.png)

*At 12,900 BP, the atlas estimates global sea level at about 65 metres below today. Teal marks exposed shelf and pale blue shows modelled ice cover. The Earth timeline counts years before 1950.*

## Run it locally

Use Python 3.11 or later and a modern browser. The app runs on the Python standard library and plain JavaScript with no build step.

```sh
git clone https://github.com/crtvartf/Paleoscope.git paleoscope
cd paleoscope
python3 atlas.py
```

Open [the atlas](http://127.0.0.1:8765) or jump straight to [the Nile at 4,500 BP](http://127.0.0.1:8765/#bp=4500&rivers=1&river=ahramat) or [Greater Adrar at 8,800 BP](http://127.0.0.1:8765/#bp=8800&rivers=1&river=adrar&markers=0&blend=42). These links use the local server. Press Ctrl+C to stop it. To change the port, run `python3 atlas.py --port 8800` or set `PORT=8800`.

The first launch creates two private SQLite files in the checkout, `paleoscope.sqlite` and `paleoscope.core.sqlite`. Git ignores both. The globe, catalogue, coastlines, ice and ancient waterways work offline. Satellite imagery, detailed elevation tiles and photo previews load from [external services](SECURITY.md#external-requests).

To build the static beta, run `python3 -m paleoscope.publish local/public` with a new output directory. The [hosting guide](docs/hosting.md) explains how to serve the static website and what stays private.

## Explore ancient waters

Open **Layers → Ancient rivers & lakes** and choose **Sahara overview**. At 7,500 BP, look south of the Sahara for the two connected basins of Lake Mega-Chad. Move the timeline towards today to see which dated samples still overlap the selected year.

![Sahara at 7,500 BP with Lake Mega-Chad, Lake Timbuktu, the Nile and river networks across North Africa](docs/screenshots/sahara.png)

Solid lines follow mapped reaches. Dashes show inferred courses, including paths modelled from present terrain. Turquoise marks a broad date range, grey keeps undated or out-of-period features visible, and blue shows modern rivers. Lake shading represents a possible high-water extent. Tap a line, lake or sample to inspect its sources.

| Choose a view | What to look for |
| --- | --- |
| **Ahramat** · 4,500 BP | Follow the former Nile branch past the pyramid fields. Look for gaps between mapped reaches. |
| **Greater Adrar** · try 8,800 BP | Compare lake deposits at El Beyed, Ouadane and Tassarat. Their dates overlap, but whether the valleys carried water at the same time remains open. |
| **Richat Structure** | Zoom into the rings to see smaller gullies. Tap the squares to examine the wadis and salt flats. |
| **Mega-Chad** · 7,500 BP | Trace the connection between the Chad and Bodélé basins. Compare the reconstructed shoreline with the modern satellite image. |

The layer includes five lake reconstructions and 1,209 dated observations at 462 locations. The [river and lake guide](docs/rivers.md) explains how the paths, lake footprints and age ranges were derived.

## How to use it

- **Find a site.** Search by name, country or evidence. Open **Features** to combine glyphs such as obelisks, submerged sites and megalithic blocks. Choose **Match all** to require every selection.
- **Compare ages.** Open Giza, choose **Chronology** and add Saqqara. Bars mark periods and diamonds mark single date estimates. Today stays at the right edge as you widen the scale. [See the comparison](docs/screenshots/giza.png).
- **Check a claim.** Open a site’s **Claims board** to compare observations and interpretations. Connect claims that support or challenge each other, then follow the citations to the original sources.
- **Follow an event.** Select an icon on the Earth timeline to explore its evidence, affected sites and competing explanations.
- **Explore Doggerland.** Choose **Countries & areas → Areas → Doggerland** to inspect [surveyed channels and sediment cores](docs/doggerland.md) beneath the North Sea.

## How it works

The site catalogue separates recorded observations from interpretations. Every research claim cites a source. The automated researcher also checks that a quoted passage appears in the source text. The atlas presents competing readings together so you can assess them yourself. See [Data files](docs/data.md) for the formats and date conventions.

Personal sites, notes and boards live in your browser. **Private workspace → Save backup** downloads an encrypted copy. Back up before clearing browser data or switching devices. [Sharing a view](docs/atlas.md#sharing-and-backups) includes the map position, date and public selections while keeping notes and files private.

## Research with your own keys

Research is optional and uses paid model APIs with your own keys. The researcher reads Wikipedia and OpenAlex and asks a model for claims. It keeps a claim only if its quote occurs verbatim in the source. Put your keys in a `.env` file in the checkout root. Git ignores this file. Make it readable only by you (`chmod 600 .env`).

```dotenv
VENICE_API_KEY=
OPENROUTER_API_KEY=
TAVILY_API_KEY=
OPENALEX_API_KEY=
SEMANTIC_SCHOLAR_API_KEY=
CORE_API_KEY=
```

Venice extracts the claims. OpenRouter inspects site photographs. You can skip that step with `--no-vision`. Tavily web search is optional. OpenAlex works without a key, but without one it allows only a few sites' paper searches a day. A free OpenAlex key raises that limit. When its daily allowance runs out, the paper search falls back to Europe PMC, Crossref and arXiv, which need no key, and to Semantic Scholar and CORE if you add their free keys. Variables set in your shell take precedence over the file.

Every command is a dry run until you add `--send`. A dry run lists the sources it would read and the number of model calls it plans. It makes no paid calls.

```sh
python3 -m paleoscope.explore "Göbekli Tepe"            # dry run
python3 -m paleoscope.explore "Göbekli Tepe" --send     # research and write local/research/gobekli-tepe.json
python3 -m paleoscope.explore --event "Younger Dryas" --topic impact   # a catastrophe, argued from every side
```

The local app offers the same research in a panel. Choose **Countries & areas → Areas → Research near map centre**, then **Preview sources**. Model calls start only when you choose **Run research**. Results go to your private local layer in `local/research/`. They appear in the site's claims marked **My research**. See the [research guide](docs/research.md) for details.

## Contribute

1. Research a site with `explore` or the app, or add personal sites and claims in the browser.
2. Open **Private workspace → Export my research**. The app downloads a plain JSON file in the `paleoscope-research/1` format.
3. In your fork, run `python3 -m paleoscope.dataset merge FILE`. The command adds the new claims to `data/research/` and updates `public-seeds.json`. If any part of the file is invalid, it writes nothing. Open a pull request with the resulting diff.

[CONTRIBUTING.md](CONTRIBUTING.md) explains the claim rules, the data files and the tests.

## Licence

Copyright (C) 2026 Paleoscope contributors.

- **Code** is licensed under the GNU Affero General Public License, version 3. See [LICENSE](LICENSE).
- **Data** in `data/` is licensed under CC BY-SA 4.0. This includes the research dataset in `data/research/` and the events in `data/events.json`. See [LICENSE-DATA](LICENSE-DATA).
- **Quotes.** The verbatim quotes inside research claims are short quotations cited from their sources so that readers can check each claim. They are not covered by CC BY-SA 4.0. Their copyright stays with their authors.

Each third-party source retains its own terms.

| Material | Files | Terms |
| --- | --- | --- |
| [p3k14c](https://www.p3k14c.org/download/) radiocarbon dates, Bird et al. 2022 | `data/samples.psv`, `data/density.json` | CC0 1.0 |
| [Sahara and Nile sources](docs/rivers.md) including Ghoneim et al., Paillou, Lézine et al. and Natural Earth | `web/assets/rivers.json` | Figure adaptations CC BY 4.0, NOAA observations, public-domain Natural Earth, GeoNames CC BY 4.0 and Copernicus GLO-30 and GLO-90 derivatives |
| [Unpath’d Waters](https://doi.org/10.5284/1126107) Doggerland survey layer, University of Bradford | `data/doggerland.json` | CC BY 4.0 |
| [Wikidata](https://www.wikidata.org/wiki/Wikidata:Licensing) identifiers and coordinates | `data/gazetteer.psv` | CC0 1.0 |
| Cormorant Garamond, Inter, IBM Plex Mono and Space Grotesk fonts | `web/assets/` | SIL Open Font License 1.1, see `web/assets/OFL-*.txt` |
| Wikimedia Commons photographs | linked from `data/media.psv` and `data/research/` | Each photo keeps the licence and author in its own credit |

The map layers use Natural Earth, NOAA ETOPO1 and [ETOPO 2022](https://doi.org/10.25921/fd45-gt74), GEBCO_2026, the PaleoMIST ice and relative sea-level reconstruction (CC BY 4.0) and the Spratt–Lisiecki sea-level stack. Satellite imagery comes from EOX and elevation tiles from Mapzen on AWS when you zoom in. See the [landscape sources](docs/atlas.md#glaciers-and-past-coastlines) and the [terrain credits](web/assets/terrain-credits.txt). Credits for the screenshots are in [Using the atlas](docs/atlas.md#screenshot-credits).

## Documentation

| Guide | What it covers |
| --- | --- |
| [Using the atlas](docs/atlas.md) | Map controls, sites, claims board, chronology, catastrophes, sharing and backups |
| [Research](docs/research.md) | `explore` for sites and catastrophes, the local layer, export and merge, video study |
| [Data files](docs/data.md) | The dataset and event formats, catalogue files, map assets and their provenance |
| [Ancient rivers and lakes](docs/rivers.md) | Sahara and Nile reconstructions, age windows and sample sources |
| [Doggerland survey layer](docs/doggerland.md) | The North Sea survey overlay, its credit and how to rebuild it |
| [Hosting](docs/hosting.md) | Building the static website and serving it from any static host |
| [Contributing](CONTRIBUTING.md) | Adding sites and claims, claim rules, tests and browser checks |
| [Security and privacy](SECURITY.md) | What stays private, external requests and keys |
