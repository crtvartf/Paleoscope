"""Build the local, approximate p3k14c lead index without touching the atlas."""
import csv
import hashlib
import math
import re
from pathlib import Path
import sqlite3
import tempfile

from .atlas import BASE, folded

HOME=BASE/'local'/'ai'


def km(lat,lon,a,b):
    half=math.sin(math.radians(lat-a)/2)**2
    half+=math.cos(math.radians(lat))*math.cos(math.radians(a))*math.sin(math.radians(lon-b)/2)**2
    return 12742*math.asin(math.sqrt(min(1,half)))


def build_index(path,home=HOME):
    home.mkdir(parents=True,exist_ok=True)
    records={}
    with open(path,encoding='utf-8-sig',newline='') as src:
        for row in csv.DictReader(src):
            site=re.sub(r'\s*\[\d+\]$','',row['SiteName'].strip())
            country=row['Country'].strip()
            lab=row['LabID'].strip()
            try:
                lat,lon,age=(float(row[k]) for k in ('Lat','Long','Age'))
            except ValueError:
                continue
            if (not -90<=lat<=90 or not -180<=lon<=180 or not 4000<=age<=100000
                    or 'ÔøΩ' in site or '�' in site or not lab or not country or not 2<len(site)<=130
                    or folded(site) in ('','unknown','unnamed','not recorded','various')):
                continue
            # A coordinate can represent an administrative centroid shared by different sites.
            key=(folded(site),country,round(lat,2),round(lon,2))
            item=records.setdefault(key,[site,country,lat,lon,{}])
            item[4][lab]=round(age)
    if not records:
        raise ValueError('No valid samples')
    with tempfile.TemporaryDirectory(dir=home) as tmp:
        target=Path(tmp)/'index.sqlite'
        db=sqlite3.connect(target)
        with db:
            db.execute('create table leads(lead text primary key,site,country,lat real,lon real,samples,oldest,lab)')
            db.execute('create index latitude on leads(lat)')
            for key,(site,country,lat,lon,labs) in records.items():
                lead=hashlib.sha256(repr(key).encode()).hexdigest()[:20]
                lab=max(labs,key=labs.get)
                db.execute('insert into leads values(?,?,?,?,?,?,?,?)',
                           (lead,site,country,lat,lon,len(labs),labs[lab],lab))
        db.close()
        target.replace(home/'index.sqlite')
    return len(records)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv',help='Path to a p3k14c 2022.06 CSV or regional subset')
    print(build_index(parser.parse_args().csv),'approximate lead locations')
