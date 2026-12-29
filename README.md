# Paleoscope

Paleoscope is an open atlas of ancient sites and the catastrophes that shaped their world. A globe follows the last 24,000 years of changing coastlines and ice cover. Each site links what has been observed there to its sources: dates, features, monuments, photographs and cited research claims. Disputed ideas stay visible next to the evidence, each with its own citation. The app runs on the Python standard library and plain JavaScript, with no build step and no account.

![Paleoscope at 12,900 years before present, showing northern European ice cover, exposed continental shelves and Mediterranean sites](docs/screenshots/ice-age.png)

*At 12,900 years before present, global sea level was about 65 metres below today. Teal shows the exposed shelf and pale blue shows modelled ice. The Younger Dryas onset is selected on the planetary timeline.*

## How it works

Paleoscope is built on a few rules. They explain what you will see and how to read it.

- **Observation comes before interpretation.** A site first shows what is there: its features, monuments, dates and photographs. Claims about what those mean are kept apart from them, so you can look before you read an argument.
- **Every claim names its source.** A claim links to the page or paper it came from. Claims written by the researcher also carry a short quote, and are kept only if that quote appears word for word in the source.
- **The app gives no verdicts.** It does not rank, approve or hide claims. Supporting, disputing and alternative readings sit side by side, so an idea most scholars reject appears next to its rebuttal, each with its own citation. Read the source before you rely on a claim.
- **The landscape changes with the date.** The timeline covers the last 24,000 years. As you drag it, the coastlines and ice sheets move with sea level, and five catastrophes sit on it, from meltwater pulse 1A to the Mount Mazama eruption, each with the arguments about its dates, extent, effects and causes.
- **Your own work stays on your machine.** Sites, notes and research you add are private to your browser and checkout until you export them. The public dataset changes only through a reviewed merge.

## How to use it

- **Find a place.** Search by name, country or feature, or pick feature glyphs such as tool marks or megalithic blocks to see where they occur. Set a date and choose **Hide younger sites** to see what already existed then.
- **Explore ancient rivers and lakes.** Turn on **Layers → Ancient rivers & lakes** and choose Mega-Chad, the Sahara overview, Greater Adrar or the Richat Structure. Tap a lake, channel or sample to inspect the evidence.
- **Compare ages.** Open **Chronology** to set the dated phases of several sites against each other and against the sea-level curve.
- **Weigh the arguments.** Open a site's **Claims board** to lay out its claims, link those that support or challenge each other, and check each quote against its source.
- **Follow a catastrophe.** Select an event on the timeline to see its outline, evidence, affected sites and claims.
- **Research and contribute.** Research a site with your own model keys, then export what you found and propose it for the public dataset (see [Research with your own keys](#research-with-your-own-keys) and [Contribute](#contribute)).

The dataset covers about two hundred sites and keeps growing, so the app shows the current counts. The formats are described in [Data files](docs/data.md).

## Run it locally

You need Python 3.11 or later and a modern browser. The offline test suite passes on Python 3.11 and 3.12. No other packages are needed.

```sh
git clone https://github.com/crtvartf/Paleoscope.git paleoscope
cd paleoscope
python3 atlas.py
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). Press Ctrl+C to stop the server. To use another port, run `python3 atlas.py --port 8800` or set `PORT=8800`; the server prints the address it serves. The first launch creates two private SQLite files in the checkout, `paleoscope.sqlite` and `paleoscope.core.sqlite`. Git ignores both. The globe, catalogue, ice and coastline layers work offline. Satellite imagery, close-up elevation tiles and photo previews load from external services. [Security and privacy](SECURITY.md) lists those services and what they can see.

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

The app offers the same research in a panel. Choose **Countries & areas → Areas → Research near map centre**, then **Preview sources**. Model calls start only when you choose **Run research**. Results go to your private local layer in `local/research/`. They appear in the site's claims marked **My research**. See the [research guide](docs/research.md) for details.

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

Third-party material keeps its own terms:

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
