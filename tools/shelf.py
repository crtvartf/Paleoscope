"""Build the marine depth mask from NOAA ETOPO1 Ice Surface grid-registered NetCDF."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.io import netcdf_file
from scipy.ndimage import label

with netcdf_file(sys.argv[1], mmap=True) as grid:
    assert grid.variables['x'][0] == -180 and np.isclose(grid.variables['y'][0], -90)
    z = grid.variables['z']
    assert z.shape == (10801,21601)
    depth = -z[:0:-1,:-1].astype(np.int16)
    del z
# Keep the connected ocean, excluding inland basins below sea level.
regions,_ = label(depth>0,structure=np.ones((3,3)))
ocean = regions[5400,1200]
assert ocean and regions[5400,9000] == ocean
# The grid can close the narrow Bosporus. Include the Black Sea explicitly.
black_sea = regions[2820,12840]
assert black_sea
depth[(regions!=ocean)&(regions!=black_sea)] = 0
del regions
# Reserve 0 for land and retain deep samples for shoreline interpolation.
shelf = depth.clip(0,255).astype('uint8')
assert 0 < shelf[2118,10944] < 120 and shelf[5400,1200]==255 and not shelf[2880,13860]
folder = Path(__file__).resolve().parent.parent/'web/assets/shelf'
folder.mkdir(exist_ok=True)
# Eight extra nodes around each tile keep curves continuous across clip edges.
def save(data, size, path):
    padded = np.pad(data, ((0,0),(8,9)), mode='wrap')
    padded = np.pad(padded, ((8,9),(0,0)), mode='edge')
    for y in range(0,data.shape[0],size):
        for x in range(0,data.shape[1],size):
            tile = padded[y:y+size+17,x:x+size+17]
            Image.fromarray(tile).save(path(y//size,x//size))
save(shelf,1800,lambda y,x: folder/f'{y}-{x}.png')
save(shelf[::4,::4],5400,lambda y,x: folder.with_suffix('.png'))
