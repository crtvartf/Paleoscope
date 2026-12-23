import unittest
from paleoscope.atlas import database, catalogue

class Atlas(unittest.TestCase):
    def test_sites(self):
        with database(':memory:') as db:
            sites = catalogue(db)
            self.assertGreaterEqual(len(sites), 24)
            self.assertEqual(len({s['name'] for s in sites}),len(sites))
            self.assertFalse(any('debated' in s for s in sites))
            for s in sites:
                if s['age'] is None:
                    self.assertEqual(s['scope'],'lead')
                else:
                    self.assertGreater(s['age'],0)
                self.assertTrue(s['finds'] and s['note'] and s['source'].startswith('https://'))
                self.assertTrue(-90<=s['lat']<=90 and -180<=s['lon']<=180)

    def test_discovery(self):
        with database(":memory:") as db:
            sites = {s["name"]: s for s in catalogue(db)}
            self.assertEqual(sites["Newgrange"]["form"], "Passage chamber")
            self.assertNotIn("type", sites["Giza"])
            self.assertNotIn("royal tombs",sites["Giza"]["summary"])
            self.assertIn("Pyramids",sites["Giza"]["finds"])
            self.assertEqual(sites["Stonehenge"]["form"], "Stone circle")
            self.assertEqual(sites["Giza"]["scope"], "historic")
            self.assertEqual(sites["Lascaux"]["scope"], "prehistoric")
            self.assertEqual(sites["Menga"]["form"], "Dolmen")
            self.assertIsNone(sites['Kaymaklı']['age'])
            self.assertLess(sites['Mycenae']['age'],4000)
            self.assertGreater(sites['Karahan Tepe']['age'],10000)
            self.assertTrue(all(s["scope"] in ("prehistoric", "historic", "lead") for s in sites.values()))

    def test_chronology(self):
        with database(':memory:') as db:
            sites = {s['name']:s for s in catalogue(db)}
        self.assertEqual(sites['Giza']['age'],4550)
        claims = sites['Giza']['phases']
        self.assertFalse(any(c['status']=='hypothesis' for c in claims))
        early = [c for c in claims if 'Schoch' in c['subject']]
        self.assertEqual(len(early),1)
        self.assertIn('Sphinx',early[0]['subject'])
        self.assertTrue(early[0]['counter'])
        self.assertTrue(any(c['status']=='reuse' for c in claims))
        for site in sites.values():
            for claim in site['phases']:
                self.assertLessEqual(claim['young'],claim['old'])
                self.assertTrue(claim['source'].startswith('https://'))

    def test_feature_evidence(self):
        with database(':memory:') as db:
            sites=catalogue(db)
        for site in sites:
            for record in [site,*site.get('places',[])]:
                self.assertTrue(record['evidence'],record['name'])
                for entry in record['evidence']:
                    self.assertTrue(entry['url'].startswith('https://'))
                    self.assertTrue(entry['note'] and entry['keys'])
        gobekli=next(s for s in sites if s['name']=='Göbekli Tepe')
        urls={k:[e['url'] for e in gobekli['evidence'] if k in e['keys']] for k in ('remains','pigment')}
        self.assertEqual(len(set(urls['remains'])),2)
        self.assertTrue(any('plos.org' in url for url in urls['remains']))
        self.assertIn('dainst.org',urls['pigment'][0])

    def test_curated_media(self):
        from paleoscope.atlas import library_page
        with database(':memory:') as db:
            for site in ('Giza','Göbekli Tepe'):
                photos=library_page(db,site,'Images')['items']
                self.assertGreaterEqual(len(photos),3)
                for image in photos:
                    self.assertTrue(image['credit'] and image['thumbnail'])
                    self.assertTrue(image['url'].startswith('https://commons.wikimedia.org/'))
            scans=library_page(db,'Giza','3D scans','Khafre')['items']
            self.assertEqual(len(scans),1)
            self.assertIn('Valley Temple',scans[0]['label'])
            self.assertIn('JE 10062',scans[0]['credit'])

    def test_density(self):
        with database(':memory:') as db:
            count,youngest = db.execute('select sum(n),min(age) from density').fetchone()
            self.assertGreater(count,10000)
            self.assertGreaterEqual(youngest,4000)

    def test_measurements(self):
        from paleoscope.atlas import library_page
        with database(':memory:') as db:
            sites={s['name']:s for s in catalogue(db)}
            self.assertNotIn('measurements',sites['Giza'])
            khafre=next(p for p in sites['Giza']['places'] if p['name']=='Pyramid of Khafre')
            self.assertTrue(any('carbon' in e['keys'] for e in khafre['evidence']))
            rows=library_page(db,'Giza','Radiocarbon','ETH-0315')
            self.assertEqual(rows['total'],1)
            item=rows['items'][0]['sample']
            self.assertEqual((item['material'],item['age'],item['error']),('charcoal',4235,90))
            self.assertEqual(item['place'],khafre['name'])
            self.assertGreater(library_page(db,'Göbekli Tepe','Radiocarbon')['total'],12)

    def test_turkiye_research_set(self):
        with database(':memory:') as db:
            sites={s['name']:s for s in catalogue(db) if s['country']=='Türkiye'}
            for name in ('Aşıklı Höyük','Çayönü Tepesi','Nevalı Çori','Boncuklu Höyük','Boncuklu Tarla',
                         'Körtik Tepe','Hallan Çemi','Karain Cave','Üçağızlı Cave','Hacılar Höyük',
                         'Çukuriçi Höyük','Ulucak Höyük','Barcın Höyük','Aktopraklık Höyük','Arslantepe',
                         'Kültepe','Alaca Höyük','Troy','Beycesultan','Yumuktepe'):
                s=sites[name]
                self.assertTrue(s['phases'] and s['evidence'],name)
                self.assertTrue(35<s['lat']<43 and 25<s['lon']<45,name)
                self.assertEqual(bool(s['form']),name=='Nevalı Çori')

    def test_turkiye_evidence_and_dating(self):
        with database(':memory:') as db:
            sites={s['name']:s for s in catalogue(db)}
            for name,expected in [('Aşıklı Höyük','house midden tool remains carbon'),
                                  ('Nevalı Çori','tpillar painting submerged'),
                                  ('Boncuklu Tarla','house jewel remains'),
                                  ('Barcın Höyük','bead ceramic pigment'),
                                  ('Alaca Höyük','relief remains'),
                                  ('Karain Cave','layers remains cave')]:
                keys={k for row in sites[name]['evidence'] for k in row['keys']}
                self.assertTrue(set(expected.split())<=keys,(name,keys))
            self.assertEqual(len([s for s in sites.values() if s['name']=='Troy']),1)

class FeatureSupport(unittest.TestCase):
    def test_scoped_support(self):
        from paleoscope import atlas
        with database(':memory:') as db:
            db.execute("insert into research_sources(id,site,url,body,site_score,site_judge) values(1,'Giza','https://example.org','granite blocks',1,'test')")
            db.execute("""insert into claims(id,source_id,claim,quote,origin,judge,support,conflict,attribution,grounding,category)
                values(1,1,'Granite','granite','worker','test',1,0,1,1,'observation')""")
            db.execute("insert into feature_support values(1,'Great Pyramid of Khufu','megablock','Granite blocks')")
            def records():
                sites=catalogue(db)
                atlas.attach_support(db,sites)
                return [p['support'] for s in sites for p in [s,*s.get('places',[])] if p.get('support')]
            self.assertEqual(records()[0][0]['note'],'Granite blocks')
            db.execute("update feature_support set place='Great Sphinx'")
            self.assertEqual(records(),[])
            db.execute("update feature_support set place='Great Pyramid of Khufu'")
            db.execute("update claims set status='rejected'")
            self.assertEqual(records(),[])

class GizaDetails(unittest.TestCase):
    def test_monument_context(self):
        with database(':memory:') as db:
            g=next(s for s in catalogue(db) if s['name']=='Giza')
            self.assertTrue(any('quarry' in e['keys'] for e in g['evidence']))
            self.assertTrue(any(p['young']==0 for p in g['phases']))
            khufu=g['places'][0]
            self.assertTrue(any('hole' in e['keys'] for e in khufu['evidence']))
            self.assertGreaterEqual(len(khufu['parts']),3)
            self.assertTrue(any(m['kind']=='Images' for m in khufu['media']))
