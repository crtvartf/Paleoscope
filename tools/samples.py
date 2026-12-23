"""Rebuild reviewed site associations from p3k14c 2022.06, retaining lab identifiers."""
import csv
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / 'data'
# Explicit reviewed labels only. Generic Giza rows lack a close location fix.
LABELS = {'Altamira','Avebury','Caral','Cueva de las Manos','Giza plateau','Giza Khafre Pyramid',
          'Göbekli Tepe','Lascaux','Liangzhu','Mycenae','Nabta Playa','Newgrange','Poulnabrone',
          'Skara Brae','Stonehenge','West Kennet Long Barrow'}


# Only these reviewed labels from the Türkiye comparison qualify. Narrow spatial gates
# exclude the distant Üçağızlı points and the less precise Hacılar group.
TURKIYE={'Asikli Höyük':'Aşıklı Höyük','Cayönü':'Çayönü Tepesi','Nevali Çori':'Nevalı Çori',
         'Körtik Tepe':'Körtik Tepe','Hallan Çemi Tepesi':'Hallan Çemi','Karain':'Karain Cave',
         'Ucagizli Magara':'Üçağızlı Cave','Hacilar':'Hacılar Höyük','Çukuriçi Höyük':'Çukuriçi Höyük',
         'Cukurici':'Çukuriçi Höyük','Ulucak Höyük':'Ulucak Höyük','Barcin Höyük':'Barcın Höyük',
         'Barcin':'Barcın Höyük','Aktopraklik':'Aktopraklık Höyük','Arslantepe':'Arslantepe',
         'Alaca Höyük':'Alaca Höyük','Troy':'Troy','Yumuktepe':'Yumuktepe','Mersin (Yumuktepe)':'Yumuktepe'}


def samples(src):
    with (DATA/'sites.psv').open(encoding='utf8') as f:
        sites={s['name']:s for s in csv.DictReader(f,delimiter='|')}
    seen=set()
    for r in csv.DictReader(src):
        label=r['SiteName']
        if label not in LABELS and label not in TURKIYE:
            continue
        name='Giza' if label.startswith('Giza ') else TURKIYE.get(label,label)
        s=sites[name]
        if r['Country']!=s['country'].replace('Türkiye','Turkey'):
            continue
        if not r['LabID'] or not all(r[k] for k in ('Age','Error','Lat','Long')):
            continue
        tolerance=.01 if label in TURKIYE else .05
        if max(abs(float(r[k])-float(s[t])) for k,t in [('Lat','lat'),('Long','lon')])>tolerance:
            continue
        if r['LabID'] in seen:
            continue
        seen.add(r['LabID'])
        place='Pyramid of Khafre' if label=='Giza Khafre Pyramid' else ''
        yield name,place,label,r['LabID'],r['Material'],float(r['Age']),float(r['Error']),r['Reference'],r['Source']


if __name__=='__main__':
    with open(sys.argv[1],encoding='utf8') as src, (DATA/'samples.psv').open('w',encoding='utf8') as out:
        writer=csv.writer(out,delimiter='|',lineterminator='\n')
        writer.writerow('site place label lab material age error reference source'.split())
        writer.writerows(samples(src))
