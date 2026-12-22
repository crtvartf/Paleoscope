"""Reduce Natural Earth admin-0 GeoJSON to name and polygon rings."""
import json
import sys
from pathlib import Path

names = {"United States of America":"United States", "Turkey":"Türkiye"}
countries = {}
for feature in json.loads(Path(sys.argv[1]).read_text())['features']:
    name = feature['properties']['NAME_EN']
    geometry = feature['geometry']
    parts = geometry['coordinates']
    if geometry['type']=='Polygon':
        parts = [parts]
    countries.setdefault(names.get(name,name), []).extend(
        [[[round(x,4),round(y,4)] for x,y in ring] for ring in polygon]
        for polygon in parts)
Path(__file__).resolve().parent.parent.joinpath('web/assets/countries.json').write_text(json.dumps(countries,ensure_ascii=False,separators=(',',':')))
