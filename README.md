# Paleoscope

Paleoscope is an open, interactive atlas for exploring ancient sites in the landscapes people knew. Which settlements once stood beside a river? Were two monuments in use at the same time? What did researchers actually date?

Use the map to find places, the timeline to compare them and the sources to check the evidence for yourself. You can explore without an account or API keys.

[Run locally](#run-locally) · [Atlas guide](docs/atlas.md) · [Host a copy](docs/hosting.md) · [Contribute](#contribute)

![Giza on the map with photographs, evidence and a timeline comparing Giza and Saqqara](docs/screenshots/giza.png)

## What can you do with Paleoscope?

**Explore a changing world.** Drag the Earth timeline to see where coastlines and ice sheets may once have been. Follow former river channels, explore submerged landscapes or select an event to see the evidence for it. Open a layer’s sources to learn which features were measured and which were reconstructed.

**Find places that share a feature.** Search for a site or country, or use **Features** to look for things like standing stones, tunnels or tool marks. Combine filters, open a site and follow the symbols to the photographs and references behind them.

**Compare dates.** Open **Chronology** on a site and add another to the same timeline. Select a period to see what the date refers to. A settlement can be much older than the walls standing there today.

**Investigate an idea.** Open a site’s **Claims board** to compare observations with competing interpretations. Follow citations, connect claims that support or challenge each other, and add your own sources and notes. You can also mark a place missing from the catalogue.

**Show someone what you found.** Use **Share map view** to send a link to the same place, date and layers. A reader, student or viewer can pick up where you left off and explore independently. Your private notes, boards and files stay out of the link.

![The Earth timeline showing exposed land in the North Sea and ice over Scandinavia](docs/screenshots/ice-age.png)

*Try tracing a route from Britain to mainland Europe. Move the timeline towards today and watch where the water cuts across your route. The [atlas guide](docs/atlas.md#things-to-try) has more starting points.*

## Run locally

With Git and Python 3.11 or later installed, run

```sh
git clone https://github.com/crtvartf/Paleoscope.git paleoscope
cd paleoscope
python3 atlas.py
```

Open [Paleoscope](http://127.0.0.1:8765) in a modern browser. Press Ctrl+C in the terminal to stop the server. To use another port, run `python3 atlas.py --port 8800`.

The atlas runs on the Python standard library and plain JavaScript. The core map and catalogue work offline. Satellite imagery, detailed terrain and photo previews use [external services](SECURITY.md#external-requests).

**Sharing with others.** A link to your local server works only for someone running a copy at the same address. To give people a link they can open directly, [host the static website](docs/hosting.md). The public build excludes your local research, databases and keys.

**Keeping your work.** Personal sites, notes and boards live in this browser on this device. Choose **Private workspace → Save backup** before clearing browser data or switching devices. See [sharing and backups](docs/atlas.md#sharing-and-backups).

## Go further

- [Using the atlas](docs/atlas.md) covers map controls, evidence, comparisons and personal research.
- [Research tools](docs/research.md) explains how to study videos, add sources and explore open sources with your choice of text and image models.
- [Data and methods](docs/data.md) describes the catalogue and its sources. The guides to [coastlines and ice](docs/atlas.md#glaciers-and-past-coastlines), [ancient waterways](docs/rivers.md) and [Doggerland](docs/doggerland.md) explain how to interpret the map.
- [Security and privacy](SECURITY.md) explains what stays on your device and when the atlas contacts external services.

## Contribute

Found a missing site, a better date or a different interpretation? Include a source so others can examine it. You can [export your research](docs/research.md#export-and-merge) for a contribution, suggest a correction or help improve the code. See the [contributing guide](CONTRIBUTING.md).

## Licence

Copyright (C) 2026 Paleoscope contributors.

- **Code** is licensed under the GNU Affero General Public License, version 3. See [LICENSE](LICENSE).
- **Data** in `data/` is licensed under CC BY-SA 4.0. This includes the research dataset in `data/research/` and the events in `data/events.json`. See [LICENSE-DATA](LICENSE-DATA).
- **Quotes.** The verbatim quotes inside research claims are short quotations cited from their sources so that readers can check each claim. They are not covered by CC BY-SA 4.0. Their copyright stays with their authors.

<details>
<summary>Third-party sources, licences and map credits</summary>

| Material | Files | Terms |
| --- | --- | --- |
| [p3k14c](https://www.p3k14c.org/download/) radiocarbon dates, Bird et al. 2022 | `data/samples.psv`, `data/density.json` | CC0 1.0 |
| [Sahara and Nile sources](docs/rivers.md) including Ghoneim et al., Paillou, Lézine et al. and Natural Earth | `web/assets/rivers.json` | Figure adaptations CC BY 4.0, NOAA observations, public-domain Natural Earth, GeoNames CC BY 4.0 and Copernicus GLO-30 and GLO-90 derivatives |
| [Unpath’d Waters](https://doi.org/10.5284/1126107) Doggerland survey layer, University of Bradford | `data/doggerland.json` | CC BY 4.0 |
| [Wikidata](https://www.wikidata.org/wiki/Wikidata:Licensing) identifiers and coordinates | `data/gazetteer.psv` | CC0 1.0 |
| Cormorant Garamond, Inter, IBM Plex Mono and Space Grotesk fonts | `web/assets/` | SIL Open Font License 1.1, see `web/assets/OFL-*.txt` |
| Wikimedia Commons photographs | linked from `data/media.psv` and `data/research/` | Each photo keeps the licence and author in its own credit |

The map layers use Natural Earth, NOAA ETOPO1 and [ETOPO 2022](https://doi.org/10.25921/fd45-gt74), GEBCO_2026, the PaleoMIST ice and relative sea-level reconstruction (CC BY 4.0) and the Spratt–Lisiecki sea-level stack. Satellite imagery comes from EOX and elevation tiles from Mapzen on AWS when you zoom in. See the [landscape sources](docs/atlas.md#glaciers-and-past-coastlines) and the [terrain credits](web/assets/terrain-credits.txt). Credits for the screenshots are in [Using the atlas](docs/atlas.md#screenshot-credits).

</details>
