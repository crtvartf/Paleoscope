# Security and privacy

Paleoscope runs as a single-user local server on loopback, or as a static website built from the public files. The local server has no accounts and no access control between local users. Keep it on loopback. It answers only requests addressed to `127.0.0.1` or `localhost`.

## Public and private

The boundary is between the open dataset and your local files.

- **Public:** everything Git tracks, including `data/`, the research dataset in `data/research/`, `data/events.json` and `public-seeds.json`. The static website is built only from these files. Anything you merge into `data/` becomes public when you push it.
- **Private:** `local/` (your research layer in `local/research/`, private run reports in `local/ai/`, captions and video metadata), the SQLite databases `paleoscope.sqlite` and `paleoscope.core.sqlite`, `.env` and the optional `data/private.psv`. Git ignores all of these, and the static build never reads them.
- **In your browser:** personal sites, notes, sources, boards, feature proposals, video moments, screenshots and bookmarks. Clearing site data removes them. **Save backup** writes an encrypted `.paleo` file. **Export my research** writes an unencrypted JSON file meant for sharing, so check it before you send it.

Public files never contain full passages, quote offsets, token counts or costs. Paid `explore` runs keep those in the private report under `local/ai/curiosity_v3/` and in `paleoscope.sqlite`.

## Keys

Store `VENICE_API_KEY`, `OPENROUTER_API_KEY` and the optional `TAVILY_API_KEY` in the process environment or in the Git-ignored `.env` in the checkout root. Keep the file readable only by you and outside `web/`. Commands read it when they need a key. Shell variables take precedence. The browser never receives keys.

## Local data

- The local server serves files under `web/`, including local media in `web/media/`. Links in `data/private.psv` are visible to anyone who can reach the server. Keep sensitive documents and signed URLs out of both. A Git ignore rule only affects version control.
- Video moments and their excerpts stay in browser storage. Personal screenshots and thumbnails use IndexedDB. Downloaded caption tracks are kept under `local/captions/`. Local video files and imported subtitle tracks are read in the browser.
- Use only trusted data files and exported research files. `python3 -m paleoscope.dataset merge` validates a file's structure, not the truth of its claims. Read the claims and their sources before merging.

## External requests

Opening a country can request EOX satellite tiles. Close zoom can request elevation tiles from AWS. A site may request preview images from Wikimedia Commons. These services can see the requested tiles or image and your IP address. For fully offline browsing, disconnect from the network and use the bundled layers.

On the hosted beta, **Send** submits the feedback text to the site's Cloudflare Worker. The Worker uses the connection IP for rate limiting. The private inbox stores the message under a timestamp and random ID for 30 days. It does not record the IP, your view, or your workspace. There is no public inbox reader.

Research makes these requests:

- **A dry run** of `explore`, and **Preview sources** in the app, can send the site or event name to Wikipedia and OpenAlex to build a free seed packet, and to Wikidata to place a site that is not in the catalogue. They make no paid calls. When OpenAlex's daily allowance is spent, the same paper searches go to Europe PMC, Crossref and arXiv instead, and to Semantic Scholar and CORE if you set their keys. Each search sends the site name and search words only.
- **`explore --send`** and **Run research** also send search queries to OpenAlex, and to Tavily when you have a key. They send each selected passage with its title, URL and the site name to Venice. Unless you pass `--no-vision`, they download up to three photographs and send each one, with the site name, to OpenRouter.
- **Draft narration with AI** in video study sends the displayed transcript excerpt to Venice after confirmation. Check the excerpt for private information first.
- The older `paleoscope.research` and `paleoscope.campaign` commands send passages to Venice and OpenRouter as described in the [research guide](docs/research.md#other-tools).

Only submit material you have permission to share. Providers may charge for each request.

**Video study** opens local records. Online caption retrieval and frame capture use optional tooling outside this repository. It checks visibility and embedding permission first, which discloses the video ID. Public, embeddable videos play through a separate loopback player. Embedding permission does not grant download or redistribution rights. See [YouTube’s terms](https://www.youtube.com/static?template=terms).

## Before pushing

Use `git status --short`, `git diff --cached --stat` and `git diff --cached` to review the exact files and changes. Check that nothing from `local/`, `.env` or a database is staged. Inspect screenshots for personal details. Scan for secrets with a current version of [Gitleaks](https://github.com/gitleaks/gitleaks): run `gitleaks git --redact .` before pushing committed changes.

If a credential is exposed, revoke or rotate it immediately. Report the affected paths and commit IDs to the maintainers privately. Do not paste credentials, private data or database dumps into a public issue.
