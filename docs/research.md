# Research and sources

[Back to Paleoscope](../README.md)

## Research queue

Run `python3 research.py` from this checkout. The queue lives in the local SQLite database. Each source belongs to one existing site. Stage a public abstract or supply a plain-text passage with its public citation. A search sends the query to [Europe PMC](https://www.ebi.ac.uk/europepmc/webservices/rest/). It returns up to ten results per request, three by default. Some records lack an abstract and some matches are incidental. Inspect the returned IDs before extraction.

```sh
python3 research.py search "Göbekli Tepe" --query '"Gobekli Tepe" AND skull' --limit 2
python3 research.py list
python3 research.py show 2
```

For articles or timestamped transcripts use `python3 research.py add SITE HTTPS_URL TITLE FILE`. Supply up to 32,000 characters per passage. Identical site, URL and text reuse an ID. Only use material you can share with the selected providers. Notebook data stays in the browser.

Use the actual source IDs from your queue in place of 2. Set API keys in the shell. Commands can incur provider charges. Running search, add, list, show, approve or reject makes no model calls.

```sh
python3 research.py extract 2 --provider venice
python3 research.py check 2 --audit
python3 research.py show 2
```

- **Extract** sends the selected passage and site name to [Venice](https://docs.venice.ai/models/gemini-3-5-flash-lite) with `VENICE_API_KEY` or [OpenRouter](https://openrouter.ai/google/gemini-3.5-flash-lite) with `OPENROUTER_API_KEY` (default). Both default to Gemini 3.5 Flash Lite. Override with a provider-specific `--model` supporting structured output. Each source gets one extraction with up to eight claims. All quotes must occur verbatim in the input. A successful empty extraction is recorded too.
- **Check** sends the passage and pending claims to [OpenRouter Decisions](https://openrouter.ai/docs/guides/features/decisions) using `OPENROUTER_API_KEY` and [Gemini Decision 2](https://openrouter.ai/google/gemini-decision-2/) by default. Use `--model typesafe/jev-1.14` for Jev. `--audit` adds existing site feature observations, monument summaries and dating evidence, and works without extraction. Both commands accept multiple source IDs. Completed work is skipped on reruns.
- **Review** compares the passage, claim, quote and two independent scores from 0 to 1. Support asks whether the passage backs the whole claim. Conflict asks whether it directly contradicts it. Both can be low when evidence is missing. Scores measure what this passage says. They cannot establish its accuracy, source independence or archaeological consensus.
- Use `python3 research.py approve CLAIM_ID` after inspecting the evidence, or `python3 research.py reject CLAIM_ID` to discard or retract a claim. Only a scored, explicitly approved extraction appears under **Sources & media → Research**. Reopen the library to see changes. Multiple claims from one URL share an entry. Raw passages, scores and audit results stay local. The workflow leaves dates, glyphs and site descriptions unchanged.

See the [roadmap](../ROADMAP.md) for planned layers.

## Source library

Open **Sources & media** from a site. Choose a populated category and search its titles, links, credits and captions. Try Giza under **Chronology** or Hawara under **Images** and **Videos**. Timestamp links open the video at the cited moment. Selecting a local still opens its full resolution.

`data/media.psv` lists photo credits and external scan links. When a matching preview exists in the ignored `web/media/` folder the server generates a thumbnail locally. Otherwise opening the site can request a small Wikimedia Commons image. External models load only when you follow the link.

At startup SQLite rebuilds the derived library index from sites, phases, video records, `data/media.psv`, `data/references.psv` and an optional Git-ignored `data/private.psv`. Keep your own HTTPS links in that last file using the following format.

```text
site|kind|label|url
Giza|Plans|North elevation|https://example.org/my-plan
```

Use the exact site name and one of **References**, **Chronology**, **Images**, **Videos**, **3D scans**, **Features**, **Monuments** or **Plans**. Restart the preview after editing. External links open at their origin. Adding a link to `private.psv` does not download the file. The local API exposes these links to everyone who can reach the instance. Keep credentials and signed URLs out of this file. The read-only `/api/library` endpoint serves 12 records per page. See [hosting options and costs](../HOSTING.md) for the public and managed service proposal.

## Video references

The optional video importer uses the parent Home workspace and its YouTube tooling. A standalone clone can display reviewed video notes and timestamp links. Local stills are optional. Paleoscope stores the reviewed notes, timestamps and credits in SQLite and publishes full-resolution stills locally. No background model or public write endpoint runs in the atlas.

1. From Paleoscope run `../.tools/venv/bin/python video.py URL`. Inspect the sheet and reference JSON. For closer inspection repeat with `--at 125 320 514` in seconds. Use the resulting folder for attachment.
2. Match an existing site or add a verified row in `data/sites.psv`. Keep proposed dates separate. Prepare a local notes JSON following `data/videos/xwK3XIxTvzU.json`. Each photos or moments entry pairs seconds with a short observation or attributed interpretation. Use only frames seen in the selected folder. Include independent sources as label and HTTPS link pairs.
3. Run `../.tools/venv/bin/python video.py URL --folder FOLDER --site NAME --notes NOTES.json`. Refresh the atlas and verify the site and timestamp links. Repeating the import updates the same video. A video belongs to one primary site. To restore local pictures on a new installation use the same command with the saved JSON as notes and omit the folder. Availability and resolution depend on YouTube. Keep media and raw captions out of Git.
