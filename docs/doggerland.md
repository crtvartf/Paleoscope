# Doggerland survey layer

The North Sea overlay combines 222 interpreted palaeochannel polygons and 102 survey boreholes, 18 of which recorded peat. It covers part of the southern North Sea. Blank areas can reflect gaps in survey coverage or this selection. The archive combines several periods. Moving the planetary timeline changes the surrounding landscape while the survey features remain a composite. An overlap with a past shoreline cannot date a channel or establish human occupation.

## Reading a sample

Choose **Countries & areas → Areas → Doggerland**. The three filters let you compare mapped channels with peat-bearing and other cores. Select a feature to inspect it. The comparison counts other surveyed cores within 10 km by great-circle distance, including hidden categories and replicate cores. It describes this sample set only. **Research nearby sites** starts a separate local search around the core or the selected point on a channel. Results may come from different periods.

For example, BB_2019_D2C -1 records peat. Its notes identify analysis of duplicate cores at the Flanders Marine Institute. The archive flags neither radiocarbon nor luminescence testing for this core. Other records flag tests, but these flags supply no ages. The builder preserves the analysis and notes fields. The ambiguous analysis code `v` has no assigned interpretation. See [Europe’s Lost Frontiers, volume 1](https://www.archaeopress.com/Archaeopress/download/9781803272689) for landscape interpretation.

## Credit and scope

University of Bradford (2025), [Digital Data from the Land Beneath the Sea Palaeolandscapes Project (Unpath’d Waters), 2016–2024](https://doi.org/10.5284/1126107), version 1. Distributed by Archaeology Data Service under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See [archive metadata](https://archaeologydataservice.ac.uk/archives/collections/view/1007678/metadata.cfm) and [mapping methods](https://archaeologydataservice.ac.uk/archives/collections/view/1007678/downloads.cfm?archive=Text). Credit the University and archive and identify the following changes when reusing the layer.

- The channel subset selects the records attributed to Europe’s Lost Frontiers. The seismic tag describes geophysical interpretation. Individual channel records have broad relative ages. The contradictory age label on channel 431 maps to unknown. One multipart channel and invalid polygon 515 are excluded. Other landscape types, external report tracings and other projects are outside this pilot.
- The boreholes come from the Submerged Landscapes Research Centre. The measured tag describes core locations. Survey years 2016–2019 indicate when cores were collected. No prehistoric ages were inferred from these years or from the presence of radiocarbon testing. Each peat marker represents one of these boreholes.
- Separate peat point data contain mixed coordinate magnitudes under one declared projection. This layer omits that file, peat polygons, archaeological find areas, hypothetical drainage lines and all raw geophysical surveys.
- Coordinates are reprojected from WGS84 UTM zone 31N to longitude and latitude. Two-dimensional channel rings are simplified at 75 m tolerance, reverting to the original ring if projected area changes by over 10%. Coordinates are rounded to five decimal places for storage. Use the original studies for local analysis.

## Reproduce the layer

Only two ZIP files from the [GIS downloads](https://archaeologydataservice.ac.uk/archives/collections/view/1007678/downloads.cfm?archive=GIS) are required. Leave them compressed in a temporary directory outside the checkout. The builder checks their SHA-256 digests before parsing. Review a new release and its reuse terms before changing the digests.

- [Palaeolandscape features](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-7678-1/dissemination/Shapefiles/Unpathd_Waters_Palaeolandscape_Features.zip) — 3,368,355 bytes
- [Boreholes](https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-7678-1/dissemination/Shapefiles/Submerged_Landscapes_Research_Centre_Boreholes_2016_to_2019.zip) — 5,467 bytes

From the checkout, using Python 3.12 for this optional build, replace the archive directory with your own.

```sh
work=$(mktemp -d)
python3 -m venv "$work/env"
"$work/env/bin/python" -m pip install --no-cache-dir pyshp==3.2.0 pyproj==3.8.0 shapely==2.2.0
"$work/env/bin/python" tools/doggerland.py /path/to/archives "$work/doggerland.json"
cmp "$work/doggerland.json" data/doggerland.json
python3 -m unittest tests.test_doggerland
```

The packaged GeoJSON takes 205,371 bytes. No GIS tools or source archives are needed to run the atlas. Remove the temporary build directory and ZIPs after verification.
