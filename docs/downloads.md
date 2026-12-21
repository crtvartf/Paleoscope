# Dataset downloads and storage

**Start with Doggerland.** The four main GIS downloads total about 3.7 MB. Keep the source files outside Git and serve only reviewed, simplified geography when the layer is active. The next best savings come from querying individual records and reusing existing samples.

This assessment used publisher listings, metadata and HTTP headers on 20 December 2026. No bulk transfers were needed for the assessment. MB and GB are decimal. Publisher figures are rounded. Transfer sizes exclude extracted files, indexes and temporary storage. The existing checkout measured 20.2 MB for `web/`, 0.60 MB for `data/` and 1.16 MB for the generated SQLite file. These are disk footprints, not page load sizes.

## Pilot measurements

The [Doggerland build](doggerland.md) uses two pinned archives totaling 3,373,822 bytes. The processed layer takes 205,371 bytes on disk and 45,542 bytes transferred with gzip in the local preview. The generated core database containing both the survey and the 977 sample records took about 0.45 MB on the test machine, including indexes and SQLite page overhead. The layer file and entire core together take about 0.65 MB. Neither the source archives nor GIS build packages ship with the application. Browser checks verified zero survey requests before activation and one request through repeated toggles in the same page.

## Acquisition order

| Source | Transfer or scale | Recommended work |
| --- | --- | --- |
| [Unpath’d Waters GIS](https://archaeologydataservice.ac.uk/archives/collections/view/1007678/downloads.cfm?archive=GIS) | Main palaeolandscape ZIP 3 MB, peat polygons 677 kB, peat points and boreholes 5 kB each | **First pilot.** Verify projection, field definitions, upstream rights and temporal coverage. Keep interpreted channels distinct from core samples. The [archive](https://api.datacite.org/dois/10.5284/1126107) lists CC BY 4.0. |
| [p3k14c 2022.06](https://www.p3k14c.org/download/) | [CSV](https://www.p3k14c.org/data/p3k14c_2022.06.csv) 25,855,422 bytes | **Skip refresh.** Our 977 selected rows already fit in 85,307 bytes. Reuse [the existing rebuild](data.md) only for new matches. Respect masked coordinates and retain raw ages. |
| [XRONOS](https://xronos.ch/api) | 315 existing lab IDs lack reference text. The API supports multiple IDs joined with a pipe in `query_labnr`. | **Test access first.** Both export headers and an example API query returned HTTP 403 here. If access works, begin with two IDs, then try batches of 20 (16 requests before retries or pagination). Compare lab, age, material and source before merging. |
| [Wikidata](https://www.wikidata.org/wiki/Wikidata:Data_access) | [15 December dump](https://dumps.wikimedia.org/wikidatawiki/entities/) 104.4 GB BZ2 or 157.9 GB GZIP | **Query individual sites.** Keep reviewed identifiers, aliases and attribution. Cache only selected fields. Review nearby monuments individually. |
| [Pleiades](https://pleiades.stoa.org/downloads) | [GIS ZIP](https://atlantides.org/downloads/pleiades/gis/) 35,809,512 bytes versus [JSON GZIP](https://atlantides.org/downloads/pleiades/json/) 137,119,513 bytes | **Use GIS first.** Stream selected CSV members and filter by region, date and place type. Fetch individual records for missing attribution. Pin a numbered release for publication. |
| [VOLCORE 2021](https://api.datacite.org/dois/10.1594/PANGAEA.934363) and [GICC05](https://api.datacite.org/dois/10.1594/PANGAEA.943193) | Publisher reports 20.6 MB and 180,616 data points respectively. Both records list CC BY 4.0. | **Later evidence pilot.** Select dated ash observations linked to one event. Preserve native time scales and uncertainty. The chronology alone does not measure temperature. |
| [IntCal curves](https://intcal.org/curves.html) | Size unknown, header requests timed out | **Defer bundling.** Verify curve rights and versions before implementing calibration. The main cost is testing sample context and probability ranges. |
| [EMODnet](https://emodnet.ec.europa.eu/en/emodnet-geology-data-product-update-submerged-landscapes) and [NOAA lake studies](https://www.ncei.noaa.gov/products/paleoclimatology/lake) | Variable by product and region | **Sample one study or region.** Check overlap with Doggerland, observation dates and product rights. Retain the survey ID for deduplication. |
| [OpenTopography](https://opentopography.org/node/2712), OpenHeritage3D, CALI, Amazon surveys and Sketchfab | One [Napa survey](https://portal.opentopography.org/lidarDataset?opentopoID=OTLAS.052010.26910.1) alone lists 64 GB of original ASCII files | **No raw mirror.** Start with links, licensed coverage metadata and eligible published observations. Avoid restricted scans and sensitive positions. Keep external model links separate from any hosted files, previews or embedded viewers. |

Keep CARD and EUROEVOL on hold until they offer demonstrable additional coverage with cleared rights. Keep [GVP](https://volcano.si.edu/gvp_cite.cfm), [AWMC](https://github.com/AWMC/geodata), [OpenStreetMap](https://www.openstreetmap.org/copyright) and the Megalithic Portal as research references outside core imports under the current license policy.

## Proposed limits for the next pilot

These are planning targets, not measured outputs or enforced settings.

- **Transfer.** Start with a 10 MB ceiling for Doggerland and a 50 MB ceiling per later tabular source. Check the actual byte count during transfer even if the server advertises a smaller file.
- **Temporary disk.** Process one release at a time in an ignored directory. Stop at 250 MB expanded including temporary database files. Read only necessary archive members. Preserve the release URL, digest, author, license, processing parameters and rejection counts before removing temporary files.
- **Distribution.** Target at most 5 MB of additional persistent data for the first region. If larger, separate an optional regional pack. Count the resulting database and derived files together.
- **Browser.** Target zero additional geography on startup and under 500 kB transferred for the first regional view. Check compressed payload, decoded size and draw time separately. Load finer geometry only at closer scales.
- **Review.** Compare sample locations, geometry and dates against originals. Test a repeat import for duplicates. Reject unknown or incompatible licenses, including NC and ND. Keep original credit and license visible on eligible reused assets.
