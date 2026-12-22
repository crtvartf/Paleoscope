# Security and privacy

Paleoscope is a single-user local preview. Keep it on loopback. It has no accounts, access controls between local users or production deployment configuration.

## Local data

- Store `OPENROUTER_API_KEY` and `VENICE_API_KEY` in the process environment or the Git-ignored `.env` in the checkout root. Keep the file owner-only and outside `web/`. The CLI and local research worker read this file on demand. The browser never receives keys. Shell variables take precedence.
- The private atlas SQLite database includes downloaded passages, pending claims and review decisions. Store backups outside the checkout. Browser storage holds personal sites, notes, links, personal hypotheses, proposals and bookmarks.
- Video moments and their excerpts stay in browser storage. Personal screenshots and thumbnails use IndexedDB. Clearing site data removes them. The preview keeps downloaded caption tracks under `local/captions/`. Local video files and imported subtitle tracks are read in the browser. Closing the workspace releases the file references.
- The preview serves files under `web/`, including local media. Entries from `data/private.psv` are visible in the local library. A Git ignore rule only affects version control. Keep sensitive documents and signed URLs out of both locations.
- Use only trusted catalogue files and local import folders. Review every proposed claim against its source before approving it.

## External requests

Opening a country can request EOX satellite tiles. Close zoom can request elevation tiles from AWS. A site may request preview images from Wikimedia Commons. These services can see the requested tiles or image and your IP address. For fully offline browsing, disconnect from the network and use the bundled layers.

The map AI tab searches OpenAlex by name on preview. Run research authorizes model requests for the previewed publications. Reports and lead queues stay under `local/ai/`. CLI searches send a query to Europe PMC by default or OpenAlex with `--index openalex`. Research sends each selected passage, source type and catalogue site details (name, country, coordinates and monument names) to the researcher on Venice and the verifier on OpenRouter by default. The researcher also receives the locator. The verifier receives claims, quotations and proposed tests, plus catalogue evidence when using `--audit`. Batch research requires `--send`. Standalone `extract` and `check` can send immediately. The video command processes trusted local footage with FFmpeg and sends a silent excerpt to OpenRouter only with `--send`. Check the clip for identifying details or sensitive locations. Only submit material you have permission to share. See the [research guide](docs/research.md).

**Video study** opens local records. The Home reader checks visibility and embedding permissions before online playback, caption retrieval, remote frame capture or CLI collection. These checks disclose the video ID. Public, embeddable videos play through a separate loopback player. Frame requests disclose the timestamp. If verification fails or embedding is restricted, use material you have permission to supply locally. Manual screenshots stay in this browser. Metadata stays under `local/video/`. The server discards temporary frame files after processing. Embedding permission does not grant download or redistribution rights. See [YouTube’s terms](https://www.youtube.com/static?template=terms). **Draft narration with AI** sends the displayed transcript excerpt to Venice after confirmation and may incur charges. Check the excerpt for private information before sending.

## Before pushing

Use `git status --short`, `git diff --cached --stat` and `git diff --cached` to review the exact files and changes. Inspect screenshots for personal details. Scan for secrets locally with a current version of [Gitleaks](https://github.com/gitleaks/gitleaks). Run `gitleaks git --redact .` before pushing committed changes.

If a credential is exposed, revoke or rotate it immediately. Contact the repository owner privately with the affected paths and commit IDs. Do not paste credentials, private data or database dumps into an issue.
