# Research

[Back to Paleoscope](../README.md)

Paleoscope researches sites and catastrophes with one command, `python3 -m paleoscope.explore`. It reads public sources, asks a model for claims, and keeps a claim only when its quote occurs verbatim in the source. Results go to your private local layer first. You can contribute them to the open dataset afterwards.

## Local field research

1. Choose **AI** in the top bar or the star on a site or monument. Select **Continue with ChatGPT**, sign in with [OpenRouter](https://openrouter.ai/docs/guides/overview/auth/oauth), add an OpenAI or OpenRouter API key, or use models configured on your local server. OpenRouter sign-in and API keys default to GPT-5.4 mini for text and photos. **Add an API key → Models** accepts separate model IDs. Use `off` as the image model to skip photos.
2. Click pins to select individual sites, or choose **Area** and drag a rectangle. Release to search public maps and the atlas. This works even on a blank map. A new rectangle replaces the selection. Escape cancels the drag.
3. The list combines atlas sites, public map records and approximate radiocarbon sample locations. **On map** marks existing atlas sites. The rectangle finds places by location. Enter an optional question and select **Find papers** to search the [public research indexes](#public-research-indexes) for the named places without calling a model. Unnamed locations stay on the map during discovery.
4. Check how many papers have text or abstracts. **Sources** includes the map record and citations. **Further reading** lists additional links. For candidates, Paleoscope also follows exact Wikidata and Pleiades links to Wikipedia and looks for credited, reusable photos on Wikimedia Commons.
5. Leave every box unchecked to process all available sites in the preview. Check one or more names in the area list or paper preview to limit AI processing to those sites. The free paper search covers the full list of named sites, up to 500 per preview. The **Process with AI** button shows how many sites will run. Check the estimated calls before starting. This step may incur charges. The reader screens passages from up to 12 sources per site and makes up to six text calls by default. For each candidate, the writer uses up to two additional calls for a physical description and feature links. The writer uses observations or the map classification when little else is available. If a draft fails the description checks, the card falls back to the map label. For existing catalogue sites the optional vision model can receive up to three credited thumbnails. Image observations stay separate from verified claims.
6. Click a circled number on the map or its matching number in the list. Checked sites have a dark center and a white ring. Once processing starts, only the sites in the run keep research markers and cards. Their original numbers carry over to the saved report. **Edit selection** brings back the full list and its checkboxes. **Show on map** fits the group into view. Expand **Features** for supporting observations, **Claims** for quotations, and **Sources** for links. A location in the search area does not establish a match to your question.
7. Choose **Add to map** on a candidate to save it in this browser. Reopen it through search to see its claims board, feature glyphs, chronology and gallery. Photos are saved as links with credits and require a connection to load. **Edit site** lets you change or remove the personal record. The public catalogue stays unchanged.
8. **Save report** downloads a private JSON summary. **AI → Open report** displays a saved summary without signing in or making new model calls. The summary includes your question, locations, evidence and usage. Keep it private.

[ChatGPT sign-in](https://developers.openai.com/siwc/token-sharing-open-source/sign-in) works on the local preview. If needed, install `python -m pip install 'PyJWT[crypto]>=2.10.1,<3'` in the environment running the server. Select an available model after signing in. **Process with AI** uses your eligible ChatGPT plan or credits and sends the question with relevant passages. The saved report includes the requested model and any model identifiers and usage counts returned by the provider. Check [ChatGPT Settings → Usage](https://help.openai.com/en/articles/20001542-using-your-chatgpt-plan-in-other-apps-and-sites) for app usage and limits.

ChatGPT sign-in and the selected model persist in this browser on the same local address across page reloads and server restarts. Sign in again if the provider revokes access or the saved session expires after 30 days without a token refresh. **Disconnect** removes the local session and requests revocation. Manual keys and OpenRouter connections stay in the current tab for up to eight hours or until the preview server restarts. Disconnecting does not revoke a key at the provider. See [credential handling](../SECURITY.md).

### Public research indexes

**Find papers** uses a shared, searchable catalogue of public titles, abstracts, report descriptions and archive links. It refreshes each selected name across OpenAlex, CORE, Semantic Scholar, [ADS](https://archaeologydataservice.ac.uk/about/policies/metadata/metadata-services/) and tDAR via DataCite, [Open Context](https://opencontext.org/about/services), [JOAD](https://openarchaeologydata.metajnl.com/) via Crossref, Harvard Dataverse and arXiv. Crossref, Europe PMC and DataCite also search with the question and any geographic context. If needed, a narrower query is retried with just the name. Private research notes stay out of this catalogue.

For existing sites, the search also checks the index for descriptive aliases of at least three words. When a regional study only mentions a site inside its pages, a reviewed passage can be saved in `data/excerpts/<site-slug>.json` using the supplied excerpt format below. Each excerpt needs a title, author credit, page locator and link to the publication. The preview labels these passages separately from existing catalogue quotations. Only attributed quotes from the public dataset are used for that step. Personal notes stay private.

The preview combines results for the selected sites. The saved report records which indexes were searched, reused or unavailable. Earlier indexed records remain searchable. A slow response can add records for the next preview. Name searches are reused for seven days. CORE and Semantic Scholar can use their optional keys. Free discovery uses OpenAlex anonymously.

To prepare a new installation or expand coverage before using the map, run any of these commands from the project directory.

```sh
python3 -m paleoscope.index_sources
python3 -m paleoscope.index_sources --only ADS --pages 10
python3 -m paleoscope.index_sources --site "Stonehenge" --site "Petra"
python3 -m paleoscope.index_sources --stats
```

The first command reads the [tDAR sitemaps](https://core.tdar.org/sitemap/sitemap_index.xml), JOAD journal metadata and up to five pages per feed from ADS, tDAR, Open Context, OpenAlex and Europe PMC. Completed bulk pages are reused for 30 days. Add `--refresh` to rebuild those pages sooner. The SQLite FTS5 catalogue in `local/ai/sources/` is private to this installation. Counts are by provider and URL. A work can appear in several indexes. A tDAR sitemap entry is a link only. Coverage is partial and does not include full repository snapshots or the S2ORC corpus.

### What the area search covers

A search sends geographic bounds to [OpenStreetMap via Overpass](https://wiki.openstreetmap.org/wiki/Overpass_API) and [Wikidata](https://query.wikidata.org/). It also checks a local copy of the [Pleiades ancient-place gazetteer](https://pleiades.stoa.org/downloads). Successful map searches are cached for seven days and the gazetteer for thirty days under `local/ai/areas/`.

The search tests representative coordinates against the drawn boundary. It combines matching identifiers and nearby names, so check the source links for aliases or uncertain positions. Unnamed features remain visible with a map link. A mapped ruin may be modern. The location, period and identity still need verification.

For very large areas, the panel asks you to zoom in before querying the two live map services. The public map search returns up to 500 candidates, with named places first. If the combined list exceeds 500 named places, select up to 500 or draw a smaller rectangle. Provider limits, missing records and approximate coordinates can all affect coverage. Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), Wikidata contributors and [Pleiades contributors](https://pleiades.stoa.org/credits).

### Choose the models

Use any server implementing OpenAI-compatible `/chat/completions` with structured JSON output. Vision also needs image input via `image_url` data URLs. Set the following in a private `.env` at the project root (mode 600) or in the shell. Replace the example names and ports with models your servers actually serve.

```dotenv
PALEOSCOPE_TEXT_BASE_URL=http://127.0.0.1:8080/v1
PALEOSCOPE_TEXT_MODEL=your-reader
PALEOSCOPE_VISION_BASE_URL=http://127.0.0.1:8081/v1
PALEOSCOPE_VISION_MODEL=your-vision-model
```

- A custom reader runs alone unless you also configure vision. Set `PALEOSCOPE_VISION_MODEL=off` to skip it explicitly. Both roles can use the same multimodal model.
- Remote endpoints require HTTPS and their own `PALEOSCOPE_TEXT_API_KEY` or `PALEOSCOPE_VISION_API_KEY`. Local loopback servers can run without keys. Use the base URL without credentials or query parameters.
- Strict JSON Schema is the default. For servers supporting JSON object mode instead, set `PALEOSCOPE_TEXT_FORMAT=json` or `PALEOSCOPE_VISION_FORMAT=json`. The schema then travels in the system prompt.
- For configured server models and the CLI, with no custom settings the reader uses Venice and the photo pass uses OpenRouter. The separate campaign, verification and video tools retain their own provider settings.

### Sources and evidence

```sh
python3 -m paleoscope.explore Ollantaytambo --sources free
python3 -m paleoscope.explore Ollantaytambo --sources offline --send
python3 -m paleoscope.explore Doggerland --sources free --topic "river channels"
python3 -m paleoscope.explore Giza --evidence local/excerpts.json
```

**Free** uses the [public research indexes](#public-research-indexes) and checks up to two open articles per query in the [PMC archive](https://pmc.ncbi.nlm.nih.gov/tools/pmcaws/). The reader gets attributed abstracts, report and book descriptions, and matching passages and captions from DOI-checked CC BY 4.0 articles. Dataset links and title-only matches remain further reading.

**Offline** uses cached texts for the same query and existing site packets. It skips source requests and downloads. With `--send` it still contacts the selected reader. Choose a loopback reader for fully local use. Search responses are cached for seven days under `local/ai/open/`. Offline mode can reuse older copies. Both modes require an existing record and write only to the local layer. Area records such as Doggerland keep their own identity. The optional SQLite queue only covers the base catalogue.

**Supplied excerpts** let you use reports from ADS or tDAR, Open Context exports and deposits linked from data papers such as JOAD. Supply a JSON array with one record per source. Include units and column labels with data rows. Use an exact site name and the original source text you have permission to share.

```json
[{"site":"Giza","title":"Report title","url":"https://example.org/report","credit":"Author and year","locator":"Table 2, row 3","body":"Paste the exact passage or labelled row here."}]
```

`--evidence` defaults to offline. Add `--sources free` to search as well. The supplied URL serves as a citation and is never fetched. Run without `--send` to preview. Inspect the private report and the quote behind every finding before contributing.

## Keys

The map uses free discovery by default. For single-site commands, a custom text model selects free discovery and an unconfigured installation retains classic discovery. Choose `--sources classic` explicitly to look up new places or use the older workflow below. Shell settings override the ignored `.env` file.

```dotenv
VENICE_API_KEY=
OPENROUTER_API_KEY=
TAVILY_API_KEY=
OPENALEX_API_KEY=
SEMANTIC_SCHOLAR_API_KEY=
CORE_API_KEY=
```

- [Venice](https://docs.venice.ai/guides/getting-started/generating-api-key) extracts claims from source passages.
- [OpenRouter](https://openrouter.ai/docs/api/reference/authentication) inspects up to three site photographs per run. Skip this with `--no-vision`.
- [Tavily](https://tavily.com/) is optional web search for extra leads. Free and offline discovery skip Tavily even when configured.
- [OpenAlex](https://openalex.org/) supplies papers for classic discovery. Empty responses, exhausted quotas and outages trigger fallbacks. Only nonempty OpenAlex results are cached for reuse by the discovery step.
- Classic discovery tries these fallback paper sources in order. [Europe PMC](https://europepmc.org/RestfulWebService) and [Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) (no key; Crossref is asked without a contact address), [Semantic Scholar](https://www.semanticscholar.org/product/api) (used only with `SEMANTIC_SCHOLAR_API_KEY`, sent as a header), [CORE](https://core.ac.uk/services/api) (used only with `CORE_API_KEY`) and [arXiv](https://info.arxiv.org/help/api/) (no key). Coverage of archaeology is thinner than OpenAlex's, especially on Crossref and arXiv.

Variables set in your shell take precedence over the file, including an explicitly empty variable. Use one literal value per line, optionally quoted, with no shell expansion or inline comments. Keys are read when a command needs them, so no restart is required. The server never sends these settings back to the browser as keys. Never paste keys into a site, source, prompt or issue.

## Explore a site with classic discovery

```sh
python3 -m paleoscope.explore "Göbekli Tepe"                 # dry run
python3 -m paleoscope.explore "Göbekli Tepe" --send          # research, write local/research/gobekli-tepe.json
python3 -m paleoscope.explore "Göbekli Tepe" --sources classic --send --dataset   # write data/research/gobekli-tepe.json instead
python3 -m paleoscope.explore "Göbekli Tepe" --send --no-vision # skip the photograph checks
python3 -m paleoscope.explore "Dahshur" --topic "Red Pyramid colour" --send   # one question, from every side
python3 -m paleoscope.explore --pictures                    # free: add every site's reusable Commons photos
```

- **A dry run is the default.** Without `--send`, `explore` lists the sources it would read and the number of model calls it plans. It makes no paid calls and writes no research file. For a site that has never been researched, the dry run fetches free Wikipedia and OpenAlex text and caches it as a seed packet under `local/ai/flagship/`.
- **Any name works.** The name is matched against the catalogue regardless of case and accents, so `gobekli tepe` finds Göbekli Tepe and never creates a duplicate. An unknown name is looked up on Wikipedia and Wikidata. If it has coordinates there, it becomes a new site with its own `record`.
- **The Wikipedia article** comes from the catalogue's `wikipedia` column, then a Wikipedia `source` URL, then the dataset `record`. Only when none names one does `explore` take the top Wikipedia search hit, and the dry run marks it `(search hit, check it)`. The seed packet is rebuilt when it was cached from a different article. When the article cannot be fetched, nothing is cached and the run stops before any model call.
- **`--send`** runs the researcher end to end. It discovers further sources on OpenAlex, and on Tavily when you have a key. It extracts claims, checks each quote against its source, and inspects photographs unless you pass `--no-vision`. It prints the claims added, the sources used, the duration, the model calls and how many of them failed, and the cost the providers reported. When every model call failed, for example on a rate limit or a missing key, it exits with an error. A missing cost figure does not mean zero cost. Check your provider billing.
- **Dated claims.** When a passage explicitly dates the subject, the researcher may return a `phase` claim with `young` and `old` in years before 2000 CE, `-1` for an unknown bound. A calendar year it copies by mistake is converted once, as the claim enters the dataset (see [kind](data.md#research-dataset)).
- **`--dataset`** writes to `data/research/` instead of `local/research/`, merging with what is there and updating `public-seeds.json`. Use it when you intend to contribute the result.
- **Private report.** Each `--send` run keeps its full report, including passages, token counts and costs, under `local/ai/curiosity_v3/`. It also records the run in the private `paleoscope.sqlite`. None of this enters the dataset. A failure of that private import is logged and never stops the claims from being written. `python3 -m paleoscope.explore --from-report local/ai/curiosity_v3/<file>.report.json [--dataset]` writes a kept site report's claims again, without any model call.
- **`--topic`** points a site run at one question. Before extraction it searches OpenAlex and Tavily for the question itself, its evidence, its criticism, alternative explanations and independent researchers, so a reading the mainstream rejects is found alongside the rebuttal. Passages containing the question's own words are read first, so the run's model calls go to them before the rest of the article. Claims are extracted as for any site run. YouTube pages are not used as sources for the dataset.
- **Photographs.** A `--send` run first checks the licence and author of each photo in the site's Wikipedia article on Wikimedia Commons. The check is free and makes no model call. Only photos under CC BY, CC BY-SA, CC0 or public domain, with a named author, enter the research file, with their credit. `--pictures` does the same check for every site without researching it, and adds the reusable photos to the local layer, or to the dataset with `--dataset`. `--only NAME ...` limits it to some sites. A photo checked once is not asked about again.
- **Search wording is the same for every site.** Web searches look for excavation reports, chronology and dating, construction technique, geology and setting, surveys, and criticism and alternative readings. A site or its country can add its own periods, terms and searches in `data/topics.json` (see [Other data files](data.md#other-data-files)). A failed search is not cached, so the next run tries it again.

## Explore every site

```sh
python3 -m paleoscope.explore --all                          # dry run: site → Wikipedia article → sources
python3 -m paleoscope.explore --all --send --no-vision       # research every site into local/research/
python3 -m paleoscope.explore --all --send --limit 20        # at most 20 sites this time
python3 -m paleoscope.explore --all --send --only Troy "Hacılar Höyük"
```

`--all` runs the catalogue sites and the research-only sites in turn and writes to the local layer only; `--dataset` is refused. Read the dry-run list first: each line shows the site, the Wikipedia article it will read and the number of sources, so a wrong article is caught before any paid call. In a `--all --send` batch a site whose article would come from a search hit is skipped (`skipped: no confirmed article — add a wikipedia title in data/sites.psv`); a single `explore NAME --send` may still use one. A rate-limited (HTTP 429/503) Wikipedia or OpenAlex request is retried up to 3 times, honouring `Retry-After` (capped at 30 s), and a failed OpenAlex lookup leaves the seed packet uncached so the next run retries it. A send run prints one line per site with the article, the claims added, the failed model calls and the seconds taken. Every run writes a summary to `local/ai/curiosity_v3/batch-<UTC>.json`.

- A site whose latest kept report is a completed paid run in which every model call succeeded is skipped. `--force` runs it again. A site where some calls failed runs again next time, and the final line lists such sites as partly failed. Reruns are safe: a claim that repeats an existing one's source, quote and kind only adds its glyphs.
- `--limit N` stops after N sites have run. `--only NAME ...` runs just those sites.
- After three sites in a row whose model calls all failed, usually a provider limit, the run stops and names the site to resume from (`--stop-after N` changes the three). Run the same command later: sites already done are skipped.
- One site's error is reported and the run goes on to the next.

The researcher keeps scholarly and institutional sources primary. A bounded share of searches looks for independent field reports and alternative readings. Their claims are marked `"class": "independent"` and shown as **Independent voice**. Hosts listed in `data/blocked-domains.txt` are dropped from web leads only when their pages cannot be quoted as a checkable source, never for the conclusions they argue. Dissenting claims are kept. Every claim must still cite a source and quote it verbatim.

## Explore a catastrophe

```sh
python3 -m paleoscope.explore --event "Younger Dryas"                      # dry run
python3 -m paleoscope.explore --event "Younger Dryas" --topic impact --send
python3 -m paleoscope.explore --event "Laacher See eruption" --send --dataset
```

`--event` searches for sources on every side of a question: mainstream papers, criticism, alternative explanations and independent researchers. `--topic` narrows the question, for example to an impact as the cause. Each claim gets a `topic` (`cause`, `effect`, `date` or `extent`) and a `stance` (`supports`, `disputes` or `alternative`). Every stance is kept.

- A name that matches an event already on the timeline adds claims to that event.
- A catastrophe that is not on the timeline yet becomes a new event. Its date comes from the first date field in the Wikipedia infobox. The event is refused unless that date is between 0 and 24,000 years BP.
- A new event gets a default scope and glyph. The scope is `regional` unless a supporting `extent` claim calls it global, and the glyph is chosen from words in its title and summary. Check both and edit them by hand if needed. An event that matches no glyph word gets `event`, which is drawn without an icon. The allowed glyphs are listed in [Data files](data.md#events).
- A new event has no map geometry. Its window opens with the summary and claims until someone adds `map` data by hand.
- Results go to `local/research/events.json`, or to `data/events.json` with `--dataset`.

## Research in the app

[Local field research](#local-field-research) is available on the local server. The public website excludes the research panel. **Stop after current request** cancels queued sites. New claims appear under **My research**.

For a fresh installation, you can build the optional index of nearby radiocarbon leads from a local p3k14c CSV with `python3 -m paleoscope.lead_index path/to/samples.csv`. Verify aliases, coordinates and sample context before treating a lead as a site.

## The local layer

`local/research/` holds your research in the [dataset format](data.md#research-dataset). Git ignores it, and only your local server reads it. When a site has both a dataset file and a local file, the dataset text wins for a claim with the same `id`. Glyphs from your local copy are added to it, and a local record never overrides a dataset record. See [Local layer](data.md#local-layer).

## Export and merge

**Export my research** under **Private workspace** downloads one plain JSON file in the `paleoscope-research/1` format. It contains:

- the results in `local/research/`, when your local server is running,
- the personal sites you added in this browser,
- your personal claims from claims boards and the feature evidence you proposed with **+** or **+ Feature**.

Only items with an HTTPS source are exported.

The file is unencrypted and meant for sharing. Check it for anything private before you send it. The encrypted **Save backup** file is a different, complete private backup.

To merge an exported file into the dataset:

```sh
python3 -m paleoscope.dataset merge paleoscope-research-2026-12-23.json
```

`merge` validates the whole file first. If any part is malformed, it refuses with a message that names the first problem, its site and claim, and writes nothing. This is stricter than loading, which skips a bad claim: fix the claim in your local layer and export again. An existing dataset file also stops a merge into that site when it cannot be read, is not a site document, has a `claims` value that is not a list, or holds a claim whose `glyphs` is not a list; the message names the file and, for a claim, its id. Other problems in existing claims are left as they are. Otherwise it adds new claims to `data/research/<slug>.json`, adds new glyphs to existing claims, adds new images and a `record` for a new site, and updates `public-seeds.json`. A new claim with the same source URL, quote and kind as a claim already in the file is the same finding worded again: the existing claim is kept and only its glyphs grow. Claims arriving in the same merge never absorb each other. It never removes or replaces dataset text or glyphs. A claim without a source URL is skipped and stays local. Review the result with `git diff` and open a pull request. See [CONTRIBUTING.md](../CONTRIBUTING.md).

`python3 -m paleoscope.dataset migrate` converted the earlier private research results into the dataset once. It rebuilds every file from the private caches rather than merging, so it refuses a folder that already holds dataset files: a rerun would replace merged and cleaned claims. Use `merge` to add research. `migrate --force` rebuilds anyway; you should not need it.

## Claim rules

Every claim needs a source URL. A claim from the researcher also needs a verbatim quote of at most 300 characters that occurs in that source. A person's claim may leave the quote empty. Keep observations separate from interpretations. Record what was actually dated: a sample date does not date a building, and reuse never extends an original construction date. Model output can be wrong. Read the source before relying on a claim.

## Dating evidence

Record the object or event actually dated. Surface finds may suggest activity. Nearby finds alone establish no construction order. An undisturbed deposit sealed by a foundation can establish that the deposit came first. Its contents can be older than deposition. Lower elevation alone does not establish that sequence. Preserve an author’s chronological interpretation separately from an observation. Model advice and keyword checks can both miss context. Inspect the original excavation record before transferring a date to another feature.

## Video study

Open **Sources & media → + Add source** on a site and paste a YouTube link into the source link field. Paleoscope selects **Video** automatically. Choose **Save & study**. A timestamp in a shared link sets the starting position. The link stays in **My sources**. For a worked example, open **Hawara → Sources & media → Videos → Study video**.

Online playback works for public videos with embedding enabled. Online caption retrieval and frame capture use an optional YouTube reader that lives outside this repository. Without it, use the manual workflow. Opening a reference alone makes no YouTube request. A link can still be saved for manual study.

For **manual study**, select a matching **Local video** or save a moment and choose **Add screenshot**. Use only material you have permission to use. PNG, JPEG and WebP files up to 16 MB are resized to fit 1280 × 720 and stored as JPEG in this browser. You can also import your own transcript. Neither local video nor screenshot is uploaded.

1. Choose **Play YouTube**. The control changes to **Pause** during playback. Selecting a still pauses playback in the same viewer. For a continuous filmstrip choose **Local video** and select a matching copy of the same cut. When a creator disables embedding, **Watch ↗** opens YouTube at the selected second.
2. Drag the timeline or scroll over it. Use **←** and **→** for one-second adjustments, **Ctrl/⌘ + scroll** to zoom and **Fit** for the full duration. Keyboard shortcuts work with focus on the atlas controls outside the player and text fields.
3. In **Transcript**, search for a phrase and select a line to jump to it. **Find YouTube captions** uses the optional reader and caches available tracks under `local/captions/`. When no track is loaded, **Import SRT or VTT** accepts a local transcript up to 5 MB.
4. Press **M** for one moment or **I** then **O** for an interval. Choose the site, monument and feature for this shot. Keep what you see separate from the speaker's narration and your interpretation. One video can cover several sites.
5. Expand the transcript excerpt to review nearby lines. Excerpts are capped at 2,000 characters. **Draft narration with AI** sends only that excerpt to Venice after confirmation. The model cannot see the footage. Check the draft against the speaker before saving.
6. **Save moment** captures the marked second or the first second of the interval. The strip shows personal stills in teal and stills from your private video records in gold, sorted by time. Seeks are approximate, so check the frame before citing it.
7. If a capture fails, the note remains saved. Choose **Add screenshot**, or use **Retry frame** with an eligible source or matching **Local video**. Deleting a moment removes its personal still.
8. Replay a saved interval from **Moments**. Search and reopen shots from the assigned site's **My moments**. They also appear in its claims board list with timestamped links. Saved moments are private to this browser.

## Other tools

These older commands remain for specific jobs. They write only to the private `paleoscope.sqlite`, to `local/` or to standard output, never to the dataset.

- `python3 -m paleoscope.research` stages source passages in a private queue (`search`, `add`, `list`, `show`, `run`). It also offers `video`, which prepares a short, silent clip from a local video file you are allowed to share and, with `--send`, asks a video model on OpenRouter for unverified visual leads. It needs FFmpeg or the `imageio-ffmpeg` package. `run` and `video` make paid calls only with `--send`. `extract` and `check` make paid calls immediately.
- `python3 -m paleoscope.campaign SITE` runs a bounded, topic-driven campaign using the `sites` topics in `data/topics.json`. It makes paid calls only with `--send MAX_CALLS`.
- `python3 -m paleoscope.video URL` collects stills and notes for a video reference. It needs the same optional YouTube tooling as online video study. `--site` and `--notes` attach them to a site. Stills are frames of the creator's footage, so the attached record goes to the private layer in `local/videos/` and its frames to `web/media/`; neither enters the public dataset or the static build. A public record in `data/videos/` holds only the video link and the timestamped notes, with no stills. A private record with the same video id replaces it on your device.
