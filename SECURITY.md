# Security and privacy

Paleoscope is a single-user local preview. Keep it on loopback. It has no accounts, access controls between local users or production deployment configuration.

## Local data

- Keep credentials in the process environment or a local secret manager. The CLI reads `OPENROUTER_API_KEY` and `VENICE_API_KEY` only for requested model operations. It does not load a dotenv file.
- The SQLite database includes downloaded passages, pending claims and review decisions. Store backups outside the checkout. Browser storage holds notes, links, personal hypotheses, proposals and bookmarks.
- The preview serves files under `web/`, including local media. Entries from `data/private.psv` are visible in the local library. A Git ignore rule only affects version control. Keep sensitive documents and signed URLs out of both locations.
- Use only trusted catalogue files and local import folders. Review every proposed claim against its source before approving it.

## External requests

Opening a country can request EOX satellite tiles. Close zoom can request elevation tiles from AWS. A site may request preview images from Wikimedia Commons. These services can see the requested tiles or image and your IP address. For fully offline browsing, disconnect from the network and use the bundled layers.

Research searches send a query to Europe PMC. Model operations send the selected source text and relevant claims to the chosen services. Only submit material you have permission to share. See the [research guide](docs/research.md).

## Before pushing

Use `git status --short`, `git diff --cached --stat` and `git diff --cached` to review the exact files and changes. Inspect screenshots for personal details. Scan for secrets locally with a current version of [Gitleaks](https://github.com/gitleaks/gitleaks). Run `gitleaks git --redact .` before pushing committed changes.

If a credential is exposed, revoke or rotate it immediately. Contact the repository owner privately with the affected paths and commit IDs. Do not paste credentials, private data or database dumps into an issue.
