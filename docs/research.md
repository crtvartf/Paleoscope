# Research

[Back to Paleoscope](../README.md)

Paleoscope researches sites and catastrophes with one command, `python3 -m paleoscope.explore`. It reads public sources, asks a model for claims, and keeps a claim only when its quote occurs verbatim in the source. Results go to your private local layer first. You can contribute them to the open dataset afterwards.

## Keys

Research uses paid model APIs with your own keys. Create a `.env` file in the checkout root with permissions only you can read (`umask 077` before creating it, or `chmod 600 .env` afterwards). Git ignores it.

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
- [Tavily](https://tavily.com/) is optional web search for extra leads. Without a key, research uses OpenAlex and Wikipedia only.
- [OpenAlex](https://openalex.org/) supplies the papers in each seed packet. It works without a key, but its anonymous daily allowance covers only a few dozen sites. A free key raises it. When its allowance is spent, the paper search moves to the fallbacks below until OpenAlex resets. Every fallback paper goes through the same check as an OpenAlex paper: its abstract must name the site and read as archaeology. Its credit line says which service supplied it, for example `via Europe PMC`. The batch summary lists the sites that got fallback papers, so you can rerun them on OpenAlex later with `--force --only`. Only when every source is spent does a batch stop at the current site. That site is not written, and the next run starts there.
- Fallback paper sources, in order: [Europe PMC](https://europepmc.org/RestfulWebService) and [Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) (no key; Crossref is asked without a contact address), [Semantic Scholar](https://www.semanticscholar.org/product/api) (used only with `SEMANTIC_SCHOLAR_API_KEY`, sent as a header), [CORE](https://core.ac.uk/services/api) (used only with `CORE_API_KEY`) and [arXiv](https://info.arxiv.org/help/api/) (no key). Coverage of archaeology is thinner than OpenAlex's, especially on Crossref and arXiv.

Variables set in your shell take precedence over the file, including an explicitly empty variable. Use one literal value per line, optionally quoted, with no shell expansion or inline comments. Keys are read when a command needs them, so no restart is required. The browser never receives them. Never paste keys into a site, source, prompt or issue.

## Explore a site

```sh
python3 -m paleoscope.explore "Göbekli Tepe"                 # dry run
python3 -m paleoscope.explore "Göbekli Tepe" --send          # research, write local/research/gobekli-tepe.json
python3 -m paleoscope.explore "Göbekli Tepe" --send --dataset   # write data/research/gobekli-tepe.json instead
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

On your local server, choose **Countries & areas → Areas → Research near map centre**. Pick **One site** from the catalogue, or **Map area** to choose a centre and radius and then up to five places. **Preview sources** runs the same dry run as `explore` and lists the public sources it would read. Model calls start only when you choose **Run research**. **Stop after current request** cancels the remaining work. Results go to your local layer and appear in each site's claims marked **My research**. The website has no research panel because it has no server.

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
