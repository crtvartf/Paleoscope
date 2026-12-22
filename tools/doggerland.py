"""Build the reviewed Unpath'd Waters subset from two pinned ADS archives."""
import argparse
import hashlib
import json
from pathlib import Path

CHANNELS='Unpathd_Waters_Palaeolandscape_Features.zip'
CORES='Submerged_Landscapes_Research_Centre_Boreholes_2016_to_2019.zip'
DIGESTS={
    CHANNELS:'5fda17628def42b11cea3f6f4b793c1bbc8173c7fc9aa57a7108c47eae90a0a0',
    CORES:'4737be12c60353c6f4b494b7a6ece6e17b91bc85070dae20388663364fbcd719',
}


def coordinate(lon,lat):
    if not (-1 < lon < 7 and 51 < lat < 57):
        raise ValueError('Outside the southern North Sea')
    return [round(lon,5),round(lat,5)]


def borehole(record,point):
    code=record['Core Name']
    kind='peat' if record['Peat']=='Yes' else 'borehole'
    return dict(type='Feature', id='core-'+code, geometry=dict(type='Point',coordinates=point),
                properties=dict(name=code,kind=kind,evidence_type='measured',
                                source='Submerged Landscapes Research Centre',survey_year=record['Date'],
                                radiocarbon=record['C14']=='Yes',osl=record['OSL']=='Yes',
                                analysis=record['Analysis'],notes=record['Notes']))


def build(root):
    for filename,digest in DIGESTS.items():
        path=root/filename
        if path.stat().st_size>4_000_000 or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
            raise ValueError(f'Unreviewed archive checksum for {filename}')

    # Build-only dependencies. Both pinned archives use WGS84 UTM zone 31N.
    import shapefile
    from pyproj import Transformer
    from shapely.geometry import Polygon
    from shapely.geometry.polygon import orient

    transform=Transformer.from_crs(32631,4326,always_xy=True).transform
    features=[]
    with shapefile.Reader(str(root/CHANNELS)) as archive:
        for row in archive.iterShapeRecords():
            shape,record=row.shape,row.record
            if record.Source!="Europe's Lost Frontiers" or record.Type!='Channel':
                continue
            if len(shape.parts)!=1:
                continue
            polygon=Polygon(shape.points)
            if not polygon.is_valid:
                continue
            # Preserve thin channels where simplifying would change their area substantially.
            simplified=polygon.simplify(75)
            if abs(simplified.area-polygon.area)>.1*polygon.area:
                simplified=polygon
            ring=[coordinate(*transform(x,y)) for x,y in orient(simplified).exterior.coords]
            if not Polygon(ring).is_valid:
                continue
            period=record.Age if record.Age!='Late Pleistocene to Early Pleistocene' else 'Unknown'
            props=dict(name=f'Channel {record.Number}',kind='channel',source=record.Source,
                       evidence_type='seismic',period=period)
            features.append(dict(type='Feature',id=f'channel-{record.Number}',properties=props,
                                 geometry=dict(type='Polygon',coordinates=[ring])))
    with shapefile.Reader(str(root/CORES)) as archive:
        for row in archive.iterShapeRecords():
            point=coordinate(*transform(*row.shape.points[0]))
            features.append(borehole(row.record,point))
    if len({item['id'] for item in features})!=len(features):
        raise ValueError('Duplicate Doggerland feature ID')
    return dict(type='FeatureCollection',author='University of Bradford',license='CC-BY-4.0',
                source_url='https://doi.org/10.5284/1126107',features=features)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    args.output.write_text(json.dumps(build(args.archives),separators=(',',':'))+'\n',encoding='utf-8')
