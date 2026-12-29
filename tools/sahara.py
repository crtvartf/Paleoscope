"""Rebuild the derived geometry and dated observations in rivers.json. See docs/rivers.md."""
from collections import defaultdict
import json
from pathlib import Path
import sys

import numpy as np
from pyproj import Geod
import pyflwdir
from rasterio.enums import Resampling
from rasterio.features import shapes
from rasterio.merge import merge
from scipy import ndimage
from shapely.geometry import LineString, Point, Polygon, box, shape
from shapely.ops import linemerge

ASSET = Path(__file__).resolve().parents[1]/'web/assets/rivers.json'
# Study box, maximum DEM height, interior point, simplification tolerance.
BASINS = {
    'megachad': ((10,8,21,20),324,(14.2,13.2),.016),
    'timbuktu': ((-6,13,-.25,18),264,(-3.21,16.52),.009),
    'nubia': ((24,17,28,21),545,(25.55,18.55),.006),
    'shati': ((13,27,15,28),290,(13.9,27.42),.004),
    'faiyum': ((30,29,31.25,29.8),15,(30.68,29.46),.004),
}
# Regional domains, maximum sink fill (m), minimum upstream area (km²)
# and points near the downstream ends of the selected valley networks.
REGIONS = [
    ((-8,21,11,35),14,1400,dict(igharghar=[(6.37,27.93),(6.55,28.1)],
                                  saoura=[(-2.25,30.9),(-2.01,30.2),(-1.3,29),(-.47,27.56)])),
    ((0,11,10,24),12,1050,dict(azawagh=[(2.93,13.4)])),
    ((-12,15,3,24),10,1500,dict(tilemsi=[(.02,16.3)],taoudeni=[(-5.3,21.5),(-5.1,21.1)])),
    ((6,22,17,30),14,800,dict(tanezzuft=[(10.37,26.2)],agial=[(11.09,26.08),(13.2,26.5)],
                               ashshati=[(13.85,27.4)])),
    ((13,16,24,24),12,950,dict(tibesti=[(16,17.8),(16.47,17.6),(16.4,17.9),(17.25,17.4),(17.25,17.8)])),
    ((24,12,35,22),15,1700,dict(melik=[(30.9,18.04)],muqaddam=[(31.6,18)],upperhowar=[(26.5,17.35)])),
]


def terrain(root, bounds, step=1):
    west,south,east,north = bounds
    files = [root/'dem'/f'N{y+15}{"W" if x<0 else "E"}{abs(x):03}.tif'
             for x in range(-15,45,15) for y in range(0,45,15)
             if x<east and x+15>west and y<north and y+15>south]
    raster,transform = merge(files, bounds=bounds, res=step/240, resampling=Resampling.average)
    return raster[0],transform


def coords(line):
    return [[round(x,4),round(y,4)] for x,y in line.coords]


def lake(root, bounds, height, point, tolerance):
    dem,transform = terrain(root,bounds)
    labels,_ = ndimage.label(dem<=height)
    col,row = ~transform * point
    seed = labels[int(row),int(col)]
    assert seed, "Lake seed is above the modelled surface"
    mask = labels==seed
    geom = shape(next(shapes(mask.astype('uint8'),mask=mask,transform=transform))[0])
    # Keep substantial islands. Tiny holes disappear at regional map scales.
    outline = Polygon(geom.exterior,[ring for ring in geom.interiors if Polygon(ring).area>tolerance**2*3])
    outline = outline.simplify(tolerance)
    assert outline.is_valid
    area = abs(Geod(ellps='WGS84').geometry_area_perimeter(outline)[0])/1e6
    return dict(area=round(area),rings=[coords(r) for r in [outline.exterior,*outline.interiors]])


def networks(root,bounds,depth,km,sites):
    dem,transform = terrain(root,bounds,2)
    flow = pyflwdir.from_dem(dem,max_depth=depth,transform=transform,latlon=True)
    mask = flow.upstream_area(unit='km2')>=km
    lines = [shape(item['geometry']).simplify(.009) for item in flow.streams(mask=mask)]
    lines = [line for line in lines if line.length]
    upstream = defaultdict(list)
    for i,line in enumerate(lines):
        upstream[line.coords[-1]].append(i)
    for key,points in sites.items():
        pending = [min(range(len(lines)),key=lambda i:lines[i].distance(Point(p))) for p in points]
        keep = set()
        while pending:
            i = pending.pop()
            if i in keep:
                continue
            keep.add(i)
            pending.extend(upstream[lines[i].coords[0]])
        merged = linemerge([lines[i] for i in sorted(keep)])
        yield key,[coords(l.simplify(.018)) for l in getattr(merged,'geoms',[merged]) if l.length>.06]


# Windows around valley floors and basin lows. Each selects upstream branches
# independently, including sinks on opposite sides of a dune or modern dam.
ADRAR = {
    'baten': [(-12.378,22.142),(-12.148,22.04),(-12.198,21.928),(-12.553,21.883),
              (-12.642,21.698),(-12.013,21.477),(-12.707,21.485),
              (-12.09,21.098),(-12.402,20.93),(-12.02,21.3),(-11.952,21.335),
              (-11.253,21.42),(-10.898,21.58),(-10.84,21.535),(-10.588,21.7)],
    'adrar': [(-11.815,20.555),(-11.85,20.70),(-11.747,21.043),(-11.675,20.983),
              (-11.573,20.93),(-11.64,20.782),(-11.697,20.703)],
    'seguellil': [(-13.15,20.327),(-13.43,20.207),(-13.247,20.183),(-13.53,20.18),
                  (-12.81,19.803),(-12.727,19.688),(-13.017,19.637)],
    'ouarane': [(-10.832,20.975),(-11.033,20.942),(-10.647,21.352),
                (-10.873,20.287),(-11.007,20.225),(-10.807,20.248),(-11.058,20.063)],
    'khatt': [(-11.745,19.132),(-11.842,19.067),(-11.355,20.237),(-11.778,20.218),
              (-12.012,20.167),(-11.428,19.897),(-11.83,19.873),(-11.252,19.825),
              (-10.912,19.915),(-10.773,19.878),(-11.415,19.683),(-11.663,19.522)]
}


def adrar(root):
    files = [root/'adrar'/f'Copernicus_DSM_COG_30_N{y}_00_W{x:03}_00_DEM.tif'
             for y in range(18,23) for x in range(11,15)]
    grid,transform = merge(files,res=1/600,resampling=Resampling.average)
    flow = pyflwdir.from_dem(grid[0],max_depth=5,transform=transform,latlon=True)
    area = flow.upstream_area(unit='km2')
    outlets = {}
    for key,points in ADRAR.items():
        for point in points:
            x,y = map(int,~transform*point)
            patch = area[y-12:y+13,x-12:x+13]
            i,j = np.unravel_index(patch.argmax(),patch.shape)
            outlets[(y-12+i)*area.shape[1]+x-12+j] = key
    keys = list(ADRAR)
    ids = np.array([keys.index(k)+1 for k in outlets.values()])
    basins = flow.basins(idxs=np.array(list(outlets)),ids=ids)
    # Break at the chosen outlets, including those upstream of another outlet.
    directions = flow.to_array()
    directions.flat[list(outlets)] = 0
    traces = pyflwdir.from_array(directions,ftype='d8',transform=transform,latlon=True)
    groups = {key:defaultdict(list) for key in keys}
    for item in traces.streams(mask=(basins>0)&(area>=9)):
        idx = item['properties']['idx']
        start = area.flat[idx]
        tier = 'inferred' if start>=150 else 'tributaries' if start>=40 else 'gullies'
        line = shape(item['geometry'])
        if line.length:
            groups[keys[basins.flat[idx]-1]][tier].append(line)
    for key,tiers in groups.items():
        yield key,{tier:[coords(line.simplify(.003)) for line in linemerge(lines).geoms
                         if line.length>.002] for tier,lines in tiers.items()}


def richat(root):
    # GLO-30 samples are centred on whole arc seconds. Keep a buffer around the rim.
    files = [root/'richat'/f'Copernicus_DSM_COG_10_N{y}_00_W012_00_DEM.tif' for y in (20,21)]
    half = 1/7200
    grid,transform = merge(files,bounds=(-11.94-half,20.78+half,-11.02-half,21.5+half))
    flow = pyflwdir.from_dem(grid[0],max_depth=2.5,transform=transform,latlon=True)
    area = flow.upstream_area(unit='km2')
    # Select whole catchments by where they end, including interior depressions.
    pits = flow.idxs_pit
    x,y = flow.xy(pits)
    inside = ((x+11.39)/.222)**2 + ((y-21.119)/.172)**2 <= 1
    basins = flow.basins(idxs=pits[inside])
    # Stop linework on nearly level floors where D8 creates artificial diagonals.
    # Retain contributing areas computed on the complete drainage surface.
    flat = ndimage.morphological_gradient(grid[0],size=19)<1
    directions = flow.to_array()
    directions[flat] = 0
    traces = pyflwdir.from_array(directions,ftype='d8',transform=transform,latlon=True)
    groups = defaultdict(list)
    for item in traces.streams(mask=(basins>0)&(area>=.45)&~flat):
        line = shape(item['geometry'])
        if line.length==0:
            continue
        start = area.flat[item['properties']['idx']]
        tier = 'inferred' if start>=12 else 'tributaries' if start>=2 else 'gullies'
        groups[tier].append(line)
    return {tier:[coords(line.simplify(.00065)) for line in linemerge(lines).geoms
                  if line.length>.0004] for tier,lines in groups.items()}


def samples(root):
    with (root/'noaa.txt').open(encoding='latin1') as f:
        for i,line in enumerate(f,1):
            t = line.split()
            if len(line)<200 or not t or t[-1] not in ('F','P','L') or not all(n.isdigit() for n in t[-3:-1]):
                continue
            lat,lon = map(float,line[30:49].split()[:2])
            young,old = map(int,t[-3:-1])
            if not (-18<=lon<=40 and 10<=lat<=28 and 0<=young<=old<=24000):
                continue
            material = line[108:143].split('(')[0].strip()
            if material.endswith('orga'):
                material = 'charcoal and plant remains'
            yield [line[:30].strip(),lon,lat,young,old,t[-1],i,material or 'N/A',line[158:173].strip()]


def rebuild(root):
    data = json.loads(ASSET.read_text())
    for key,params in BASINS.items():
        data['lakes'][key].update(lake(root,*params))
    for region in REGIONS:
        for key,lines in networks(root,*region):
            data['systems'][key]['inferred'] = lines
    data['systems']['richat'].update(richat(root))
    for key,paths in adrar(root):
        data['systems'][key].update(paths)
    data['samples'] = list(samples(root))
    refs = data['systems']['reference']['mapped'] = []
    for feat in json.loads((root/'nerivers.json').read_text())['features']:
        if feat['properties'].get('name') in ('Niger','Bani','Chari','Logone','Komadugu Yobe','Hadejia','Sénégal','Atbara'):
            line = shape(feat['geometry']).intersection(box(-18,9,38,33))
            refs.extend(coords(part.simplify(.018)) for part in getattr(line,'geoms',[line]) if part.length>.03)
    write(data)


def write(data):
    def dump(x):
        return json.dumps(x,ensure_ascii=False,separators=(',',':'))
    def objects(items):
        return '{\n'+',\n'.join(dump(k)+':{\n'+',\n'.join(dump(a)+':'+dump(b) for a,b in v.items())+'\n}' for k,v in items.items())+'\n}'
    ASSET.write_text('{"views":'+dump(data['views'])+',\n"systems":'+objects(data['systems'])+
                     ',\n"lakes":'+objects(data['lakes'])+',\n"archive":'+dump(data['archive'])+
                     ',\n"samples":[\n'+',\n'.join(map(dump,data['samples']))+'\n]}\n')


if __name__=='__main__':
    rebuild(Path(sys.argv[1]))
