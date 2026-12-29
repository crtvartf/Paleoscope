# Data files

[Back to Paleoscope](../README.md)

Everything under `data/` is public and licensed under CC BY-SA 4.0, except the third-party files listed in the [README](../README.md#licence). Your own research stays private in `local/`, which Git ignores. The local server reads both. The static website reads only `data/`.

## Research dataset

`data/research/<slug>.json` holds the research claims for one site. The slug is the site name in lower case, without accents, with hyphens between words, for example `gobekli-tepe.json`. Files are UTF-8 JSON with sorted keys and two-space indentation, and claims are sorted by `id`, so that diffs stay small.

```json
{
  "site": "Baalbek",
  "record": {"country": "Lebanon", "lat": 34.0069, "lon": 36.2039,
             "summary": "...", "wikipedia": "Baalbek", "area": false},
  "claims": [
    {"id": "baalbek-3f9a1c2e", "kind": "observation", "author": "researcher",
     "note": "...", "glyphs": ["tell"], "place": "Baalbek", "part": "Tell Baalbek hilltop",
     "young": -1, "old": -1, "quote": "...",
     "source": {"url": "https://en.wikipedia.org/wiki/Baalbek", "title": "Baalbek",
                "credit": "Wikipedia contributors · CC BY-SA 4.0", "class": "curated"}}
  ],
  "images": [{"url": "https://commons.wikimedia.org/wiki/File:...", "thumbnail": "https://upload.wikimedia.org/...",
              "credit": "Author · CC BY-SA 4.0", "license": "CC BY-SA 4.0", "author": "...",
              "place": "...", "label": "...", "kind": "Images"}]
}
```

- **`record`** is present only for a site that has no row in `data/sites.psv`. It supplies `lat` and `lon` (required), and `country`, `summary` (at most 600 characters) and `wikipedia` (the English article title). `area: true` draws a research-only site as an area instead of a marker.
- **`id`** is stable. It is the slug plus a hash of the source URL and the normalised note, so a claim keeps its id when it moves between files.
- **`kind`** is `observation`, `interpretation` or `phase`. A phase claim with `young` and `old` in years BP becomes a chronology phase. Use `-1` for an unknown bound. Stored phase claims use a legacy convention counting back from 2000 CE: a CE year is 2000 minus the year, a BCE year is the year plus 2000. This is close to b2k and is not the radiocarbon convention of 1950; the reference is the one constant `REFERENCE_YEAR` in `paleoscope/eras.py`. When a phase bound repeats a calendar year that the claim's own note or quote writes with an era (AD 800, 1100 BCE) or a date cue (in 1586, June 2013), `explore` and `migrate` convert it this way, once, as the claim enters the dataset. A number written as BP, cal BP, b2k, ka or years ago is never converted, and an ambiguous or bare number stays as it is. Events wholly after 1950, such as a listing, a road closure or a modern survey, are modern history, not occupation phases: they are stored as undated observations, and the atlas never shows such a phase as a date.
- **`author`** is `researcher` for claims extracted by `explore`, or `person` for claims a person wrote. A researcher claim needs a `quote`. For a person's claim the quote may be empty.
- **`quote`** is a verbatim quotation from the source, at most 300 characters. It is a short cited quotation, not CC BY-SA content.
- **`site`** is the site name: at most 120 characters, with no `<`, `>`, `/`, `\`, control character or leading dot. A file with another name is skipped, and `merge` refuses it.
- **`glyphs`** lists feature keys (see [Feature glyphs](#feature-glyphs)). An unknown key makes the claim invalid. A claim with glyphs counts as evidence for those features on the site. A claim without glyphs appears only in the claims list.
- **`place`** and **`part`** name the monument and the part of it that the claim is about.
- **`source`** needs an `https` URL, a `title`, a `credit` and a `class`. The class is `curated` for scholarly and institutional sources or `independent` for independent researchers and single-author reports. It describes the source, not a review state.
- **`images`** link to Wikimedia Commons. Each image needs an `https` URL and may have `thumbnail`, `credit`, `license`, `author`, `place`, `label`, `caption`, `kind` and `frame`.

Public files never hold full passages, quote offsets, token counts or costs.

When the server loads a file, it skips a bad claim, record or image and logs one line saying why. The rest of the site still loads. A claim is bad if it has a missing `source.url`, a quote over 300 characters, an unknown `kind` or a duplicate `id`. A `claims` value that is not a list is skipped the same way. If two files name the same `site`, their claims are combined and a line names both files.

### Local layer

Your own research goes to `local/research/<slug>.json` in the same format. Local events go to `local/research/events.json`. Git ignores `local/`. Only the local server reads it, and the static build never does. When a dataset file and a local file describe the same site:

- Claims are matched by `id`. A claim that exists only locally is added and shown with **My research**.
- For a claim in both, the dataset text wins. Glyphs from the local copy are added to it and never replace dataset glyphs.
- A local `record` is used only for a site that has no dataset `record`. It never overrides one.
- Local images are added to the dataset images.

[Export and merge](research.md#export-and-merge) moves local research into the dataset.

## Events

`data/events.json` holds every catastrophe on the timeline as `{"events": [...]}`.

```json
{"id": "storegga-tsunami", "bp": 8150, "title": "Storegga tsunami",
 "scope": "regional", "glyph": "wave", "summary": "...", "source": "https://...",
 "map": {"origin": [64, 4], "view": [60, 1, 2.4], "zone": [[64.7, 3], "..."],
         "caption": "...", "credit": "...", "url": "https://..."},
 "evidence": [[60.45, -1.3, "Sullom Voe · tsunami sand in peat", "https://..."]],
 "claims": [{"id": "...", "topic": "cause", "stance": "supports", "note": "...", "quote": "...",
             "source": {"url": "https://...", "title": "...", "credit": "...", "class": "curated"}}]}
```

- **`bp`** is a whole number of years before present from 0 to 24,000. Events outside that range are refused. Event years count back from 1950, the radiocarbon convention (cal BP), because event dates come from calibrated radiocarbon and infobox dates. The API and static build run `eras.align_sites` once on fresh copies of the site records. The same conversion in `earth_bounds` is used when dating a new event. Legacy calendar phases count back from 2000 CE and lose 50 years on the Earth axis. For example, 2589–2566 BCE displays as 4,539–4,516 BP. The conversion checks the evidence and claim quotation for matching calendar years, explicit BP ages and calendar equivalents already using 1950. It preserves catalogue estimates and leaves ambiguous catalogue bounds without calendar evidence alone. Research claims default to their stored 2000 convention unless the source indicates otherwise. This inference cannot resolve every ambiguous source. No source text, laboratory measurement, personal hypothesis or stored phase is rewritten. See [river dates](rivers.md) for study-specific windows.
- **`scope`** is `regional` or `global`.
- **Events have no hypothesis or status field.** An event is normally an observed catastrophe whose occurrence is not in dispute, and the arguments about it are claims. When the occurrence itself is argued, the summary says so plainly and the evidence for and against is still claims.
- **Claims** follow the site claim rules and add a `topic` and a `stance`. The topic is `cause`, `effect`, `date` or `extent`. The stance is `supports`, `disputes` or `alternative`, relative to the claim's own proposition. For example, on the Younger Dryas a paper arguing for an impact cause `supports` a `cause` claim, a critique `disputes` it, and a meltwater cause is an `alternative`.
- **`map`** is optional. `view` is `[latitude, longitude, zoom]` and `origin` is `[latitude, longitude]`. `zone` is an outline of at least three `[latitude, longitude]` points and needs a `caption` and a `credit`. `evidence_view` frames the evidence points. An event without `map` geometry still opens with its summary and claims.
- **`evidence`** lists `[latitude, longitude, label, https URL]` research locations.
- **`glyph`** picks the timeline icon from `web/event-glyphs.js`. The allowed names are `melt`, `cold`, `wave`, `eruption` and `comet`. Any other name, including `event`, which `explore` gives to an event it cannot classify, is drawn without an icon and with no warning. Check the glyph of every new event.

## Catalogue files

All `.psv` files are UTF-8, pipe-delimited, one record per line with a header row and no embedded pipes. Site names must match `data/sites.psv` exactly.

| File | Columns | Contents |
| --- | --- | --- |
| `sites.psv` | `name country lat lon age finds summary note source scope form rank wikipedia aliases confused_with` | One row per catalogue site. See below. |
| `features.psv` | `site symbols observation url` | A cited observation supporting one or more space-separated feature glyphs on a site. |
| `phases.psv` | `site subject status young old basis evidence source counter response` | Dated phases. `status` is `reference` or `reuse`. A phase carries no verdict: a disputed date stays a sourced phase, and its `counter` and `response` cite the other side. `young` and `old` are years BP, younger first. `counter` and `response` hold an optional sourced counterargument. |
| `places.psv` | `site name lat lon symbols summary source phase_aliases` | Monuments within a site, with their own position, glyphs and source. `phase_aliases` lists, separated by `;`, other phase subjects in `phases.psv` that belong on this monument's card, such as a stela between a statue's paws. |
| `parts.psv` | `site place name note symbols url` | Cited observations about parts of a monument. |
| `references.psv` | `site kind label url` | Links shown under **Sources & media**. |
| `media.psv` | `site kind label url credit preview author license` | Photo credits and external 3D scan links. Each photo keeps its own licence. |
| `samples.psv` | `site place label lab material age error reference source` | p3k14c radiocarbon measurements (CC0). |
| `gazetteer.psv` | `site qid revision lat lon` | Wikidata items and revisions for compiled locations (CC0). |
| `videos/<id>.json` | | Reviewed notes and timestamps for one video. |

### Sites

- **`name`, `country`, `lat`, `lon`.** One distinct site per row, at a public representative location in decimal WGS84 degrees.
- **`age`** is an approximate age in years for one phase or claim. Leave it empty for an undated lead.
- **`finds`, `summary`, `note`.** Comma-separated physical finds, an original description and an editorial observation or caveat. The `summary` is the first text a visitor reads; it follows [Writing a description](#writing-a-description).
- **`source`** is a direct `https` URL, or a number that refers to the [UNESCO World Heritage List](https://whc.unesco.org/en/list/).
- **`scope`** is `prehistoric`, `historic` or `lead`. **`form`** is a megalithic form filter such as `Stone circle`, or empty.
- **`rank`** is an optional positive integer. Lower ranks claim globe label space first.
- **`wikipedia`** is the optional English Wikipedia article title, with underscores.
- **`aliases`** lists other names that identify the site in a publication title, separated by `;`.
- **`confused_with`** lists similarly named neighbouring places that must not count as mentions of this site, separated by `;`.

Site traits such as label priority, aliases and confusable neighbours live in these columns, never in code. Nothing in `paleoscope/` or `web/` may branch on a named site.

Coordinates and ages are for exploration. Some entries describe broad regions, and the linked overviews do not independently substantiate every field. The 134 sites added in the six-country expansion and 33 existing sites have Wikidata items in `gazetteer.psv`. A further 147 sites, added in a worldwide expansion focused on pyramids, megaliths, colossal statues and fitted stone masonry (seventeen of them China's imperial and royal tomb mounds), also have Wikidata items there, and each has a research file of quoted claims checked word for word against its source. Their photos are limited to each article's lead picture and pictures whose Commons description names the site or one of its monuments. Their dates and physical descriptions have separate editorial citations, often secondary overviews. Positions for the twenty Türkiye additions are approximate reference points, mostly following p3k14c. Coordinate compilations disagree for Üçağızlı and Beycesultan. Consult excavation reports and survey plans before relying on a date or position.

### Writing a description

A site or catastrophe description (`summary` in `sites.psv`, a research file's `record.summary`, an event's `summary`) says what a visitor would find and could measure there, at any point of the site's timeline. Purpose, builders and dates live in claims and the dating panel, where they are cited and can be disputed.

- **Lead with the most striking physical feature**, then form, material, size, count, layout and surface. Up to five sentences and 600 characters.
- **Catastrophe traces are features.** A burnt layer, flood or tsunami deposit, ash, collapse or ground now under water belongs in the description. Name the trace; the event behind it stays in the claims.
- **A word for a use must pass the fittings test.** What is physically there shows the use, or the building was built for it: burials found make a tomb or cemetery (and a large necropolis is stated plainly), mangers make a stable, a measurable solar alignment makes an observatory, a building built as a palace or temple stays one. A use read from shape alone, a later reuse or a disputed use stays out: write "a stone box", not "a sarcophagus".
- **Finds belong to the monument they came from.**
- **No culture, period or builder labels**, research process, sources, museums or praise. Proper names stay.
- **Present state only when it limits access or changes what is there**, such as a military zone, a reservoir or a collapse.
- **Every number comes from the site's own claims, monuments or features.**

A **catastrophe** description works differently: it says what changed on Earth, not what records show it. Give the kind of change (sea-level rise, cooling, tsunami, eruption, impact), its size and speed in the claims' own numbers, where it reached and what it did to land and coasts. Leave out corals, ice cores, boreholes, sand layers and the places they were taken from, because the card's Evidence and Claims tabs show them. Leave out the date too, because the card prints it in front of the text. A disputed size, cause or existence gets one short clause.

`data/descriptions.json` holds the writer instructions (`rules` for sites, `event_rules` for catastrophes) and word lists. `python3 -m paleoscope.describe check` reports every description: errors (research-process wording, length, empty) block `dataset merge`, and warnings (use words without evidence, labels, praise, numbers not in the site data) are for review. A research run drafts a new site's description from its claims with one model call; `python3 -m paleoscope.describe draft "Site name" --send` (or `draft EVENT_ID --event --send`) redrafts one by hand, and `python3 -m paleoscope.describe apply FILE` writes a reviewed batch of `{"site" or "event", "text"}` entries, adding the `retired.json` entries and hashes.

### Feature glyphs

`features.psv`, `places.psv`, `parts.psv` and research claims use these keys, defined in `web/glyphs.js`:

`arcsaw ashlar bead boss carbon cave ceramic channel chisel circle column core cyclopean dolmen facade fieldstone hole house jewel layered layers masonry megablock menhir metal midden mudbrick outcrop painting petro pigment point pound pyramid quarry relief remains reuse sawcut shaft shipwreck sky statue steppyr stonetype submerged tell tool tower tpillar track trapdoor tumulus under waterworks`

Use a glyph only when the cited observation shows that feature. The keys describe recorded forms and finds, not an original purpose.

### Other data files

- **`topics.json`** holds research vocabulary, so the researcher's code names no site, region or period.
  - `sites` maps a site name to curated campaign topics. Each topic has `topic`, `query`, an optional `followup` query and a `match` regular expression. Sites without curated topics use their monuments and generic themes.
  - `research` maps a country (as written in `sites.psv`) or a site name to terms for `explore`. A site's entry overlays its country's, key by key. `periods` names periods and cultures that mark chronology, such as `Byzantine`. `terms` are topic or local-language words that make a found paper relevant, such as `tuff`. `stop` lists words never searched alone, such as a region name. `queries` replaces the generic web search for a research gap (`local_archives`, `chronology_reuse`, `geology_formation` and so on) with the site's own wording, with `{site}` for the name. `fallback_queries` run when the other web searches find nothing, for example in the local language. `thematic_places` lists place values, such as a region or an institution, that never become a monument on the map.
- **`descriptions.json`** holds the description writer's instructions and the word lists its checker uses (see [Writing a description](#writing-a-description)).
- **`areas.json`** defines the map areas in **Countries & areas → Areas**. Each area has `key`, `name`, `lat`, `lon`, `zoom`, a search `radius` in km and an optional `layer`. `"layer": "survey"` marks an area with its own survey overlay, such as Doggerland.
- **`retired.json`** lists site values and phase rows that later seed files replaced. On every start the server swaps a site field that still holds the retired text for the new text. It drops a phase row that still matches every listed field. Local edits stay.
- **`blocked-domains.txt`** lists hosts and URL fragments that the researcher drops from web search leads. Each line is one case-insensitive regular expression. Blank lines and lines starting with `#` are ignored.
- **`doggerland.json`** is the processed [Doggerland survey layer](doggerland.md) (CC BY 4.0). **`density.json`** is an archived density grid derived from p3k14c (CC0).

### public-seeds.json

`public-seeds.json` in the checkout root records a SHA-256 hash for every public data file, keyed by its path under `data/`. Line endings are normalised before hashing. The static build refuses to run if any file differs from its recorded hash, so an accidental change cannot reach the website. `python3 -m paleoscope.dataset merge` and `explore --dataset` update the hashes of the files they write. After editing a data file by hand, review the diff, then record its new hash:

```sh
python3 -c "from paleoscope import dataset; dataset.refresh_seeds(['data/sites.psv'])"
```

## Reviewed imports

The server attaches `paleoscope.core.sqlite` as `core`. The three reviewed inputs are [p3k14c](https://github.com/people3k/p3k14c#licenses) measurements, the [Doggerland survey](doggerland.md) and selected [Wikidata](https://www.wikidata.org/wiki/Wikidata:Licensing) records. The core contains no media files.

- Each imported row requires a source ID. The referenced release carries a mandatory author, version, HTTPS URL and exact licence identifier. The SQL allowlist in `paleoscope/core.py` admits CC0 1.0 and listed CC BY and CC BY-SA versions. Unknown, NC and ND terms fail. An allowlist cannot verify who granted the licence. Review upstream rights and location sensitivity before accepting a new release. SQLite connections must enable foreign keys as `core.attach` does.
- The importer verifies SHA-256 digests of the reviewed UTF-8 files with normalised line endings before writing. To change an input, build a candidate outside the live checkout first. Review its source, credit, version, method and record differences, then update the packaged input and reviewed digest together. Never reuse a release ID for different material.
- `core.samples` stores raw radiocarbon years BP with laboratory uncertainty. `calibration_curve` and `calibrated_range` stay empty unless a calibration exists. A sample is never used as a building date. No automatic calibration runs in this release.
- `data/samples.psv` links 2,937 laboratory records from [PEOPLE 3000, June 2022](https://www.p3k14c.org/download/) to 75 sites, nine of them to a named monument. See [Bird et al., Scientific Data 9, 27 (2022)](https://doi.org/10.1038/s41597-022-01118-7). Run `python3 tools/samples.py /path/to/p3k14c_2022.06.csv` to rebuild from the original CSV and restart the server. The importer requires a reviewed name, a country match and coordinates close to the catalogue location. A reviewed name is the site's own or one of its parts (Saqqara Teti Pyramid, Pin Hole Cave at Creswell Crags); neighbouring but separate places, such as Woodhenge beside Durrington Walls, stay out. These are dataset associations, with no independent check of excavation context. Each association supplies the Radiocarbon glyph and a source link. **Inspect samples** shows uncalibrated ages, errors, lab IDs, material and references. These dates do not determine construction dates or activate other glyphs.
- The two Sketchfab records in `data/media.psv` are outbound citations with author and licence labels. No files, thumbnails, embeds or automated requests to those models are included. Check the [model licence](https://sketchfab.com/developers/download-api/guidelines) before any reuse.

## Private local files

These files are created on your machine and never published.

- **`paleoscope.sqlite`** is created on first launch. It holds sites, phases, video records, the library index and the researcher's working store (`research_runs`, `research_run_claims`, `research_sources`). Startup adds missing seed sites without overwriting existing descriptions. To rebuild from changed seed files, stop the server and move the database to a backup name before restarting.
- **`local/research/`** is your local research layer (see [Local layer](#local-layer)).
- **`local/ai/curiosity_v3/`** keeps the full private report of each paid `explore` run. **`local/ai/flagship/`** caches free seed packets of Wikipedia and OpenAlex text per site.
- **`data/private.psv`** is an optional, Git-ignored list of your own links in the `references.psv` format.

## Asset provenance and optional rebuild

Run `python3 tools/countries.py /path/to/ne_50m_admin_0_countries.geojson` with [Natural Earth admin-0 countries](https://github.com/nvkelso/natural-earth-vector/blob/master/geojson/ne_50m_admin_0_countries.geojson) to regenerate the local polygon file. To regenerate the archived density file, save [p3k14c 2022.06](https://www.p3k14c.org/data/p3k14c_2022.06.csv) as `paleo-dates.csv` and run `python3 tools/prepare.py INPUT_DIRECTORY`. Both scripts use the Python standard library.

The fonts are Cormorant Garamond, Inter, IBM Plex Mono and Space Grotesk under the SIL Open Font License. Their licences are in `web/assets/OFL-*.txt`.

Satellite and relief caches hold at most 160 and 128 decoded 256×256 RGBA tiles respectively (40 and 32 MiB before browser overhead). Where supported, WebGL uses up to 4× anisotropic filtering to preserve coast detail where longitudes converge. At close zoom the atlas shades [Mapzen terrain tiles on AWS](https://registry.opendata.aws/terrain-tiles/) from the northwest. See [terrain data credits](../web/assets/terrain-credits.txt). Run `python3 checks/check_relief.py` against a running server with internet access to check multiple levels.

For offline shaded relief, `python3 tools/relief.py ETOPO1_Ice_g_gmt4.grd` uses the same NOAA grid and dependencies as the shelf rebuild in [Using the atlas](atlas.md#glaciers-and-past-coastlines). The relief layer exaggerates slopes for readability. It represents modern topography, even when comparing past coastlines.
