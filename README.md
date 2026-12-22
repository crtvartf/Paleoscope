# Paleoscope

Explore megalithic and prehistoric sites on a globe that follows the last 24,000 years of changing coastlines and ice cover. The public catalogue contains **200 sites** and **977 radiocarbon measurements**. Each site connects observations with their sources, competing dates and places you can explore in detail.

![Paleoscope at 21,000 years before present, showing northern European ice cover, exposed continental shelves and Mediterranean sites](docs/screenshots/ice-age.png)

*At 21,000 years before present, the timeline puts global sea level about 120 metres below today. Teal shows the exposed shelf and pale blue shows modeled ice. Site markers stay visible across time unless you select Hide younger sites.*

## Run locally

Use Python 3.10 or later and a modern browser. From the repository root, run

```sh
python3 atlas.py
```

Open [127.0.0.1:8765](http://127.0.0.1:8765) and stop the server with Ctrl+C. The first launch builds a private SQLite atlas and a separate database for reviewed imports. The globe, catalogue, ice and shoreline layers work offline with the Python standard library. No API key or frontend build is required.

Satellite imagery, close-up elevation tiles and some photo previews use external services. Install Pillow if you add local images. Keep the server on loopback and read [Security and privacy](SECURITY.md) before importing private material.

## Explore the atlas

**Follow a vanished coastline.** Move the timeline to 21,000 years ago and look between Britain and continental Europe. Scrub toward today to see the North Sea return. The map uses modern depths and a global sea-level curve. Local shorelines can differ substantially.

**Explore Doggerland.** Choose **Countries & areas → Areas → Doggerland** to locate the North Sea survey. Select a channel or core to inspect the evidence. The shoreline changes with the date. The [survey overlay](docs/doggerland.md) spans several periods.

**Open a site.** Choose Egypt, then Giza. Click the date to compare evidence, open a glyph to inspect its citations or use **Monuments → Show all 7 on map** to find individual pyramids, temples and the Osiris Shaft. **Finds** links to 3D scans. **Notebook** keeps personal notes and sources in your browser.

![Egypt in satellite view with Giza selected and its photographs, evidence glyphs, date and site tabs open](docs/screenshots/giza.png)

**Study a video.** Open **Hawara → Sources & media → Videos → Study video**, or paste a YouTube link into **+ Add source**. Online study requires public, embeddable footage. For other sources use a permitted local video or supply your own screenshot. Search the transcript, mark a moment with **M** or a shot with **I** and **O**, then save observations to [My moments](docs/research.md#video-study). Your stills appear in teal alongside the gold catalogue stills. Revisit the footage from the site's claims board.

**Compare site histories.** Open Yumuktepe and choose [Chronology](docs/atlas.md#comparing-ages). Search for another site to compare its dates with the two recorded phases at Yumuktepe. Bars show periods and diamonds show single estimates. Drag the date slider past either edge to keep moving through time. Choose **Fit** to frame the compared sites again. Open the [Claims board](docs/atlas.md#claims-board) to drag claims onto the canvas, attach sources, write notes and connect competing interpretations. Keyboard users can focus a claim and press Enter. Open **Sources** to check its status and original passage.

**Search by observation.** Open **Features** and select several glyphs. Try **Notable chemicals** and **Human remains**. Switch from **Match any** to **Match all** to narrow the results, then open **Sources** to compare citations.

![The feature picker with colored glyphs for objects, human activity and water, and two features selected](docs/screenshots/glyphs.png)

**Add a personal site.** Choose **+ Add site**, pick a point or enter coordinates, and record an observation and HTTPS citation. Dates and features are optional. [Personal sites](docs/atlas.md#personal-sites) stay in the current browser.

**Explore Türkiye.** Search for `Turkey` or `Türkiye` to see 48 sites, including the [20 researched additions](docs/turkiye-research.md#site-by-site-review). Select a glyph to read the cited observation.

**Review site research.** Select a site and open **Claims board**. The local edition includes drafts with sources and a **Needs review** filter. To start research, open **Countries & areas → Areas → Research near map centre** and choose a site or area. Preview sources before starting paid research. Set `VENICE_API_KEY` and `OPENROUTER_API_KEY` in a private `.env` in this directory. DeepSeek on Venice proposes observations and testable hypotheses. Gemini Decision 2 on OpenRouter checks the site and evidence before human review. The [research guide](docs/research.md) covers free previews, passage-level review, credits and short video analysis.

**Correct a video moment.** In Video study, open Moments and choose **Replace screenshot** to supply a new image while keeping the note and time. A matching local video gives the most precise capture. Online frames can be approximate.

**Enrich the local atlas.** The [private shortlist worker](docs/research.md#private-shortlist-worker) uses Venice for 16 sites and areas. It checks excerpts and assembles local records for the map, chronology, feature glyphs, monuments and photo galleries. Curiosity v3 adds deterministic-first extraction, bounded discovery loops, optional Tavily leads and a 25% independent-voice quota while keeping scholarly and institutional sources primary. Promoted results use `local/ai/flagship/<site>.v3.result` and do not overwrite the v1 cache. These records are provisional. A fresh checkout contains the public catalogue and the worker code. Research packets and private annotations stay on the original device.

## Guides

| Guide | What it covers |
| --- | --- |
| [Using the atlas](docs/atlas.md) | Map controls, countries, date ranges, disputed proposals and landscape uncertainty |
| [Catalogue and map assets](docs/data.md) | Seed records, data provenance, credits and optional rebuilds |
| [Site research handoff](docs/site-intake.md) | Required fields, evidence checks and the six-country expansion |
| [Dataset downloads](docs/downloads.md) | Transfer sizes, storage limits and integration priorities |
| [Research and sources](docs/research.md) | Paper discovery, Venice and OpenRouter, claim review, source libraries and video references |
| [Türkiye research comparison](docs/turkiye-research.md) | 20 new sites, source-by-source comparisons, costs and failures of the live research agent |

## Verification

Run the offline suite with `python3 -m unittest`. The optional browser checks use a running preview, Pillow, Playwright for Python and a Chromium-based browser. Set `PALEOSCOPE_BROWSER` to the browser executable if it differs from `/usr/bin/brave-browser`. The checks default to the local preview above. Set `PALEOSCOPE_URL` to test another local instance. They expect the public 200-site catalogue from a clean checkout. Local research records add sites and change counts. Some tests require network access for tiles and photographs.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install Pillow playwright
for check in checks/check_*.py; do python "$check" || break; done
```

## Credits

The maps use Natural Earth, NOAA ETOPO1, PaleoMIST and the Spratt–Lisiecki sea-level stack. See the [landscape sources](docs/atlas.md#glaciers-and-past-coastlines) and [terrain credits](web/assets/terrain-credits.txt).

The Giza screenshot shows clipped [EOxCloudless imagery](https://cloudless.eox.at/) by EOX IT Services GmbH with modified Copernicus Sentinel data from 2016 ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). The cropped gallery previews show [the pyramids by KennyOMG](https://commons.wikimedia.org/wiki/File:Pyramids_of_the_Giza_Necropolis.jpg) ([CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)) and public-domain photographs by [Auguste Léon](https://commons.wikimedia.org/wiki/File:Egypt%2C_Giza.jpg) and [Maison Bonfils](https://commons.wikimedia.org/wiki/File:Sphinx_partially_excavated2.jpg). Font licenses are included in [web/assets](web/assets/).

## Share and transfer research

Open a catalogue site and use the share icon beside its bookmark to copy a view with the current camera, date, layers, filters, selected catalogue site and chronology comparisons. Anyone with the link can see the included map position. Sharing is unavailable for personal sites. Shared links exclude search text, notes, boards and files. A loopback link requires a running local preview. To reopen a research-only site, the recipient also needs that record in their local catalogue. The link carries its name and map position, without its research files.

Open **Private workspace** in the top right and choose **Save backup** to download an encrypted `.paleo` file. Keep its passphrase separately. To move browsers, close other Paleoscope tabs, back up the destination first and choose **Restore backup**. Restoration replaces this browser's Paleoscope workspace, including saved stills. Only restore trusted files you created. Original videos, the server database, API keys and queued research remain separate.

Use **Report an issue** in the top right to save feedback locally. Only the text and creation time go into the browser’s `paleoscope.feedback` IndexedDB database. The dialog shows the latest 20 entries. No feedback is sent or included in workspace backups. Clearing site data removes these reports.
