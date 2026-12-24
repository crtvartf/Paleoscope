"""Reproducible, rights-checked imports. The owner's atlas remains a separate DB."""
import csv
import hashlib
import json
import sqlite3
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / 'data'
SAMPLE_SOURCE = 'https://www.p3k14c.org/download/'
DOG_FILE = DATA / 'doggerland.json'
DOG_ID = 'ads-1126107'


def attach(db, path):
    db.execute('pragma foreign_keys=on')
    core = ':memory:' if str(path)==':memory:' else str(Path(path).with_suffix('.core.sqlite'))
    db.execute('attach database ? as core', (core,))


def schema(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS core.sources (
        id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0),
        license TEXT NOT NULL CHECK(license IN (
          'CC0-1.0','CC-BY-1.0','CC-BY-2.0','CC-BY-2.5','CC-BY-3.0','CC-BY-4.0',
          'CC-BY-SA-1.0','CC-BY-SA-2.0','CC-BY-SA-2.5','CC-BY-SA-3.0','CC-BY-SA-4.0')),
        author TEXT NOT NULL CHECK(length(trim(author, char(9,10,13,32)))>0),
        source_url TEXT NOT NULL CHECK(source_url GLOB 'https://[a-zA-Z0-9]*.*'
          AND source_url NOT GLOB '*[ '||char(9,10,13)||']*'),
        version TEXT NOT NULL CHECK(length(trim(version))>0)
    );
    CREATE TABLE IF NOT EXISTS core.gazetteer (
        source_id TEXT NOT NULL REFERENCES sources(id),
        site TEXT PRIMARY KEY NOT NULL CHECK(length(trim(site))>0),
        qid TEXT NOT NULL UNIQUE CHECK(qid GLOB 'Q[1-9]*' AND substr(qid,2) NOT GLOB '*[^0-9]*'),
        revision INTEGER NOT NULL CHECK(typeof(revision)='integer' AND revision>0),
        lat REAL NOT NULL CHECK(lat BETWEEN -90 AND 90),
        lon REAL NOT NULL CHECK(lon BETWEEN -180 AND 180),
        evidence_type TEXT NOT NULL CHECK(evidence_type='gazetteer')
    );
    CREATE TABLE IF NOT EXISTS core.samples (
        source_id TEXT NOT NULL REFERENCES sources(id),
        lab TEXT NOT NULL CHECK(length(trim(lab))>0),
        site TEXT NOT NULL, place TEXT NOT NULL, label TEXT NOT NULL,
        material TEXT NOT NULL, reference TEXT NOT NULL, source TEXT NOT NULL,
        evidence_type TEXT NOT NULL CHECK(evidence_type='radiocarbon'),
        raw_date REAL NOT NULL CHECK(typeof(raw_date)='real' AND abs(raw_date)<1e308),
        error REAL NOT NULL CHECK(typeof(error)='real' AND error>0 AND error<1e308),
        calibration_curve TEXT,
        calibrated_range TEXT,
        PRIMARY KEY(source_id,lab),
        CHECK((calibration_curve IS NULL)=(calibrated_range IS NULL)),
        CHECK(calibration_curve IS NULL OR length(trim(calibration_curve))>0),
        CHECK(calibrated_range IS NULL OR CASE WHEN json_valid(calibrated_range)
          THEN json_array_length(calibrated_range)>0 ELSE 0 END)
    );
    CREATE INDEX IF NOT EXISTS core.sample_site ON samples(site,place);
    CREATE TABLE IF NOT EXISTS core.landscape (
        source_id TEXT NOT NULL REFERENCES sources(id),
        record_id TEXT NOT NULL CHECK(length(trim(record_id))>0),
        evidence_type TEXT NOT NULL CHECK(evidence_type IN
            ('measured','seismic','radiocarbon','modeled','paper-derived')),
        geometry TEXT NOT NULL CHECK(json_valid(geometry) AND
          coalesce(json_extract(geometry,'$.type') IN ('Point','Polygon','LineString'),0) AND
          coalesce(json_array_length(geometry,'$.coordinates')>0,0)),
        properties TEXT NOT NULL CHECK(json_valid(properties) AND json_type(properties)='object'),
        PRIMARY KEY(source_id,record_id)
    );
    """)
    # Disjoint calendar intervals stay separate. SQLite CHECK cannot iterate JSON.
    for event in ('INSERT','UPDATE'):
        db.execute(f"DROP TRIGGER IF EXISTS core.interval_{event}")
        db.execute(f"""CREATE TRIGGER core.interval_{event}
            BEFORE {event} ON samples WHEN json_valid(new.calibrated_range)
            BEGIN
              SELECT RAISE(ABORT,'Expected pairs of younger and older calendar BP bounds')
              FROM json_each(new.calibrated_range)
              WHERE CASE WHEN type='array' THEN
                length(trim(new.calibration_curve,char(9,10,13,32)))=0
                OR abs(json_extract(value,'$[0]'))>=1e308 OR abs(json_extract(value,'$[1]'))>=1e308
                OR json_array_length(value)!=2 OR json_type(value,'$[0]') NOT IN ('integer','real')
                OR json_type(value,'$[1]') NOT IN ('integer','real')
                OR json_extract(value,'$[0]')>json_extract(value,'$[1]')
                ELSE 1 END;
            END""")


def reviewed(path, digest):
    text = path.read_text(encoding='utf-8')
    if hashlib.sha256(text.encode()).hexdigest() != digest:
        raise ValueError(f'Check source rights and review changes before importing {path.name}')
    return text


def seed(db):
    # A release's attribution only applies to the reviewed bytes, never arbitrary local files.
    samples=reviewed(DATA/'samples.psv','02002b96f927493f1cec8325a2436ab55e0d05446ff4e3e3e4ace1bf9fd2d85a')
    places=reviewed(DATA/'gazetteer.psv','990b680849a05cee1654a8714484477810874aa11bc49ee5ad68678a4d63e31d')
    dog=json.loads(reviewed(DOG_FILE,'9963ebb568e5476036bc302fa6752a41b38a9e45e044c01fbb9df9d3c209221a'))
    db.executemany("""INSERT INTO core.sources VALUES (?,?,?,?,?)
        ON CONFLICT(id) DO UPDATE SET license=excluded.license,author=excluded.author,
          source_url=excluded.source_url,version=excluded.version""",[
        ('p3k14c-2022.06','CC0-1.0','Bird et al. · PEOPLE 3000',SAMPLE_SOURCE,'2022.06'),
        ('wikidata','CC0-1.0','Wikidata contributors','https://www.wikidata.org/','Per-item revisions'),
        (DOG_ID,dog['license'],dog['author'],dog['source_url'],'2025 v1')])
    db.execute("delete from core.gazetteer where source_id='wikidata'")
    db.executemany("""insert into core.gazetteer values
        ('wikidata',:site,:qid,:revision,:lat,:lon,'gazetteer')""",
        csv.DictReader(places.splitlines(),delimiter='|'))
    db.executemany("""INSERT INTO core.samples
        (source_id,lab,site,place,label,material,reference,source,evidence_type,raw_date,error)
        VALUES ('p3k14c-2022.06',:lab,:site,:place,:label,:material,:reference,:source,
                'radiocarbon',:age,:error)
        ON CONFLICT(source_id,lab) DO UPDATE SET
          site=excluded.site,place=excluded.place,label=excluded.label,reference=excluded.reference,
          source=excluded.source,material=excluded.material,raw_date=excluded.raw_date,error=excluded.error,
          calibration_curve=NULL,calibrated_range=NULL
        WHERE (site,place,label,reference,source,material,raw_date,error) IS NOT
              (excluded.site,excluded.place,excluded.label,excluded.reference,excluded.source,
               excluded.material,excluded.raw_date,excluded.error)""",csv.DictReader(samples.splitlines(),delimiter='|'))
    db.execute('delete from core.landscape where source_id=?',(DOG_ID,))
    db.executemany('insert into core.landscape values (?,?,?,?,?)',(
        (DOG_ID,row['id'],row['properties'].pop('evidence_type'),
         json.dumps(row['geometry'],separators=(',',':')),json.dumps(row['properties']))
        for row in dog['features']))


def doggerland(db):
    author,license,url,version=db.execute(
        'select author,license,source_url,version from core.sources where id=?',(DOG_ID,)).fetchone()
    rows=db.execute('select record_id,evidence_type,geometry,properties from core.landscape where source_id=?',
                    (DOG_ID,))
    return dict(type='FeatureCollection',author=author,license=license,source_url=url,version=version,
                features=[dict(type='Feature',id=key,geometry=json.loads(geo),
                               properties=dict(json.loads(props),evidence_type=method))
                          for key,method,geo,props in rows])


def sample_page(db,site,query,size,offset):
    where='from core.samples m join core.sources s on m.source_id=s.id where site=?'
    args=[site]
    if query:
        where+=''' and instr(lower(lab||' '||place||' '||label||' '||material||' '||reference||
                   ' '||source||' '||raw_date||' '||source_id||' '||author),lower(?))'''
        args.append(query)
    total=db.execute('select count(*) '+where,args).fetchone()[0]
    cur=db.cursor()
    cur.row_factory=sqlite3.Row
    rows=cur.execute('select m.*,raw_date age,license,author,source_url,version '+where+
                     ' order by m.rowid limit ? offset ?',(*args,size,offset))
    items=[]
    for row in rows:
        sample=dict(row)
        if sample['calibrated_range']:
            sample['calibrated_range']=json.loads(sample['calibrated_range'])
        items.append(dict(label=row['lab'],url=row['source_url'],credit='p3k14c '+row['version'],sample=sample))
    return total,items
