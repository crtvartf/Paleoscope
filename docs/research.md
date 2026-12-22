# Research and sources

[Back to Paleoscope](../README.md)

## Local credentials

Run commands from the Paleoscope checkout. Open the private `.env` in the checkout root in a text editor. If setting up a new clone, create that file with owner-only permissions (`umask 077` before creating it, or `chmod 600 .env` on Unix). Fill in the two lines below. Never paste keys into a site, source, prompt or issue.

```dotenv
VENICE_API_KEY=
OPENROUTER_API_KEY=
```

The default pipeline needs both keys. [Venice](https://docs.venice.ai/guides/getting-started/generating-api-key) handles research and [OpenRouter](https://openrouter.ai/docs/api/reference/authentication) handles verification. Short clip analysis uses OpenRouter. Optional transcript drafts in the atlas use Venice. Shell variables override the file, including an explicitly empty variable. Use one literal value per line, optionally quoted. No shell evaluation, expansion or inline comments. The CLI reads credentials on demand. No restart is required.

## Research on the map

Open **Countries & areas → Areas → Research near map centre**. Choose **One site** for the catalogue picker or **Map area** to pick a centre and radius. Catalogue records and approximate leads appear separately. Choose up to five places. Area lookup is local. For a fresh installation, build the optional lead index from a local p3k14c CSV or regional subset with `python3 -m paleoscope.lead_index path/to/samples.csv`. The index groups named locations with samples at least 4,000 uncalibrated radiocarbon years old. Verify aliases, coordinates and sample context before creating a site.

**Preview sources** searches OpenAlex by name and ranks abstracts for the chosen topic. **Run research** uses at most three previewed sources per place and two model requests per source. Up to three places run concurrently. Completed checks are reused. The worker can stop early when findings cover the chosen topic. Cancellation allows in-flight requests to finish.

The shortlist and flagged drafts are both available for review. Review catalogue claims with the CLI. Lead queues and the last completed report stay under `local/ai/`. An observation from a lead can prefill a personal site for review. Research never publishes a site automatically.

## Research queue

Start with a catalogue site. Personal sites and notebook entries stay in the browser and are outside the CLI queue. By default, search sends the query and search parameters to [Europe PMC](https://www.ebi.ac.uk/europepmc/webservices/rest/). It requests three records by default, up to ten. Records without abstracts are skipped. Inspect the results for incidental mentions.

```sh
python3 -m paleoscope.research search "Göbekli Tepe" --query '"Gobekli Tepe" AND skull' --limit 2
python3 -m paleoscope.research list
python3 -m paleoscope.research show 2
```

For archaeological material, try [OpenAlex](https://openalex.org/) with a geographic or period qualifier for ambiguous names.

```sh
python3 -m paleoscope.research search Troy --index openalex --query "Troy Anatolia Bronze Age" --limit 2
```

This sends a search to OpenAlex and ranks up to 20 abstracts locally. It checks spelling variants, archaeological terms and repeated sources. It can miss aliases, non-English terms and records with incomplete metadata. The quoted text comes from reconstructed abstract positions. Verify it against the original publication before approval. See [the Türkiye comparison](turkiye-research.md) for what worked and where the models failed.

Replace the example IDs with the IDs printed by your search or import. The local queue stores passages and claims in SQLite. To preview paid work, select the exact passages to process.

```sh
python3 -m paleoscope.research run 1 2
```

The preview shows models, input characters and the maximum number of model requests. It sends nothing. To extract and check those passages, repeat with `--send`. The defaults are [DeepSeek V4.1 Flash Uncensored on Venice](https://venice.ai/models/deepseek-v4-1-flash-uncensored) for research and [Gemini Decision 2 on OpenRouter](https://openrouter.ai/google/gemini-decision-2) for verification. The optional `--provider openrouter` switches extraction to Gemini 3.5 Flash Lite. The batch command also accepts explicit model overrides with `--model` and `--judge`.

```sh
python3 -m paleoscope.research run 1 2 --send
python3 -m paleoscope.research show 1 2
```

Each new passage can trigger one extraction and one check. Both models receive the passage, source type, site name, country, coordinates and known monument names. The researcher also receives the locator. The verifier sees the proposed claims, quotes and tests. Successful extractions are committed before checking, so a failed check can resume without repeating the extraction. Character counts exclude prompts and generated claims. Providers may bill for both input and output. Numeric usage and cost fields, when returned, go to stderr. Check provider billing for actual spend. Missing figures do not mean zero cost.

## Source handling

Use a public HTTPS citation and a local UTF-8 text file. This command stages the text without fetching the URL or sending it to a model.

```sh
python3 -m paleoscope.research add Giza https://example.org/report "Field report" local/report.txt \
  --kind report --credit "Survey team, 2025" --locator "Section 4, pp. 36–40" --weight direct --split
```

- **Type** can be `report`, `catalogue`, `article`, `abstract`, `transcript`, `field-notes` or the default `excerpt`. Attribute narration to the speaker and distinguish it from what the footage shows.
- **Length** is limited to 32,000 characters per passage. `--split` accepts up to 320,000 characters and prefers paragraph, line and word boundaries. Review the character ranges before sending. If an argument spans a boundary, stage a self-contained passage that includes its qualifications.
- **Credit and locator** identify authors, institutions, publication dates, pages or timestamps. These fields become visible alongside approved claims. Include only public attribution. Europe PMC records carry available authors, journal and year.
- **Weight** sorts the review list. Use `direct` for a first-hand record of the specific observation, `context` for interpretation, `lead` for material needing corroboration and `unrated` when undecided. Abstracts start as leads. Weight never changes model scores or approves a claim.
- **Independence** needs human review. Two excerpts from one report, or videos quoting that report, still share one underlying source. Identical site, URL and text reuse the original record and its metadata. Approved passages with the same site and URL share a library entry.

## Separate extraction, checking and approval

The individual `extract` and `check` commands below can incur charges immediately. Use them for a single step or a catalogue audit. Search, add, list, show, approve and reject make no model calls.

```sh
python3 -m paleoscope.research extract 2
python3 -m paleoscope.research check 2 --audit
python3 -m paleoscope.research show 2
```

**Research.** DeepSeek starts with observations and can propose a hypothesis when the passage warrants one. It must give a specific test that could distinguish the explanation from an alternative. It must separate sample dates from construction, and consider reuse, repair and other explanations. The prompt asks for up to three claims with verbatim excerpts. A failed quotation is discarded individually. If none survive, extraction stops for review or retry. The researcher can return zero claims.

**Verification.** [OpenRouter Decisions](https://openrouter.ai/docs/guides/features/decisions) checks whether the passage discusses the target, even with no claims. Run `python3 -m paleoscope.research check 2` before extraction for a source-only check. Adding `--audit` also compares existing catalogue features, monuments and dating evidence against the passage. Audit results cannot be published. Both commands accept multiple IDs and skip completed work.

**Review.** Inspect `site_score` and each claim’s `screen` in `show`. A paper on Giza and Saqqara can pass the passage check while a Saqqara find attributed to Giza fails the claim check. These thresholds are provisional screening rules. A high score cannot establish the truth of a source or independence from other reports.

| Check | Question | Shortlist guideline |
| --- | --- | --- |
| Site | Does the passage substantively discuss the site or one of its monuments? | ≥ 0.85 |
| Attribution | Does this particular claim belong to that site? | ≥ 0.85 |
| Support | Does the passage support the full claim, including its qualifications? | ≥ 0.85 |
| Conflict | Does the passage contradict the claim? | ≤ 0.10 |
| Grounding | Is there concrete evidence and, for a hypothesis, a meaningful way to test it? | ≥ 0.80 |

A missing, invalid or refused answer leaves the check incomplete. Retry the same batch to resume. Older two-score approvals need a new check and fresh human review.

Use `python3 -m paleoscope.research approve CLAIM_ID` after inspecting an `eligible` claim, or `python3 -m paleoscope.research reject CLAIM_ID` to discard or retract one. To accept a flagged claim after independent review, use `python3 -m paleoscope.research approve CLAIM_ID --reason "Your review rationale"`. The reason stays private. A missing verbatim quotation, an unresolved known namesake or a hypothesis without a test still requires correction. Only explicitly approved summaries and their citations appear under **Sources & media → Research**. Source interpretations and agent hypotheses carry distinct labels. The atlas omits raw passages, quotes, proposed tests, scores and audit results. Reopen the library to see changes. Dates, glyphs and site descriptions stay unchanged.

## Source library

Open **Sources & media** from a site. Choose a populated category and search its titles, links, credits and captions. Try Giza under **Chronology** or Hawara under **Images** and **Videos**. Timestamp links open the video at the cited moment. Selecting a local still opens its full resolution.

`data/media.psv` lists photo credits and external scan links. When a matching preview exists in the ignored `web/media/` folder the server generates a thumbnail locally. Otherwise opening the site can request a small Wikimedia Commons image. External models load only when you follow the link.

At startup SQLite rebuilds the derived library index from sites, phases, video records, `data/media.psv`, `data/references.psv` and an optional Git-ignored `data/private.psv`. Keep your own HTTPS links in that last file using the following format.

```text
site|kind|label|url
Giza|Plans|North elevation|https://example.org/my-plan
```

Use the exact site name and one of **References**, **Chronology**, **Images**, **Videos**, **3D scans**, **Features**, **Monuments** or **Plans**. Restart the preview after editing. External links open at their origin. Adding a link to `private.psv` does not download the file. The local API exposes these links to everyone who can reach the instance. Keep credentials and signed URLs out of this file. The read-only `/api/library` endpoint serves 12 records per page. See [hosting options and costs](../HOSTING.md) for the public and managed service proposal.

## Video study

Open **Sources & media → + Add source** on a site and paste a YouTube link into the source link field. Paleoscope selects **Video** automatically. Choose **Save & study**. A timestamp in a shared link sets the starting position. The link stays in **My sources**. For a worked example, open **Hawara → Sources & media → Videos → Study video**.

Playback, online caption and frame requests, and command-line collection and attachment require a public video with embedding explicitly enabled. The local Home installation checks YouTube metadata before each online action. Private, unlisted, blocked and unverifiable videos cannot be processed automatically. Opening a reference alone makes no YouTube request. A link can still be saved for manual study.

For **manual study**, select a matching **Local video** or save a moment and choose **Add screenshot**. Use only material you have permission to use. PNG, JPEG and WebP files up to 16 MB are resized to fit 1280 × 720 and stored as JPEG in this browser. You can also import your own transcript. Neither local video nor screenshot is uploaded.

1. Choose **Play YouTube**. The control changes to **Pause** during playback. Selecting a still pauses playback in the same viewer. Choose **Play** to resume from that still. Where reviewed stills are available, their labels give the actual frame times. For a continuous filmstrip choose **Local video** and select a matching copy of the same cut. The browser samples ten previews across the visible interval as you zoom. When a creator disables embedding, **Watch ↗** opens YouTube at the selected second. To return to the same point in Paleoscope, copy a timestamped share link from YouTube and paste it into Video Study outside a text field. The two tabs do not sync automatically.
2. Drag the timeline or scroll over it. Use **←** and **→** for one-second adjustments, **Ctrl/⌘ + scroll** to zoom and **Fit** for the full duration. Keyboard shortcuts work with focus on the atlas controls outside the player and text fields.
3. In **Transcript**, search for a phrase and select a line to jump to it. **Find YouTube captions** uses the optional Home reader and caches available tracks locally. When no track is loaded, **Import SRT or VTT** accepts a local transcript up to 5 MB. Imported tracks last for this session. You can also work entirely by hand.
4. Press **M** for one moment or **I** then **O** for an interval. Choose the site, monument and feature for this shot. Keep what you see separate from the speaker's narration and your interpretation. One video can cover several sites.
5. Expand the transcript excerpt to review nearby lines for a point or overlapping lines for a range. Excerpts are capped at 2,000 characters. **Draft narration with AI** sends only that excerpt to Venice after confirmation. The model cannot see the footage. Check the draft against the speaker before saving.
6. **Save moment** captures the marked second or the first second of the interval. The strip shows personal stills in teal and catalogue stills in gold, sorted by time. Select a mark to view its frame. Select a thumbnail to see its description. Capture uses the selected local file first, then an exact local still if available, then the Home YouTube reader. A nearby preview is never substituted for a missing screenshot. Seeks are approximate, so check the frame before citing it.
7. If a capture fails, the note remains saved. Choose **Add screenshot**, or use **Retry frame** with an eligible source or matching **Local video**. You can also use this to add stills to older notes. Deleting a moment removes its personal still.
8. Replay a saved interval from **Moments**. Expand **Transcript** under a note to read the saved excerpt. Search and reopen shots from the assigned site's **My moments**. They also appear in its claims board list with timestamped links. Saved moments are private to this browser. Removing a source link leaves the moments intact. Cards already placed on a board retain their own copy.

## Short video analysis

For footage you can share, select a short interval from a local MP4, MOV, WebM or MKV file. The public URL supplies attribution. It is not a download instruction. Use the existing YouTube workflow below for public-video frames and captions.

```sh
../.tools/venv/bin/python -m paleoscope.research video Giza https://example.org/footage "Temple walkthrough" \
  local/visit.mp4 --credit "Camera operator, 2025" --start 120 --seconds 20
```

The default preview prepares a temporary, silent MP4 at one frame per second, up to 640 pixels per side. It reports the actual duration and bytes without uploading. Choose 1–60 seconds. Use system FFmpeg or Python with `imageio-ffmpeg` as in the Home virtual environment.

Repeat with `--send` to submit that one clip and the site name to [Gemma 4 26B A4B](https://openrouter.ai/google/gemma-4-26b-a4b-it) through [OpenRouter video input](https://openrouter.ai/docs/guides/overview/multimodal/videos). An override via `--model` must support video. Providers and prices can change. Each send is a new request. Redirect stdout to a private file, for example `> local/clip-notes.json`, to retain the result.

The JSON contains unverified visual leads with approximate seconds from the original file. Check these against the footage. The model can mistake reconstructions for site footage or miss brief details between samples. No audio, source URL or author credits are included in the model prompt. The CLI publishes nothing from this step. Keep transcript claims and their verbatim quotations separate.

## Video references

The optional video importer uses the parent Home workspace and its YouTube tooling. A standalone clone can display reviewed video notes and timestamp links. Local stills are optional. Paleoscope stores the reviewed notes, timestamps and credits in SQLite and publishes full-resolution stills locally. Attaching a reference with captions also caches the track in the Git-ignored `local/captions/` directory. Model requests require an explicit action.

1. From Paleoscope run `../.tools/venv/bin/python -m paleoscope.video URL`. Inspect the sheet and reference JSON. For closer inspection repeat with `--at 125 320 514` in seconds. Use the resulting folder for attachment.
2. Match an existing site or add a verified row in `data/sites.psv`. Keep proposed dates separate. Prepare a local notes JSON following `data/videos/xwK3XIxTvzU.json`. Each photos or moments entry pairs seconds with a short observation or attributed interpretation. Use only frames seen in the selected folder. Include independent sources as label and HTTPS link pairs.
3. Run `../.tools/venv/bin/python -m paleoscope.video URL --folder FOLDER --site NAME --notes NOTES.json`. Refresh the atlas and verify the site and timestamp links. Repeating the import updates the same video. A video belongs to one primary site. To restore local pictures on a new installation use the same command with the saved JSON as notes and omit the folder. Availability and resolution depend on YouTube. Keep media and raw captions out of Git.

## Dating evidence

Record the object or event actually dated. Surface finds may suggest activity. Nearby finds alone establish no construction order. An undisturbed deposit sealed by a foundation can establish that the deposit came first. Its contents can be older than deposition. Lower elevation alone does not establish that sequence. Preserve an author’s chronological interpretation separately from an observation. Model advice and keyword checks can both miss context. Inspect the original excavation record before transferring a date to another feature.

## Deep site research

Open **Giza → Claims board** in the local edition. The default list includes shortlisted drafts. Select **Needs review** to see drafts with questions about location, wording, evidence or chronology. Open **Sources** on a draft for its excerpt, locator, authors and claim ID. Search the text, select a topic or compare paired statements. These are private candidates for human review. The public snapshot excludes them. The original Preview sources workflow remains a small, separate search.

Run a campaign from this directory. The first three commands make no paid model requests. Discovery sends public site names and topic queries to OpenAlex. The full-paper reader accepts versioned PubMed Central identifiers from a fixed public archive. It requires explicit CC BY 4.0, author metadata and a site or known monument match. Review the paper and its relevance before adding it.

```sh
python3 -m paleoscope.campaign Giza --discover
python3 -m paleoscope.campaign Giza --paper PMC11920056.1 "Khufu · scanning"
python3 -m paleoscope.campaign Giza --gaps
python3 -m paleoscope.campaign Giza --target 200 --send 40
python3 -m paleoscope.campaign Giza
python3 -m paleoscope.campaign Giza --json > local/ai/giza-review.json
```

- **Bounded execution.** The target is a cumulative number of screened drafts. The send limit covers paid requests for one invocation, including checks and comparisons. A passage may yield multiple drafts. The default is three workers. Use one process per queue. Rerun to resume. Completed stages persist, pending checks go first, and sources with fewer processed passages have priority. Interrupted provider calls may be billed again on retry. Auth, credit and rate-limit errors stop the batch. No background scheduler runs.
- **Discovery.** Giza has a dedicated monument and subject plan. Other sites use catalogue monuments and general archaeological topics. Searches are cached until `--refresh`. The gaps pass follows up topics with fewer than three matching cited URLs. Some repository identifiers and speculative title patterns are held for separate review. Explicit `--include-leads` processes them under the same evidence checks. This coarse filter does not establish peer review or reliability.
- **Evidence.** Venice extracts observations and testable hypotheses. Exact quotation checks exclude article context used only for identification. Gemini Decision 2 screens site relevance, attribution, support, conflict and grounding. Review the original study before approval. Exact wording matches within a category share a display entry with multiple citations. Similar wording triggers comparison, with a second decision when call budget remains. This can miss paraphrases or disagreements. Related statements stay separate. Coverage counts distinct document URLs per keyword topic. They can refer to the same study. Suggested glyphs and measurements in JSON are search hints only.
- **Privacy and costs.** Campaign tables live in the private SQLite database. Only passages registered through campaign discovery or the paper reader enter this queue. Keep JSON exports private. Usage reports distinguish priced responses from calls with token counts only. Avoid treating missing charges as zero.

### Giza benchmark

The first campaign ran 25 searches, registered 149 document URLs and processed 226 passages from 73 URLs. Of 574 proposed claims, 259 failed attribution or site checks, 74 lacked grounding, 39 lacked support and two conflicted with their own source. The 200 remaining drafts comprised 192 observations and eight hypotheses from 30 URLs. Five papers supplied 164 drafts. Six comparison pairs were assessed as related details. The benchmark measures screening throughput, not archaeological accuracy. Prioritize independent field reports, especially for the Sphinx, boats and dating, before expanding the chamber literature.

### Curiosity v3

`paleoscope.curiosity_v3` merges the deterministic-first curiosity engine with the flagship projection. It preserves v1 (`paleoscope.flagship`) and v2 (`paleoscope.curiosity`) unchanged and writes separate artifacts under `local/ai/curiosity_v3/`.

```sh
python3 -m paleoscope.curiosity_v3 Derinkuyu --out local/ai/curiosity_v3/Derinkuyu.dry.json
python3 -m paleoscope.curiosity_v3 Derinkuyu --send --discover --compare --out local/ai/curiosity_v3/Derinkuyu.live.json
python3 -m paleoscope.curiosity_v3 Derinkuyu --send --discover --tavily --compare --out local/ai/curiosity_v3/Derinkuyu.live-tavily.json
python3 -m paleoscope.curiosity_v3 --import-report local/ai/curiosity_v3/Derinkuyu.live-tavily.json --db paleoscope.sqlite
python3 -m paleoscope.flagship --v3 --site Derinkuyu --send --discover --tavily
```

- **Dry-run is deterministic.** Without `--send`, the run reads cached flagship packets and never touches the network, models or Tavily.
- **Bounded exploration.** The v2 budget applies to passages, sources, claims, model calls, rounds, `Q -> D` loops, `S -> D` loops and wall time. Stagnation stops repeated rounds.
- **Merged output.** Each accepted record keeps the v3 canonical fields (`probe`, `score`, `socialStatus`, start/end offsets, `sourceClass`) and gains a flagship-compatible projection (`note`, `glyph`, `young`, `old`). `flagshipValid` marks rows accepted by `flagship.valid()`. Invalid rows stay in the v3 report but are excluded from `merged.flagshipClaims`. Promotion writes `local/ai/flagship/<site>.v3.result` without changing the v1 `.0.result`; the atlas overlay prefers `.v3.result` when present.
- **Photos.** Cached Commons rights from `local/ai/flagship/images/` are reused. No remote image metadata is fetched in dry-run. `--vision --send` optionally asks Gemma on OpenRouter for unverified visual leads; these are never accepted claims.
- **Measurement.** Every report includes `tokens` (`prompt_tokens`, `completion_tokens`, `total_tokens`, `cost`, `priced`) and `usage.wallSeconds`, alongside v2's `usage.seconds`, calls, passages and stop reason.
- **Tavily (optional).** `--tavily --send` queries Tavily when `TAVILY_API_KEY` is set in the environment or `.env`. Tavily results are leads only: they are cached and still pass exact-quote, site and namesake checks. Without a key the run continues with OpenAlex and reports `tavily.enabled: false`.
- **Independent voices.** Scholarly and institutional leads remain primary. A bounded 25% exploratory quota (one of four queries, or two of eight) deliberately searches for substantive independent or single-author field reports and alternative readings. Independent leads need a site-anchored title, a real article path, sufficient length and concrete probe vocabulary; platform posts also require explicit attribution. They are marked `sourceClass: "independent"` and their claims stay attributed observations or interpretations rather than established fact. Sensational, conspiracy and low-quality hosts remain rejected.
- **Front matter filter.** Thesis front matter (degrees, approvals, page counts, "this thesis attempts...") is rejected during deterministic extraction, model validation and DB import. Older reports can be cleaned with the same `is_thesis_metadata` check before promotion.
- **Private DB import.** `--db-import` or `--import-report` writes `research_runs` and `research_run_claims` rows, registers v3 sources and pending claims with `origin='curiosity_v3'`, including `research_sources.source_class` and `research_runs.tavily`. Imported claims appear on the local claims board as `unchecked`, but never enter the public Research library until approved with `paleoscope.research approve`. Existing `worker` claims and the public snapshot are unchanged.

`research_runs` stores one row per run: site, mode, start time, seconds, stop reason, source/passage/call counts, token totals, cost, budget, usage, ledger, queue, fingerprint and the Tavily summary (`tavily`). `research_run_claims` links each run to its claims with probe, score, social status and quote offsets. `research_sources.source_class` records `curated`, `independent` or `other` provenance.

## Private shortlist worker

Run `python3 -m paleoscope.flagship` to cache the shortlist source packets under
`local/ai/flagship/` (requires Beautiful Soup). Run
`python3 -m paleoscope.flagship --send --pictures` to spend Venice credits on extraction,
a second pass with the same model, and gap checks, then retrieve Commons credits.
Use `--pictures` alone to retry missing metadata without inference.
A completed batch is reused on rerun. Keep its input packet unchanged.
Do not run two writers on the same cache.

Reload the local atlas to see the latest complete batches. Touch
`local/ai/flagship/paused` and reload to disable the overlay. Remove that
file to re-enable it. The CLI writes structured drafts only. The preview
checks exact excerpts and projects observations, phases and source references.
Interpretations stay off feature glyphs. Unlocated components stay in
Monuments. Image selection uses captions and file metadata, with remote
previews loaded by the browser. The process does not inspect image pixels.
Treat all output as unreviewed. A second pass by the same model is not
independent corroboration. Keep source packets, excerpts and output local.
Nothing here approves redistribution or changes the public seed database.
