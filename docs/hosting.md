# Hosting

[Back to Paleoscope](../README.md)

Anyone can host the Paleoscope website. It is a folder of static files with no server code, database or keys.

## Build

From a checkout, run

```sh
python3 -m paleoscope.publish OUT
```

`OUT` must not exist yet. Without an argument the build goes to `local/public/`. The build:

- copies the public data files and checks each against its hash in `public-seeds.json`. It stops with `Unreviewed public seed: NAME` if a file changed since its hash was recorded. See [public-seeds.json](data.md#public-seedsjson).
- runs the catalogue in a clean temporary copy and writes `atlas.json` with every site, the research dataset, the events and the map areas, plus `sources/` and `doggerland.json`.
- copies the JavaScript, CSS, fonts and map layers, and marks `index.html` as the public edition.
- writes `_headers` with the security headers and a Content Security Policy, and a `404.html`.

The build reads only files in the repository. It never reads your SQLite databases, `.env` or `local/`, so your private research and keys stay out of it.

## Faster first visit

For the production build, install `jpegtran` from libjpeg-turbo and run `python3 -m paleoscope.publish OUT --fast-start`. The browser starts the catalogue and borders as soon as the page arrives. It loads the visible terrain at the original resolution and reuses tiles as you move. Shared map links start at the saved camera.

The publisher crops the original JPEG without recompression and stores exact country coordinates as integer differences. Only the versioned files under `assets/terrain/` get a year of immutable caching. Keep the original country file and terrain image in the upload for browsers that cannot load the new files.

To test a served build with Playwright, set `PALEOSCOPE_URL` to the site origin and run `python3 checks/check_first_view.py`.

## Serve

Upload the contents of `OUT` to any static host. Some hosts apply `_headers` automatically. On others, set the same headers in the host's configuration. To try the build on your machine:

```sh
python3 -m http.server 8000 --bind 127.0.0.1 --directory OUT
```

Then open [http://127.0.0.1:8000](http://127.0.0.1:8000).

## Optional Cloudflare feedback inbox

The static build and local atlas hide the feedback button by default. To accept messages on a Cloudflare Worker, create a private Workers KV namespace for feedback. Copy [the example configuration](../cloudflare/wrangler.example.json) to `local/wrangler.json`, set your Worker name and replace the namespace ID. Keep the configuration and Worker code outside the assets folder.

Build into a fresh output directory and test locally with Wrangler.

```sh
python3 -m paleoscope.publish local/public --fast-start --feedback
npx wrangler dev --local --config local/wrangler.json
```

Deploy the Worker and assets together with `npx wrangler deploy --config local/wrangler.json`. Uploading only the assets leaves the Send button without a receiver. Read messages in your private KV namespace on Cloudflare. Each entry expires after 30 days. The Worker limits submissions per IP and accepts only same-origin JSON posts to `/api/feedback`.

## What the website leaves out

The local server's private endpoints, such as the research panel and the export of `local/research/`, accept requests only on loopback addresses and are not part of the static build. The website has no research panel. Visitors can still add personal sites, notes, boards and claims in their own browser, back them up, and use **Export my research** to download what they added there.

The website loads satellite imagery from EOX, elevation tiles from AWS and photo previews from Wikimedia Commons, as the local server does. See [Security and privacy](../SECURITY.md#external-requests).
