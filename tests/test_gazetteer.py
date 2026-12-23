"""Integrity checks for the reviewed gazetteer and editorial associations."""
import re
import sqlite3
import unittest
from pathlib import Path

from paleoscope.atlas import database, catalogue, library_page


class Gazetteer(unittest.TestCase):
    def setUp(self):
        self.db=database(':memory:')
        self.addCleanup(self.db.close)

    def test_expansion(self):
        sites={s['name']:s for s in catalogue(self.db)}
        self.assertGreaterEqual(len(sites),200)
        names=Path(__file__).resolve().parent.parent.joinpath('web/glyphs.js').read_text(encoding='utf8').split('export const names = {')[1].split('};')[0]
        glyphs=set(re.findall(r"(\w+):\s*'",names))
        rows=self.db.execute('select site,qid,revision,lat,lon from core.gazetteer').fetchall()
        self.assertGreaterEqual(len(rows),167)
        for site,qid,rev,lat,lon in rows:
            s=sites[site]
            self.assertRegex(qid,r'^Q[1-9][0-9]*$')
            self.assertGreater(rev,0)
            for e in s['evidence']:
                self.assertTrue(set(e['keys'])<=glyphs,(site,e['keys']))
            if s['name'] in ('Giza','Caral','Sannai-Maruyama','Stonehenge','Göbekli Tepe'):
                self.assertTrue(any(qid in item['label'] for item in library_page(self.db,site,'References','Wikidata')['items']),site)
        self.assertEqual(len(set(x[1] for x in rows)),len(rows))

    def test_cited_locations_by_country(self):
        sites = {s['name']: s for s in catalogue(self.db)}
        minimum = {'Türkiye': 20, 'Peru': 24, 'Egypt': 26, 'Japan': 23,
                   'Cambodia': 17, 'United Kingdom': 24}
        totals = dict.fromkeys(minimum, 0)
        for name, lat, lon in self.db.execute('select site,lat,lon from core.gazetteer'):
            site = sites[name]
            if site['country'] not in totals or (lat, lon) != (site['lat'], site['lon']):
                continue
            dated = any(0 < p['young'] <= p['old'] and p['evidence']
                        and p['source'].startswith('https://') for p in site['phases'])
            cited = any(e['keys'] and e['note'] and e['url'].startswith('https://')
                        for e in site['evidence'])
            if dated and cited:
                totals[site['country']] += 1
        for country, count in minimum.items():
            self.assertGreaterEqual(totals[country], count, country)

    def test_reject_invalid_identity(self):
        for key,value in [('qid','Q-2'),('qid','Q5x'),('revision',0),('lat',91),('lon',-181)]:
            with self.subTest(key=key),self.assertRaises(sqlite3.IntegrityError):
                self.db.execute(f'update core.gazetteer set {key}=? where site="Caral"',(value,))
