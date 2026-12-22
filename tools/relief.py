"""Generate subtle terrain shading for the atlas from the same grid as shelf.py."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.io import netcdf_file
from scipy.ndimage import gaussian_filter

with netcdf_file(sys.argv[1], mmap=True) as grid:
    z=grid.variables['z']
    elevation=np.empty((2700,5400),dtype='float32')
    for j in range(0,2700,50):
        elevation[j:j+50]=z[4*j:4*(j+50),:-1].reshape(50,4,5400,4).mean(axis=(1,3))
    del z
elevation=elevation[::-1]
# Mix broad ridgelines with local slopes, lit from the northwest.
shade=np.full_like(elevation,128)
for sigma,strength in [(0,48),(2,40),(9,26)]:
    dy,dx=np.gradient(gaussian_filter(elevation,sigma))
    shade+=strength*np.tanh((dx+dy)/155)
shade+=np.clip(elevation/85,-16,24)
Image.fromarray(shade.clip(12,245).astype('uint8')).save(Path(__file__).resolve().parent.parent/'web/assets/relief.jpg',quality=91,optimize=True)
