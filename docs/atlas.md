# Using the atlas

[Back to Paleoscope](../README.md)

## Things to try

**Follow a vanished coastline.** Move the timeline to 21,000 years ago and look between Britain and continental Europe. Scrub toward today to see the North Sea return. The map combines seabed depths with regional water heights that account for ice loading and rebound.

**Explore Doggerland.** Choose **Countries & areas → Areas → Doggerland** to locate the North Sea survey. Select a channel or core to inspect the evidence. The [survey overlay](doggerland.md) spans several periods.

**Open a site.** Choose Egypt, then Giza. Click the date to compare evidence, open a glyph to inspect its citations or use **Monuments → Show 16 places on map** to find individual pyramids, temples and the Osiris Shaft. **Finds** links to 3D scans. **Notebook** keeps personal notes and sources in your browser.

![Giza’s gallery and evidence glyphs beside the Nile Delta, with Giza and Saqqara compared on the chronology panel](screenshots/giza.png)

**Compare site histories.** Open Yumuktepe and choose [Chronology](#comparing-ages). Search for another site to compare its dates. Open the [Claims board](#claims-board) to drag claims onto the canvas, attach sources, write notes and connect competing interpretations.

**Search by observation.** Open **Features** and select several glyphs. Try **Notable chemicals** and **Human remains**. Switch from **Match any** to **Match all** to narrow the results, then open **Sources** to compare citations.

![The Features panel with Notable chemicals and Human remains selected under Match any](screenshots/glyphs.png)

**Open a catastrophe.** Select an event icon below the timeline, such as the Storegga tsunami, to see its outline, affected sites, evidence and [claims](#exploring-an-event).

**Study a video.** Open **Hawara → Sources & media → Videos → Study video**, or paste a YouTube link into **+ Add source**. See [Video study](research.md#video-study).

**Add a personal site.** Choose **+ Add site**, pick a point or enter coordinates, and record an observation and HTTPS citation. [Personal sites](#personal-sites) stay in the current browser.

## Explore

**Countries** selects the geographic area. Click a country on the map to focus it, Shift-click to toggle additional countries, or use the searchable checkbox list. Selected countries restrict the map, search results and Saved list. An empty selection includes the world. Zooming out preserves that selection. **Fit selection** frames the main landmasses, returning to the globe for widely separated choices. Right-click the map or use the globe × button beside zoom to clear all countries. Shift-click a selected country to remove just that one. Other filters stay in place.

**Features** combines the map legend and site filters. Select one or more glyphs. **Match any** is the default. Choose **Match all** to require every selected feature. The full legend and its counts cover the entire atlas, regardless of site, cluster or active filters. The footer counts matching sites on the filtered map. Each category has its own colour. Radiocarbon appears under **Objects & materials**. Search the header for architectural forms, finds and site names. Try searching for **Taş Tepeler** or **Underground city**. **Reset filters** restores all sites and keeps the timeline position. Click the wordmark to reset the entire view.

**Layers** switches between shaded relief and satellite imagery. Country view starts with 25% relief and 75% satellite imagery. Drag left for more relief and right for more satellite imagery. Setting satellite to 0% or choosing Relief avoids satellite requests. Separate switches control past coastlines, ice cover, site markers and names. The timeline controls the date, Earth events and chronological filters.

**Countries & areas** has two modes. Countries can be combined to filter sites. Choosing an area clears country filters and moves the camera without changing the date. Sundaland, the Azores and Rapa Nui are views for exploration. Their search radii do not define historic boundaries. Choose **Research nearby sites** to explore the local catalogue and sample leads around the area centre, or clear the area to research around the current map centre.

**Countries & areas → Areas → Doggerland** loads a [North Sea survey](doggerland.md) on demand. Turquoise outlines show interpreted channels. Amber points indicate peat-bearing cores and pale points show other boreholes. Select any marker or outline to inspect its evidence. **Locate** returns to the survey. Changing the date moves the shoreline while the surveyed features stay in place.

Use dragging or arrow keys to pan and scrolling or pinching to zoom. The compass resets the view. Numbered circles group sites that overlap. The main glyph identifies a site. Smaller badges mark selected features, with a count for multiple matches. Country names disappear after 2.5 seconds and stay hidden until you hover over a different country.

Select a site to open four tabs. The date opens dating evidence and **Sources & media** stays available as you scroll.

- **Overview** shows glyphs, up to three available photos, a site description. Click the preview for the credited gallery.
- **Monuments** lists individual places where available, or sourced observations about structures.
- **Finds** shows recorded observations and up to three links to external 3D scans. At Giza, select Khafre’s Valley Temple under the statue to inspect the findspot.
- **Notebook** saves research notes and HTTPS sources in this browser profile. Add a title, type and optional context. The three most recent links appear here. Search, edit or remove links in **Sources & media → My sources**. Personal links and their search terms stay in the browser. Saving a link alone does not activate a feature. Clearing site data removes personal notes, links, feature proposals and bookmarks.

Run `python3 checks/check_panels.py` against the preview for desktop and mobile checks.

## Claims board

Open **Claims board** on a site. Search the list on the right by glyph, text or source. **Claims** shows or hides the list. On phones it starts closed. The list starts with individual monuments and recorded features. A single observation can document multiple features. At Giza, for example, the Osiris Shaft record includes human remains and ceramics. The list also includes dates, differing interpretations, personal proposals, research claims and timestamped video notes where available. Select a name to read the full text. Review source links before relying on an observation. A single research entry may summarize several claims from the same publication. The board keeps a snapshot of the wording when placed. Recheck the list and source for later changes.

Research claims from the open dataset appear in the list with their source. Claims from independent researchers outside academic and heritage publishing are labelled **Independent voice**. On your own server, claims from your private local layer in `local/research/` appear too, marked **My research**. Select **Sources** to inspect the quotation and attribution. Placing a claim on your board saves a private snapshot. It does not change the claim.

- Drag a glyph from the list to place it. Dragging it again moves the same card. Pressing Enter on a focused claim places a card automatically and **Locate** recentres it. Each name sits above its glyph. Hover to read the full observation. Click or tap to keep the details open. Select the glyph again or click the background to close them.
- **Sources** opens the references for one item. You can append HTTPS links before or after placing it. Your links stay in this browser and you can remove them without changing catalogue references.
- **Claim** adds a private, unreviewed claim with a name and a glyph of your choice. A citation is optional and must use HTTPS if supplied.
- Double-click empty space, press **N** or choose **Note** to write. Press Enter to save, Shift+Enter for a line break or Escape to cancel. Double-click text to edit it.
- Drag a dot to another card or note to connect them. Hover over a note or select it to reveal its dot. You can also choose **Connect** and pick two items. Teal means **Related**. Choose **Supports** (dark green) or **Challenges** (brick red) to give a connection a direction. The arrow runs from the first item to the second.
- Click to select, Shift-click to add or remove items, and drag to move the selection. **Group** keeps selected items together. Double-click the group name to rename it. Enter saves the name and Escape cancels the edit. Drag the background to pan, scroll to zoom, or use **Fit**.
- Press Delete or click the trash icon to remove selected items. A personal claim stays in the list until deleted in its editor. Removing a note removes its text. Undo and redo retain up to 40 recent changes while the board stays open. Use Ctrl/Cmd+Z and Ctrl/Cmd+Shift+Z outside the editor.

This browser stores a separate board for each site name. It has no cloud backup. Clearing site data removes personal work. If another tab changes a board, reopen it to load that change. A failed save leaves the previous board intact. The board never approves a claim, edits shared records or launches model calls.

## Personal sites

Choose **+ Add site** in the header. Zoom and pan, then select a point, or choose **Enter coordinates** for a latitude and longitude in decimal degrees. Check the suggested country, especially near borders and underwater. Escape cancels placement.

Give the site a distinct name, an area, an observation and an HTTPS citation. Add an approximate age in years ago if available. An empty age produces an undated lead, hidden when **Hide younger sites** is on. A selected feature receives the citation. Add more features from the site card. Saving shows the record and clears filters that could hide it.

Use **Features → Personal sites** to isolate local entries. **Overview → Edit site** lets you reposition or remove a site. Its name stays fixed because notes, links and proposals use it as their identifier. Removing a site keeps those separate records. Clearing browser storage removes personal sites. They do not enter the SQLite catalogue, the CLI research queue or a shared map.

## Geography and terrain

At close zoom the globe redraws a local section of the Natural Earth outlines and reuses it while panning. This improves edge resolution without changing the underlying geography.

Country view uses a local equirectangular projection with a broader standard parallel for wide high-latitude views. Date-line crossings are joined for framing. The 1:50m Natural Earth outlines are generalized, particularly around coasts and borders. Satellite imagery comes from [EOxCloudless by EOX IT Services GmbH](https://cloudless.eox.at/) with modified Copernicus Sentinel data from 2016, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). EOX's 2017 layer has the same licence but is blank at close zoom across much of Asia, Africa, Oceania and the Americas, and later years are licensed for non-commercial use only. Blank areas in the tiles, mostly open sea, are left transparent. Imagery extends about 5 km past the generalized country outline so that coasts and small islands are not cut off. The viewer uses the WGS84 tile service through level 13. At that level a source pixel spans roughly 10 metres north to south. Individual stones may be too small to resolve. A tile request can cover areas across a border, but only selected countries and that 5 km margin receive imagery. Blank or unavailable tiles leave lower-resolution imagery or relief visible. Switch to Relief and back to Satellite to retry.

## Feature evidence

Use **Notable chemicals** for a sourced identification of a substance or residue, including pigments or mercury. The glyph retains the existing `pigment` key to preserve older contributions. Specify the substance and context in the observation. Searching for mercury in the glyph picker finds this category. Searching the atlas for mercury looks for actual mentions in the records.

Use **+** on a site or monument to propose a feature. Enter an observation and a public HTTPS citation. Use a page, figure or timestamp where possible. The app checks URL format and rejects repeated links for the same feature. It cannot determine whether a source supports the observation. Dashed glyphs indicate personal contributions in this browser. The app sends no proposals to a shared server.

Open a glyph to inspect its citations. **Retract** withdraws one personal citation. If it was the last source for a personal feature, the glyph disappears from the card and filters. Use **+** to restore a withdrawn citation or supply a source for an older draft. Catalogue citations are read-only. Use **Features → Sources** after selecting glyphs to compare evidence across the matching sites. The comparison includes individual monuments.

Each row in `data/features.psv` links one observation and URL to one or more glyph keys for a site. Multiple rows can support a feature. For a monument, `data/places.psv` supplies the source, summary and glyph keys. New text in the finds field alone cannot create a glyph. Include specific supporting evidence when adding a site. The catalogue includes broad site references whose coverage still needs individual review. To contribute evidence, see [CONTRIBUTING.md](../CONTRIBUTING.md).

## Places within sites

Choose **Giza → Monuments → Show 16 places on map** to frame the complex in country view. The country map automatically switches between a site and its places as you zoom. A place has its own source, description, glyphs and personal observations. The parent shows each glyph once. Open it for site and monument citations with their location names. Edit personal citations at their original location. A search or glyph filter matches the parent once. The date filter selects sites. A disputed Sphinx date does not date the pyramids or shafts.

The prototype uses approximate positions from `data/places.psv`. See the [plateau plan](https://commons.wikimedia.org/wiki/File:Giza_pyramid_complex_(multilingual_map).svg), [Valley Temple map](https://mapcarta.com/32903444) (© OpenStreetMap contributors) and [shaft excavation report](https://lah.ru/wp-content/uploads/2018/04/Zahi-Hawass-Shaft-of-Osiris.pdf). The Osiris Shaft pin marks a general area beneath the causeway. The terrain layer has limited detail at monument scale. Run `python3 checks/check_places.py` against the preview for desktop and phone checks.

## Glaciers and past coastlines

**Glaciers** overlays estimated ice in pale blue at the timeline date. Try 21,000 years ago over Scandinavia or Canada, then scrub toward today. Terrain and site markers remain available underneath and above the overlay respectively. The toggle works offline and does not filter sites.

The ice margins use [Gowan et al., PaleoMIST 1.0](https://doi.org/10.1594/PANGAEA.905800) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See the [reconstruction paper](https://doi.org/10.1038/s41467-021-21469-w). The atlas uses 11 quarter-degree grids from 0 to 25,000 years BP at 2,500-year intervals. It treats modeled thickness of at least 10 m as ice to suppress edge noise and interpolates signed grid distances between successive margins. The intermediate outlines are illustrative. This is a continental reconstruction with limited coverage of mountain glaciers. It excludes seasonal snow and sea ice. The shoreline and ice layers use the same reconstruction dates.

To rebuild the local ice asset with NumPy, SciPy, Pillow and netCDF4 installed, extract the dataset and run `python3 tools/glaciers.py ice_reconstruction/global_grid/reconstruction_0.25_degree.nc`.


Drag the timeline from 24,000 years ago to today. Teal marks exposed seabed. Dark water can also extend inland of the modern shore, particularly around former ice sheets. A dashed line traces the estimated coast. Borders, site coordinates, imagery and selection targets remain modern. The 50-year slider step is for viewing. It does not imply 50-year dating precision.

The shoreline uses the PaleoMIST 1.0 SELEN relative sea-level grids (minimal scenario). These already include the sea-level signal and ice-related deformation. We interpolate 11 quarter-degree grids from 0 to 25,000 BP in time and bilinearly in space. At each point we add the local water height relative to today to modern depth and contour the result. The separate global reference in the timeline uses the rounded [Spratt and Lisiecki stack](https://doi.org/10.5194/cp-12-1079-2016) ([data](https://doi.org/10.25921/rd66-5820)), approximated as zero over the last 5,000 years. Adding that curve to SELEN would count sea-level change twice.

The global terrain uses [NOAA ETOPO1 Ice Surface](https://doi.org/10.7289/V5C8276M) at 1 arc minute, with a 4 arc-minute overview. Four regions incorporate [GEBCO_2026](https://doi.org/10.5285/4f68d5c7-45eb-f999-e063-7086abc036fa) from the GEBCO Bathymetric Compilation Group, NERC EDS British Oceanographic Data Centre NOC. The Azores, southern Spain, Palk Strait and southern North Sea use 15 arc-second spacing at close zoom (roughly 460 m north to south). At the perimeter the regional terrain blends into the global grid over a quarter degree. Survey coverage varies. These are modified grids for historical exploration and are unsuitable for navigation.

Ocean connectivity excludes isolated inland basins, with an explicit Black Sea seed. A maximum water-height envelope screens low land for possible inundation. Connectivity is approximate, particularly around sills. Neither inland lake histories nor past sediment, reef growth, volcanic changes, local fault movements or event inundation are modelled. Ice can cover the reconstructed surface. Local archaeological dates, habitability and exact land bridges require independent evidence.

At around 5500 BCE (7,450 calendar years BP), parts of the former Doggerland may still have been exposed. [Walker et al. (2020), figure 2](https://www.cambridge.org/core/journals/antiquity/article/great-wave-the-storegga-tsunami-and-the-end-of-doggerland/CB2E132445086D868BF508041CC1B827) reconstruct a transition from archipelago to coastal remnants. The global curve and modern depths cannot establish which individual islands survived.

To rebuild, use NumPy, SciPy, Pillow and netCDF4. Supply the [ETOPO1 grid](https://www.ngdc.noaa.gov/mgg/global/relief/ETOPO1/data/ice_surface/grid_registered/netcdf/ETOPO1_Ice_g_gmt4.grd.gz), the deformation archive from the PaleoMIST download above and the [GEBCO ice surface elevation NetCDF](https://www.gebco.net/data-products/gridded-bathymetry-data).

```sh
python3 tools/shelf.py ETOPO1_Ice_g_gmt4.grd ice_reconstruction/deformation/icesheet_Evan_ehgr_71_67_64_65_quarter.dat.zip GEBCO_2026.nc
python3 checks/check_coast.py
```

## Ancient rivers and lakes

Enable **Layers → Ancient rivers & lakes** and choose **Ahramat** to compare the western Nile floodplain with the pyramid fields around 4,500 BP. The Sahara overview shows the region at 7,500 BP. Select **Mega-Chad** to see how its two basins joined. Choose **Greater Adrar** in Mauritania for the surrounding valleys. Try 8,800 BP to compare lake samples north, west and southeast of the rings. Choose **Richat Structure** to follow the wadis around the rings. Zoom in for gullies and tap the squares for named valleys and salt flats. Tap a lake, river or sample for the [evidence and dating limits](rivers.md).

![Greater Adrar at 8,800 BP with the El Beyed Lake carbonate sample selected and undated drainage paths around Richat](screenshots/adrar.png)

*The El Beyed Lake sample spans 8,979–8,460 BP. That date range applies to the carbonate. The surrounding grey paths follow present terrain and remain undated.*

## Comparing ages

Open **Chronology** from a site or use the chevron above the Earth timeline. Search by site or country in **Compare sites**. The first eight matches appear as you type. Choose one to add it to the shared scale. Click a site name to reveal individual phases and dates.

Each site has one row. Overlapping or closely spaced phases share a brighter mark at the current zoom. Select it to choose among the original phases and their sources. Choose a phase from the list when dates overlap. Bars mark estimated periods, even at low zoom. Diamonds mark single date estimates. The display uses BP (years before present). Select a mark to see its date, evidence and sources. Historical references retain their original wording. A gap means the catalogue has no intervening interval. It cannot establish abandonment or uninterrupted occupation.

Today stays at the right edge. Drag the scale left to include earlier dates or scroll to change its span. Holding the date slider beyond the left edge also widens the view up to 24,000 BP. **Fit** includes every compared phase and Today. Zooming to a phase keeps the time from that phase to Today visible. The sea-level curve shares its scale with the site rows. Drag the slider below the curve to preview coastlines and glaciers within the last 24,000 years. Older phases remain available in the comparison.

Earth events appear below the planetary slider. Fine ticks preserve the dates when neighbouring icons need more room. Focus, hover or select an icon for its label.

### Exploring an event

Selecting a regional event automatically centres the map on its source and shows the striped outline. The Mazama ash outline is a coarse tracing of [USGS figure 1](https://pubs.usgs.gov/of/1986/0342/report.pdf#page=4). The Storegga corridor illustrates part of the North Sea propagation shown in [NGI simulations](https://www.ngi.no/globalassets/dokumenter/prosjekter/initiator/stg_ngi_numerical_modelling_storegga.pdf#page=15). Both outlines are for regional exploration. They cannot establish local ash thickness, inundation or damage.

**Affected sites** checks catalogue coordinates against the same outline. The date labels compare recorded phases with the event age. A later phase does not rule out earlier occupation. Select a row to locate a site.

**Evidence** shows numbered research locations. Select a row to zoom or follow its study link. Locations represent the named areas approximately. For the Younger Dryas and both meltwater pulses, only the evidence view is available. A measurement location cannot define the geographic limits of a climate change. Select the active view again to return to the overview.

**Claims** lists the arguments about an event, grouped as **Supports**, **Disputes** and **Alternative**, each with its source. An event is a catastrophe that happened, or one whose summary says plainly that its occurrence is still argued. Its causes, effects, dates and extent are what people argue about, so those are claims on the event. An event researched before anyone has drawn its map geometry opens with its summary and claims only.

The age filter asks whether any qualifying phase could meet the minimum. The oldest end of a range determines inclusion. A dashed amber ring and an index label flag partial overlaps and your own age hypotheses. A range may represent a period of activity, a reign or an estimated date. Read the attached evidence before interpreting it. The Earth timeline uses 1950 as the BP reference. Calendar-based phases are aligned to that axis. Single estimates retain their approximate status.

- A separately attributed proposal can keep an individual structure’s site visible beyond its reference age. The date on the card identifies disputed proposals and personal hypotheses. Open the date to compare them with the reference evidence.
- **Hide younger sites** excludes undated records and uses the timeline value as the minimum. The slider, event markers and return to present button all update the cutoff.
- Click the date on the site card to open **Dating evidence**. It separates occupation, construction and later reuse. Reuse never extends the original construction date. The 38 phase entries cover 31 sites. Other records retain approximate catalogue dates until evidence is added.
- **Add an age hypothesis** saves a structure, observation, basis and proposed age range in this browser. You can edit or remove one proposal per site. This does not modify the SQLite catalogue. A proposal is a scenario, not an archaeological validation.

The sourced phase records are in `data/phases.psv`. Startup adds missing records keyed by site and subject. Run `python3 checks/check_dates.py` with the same prerequisites as the map check to exercise age and hypothesis behavior.

## Local report figures

The Osiris Shaft gallery links to [Hawass’s excavation report](https://lah.ru/wp-content/uploads/2018/04/Zahi-Hawass-Shaft-of-Osiris.pdf). The local preview can display figures 5 and 7 from an existing copy. The static export keeps the page links and excludes the private images. To prepare the previews with Poppler from the same PDF saved as `report.pdf`, run

```sh
mkdir -p web/media
pdftoppm -f 17 -l 17 -singlefile -scale-to 1775 -x 231 -y 199 -W 632 -H 418 -jpeg report.pdf web/media/osiris-fig5
pdftoppm -f 22 -l 22 -singlefile -scale-to 1775 -x 114 -y 213 -W 692 -H 456 -jpeg report.pdf web/media/osiris-fig7
```

## Sharing and backups

Choose **Share map view** next to the zoom controls, or use the share icon beside a site’s bookmark. The link restores the camera, date, layers, filters, selected catalogue site and chronology comparisons. You can also share a river, lake or sample with its evidence open. On phones the river controls tuck away while site details or search results are open. Close the panel to see them again.

Anyone with the link can see the included map position. Sharing is unavailable for personal sites. Shared links exclude search text, notes, boards and files. A loopback link requires a running local server. To reopen a site that exists only in your local layer, the recipient also needs that record. The link carries its name and map position, without its research files.

Open **Private workspace** in the top right and choose **Save backup** to download an encrypted `.paleo` file. Keep its passphrase separately. To move browsers, close other Paleoscope tabs, back up the destination first and choose **Restore backup**. Restoration replaces this browser's Paleoscope workspace, including saved stills. Only restore trusted files you created. Original videos, the server database, API keys and queued research remain separate. **Export my research** is different: it saves a plain, unencrypted JSON file of your sources and claims for contributing to the dataset. See [Export and merge](research.md#export-and-merge).

Use **Give feedback** to copy a report and reply to the person who shared the link. On supported devices, **Share feedback** opens the system share menu with the report text. You can also open GitHub. Posting there requires sign-in and makes the report public. Choose **Save locally only** for a private draft. Only the text and creation time go into the browser’s `paleoscope.feedback` IndexedDB database. The dialog shows the latest 20 entries. Local drafts are never sent or included in workspace backups. Clearing site data removes these reports.

## Screenshot credits

The Giza, Sahara, Greater Adrar and Richat screenshots use [EOxCloudless imagery](https://cloudless.eox.at/) by EOX IT Services GmbH with modified Copernicus Sentinel data from 2016 ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). The [river and lake guide](rivers.md) credits the water reconstructions, Copernicus elevation data and NOAA observations.

The cropped Giza gallery previews show [the pyramids by KennyOMG](https://commons.wikimedia.org/wiki/File:Pyramids_of_the_Giza_Necropolis.jpg) ([CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)) and public-domain photographs by [Auguste Léon](https://commons.wikimedia.org/wiki/File:Egypt%2C_Giza.jpg) and [Maison Bonfils](https://commons.wikimedia.org/wiki/File:Sphinx_partially_excavated2.jpg). The ice-age screenshot shows the map layers credited in [Glaciers and past coastlines](#glaciers-and-past-coastlines).
