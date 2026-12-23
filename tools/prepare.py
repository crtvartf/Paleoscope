"""Rebuild radiocarbon density from the source CSV in README."""
import csv, json, sys, collections
from pathlib import Path
root=Path(sys.argv[1])
def source(name):
    return root/('paleo-'+name)
counts=collections.Counter()
with source('dates.csv').open() as f:
    for row in csv.DictReader(f):
        try:
            age=float(row['Age'])
            lat,lon=float(row['Lat']),float(row['Long'])
        except ValueError:
            continue
        if 4000<=age<=60000 and abs(lat)<=90 and abs(lon)<=180 and (lat or lon):
            counts[round(lat*4)/4,round(lon*4)/4,int(age//500)*500]+=1
print(sum(counts.values()),len(counts))
Path(__file__).resolve().parent.parent.joinpath('data/density.json').write_text(json.dumps([(*k,n) for k,n in sorted(counts.items())],separators=(',',':')))
