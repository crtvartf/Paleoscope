"""Build the atlas ice margins from PaleoMIST 1.0 (see README for attribution)."""
import sys
from pathlib import Path

import numpy as np
from netCDF4 import Dataset
from PIL import Image
from scipy.ndimage import distance_transform_edt


def margins(dataset):
    assert np.allclose(dataset['lon'][:], np.linspace(-180, 180, 1441))
    assert np.allclose(dataset['lat'][:], np.linspace(-90, 90, 721))
    times = list(dataset['time'][:])
    for age in range(0, 25001, 2500):
        # Exclude metre-scale noise in the resampled thickness field.
        ice = dataset['ice_thickness'][times.index(-age), ::-1, :].filled(0) >= 10
        # Wrap longitude beyond the largest encodable distance on both sides.
        ice = np.concatenate([ice[:, -66:-1], ice, ice[:, 1:66]], axis=1)
        distance = distance_transform_edt(~ice) - distance_transform_edt(ice)
        field = np.clip(128 + 2 * distance[:, 65:-65], 0, 255).astype('uint8')
        yield Image.fromarray(np.pad(field, 1, constant_values=255))


if __name__ == '__main__':
    with Dataset(sys.argv[1]) as dataset:
        folder=Path(__file__).resolve().parent.parent/'web/assets/glaciers'
        folder.mkdir(exist_ok=True)
        for i,frame in enumerate(margins(dataset)):
            frame.save(folder/f'{i}.png', optimize=True)
