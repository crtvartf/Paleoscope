"""Rebuild reviewed site associations from p3k14c 2022.06, retaining lab identifiers."""
import csv
import math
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


# Further reviewed labels: p3k14c site name -> (catalogue site, monument or '', farthest distance in km
# from that monument, or else from the site or the nearest of its monuments). A label qualifies only when it names the site, one of its parts or one of
# its monuments. Neighbouring but separate places stay out: Woodhenge, the Stonehenge Cursus, Sechin Alto,
# Deir el-Bahari, Umm el-Qa'ab, Gough's Old Cave, Dolmen de Viera, the Kiusu loci and Ballynahatty.
NAMED={
    # Egypt
    'Abu Roash Djedefre Pyramid Temple':('Abu Rawash','Pyramid of Djedefre',.5),
    'Abusir':('Abusir','',2.5),'Abusir Ptahshepses Mastaba':('Abusir','',1),
    'Dahshur':('Dahshur','',2),'Dahshur Senusret III boat pit':('Dahshur','Pyramid of Senusret III',.5),
    'Deir el-Medina':('Deir el-Medina','',1),'Giza Western Cemetery':('Giza','',1),
    'Illahun Senusret II Pyramid':('El Lahun','Pyramid of Senusret II',.5),
    'Illahun [1]':('El Lahun','',3),'Illahun [2]':('El Lahun','',3),
    'Meydum':('Meidum','',1),'Meydum Sneferu Pyramid':('Meidum','Meidum Pyramid',.5),
    'Merimde Beni Salame':('Merimde Beni Salama','',2.5),'Nabta':('Nabta Playa','',5),
    'Saqqara':('Saqqara','',1),'Saqqara Grab':('Saqqara','',1),'Saqqara Heil':('Saqqara','',1),
    'Saqqara Reg.':('Saqqara','',1),'Saqqara [1]':('Saqqara','',1),'Saqqara [5]':('Saqqara','',1),
    'Saqqara [7]':('Saqqara','',1),'Saqqara Horemheb Tomb':('Saqqara','',1),
    'Saqqara Iurudef Tomb':('Saqqara','',1),'Saqqara Maya Tomb':('Saqqara','',1),
    'Saqqara Mereruka Mastaba':('Saqqara','',1),
    'Saqqara (South) Shepseskaf Mastaba el-Faraoun':('Saqqara','',4),
    'Saqqara (South) Shepseskaf Mortuary Temple':('Saqqara','',4),
    'Saqqara Teti Pyramid':('Saqqara','Pyramid of Teti',.5),'Saqqara Unas Pyramid':('Saqqara','Pyramid of Unas',.5),
    'Saqqara Userkaf Pyramid':('Saqqara','Pyramid of Userkaf',.5),
    "Saqqara Userkaf Queen's Pyramid":('Saqqara','Pyramid of Neferhetepes',.5),
    # Britain and Ireland
    'Avebury 1985/86':('Avebury','',1),'Avebury southern car park':('Avebury','',1),
    'Silbury Hill':('Silbury Hill','',1),'Silbury Hill Avebury':('Silbury Hill','',1),
    'Barnhouse':('Barnhouse Settlement','',1),'Barnhouse Stenness':('Barnhouse Settlement','',1),
    'Stones of Stenness Orkney':('Standing Stones of Stenness','',1),
    'Beaghmore':('Beaghmore','',1),'Bryn Celli Ddu':('Bryn Celli Ddu','',1),
    'Callanish Lewis':('Callanish Stones','',1),'Callanish Kerb Cairn':('Callanish Stones','',1),
    'Creswell Crags':('Creswell Crags','',2),'Church Hole Creswell Crags':('Creswell Crags','',2),
    "Mother Grundy's Parlour":('Creswell Crags','',2),"Mother Grundy's Parlor":('Creswell Crags','',2),
    "Mother Grundy's Parlour Creswell Crags":('Creswell Crags','',2),'Pin Hole Cave':('Creswell Crags','',2),
    'Pinhole Cave':('Creswell Crags','',2),"Robin Hood's Cave":('Creswell Crags','',2),
    'Durrington Walls':('Durrington Walls','',1),'Durrington Walls Amesbury':('Durrington Walls','',3.5),
    'Stonehenge Amesbury':('Stonehenge','',1),
    "Gough's Cave":("Gough's Cave",'',1),"Gough's New Cave":("Gough's Cave",'',1),
    "Gough’s Cave Cheddar":("Gough's Cave",'',1),"Gouch's Cave":("Gough's Cave",'',1),
    "Grime's Graves":("Grime's Graves",'',1),'Grimes Graves':("Grime's Graves",'',1),
    "Grime´s Graves":("Grime's Graves",'',1),
    'Knap of Howar':('Knap of Howar','',1),'Knap of Howar Papa Westray':('Knap of Howar','',1),
    'Maeshowe':('Maeshowe','',1),'Maes Howe':('Maeshowe','',1),
    'Midhowe Rousay':('Midhowe Chambered Cairn','',1),'Ness of Brodgar':('Ness of Brodgar','',1),
    'Rollright Stones (King Stone)':('Rollright Stones','',1),'King Stone':('Rollright Stones','',1),
    'Star Carr':('Star Carr','',1),'Star Carr B':('Star Carr','',1),
    'Star Carr Vale of Pickering':('Star Carr','',1),'Starr Carr':('Star Carr','',1),
    "Wayland's Smithy":("Wayland's Smithy",'',1),"Wayland's Smithy Ashbury":("Wayland's Smithy",'',1),
    'West Kennet':('West Kennet Long Barrow','',1),
    # Rest of Europe
    'Altamira II':('Altamira','',1),'Altamira III':('Altamira','',1),'Altamira inner vestibule':('Altamira','',1),
    'Chauvet':('Chauvet Cave','',1),"Chauvet-Pont d'Arc":('Chauvet Cave','',1),
    'Dolmen de Menga':('Menga','',1),
    # Southwest Asia
    'Atlit-Yam':('Atlit Yam','',1),'Jericho':('Tell es-Sultan','',1),
    'GÔøΩbekli Tepe':('Göbekli Tepe','',1),'Bogazköy':('Hattusa','',1),'Bogazköy-Büyükkaya':('Hattusa','',1),
    'Gordion':('Gordion','',2),'Yassi Höyük (Gordion)':('Gordion','',2),'Karain B':('Karain Cave','',2.5),
    'Kösk Höyük':('Köşk Höyük','',2.5),'Troia':('Troy','',1),'Yesilova':('Yeşilova Höyük','',1),
    'Çadir Höyük':('Çadır Höyük','',1),'Catalhöyük East':('Çatalhöyük','',1),'Çatalhöyük East':('Çatalhöyük','',1),
    'Catalhöyük West':('Çatalhöyük','',1),'Çatalhöyük West':('Çatalhöyük','',1),
    # Americas
    'Huaca Prieta':('Huaca Prieta','',1),'La Galgada':('La Galgada','',1),
    'Boqueirao da Pedra Furada':('Pedra Furada','',3),'Boqueirao de Pedra Furada':('Pedra Furada','',3),
    # Japan
    'Karinba 1':('Karinba Site','',1),'Karinba 3':('Karinba Site','',1),'Kasori':('Kasori Shell Mound','',1),
    'Kazahari(1)':('Kazahari I Site','',1),'Kitakogane 2':('Kitakogane Shell Mound','',1),
    'Komakino':('Komakino Site','',1),'Sannai':('Sannai-Maruyama','',1),'Takasago':('Takasago Burial Site','',1),
}


def km(lat,lon,lat2,lon2):
    p=math.pi/180
    return 12742*math.asin(math.sqrt(math.sin((lat2-lat)*p/2)**2+math.cos(lat*p)*math.cos(lat2*p)*math.sin((lon2-lon)*p/2)**2))


def samples(src):
    with (DATA/'sites.psv').open(encoding='utf8') as f:
        sites={s['name']:s for s in csv.DictReader(f,delimiter='|')}
    with (DATA/'places.psv').open(encoding='utf8') as f:
        places={(p['site'],p['name']):p for p in csv.DictReader(f,delimiter='|') if p['lat'] and p['lon']}
    seen=set()
    for r in csv.DictReader(src):
        label=r['SiteName']
        if label not in LABELS and label not in TURKIYE and label not in NAMED:
            continue
        if label in NAMED:
            name,place,limit=NAMED[label]
        else:
            name='Giza' if label.startswith('Giza ') else TURKIYE.get(label,label)
            place='Pyramid of Khafre' if label=='Giza Khafre Pyramid' else ''
        s=sites[name]
        if r['Country']!=s['country'].replace('Türkiye','Turkey'):
            continue
        if not r['LabID'] or not all(r[k] for k in ('Age','Error','Lat','Long')):
            continue
        if label in NAMED:
            # A necropolis spreads over kilometres, so a sample may sit by any of its monuments.
            near=[places[name,place]] if place else [s,*(p for (site,_),p in places.items() if site==name)]
            if min(km(float(r['Lat']),float(r['Long']),float(at['lat']),float(at['lon'])) for at in near)>limit:
                continue
        else:
            tolerance=.01 if label in TURKIYE else .05
            if max(abs(float(r[k])-float(s[t])) for k,t in [('Lat','lat'),('Long','lon')])>tolerance:
                continue
        if r['LabID'] in seen:
            continue
        seen.add(r['LabID'])
        yield name,place,label,r['LabID'],r['Material'],float(r['Age']),float(r['Error']),r['Reference'],r['Source']


if __name__=='__main__':
    with open(sys.argv[1],encoding='utf8') as src, (DATA/'samples.psv').open('w',encoding='utf8') as out:
        writer=csv.writer(out,delimiter='|',lineterminator='\n')
        writer.writerow('site place label lab material age error reference source'.split())
        writer.writerows(samples(src))
