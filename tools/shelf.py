"""Build seamless terrain and relative sea-level grids. See docs/atlas.md for inputs."""
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
from netCDF4 import Dataset
from PIL import Image
from scipy.io import netcdf_file
from scipy.ndimage import label, maximum_filter, zoom, binary_propagation

assets = Path(__file__).resolve().parent.parent/'web/assets'


def relative_sea(path):
    # Gowan's deformation file gives sea relative to today's bed in metres,
    # including the common sea-level signal. Ages run fastest, latitude south first.
    with zipfile.ZipFile(path) as src, src.open(src.namelist()[0]) as stream:
        samples = []
        for lat in range(721):
            block = stream.read(1441*33*36)
            rows = np.frombuffer(block, 'S36').reshape(1441, 33)
            assert np.isclose(float(rows[0, 0].split()[2]), lat/4-90)
            samples.append(np.array([r.split()[3] for r in rows[:-1, :11].flat], dtype='f').reshape(1440,11))
    fields = np.roll(np.array(samples)[::-1], 720, axis=1).transpose(2,0,1)
    assert np.max(abs(fields[0])) < .01 and fields[8,208,608] < -70 and fields[4,120,800] > 100
    # Decimetres as two grayscale planes. Pad for the shared grid decoder.
    encoded = np.rint(fields*10+32768).astype('uint16').reshape(-1,1440)
    Image.fromarray(np.pad(np.hstack((encoded >> 8, encoded & 255)).astype('uint8'),1)).save(assets/'relative-sea.png')
    return fields.max(axis=0)


def calibrate(depth, path):
    patches = []
    # 15-second cell centres to 1-minute nodes. Feather the outer 0.25 degrees.
    with Dataset(path) as grid:
        grid.set_auto_mask(False)
        assert grid['elevation'].shape == (43200,86400)
        assert np.isclose(grid['lat'][0], -90+1/480) and np.isclose(grid['lon'][0], -180+1/480)
        regions = json.loads((assets/'calibration.json').read_text())
        for name,(west,south,east,north) in regions.items():
            x,y = (180+west)*60,(90-north)*60
            w,h = (east-west)*60,(north-south)*60
            a,b = (90+south)*240,x*4
            z = grid['elevation'][a-1:a+h*4+1,b-1:b+w*4+1][::-1].astype('f')
            assert z.min() < -20 and z.max() > 10
            target = depth[y:y+h+1,x:x+w+1]
            r,c = np.ogrid[:h+1,:w+1]
            blend = np.minimum(np.minimum(r,h-r),np.minimum(c,w-c)).clip(0,15)/15
            centre = sum(z[i::4,j::4] for i in range(2) for j in range(2))/4
            target[:] = np.rint(target*(1-blend)-centre*blend)
            # At close zoom retain the regional spacing. Match the coarse
            # terrain at the perimeter and keep the same eight-node gutter.
            base = depth[y-2:y+h+3,x-2:x+w+3].astype('f')
            factors = [(4*(n-1)+1)/n for n in base.shape]
            fine = zoom(base,factors,order=1)
            native = -sum(z[i:i+h*4+1,j:j+w*4+1] for i in range(2) for j in range(2))/4
            weight = zoom(blend,[(4*(n-1)+1)/n for n in blend.shape],order=1)
            interior = fine[8:-8,8:-8]
            interior += (native-interior)*weight
            fine = np.rint(fine).astype('int16')
            patches.append((name,y,x,h,w,fine))
    return patches


def save_patch(shelf, name, y, x, h, w, fine):
    # Seed with the connected ocean in the parent tile, even on shallow shelves.
    parent = shelf[y-2:y+h+3,x-2:x+w+3]
    factors = [(4*(n-1)+1)/n for n in parent.shape]
    seeds = zoom(parent,factors,order=0)
    marine_water = binary_propagation((seeds>56)&(fine>0),mask=fine>0,structure=np.ones((3,3)))
    assert np.any(marine_water)
    fine[(fine>0)&~marine_water] = -2000
    fine[(fine<=0)&(seeds==0)] = -2000
    Image.fromarray(encode(fine)).save(assets/'shelf'/f'{name}.png')


def marine(depth, high):
    # Preserve positive elevations only where marine water could reach them.
    regions,_ = label(depth>0,structure=np.ones((3,3)))
    sea = regions[5400,1200]
    black = regions[2820,12840]
    assert sea and black and regions[5400,9000] == sea
    ocean = (regions==sea)|(regions==black)
    depth[(depth>0)&~ocean] = -2000
    del regions
    high = maximum_filter(high,3,mode=('nearest','wrap'))
    envelope = np.repeat(np.repeat(high[:-1],15,axis=0),15,axis=1)
    connected,_ = label((depth+envelope>=0),structure=np.ones((3,3)))
    reachable = (connected==connected[5400,1200])|(connected==connected[2820,12840])
    depth[~reachable | ((depth<=0)&(envelope<.5))] = -2000
    return encode(depth)


def encode(depth):
    # One metre steps from +24 to -199 m, quadratic steps for high ground.
    above = (depth < -24)
    depth[above] = -24-np.rint(np.sqrt(-depth[above]-24))
    return (depth+56).clip(0,255).astype('uint8')


def save(data, size, path):
    padded = np.pad(data, ((0,0),(8,9)), mode='wrap')
    padded = np.pad(padded, ((8,9),(0,0)), mode='edge')
    for y in range(0,data.shape[0],size):
        for x in range(0,data.shape[1],size):
            tile = padded[y:y+size+17,x:x+size+17]
            Image.fromarray(tile).save(path(y//size,x//size))


if __name__ == '__main__':
    folder = assets/'shelf'
    folder.mkdir(exist_ok=True)
    high = relative_sea(sys.argv[2])
    with netcdf_file(sys.argv[1], mmap=True) as grid:
        assert grid.variables['x'][0] == -180 and np.isclose(grid.variables['y'][0], -90)
        depth = -grid.variables['z'][:0:-1,:-1].astype(np.int16)
        assert depth.shape == (10800,21600)
    patches = calibrate(depth,sys.argv[3])
    shelf = marine(depth,high)
    for patch in patches:
        save_patch(shelf,*patch)
    save(shelf,1800,lambda y,x: folder/f'{y}-{x}.png')
    save(shelf[::4,::4],5400,lambda y,x: folder.with_suffix('.png'))
