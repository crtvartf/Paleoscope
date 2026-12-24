# Contributing

Thank you for helping. Most contributions are data: a new site, a cited claim, a better date or a catastrophe. Code contributions are welcome too. By contributing you agree that your code is licensed under the AGPL-3.0 ([LICENSE](LICENSE)) and your data under CC BY-SA 4.0 ([LICENSE-DATA](LICENSE-DATA)).

## Rules for claims

- **Every claim cites a source.** `source.url` must be an `https` URL that a reader can open.
- **Researcher claims quote their source verbatim.** The `quote` must occur word for word in the source and be at most 300 characters. A claim a person wrote may leave the quote empty, but it still needs a source.
- **Quote, don't copy.** A quote is a short citation so readers can check the claim. Never paste whole passages, and never add quote offsets, token counts or costs to public files.
- **Observation or interpretation.** Use `observation` for what was recorded and `interpretation` for what someone argues it means. Use `phase` with `young` and `old` in years BP for a dated phase. Record what was actually dated.
- **Keep dissent.** A contested claim is kept with its source. Do not remove a claim because you disagree with it. Add a claim that disputes it, with its own source.
- **No site-specific code.** Nothing in `paleoscope/` or `web/` may branch on, list or special-case a named site. Site traits such as research-only areas, label priority, aliases, places, monuments and corrections live in data, so any site can grow as data accrues. Tests may name sites only as fixture data. `tests/test_generic.py` enforces this.

The full formats are in [Data files](docs/data.md).

## Add a site

**With the researcher.** Run `python3 -m paleoscope.explore "Site name"` for a dry run, then add `--send --dataset`. A name the catalogue does not know is looked up on Wikipedia and Wikidata and becomes a new site with a `record` in `data/research/<slug>.json`. Keys are described in the [research guide](docs/research.md#keys).

**By hand.** Add a row to `data/sites.psv` and at least one cited observation to `data/features.psv`. Add a dated phase to `data/phases.psv` if you have a sourced date. The columns and glyph keys are in [Data files](docs/data.md#catalogue-files). Use a public, representative location and the exact same site name in every file. Then record the new hashes, because the static build refuses unrecorded changes:

```sh
python3 -c "from paleoscope import dataset; dataset.refresh_seeds(['data/sites.psv', 'data/features.psv', 'data/phases.psv'])"
```

To change the `finds`, `summary`, `note`, `form` or `scope` of an existing site, edit it in `data/sites.psv` and add the site, column, old text and new text to `data/retired.json`. Otherwise existing local databases keep the old text. Refresh the hashes of both files.

A `summary` describes what is physically there, not what it was for; see [Writing a description](docs/data.md#writing-a-description). `python3 -m paleoscope.describe apply FILE` writes reviewed descriptions with their `retired.json` entries and hashes in one step.

## Add a claim

- **From your own research.** Research with `explore` or the app's research panel, or add personal claims and feature evidence in the browser. Then use **Private workspace → Export my research** and run `python3 -m paleoscope.dataset merge FILE`. See [Export and merge](docs/research.md#export-and-merge).
- **With the researcher, straight into the dataset.** `python3 -m paleoscope.explore "Site name" --send --dataset`.
- **By hand.** Edit `data/research/<slug>.json`. Compute the claim `id` from the site, source URL and note, then refresh the file's hash:

```sh
python3 -c "from paleoscope import dataset; print(dataset.claim_id('Site name', 'https://example.org/report', 'Your note.'))"
python3 -c "from paleoscope import dataset; dataset.refresh_seeds(['data/research/site-name.json'])"
```

## Add a catastrophe

Run `python3 -m paleoscope.explore --event "Name" --send --dataset`, optionally with `--topic`. Check the new event in `data/events.json`. Its scope and glyph are defaults and may need a hand edit, and an unknown glyph is drawn without an icon. Map geometry is added by hand. See [Explore a catastrophe](docs/research.md#explore-a-catastrophe) and [Events](docs/data.md#events).

## Run the tests

The offline suite needs only Python 3.11 or later.

```sh
python3 -m unittest
```

Tests never make network or model calls and never write to `local/`, `.env` or the SQLite databases. They use temporary directories and mock every request. `tests/test_docs.py` checks that relative links in Markdown files resolve and that no private planning material is published.

## Run the browser checks

The browser checks in `checks/` drive a running server with Playwright. They need Pillow, Playwright for Python and a Chromium-based browser.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install Pillow playwright
```

Set `PALEOSCOPE_BROWSER` to the browser executable if it is not `/usr/bin/brave-browser`. The checks use `http://127.0.0.1:8765` unless you set `PALEOSCOPE_URL`.

The checks expect the public catalogue. Your local research layer adds claims and sites and changes the counts, so run them against a clean copy of the files Git would publish. Stop your own server first, because the copy uses the same port.

```sh
copy=$(mktemp -d)
git ls-files -co --exclude-standard -z | tar --null -T - -cf - | tar -xf - -C "$copy"
(cd "$copy" && python3 atlas.py) &
for check in checks/check_*.py; do python "$check" || break; done
```

Stop the server afterwards. Some checks need network access for map tiles and photographs. Checks that use local video stills need the Git-ignored `web/media/` folder in the copy.

## Pull requests

- Keep each pull request to one change, with a short imperative title such as `Add Laacher See eruption`.
- For data, include the diff of `data/` and `public-seeds.json` and say where the sources come from.
- For code, use only the Python standard library and plain JavaScript modules. There is no build step and no new dependency.
- Add or update a test with each change. Name a test for the behaviour it checks.
- List the tests and checks you ran and their results. Include a screenshot for a visible interface change.
- Keep keys, databases, `local/` and personal details out of commits. See [Security and privacy](SECURITY.md#before-pushing).
