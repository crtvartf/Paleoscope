# Security and privacy

Paleoscope is a single-user local preview. Keep it on loopback. It has no accounts, access controls between local users or production deployment configuration.

## Local data

- Store `OPENROUTER_API_KEY` and `VENICE_API_KEY` in the process environment or the Git-ignored `.env` beside `research.py`. Keep the file owner-only and outside `web/`. The CLI and local research worker read this file on demand. The browser never receives keys. Shell variables take precedence.
- The SQLite database includes downloaded passages, pending claims and review decisions. Store backups outside the checkout. Browser storage holds personal sites, notes, links, personal hypotheses, proposals and bookmarks.
- The preview serves files under `web/`, including local media. Entries from `data/private.psv` are visible in the local library. A Git ignore rule only affects version control. Keep sensitive documents and signed URLs out of both locations.
- Use only trusted catalogue files and local import folders. Review every proposed claim against its source before approving it.

## External requests

Opening a country can request EOX satellite tiles. Close zoom can request elevation tiles from AWS. A site may request preview images from Wikimedia Commons. These services can see the requested tiles or image and your IP address. For fully offline browsing, disconnect from the network and use the bundled layers.

The map AI tab searches OpenAlex by name on preview. Run research authorizes model requests for the previewed publications. Reports and lead queues stay under `local/ai/`. CLI searches send a query to Europe PMC by default or OpenAlex with `--index openalex`. Research sends each selected passage, source type and catalogue site details (name, country, coordinates and monument names) to the researcher on Venice and the verifier on OpenRouter by default. The researcher also receives the locator. The verifier receives claims, quotations and proposed tests, plus catalogue evidence when using `--audit`. Batch research requires `--send`. Standalone `extract` and `check` can send immediately. The video command processes trusted local footage with FFmpeg and sends a silent excerpt to OpenRouter only with `--send`. Check the clip for identifying details or sensitive locations. Only submit material you have permission to share. See the [research guide](docs/research.md).

## Before pushing

Use `git status --short`, `git diff --cached --stat` and `git diff --cached` to review the exact files and changes. Inspect screenshots for personal details. Scan for secrets locally with a current version of [Gitleaks](https://github.com/gitleaks/gitleaks). Run `gitleaks git --redact .` before pushing committed changes.

If a credential is exposed, revoke or rotate it immediately. Contact the repository owner privately with the affected paths and commit IDs. Do not paste credentials, private data or database dumps into an issue.
