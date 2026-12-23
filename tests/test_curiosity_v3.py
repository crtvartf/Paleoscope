import hashlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from paleoscope import atlas
from paleoscope import curiosity_v3 as v3
from paleoscope import flagship


def source(url, title, body, kind="excerpt"):
    return {"url": url, "title": title, "body": body, "kind": kind, "credit": "Test"}


class Projection(unittest.TestCase):
    def test_deterministic_claim_projects_to_flagship_contract(self):
        body = "Derinkuyu contains a central ventilation shaft measuring 3 m by 2.8 m that connects several levels."
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            report = v3.run(
                "Derinkuyu",
                docs=[source("https://example.org/a", "Derinkuyu", body)],
                flagship_home=tmp,
                cache_home=tmp / "cache",
                budget=v3.c2.Budget(max_passages=4, max_claims=4),
            )
        self.assertEqual(report["version"], "curiosity_v3")
        self.assertEqual(report["mode"], "dry-run")
        self.assertEqual(report["tokens"]["total_tokens"], 0)
        accepted = report["accepted"]
        self.assertTrue(accepted)
        claim = accepted[0]
        self.assertIn("note", claim)
        self.assertIn("glyph", claim)
        self.assertEqual((claim["young"], claim["old"]), (-1, -1))
        self.assertIn(claim["quote"], body)
        self.assertTrue(report["merged"]["flagshipClaims"])
        self.assertEqual(report["merged"]["flagshipValid"], len(report["merged"]["flagshipClaims"]))
        for row in report["merged"]["flagshipClaims"]:
            self.assertTrue(flagship.valid(row, report["sourceDocuments"]))

    def test_projection_keeps_model_years_and_the_dataset_converts_once(self):
        from paleoscope import explore
        body = ("The AD 1170 earthquake ruined the walls of Zzyzx Hall. "
                "Zzyzx Hall was inscribed as a World Heritage Site in 1984. "
                "A shrine below the hall is dated 1100–700 BCE. "
                "The town flourished from AD 800 to 1200.")
        docs = [source("https://example.org/zz", "Zzyzx Hall", body)]
        def claim(quote, young, old):
            return dict(doc=0, quote=quote, claim=quote, note=quote, kind="phase", part="event",
                        place="Zzyzx Hall", glyph="", young=young, old=old)
        rows = [claim("The AD 1170 earthquake ruined the walls of Zzyzx Hall.", 1170, 1170),
                claim("Zzyzx Hall was inscribed as a World Heritage Site in 1984.", 1984, 1984),
                claim("A shrine below the hall is dated 1100–700 BCE.", 1100, 700),
                claim("The town flourished from AD 800 to 1200.", 1200, 1200)]
        merged, flagship_claims = v3.project("Zzyzx Hall", dict(accepted=rows), docs, [])
        # Projecting the projection again changes nothing: no conversion happens here.
        again, _ = v3.project("Zzyzx Hall", dict(accepted=merged), docs, [])
        raw = [(1170, 1170), (1984, 1984), (700, 1100), (1200, 1200)]
        for got in (merged, flagship_claims, again):
            self.assertEqual([(r["young"], r["old"]) for r in got], raw)
        report = dict(accepted=again, sourceDocuments=docs)
        out = {c["note"][:12]: (c["kind"], c["young"], c["old"]) for c in explore.to_dataset("Zzyzx Hall", report)}
        self.assertEqual(out, {"The AD 1170 ": ("phase", 830, 830), "Zzyzx Hall w": ("observation", -1, -1),
                               "A shrine bel": ("phase", 2700, 3100), "The town flo": ("phase", 1200, 1200)})

    def test_model_phase_survives_to_dataset_with_its_bounds(self):
        from paleoscope import dataset, explore
        body = ("Zzyzx Hall was built about 1600-1100 BC on a terrace above the river. "
                "Zzyzx Hall was rebuilt in AD 1170 after an earthquake damaged its walls.")
        rows = [{"claim": "Zzyzx Hall was built about 1600-1100 BC on the river terrace.",
                 "quote": "Zzyzx Hall was built about 1600-1100 BC on a terrace above the river.",
                 "kind": "phase", "place": "Zzyzx Hall", "young": 3100, "old": 3600},
                {"claim": "Zzyzx Hall was rebuilt in AD 1170 after an earthquake.",
                 "quote": "Zzyzx Hall was rebuilt in AD 1170 after an earthquake damaged its walls.",
                 "kind": "phase", "place": "Zzyzx Hall", "young": 1170, "old": 1170},
                {"claim": "Zzyzx Hall has a terrace of unknown date above the river.",
                 "quote": "Zzyzx Hall was built about 1600-1100 BC on a terrace above the river.",
                 "kind": "phase", "place": "Zzyzx Hall", "young": -1, "old": 3600}]
        def model(site, passage, probe_name="", prior=()):
            return [row for row in rows if row["quote"] in passage["text"]]
        with tempfile.TemporaryDirectory() as tmp, patch.object(v3.c2, "request_model", side_effect=model):
            tmp = Path(tmp)
            report = v3.run("Zzyzx Hall", send=True, docs=[source("https://example.org/zz", "Zzyzx Hall", body)],
                            flagship_home=tmp, cache_home=tmp / "cache",
                            budget=v3.c2.Budget(max_passages=4, max_calls=4, max_claims=6))
        claims = {c["note"][:24]: c for c in explore.to_dataset("Zzyzx Hall", report)}
        built, rebuilt = claims["Zzyzx Hall was built abo"], claims["Zzyzx Hall was rebuilt i"]
        self.assertEqual((built["kind"], built["young"], built["old"]), ("phase", 3100, 3600))
        self.assertEqual((rebuilt["kind"], rebuilt["young"], rebuilt["old"]), ("phase", 830, 830))
        self.assertEqual((claims["Zzyzx Hall has a terrace"]["kind"], claims["Zzyzx Hall has a terrace"]["young"]),
                         ("observation", -1))
        for c in claims.values():
            self.assertIsNone(dataset.validate_claim(c))

    def test_extraction_prompts_ask_for_years_before_the_reference_year(self):
        self.assertIn("years before 2000 (a BCE year plus 2000, a CE year subtracted from 2000", flagship.SYSTEM)
        self.assertIn("An event after 1950", flagship.SYSTEM)
        self.assertNotIn("1950)", flagship.SYSTEM)
        self.assertIn("years before 2000", flagship.REVIEW_DATING)

    def test_independent_source_class_survives_projection(self):
        body = ("Derinkuyu contains a central ventilation shaft measuring 3 m by 2.8 m "
                "that connects several levels.")
        independent = source("https://independent.example/derinkuyu-notes", "Derinkuyu field notes", body)
        independent["sourceClass"] = "independent"
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            report = v3.run(
                "Derinkuyu",
                docs=[independent],
                flagship_home=tmp,
                cache_home=tmp / "cache",
                budget=v3.c2.Budget(max_passages=4, max_claims=4),
            )
        self.assertTrue(report["accepted"])
        self.assertEqual(report["accepted"][0]["sourceClass"], "independent")
        self.assertEqual(report["sourceDocuments"][0]["sourceClass"], "independent")

    def test_glyph_mapping_is_conservative(self):
        self.assertEqual(v3.map_glyph({"claim": "A tube drill hole was cut into the rock.", "quote": "tube drill hole", "probe": "drill_core"}), "hole")
        self.assertEqual(v3.map_glyph({"claim": "A ventilation shaft is 55 m deep.", "quote": "ventilation shaft", "probe": "shafts_ventilation"}), "shaft")
        self.assertEqual(v3.map_glyph({"claim": "The site is near the modern town.", "quote": "near the modern town", "probe": "unexcavated_extent"}), "")

    def test_drill_glyphs_only_for_holes_bored_into_stone_by_its_makers(self):
        glyph = lambda claim: v3.map_glyph({"claim": claim, "quote": "", "probe": "drill_core"})
        self.assertEqual(glyph("Petrie recorded a tube-drilled hole in a granite sarcophagus."), "hole")
        self.assertEqual(glyph("Carved marble toes were drilled with dowel holes."), "hole")
        self.assertEqual(glyph("Artisans drilled through agate and carnelian beads."), "hole")
        self.assertEqual(glyph("A granite drill core shows a spiral groove."), "core")
        for modern in ("Two cores were drilled from the stone during conservation work in 1958.",
                       "Two 1958 drill cores from Stone 58 show the sarsen is a silcrete.",
                       "A dry core drilling conducted in 2015 revealed the site is larger.",
                       "Drill sondages in the valley confirmed a harbour wall.",
                       "A drilled sample section revealed a first cultural layer.",
                       "Coring beside the temple reached 12 m, with drill bits of steel.",
                       "The Aubrey holes are a ring of 56 pits.",
                       "Early postholes suggest a timber structure."):
            self.assertEqual(glyph(modern), "", modern)


class Photos(unittest.TestCase):
    def test_cached_rights_are_reused_without_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "images").mkdir()
            frame = "8/86/Derinkuyu_test.jpg"
            rights = {
                "frame": frame,
                "url": "https://commons.wikimedia.org/wiki/File:Derinkuyu_test.jpg",
                "thumbnail": "https://upload.wikimedia.org/wikipedia/commons/thumb/8/86/Derinkuyu_test.jpg/500px-Derinkuyu_test.jpg",
                "author": "Author",
                "license": "CC BY-SA 4.0",
                "credit": "Author · CC BY-SA 4.0",
            }
            (home / "images" / (hashlib.sha256(frame.encode()).hexdigest() + ".json")).write_text(json.dumps(rights))
            packet = [{"url": "https://en.wikipedia.org/wiki/Derinkuyu_underground_city",
                       "title": "Derinkuyu", "body": "Derinkuyu has a deep shaft.", "kind": "article",
                       "credit": "Wikipedia", "images": {frame: "A deep ventilation well"}}]
            (home / "Derinkuyu.json").write_text(json.dumps(packet))
            with patch("paleoscope.curiosity_v3.urlopen") as fetch:
                report = v3.run(
                    "Derinkuyu",
                    docs=[source("https://example.org/a", "Derinkuyu",
                                 "Derinkuyu has a central ventilation shaft measuring 3 m by 2.8 m.")],
                    flagship_home=home,
                    cache_home=home / "cache",
                    budget=v3.c2.Budget(max_passages=2, max_claims=2),
                )
            fetch.assert_not_called()
        self.assertEqual(len(report["photos"]), 1)
        photo = report["photos"][0]
        self.assertEqual(photo["frame"], frame)
        self.assertEqual(photo["credit"], "Author · CC BY-SA 4.0")
        self.assertTrue(photo["thumbnail"].startswith("https://upload.wikimedia.org/"))
        self.assertEqual(report["merged"]["photoCount"], 1)


class MeasurementAndDiscovery(unittest.TestCase):
    def test_token_and_cost_accounting_from_provider_usage(self):
        body = ("Derinkuyu contains a central ventilation shaft measuring 3 m by 2.8 m "
                "that connects several levels. The shaft was sealed in later reuse." * 2)

        def fake_request(url, payload=None, key=None):
            content = json.dumps({"claims": [{
                "claim": "The passage describes a sealed shaft and its reuse.",
                "quote": "The shaft was sealed in later reuse.",
                "kind": "observation", "place": "Shafts",
            }]})
            result = {
                "choices": [{"message": {"content": content}}],
                "usage": {"prompt_tokens": 120, "completion_tokens": 30,
                          "total_tokens": 150, "cost": 0.0004},
            }
            v3.r.usage(result)
            return result

        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            with patch("paleoscope.research.request", side_effect=fake_request) as api:
                report = v3.run(
                    "Derinkuyu",
                    send=True,
                    docs=[source("https://example.org/a", "Derinkuyu", body)],
                    flagship_home=tmp,
                    cache_home=tmp / "cache",
                    budget=v3.c2.Budget(max_passages=2, max_calls=1, max_claims=4),
                )
        self.assertGreaterEqual(api.call_count, 1)
        self.assertEqual(report["tokens"]["prompt_tokens"], 120)
        self.assertEqual(report["tokens"]["completion_tokens"], 30)
        self.assertEqual(report["tokens"]["total_tokens"], 150)
        self.assertAlmostEqual(report["tokens"]["cost"], 0.0004)
        self.assertTrue(report["tokens"]["priced"])
        self.assertGreater(report["usage"]["wallSeconds"], 0)

    def test_tavily_is_never_called_in_dry_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            with patch("paleoscope.curiosity_v3.urlopen") as fetch, \
                 patch("paleoscope.curiosity_v3.r.api_key") as key:
                report = v3.run(
                    "Derinkuyu",
                    send=False,
                    tavily=True,
                    docs=[source("https://example.org/a", "Derinkuyu",
                                 "Derinkuyu has an unexcavated tunnel and unknown extent.")],
                    flagship_home=tmp,
                    cache_home=tmp / "cache",
                    budget=v3.c2.Budget(max_passages=3, max_claims=3),
                )
            fetch.assert_not_called()
            key.assert_not_called()
        self.assertTrue(report["tavily"]["requested"])
        self.assertFalse(report["tavily"]["enabled"])
        self.assertEqual(report["tavily"]["documents"], 0)

    def test_tavily_requires_key_even_when_send(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            with patch.dict("os.environ", {}, clear=True), \
                 patch("paleoscope.curiosity_v3.r.api_key", side_effect=ValueError("Set TAVILY_API_KEY")):
                self.assertEqual(v3.tavily_discover("Derinkuyu", [], cache_home=tmp), [])

    def test_tavily_filter_rejects_noise_and_keeps_anchored_leads(self):
        rows = [
            {
                "url": "https://www.youtube.com/watch?v=noise",
                "title": "Derinkuyu: 18 Levels They Still Can't Date",
                "content": "Derinkuyu underground city " * 30,
            },
            {
                "url": "https://4biddenknowledge.ai/derinkuyu-explained",
                "title": "Derinkuyu Underground City: Who Built It and Why",
                "content": "Derinkuyu underground city " * 30,
            },
            {
                "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC3033513",
                "title": "Statistical analysis of kerf mark measurements in bone",
                "content": "This paper studies kerf marks on bone and has nothing to do with the site. " * 10,
            },
            {
                "url": "https://etd.lib.metu.edu.tr/upload/12609499/index.pdf",
                "title": "Derinkuyu underground city geology and tunnel survey",
                "content": "The Derinkuyu underground city is cut into tuff. " * 20,
            },
        ]
        docs = v3._normalize_tavily_results("Derinkuyu", rows)
        self.assertEqual(len(docs), 1)
        self.assertIn("etd.lib.metu.edu.tr", docs[0]["url"])
        self.assertEqual(docs[0]["origin"], "tavily")

    def test_tavily_filter_blocks_domains_listed_in_data(self):
        rows = [{
            "url": "https://kel-mound-tours.example/visit",
            "title": "Kel Mound excavation report",
            "content": "The Kel Mound excavation exposed a stone gate and timber posts. " * 8,
        }]
        self.assertEqual(len(v3._normalize_tavily_results("Kel Mound", rows)), 1)
        with tempfile.TemporaryDirectory() as tmp:
            blocked = Path(tmp) / "blocked-domains.txt"
            blocked.write_text("# test list\n\nkel-mound-tours\\.example\n", encoding="utf-8")
            with patch.object(v3, "BLOCKED_DOMAINS", blocked):
                self.assertEqual(v3._normalize_tavily_results("Kel Mound", rows), [])
        self.assertTrue(v3.blocked_domains().search("derinkuyuundergroundcity.com"))

    def test_tavily_leads_do_not_crowd_out_curated_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            core = source(
                "https://en.wikipedia.org/wiki/Derinkuyu_underground_city",
                "Derinkuyu underground city",
                "Derinkuyu contains a central ventilation shaft measuring 3 m by 2.8 m that connects several levels. " * 8,
            )
            lead = {
                "url": "https://etd.lib.metu.edu.tr/upload/12609499/index.pdf",
                "title": "Derinkuyu underground city survey",
                "body": "Derinkuyu has an unexcavated lower tunnel and a borehole study. " * 8,
                "kind": "excerpt",
                "credit": "Tavily lead",
                "origin": "tavily",
            }
            with patch("paleoscope.curiosity_v3.tavily_discover", return_value=[lead]):
                report = v3.run(
                    "Derinkuyu",
                    send=True,
                    tavily=True,
                    docs=[core],
                    flagship_home=tmp,
                    cache_home=tmp,
                    budget=v3.c2.Budget(max_sources=2, max_passages=6, max_calls=0, max_claims=8),
                )
        self.assertEqual(report["sources"][0]["url"], core["url"])
        self.assertEqual(report["tavily"]["documents"], 1)
        self.assertTrue(report["tavily"]["enabled"])

    def test_tavily_keeps_two_slots_when_the_packet_is_full(self):
        """A full seed packet still leaves room for two search finds, so paid searches are never discarded."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            core = [source(f"https://example.org/derinkuyu-{n}", f"Derinkuyu study {n}",
                           f"Derinkuyu contains ventilation shaft {n} that connects several levels. " * 8)
                    for n in range(3)]
            leads = [{"url": f"https://etd.lib.metu.edu.tr/upload/{n}/index.pdf", "title": f"Derinkuyu survey {n}",
                      "body": f"Derinkuyu has unexcavated lower tunnel {n} and a borehole study. " * 8,
                      "kind": "excerpt", "credit": "Tavily lead", "origin": "tavily"} for n in range(3)]
            with patch("paleoscope.curiosity_v3.tavily_discover", return_value=leads):
                report = v3.run("Derinkuyu", send=True, tavily=True, docs=core, flagship_home=tmp, cache_home=tmp,
                                budget=v3.c2.Budget(max_sources=3, max_passages=6, max_calls=0, max_claims=8))
        self.assertEqual(report["tavily"]["documents"], 2)

    def test_tavily_keeps_bounded_independent_voices(self):
        body = (
            "Derinkuyu underground city: the author argues the ventilation shaft "
            "and drill core marks reflect an unusual extraction sequence. "
            "Measurements give a depth of 55 m and a tunnel width of 2 m. "
            "Tool marks on the tuff walls suggest chisel work and possible reuse. "
        ) * 6
        rows = [
            {
                "url": "https://independent.academia.edu/Author/Derinkuyu-notes",
                "title": "Derinkuyu underground city: an independent survey",
                "content": body,
            },
            {
                "url": "https://www.tripadvisor.com/Attraction_Review-g123-Derinkuyu",
                "title": "Derinkuyu underground city tours",
                "content": body,
            },
        ]
        docs = v3._normalize_tavily_results("Derinkuyu", rows)
        self.assertEqual(len(docs), 1)
        self.assertEqual(docs[0]["sourceClass"], "independent")
        self.assertNotIn("tripadvisor", docs[0]["url"])

    def test_attributed_unconventional_article_retained_but_generic_blog_rejected(self):
        body = (
            "Derinkuyu underground city: in my field notes I argue the 55 m ventilation shaft "
            "and the drill core marks point to an unconventional extraction sequence. "
            "I measured a tunnel passage width of 2 m and recorded chisel tool marks on the tuff walls. "
        ) * 7
        rows = [
            {
                "url": "https://independentresearcher.org/derinkuyu-field-survey",
                "title": "Derinkuyu underground city: an outside field survey",
                "content": body,
            },
            {
                "url": "https://writer.substack.com/p/derinkuyu-mystery",
                "title": "Derinkuyu underground city: the secret they hide",
                "content": "Derinkuyu underground city is mysterious and ancient. " * 30,
            },
        ]
        docs = v3._normalize_tavily_results("Derinkuyu", rows)
        self.assertEqual(len(docs), 1)
        self.assertIn("independentresearcher.org", docs[0]["url"])
        self.assertEqual(docs[0]["sourceClass"], "independent")

    def test_independent_substack_requires_concrete_attributed_article(self):
        body = (
            "Derinkuyu underground city: in my field notes I measured the ventilation shaft "
            "and recorded drill core marks and chisel tool marks on the tuff walls. "
            "The tunnel passage width is 2 m and the shaft depth is 55 m. "
        ) * 8
        rows = [
            {
                "url": "https://writer.substack.com/p/derinkuyu-independent-survey",
                "title": "Derinkuyu underground city: an independent survey",
                "content": body,
            },
            {
                "url": "https://www.medium.com/random/derinkuyu-theory",
                "title": "Derinkuyu underground city",
                "content": "Derinkuyu underground city is mysterious. " * 30,
            },
        ]
        docs = v3._normalize_tavily_results("Derinkuyu", rows)
        self.assertEqual(len(docs), 1)
        self.assertIn("substack.com", docs[0]["url"])
        self.assertEqual(docs[0]["sourceClass"], "independent")

    def test_tavily_exploratory_quota_scales_with_query_count(self):
        probes = [
            {"name": "drill_core", "status": "missing"},
            {"name": "tool_marks", "status": "missing"},
            {"name": "shafts_ventilation", "status": "missing"},
            {"name": "water_management", "status": "missing"},
            {"name": "unexcavated_extent", "status": "missing"},
            {"name": "underground_passages", "status": "missing"},
            {"name": "geology_formation", "status": "missing"},
            {"name": "chronology_reuse", "status": "missing"},
            {"name": "local_archives", "status": "missing"},
        ]
        requested = []

        class FakeResponse:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self):
                return b'{"results": []}'

        def fake_urlopen(req, timeout=0):
            payload = json.loads(req.data.decode("utf-8"))
            requested.append(payload["query"])
            return FakeResponse()

        with tempfile.TemporaryDirectory() as tmp, \
             patch("paleoscope.curiosity_v3.r.api_key", return_value="test"), \
             patch("paleoscope.curiosity_v3.urlopen", side_effect=fake_urlopen):
            for count in (4, 8):
                requested.clear()
                v3.tavily_discover("Derinkuyu", probes, cache_home=Path(tmp) / str(count),
                                   max_queries=count, exploratory_share=0.25)
                exploratory = [q for q in requested if "independent researcher" in q]
                self.assertEqual(len(exploratory), max(1, round(count * 0.25)))

    def tavily(self, tmp, answers, topics=None):
        """Run tavily_discover for Kel Mound with a fake Tavily; return the queries sent."""
        requested = []

        class Response:
            def __init__(self, rows):
                self.rows = rows
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self):
                return json.dumps({"results": self.rows}).encode()

        def fake_urlopen(req, timeout=0):
            requested.append(json.loads(req.data.decode("utf-8"))["query"])
            answer = answers(requested[-1])
            if isinstance(answer, Exception):
                raise answer
            return Response(answer)
        path = Path(tmp) / "topics.json"
        path.write_text(json.dumps(topics or {}))
        probes = [{"name": n, "status": "missing"} for n in ("local_archives", "chronology_reuse", "tool_marks",
                                                             "geology_formation", "underground_passages")]
        with patch("paleoscope.curiosity_v3.r.api_key", return_value="test"), \
                patch("paleoscope.curiosity_v3.urlopen", side_effect=fake_urlopen), \
                patch.object(atlas, "TOPICS", path):
            v3.tavily_discover("Kel Mound", probes, cache_home=Path(tmp) / "cache", max_queries=8)
        return requested

    def test_tavily_queries_are_generic(self):
        with tempfile.TemporaryDirectory() as tmp:
            sent = self.tavily(tmp, lambda q: [])
        self.assertEqual(sent[:4], ["Kel Mound excavation report", "Kel Mound chronology dating",
                                    "Kel Mound construction technique", "Kel Mound geology setting"])
        self.assertTrue(any("criticism" in q for q in sent))
        self.assertFalse([q for q in sent if "underground" in q or "tuff" in q])

    def test_tavily_site_queries_and_fallback_come_from_data(self):
        topics = {"research": {"Kelland": {"fallback_queries": ["{site} kel rapor"]},
                               "Kel Mound": {"queries": {"local_archives": "{site} kel archive"}}}}
        traits = dict(atlas.TRAITS, **{"Kel Mound": dict(rank=None, wikipedia="", country="Kelland",
                                                          aliases=[], confused_with=[])})
        with tempfile.TemporaryDirectory() as tmp, patch.object(atlas, "TRAITS", traits):
            sent = self.tavily(tmp, lambda q: [], topics)
        self.assertEqual(sent[0], "Kel Mound kel archive")
        self.assertEqual(sent[-1], "Kel Mound kel rapor")

    def test_failed_tavily_query_is_not_cached(self):
        failing = {"Kel Mound excavation report"}

        def answers(query):
            return OSError("timed out") if query in failing else []
        with tempfile.TemporaryDirectory() as tmp:
            self.tavily(tmp, answers)
            cache = json.loads((Path(tmp) / "cache" / "Kel Mound.tavily.json").read_text())
            self.assertNotIn("Kel Mound excavation report", cache)
            self.assertIn("Kel Mound chronology dating", cache)
            failing.clear()
            again = self.tavily(tmp, answers)
        self.assertEqual(again, ["Kel Mound excavation report"])

    def test_failed_tavily_query_is_logged_not_printed(self):
        import io, contextlib
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(out), \
                self.assertLogs("paleoscope.curiosity_v3", level="WARNING") as logs:
            self.tavily(tmp, lambda query: OSError("timed out"))
        self.assertEqual(out.getvalue(), "")
        self.assertIn("tavily query failed: OSError", logs.output[0])

    def test_discovery_mix_caps_independent_share(self):
        curated = [
            {"url": f"https://doi.org/10.1/x{i}", "title": f"Derinkuyu study {i}",
             "body": f"Derinkuyu shaft study {i} " * 10, "sourceClass": "curated"}
            for i in range(4)
        ]
        independent = [
            {"url": f"https://independent.example/derinkuyu-{i}",
             "title": f"Derinkuyu independent view {i}",
             "body": f"Derinkuyu tunnel theory {i} " * 10, "sourceClass": "independent"}
            for i in range(3)
        ]
        mixed = v3.c2.select_discovery_mix([*curated, *independent], 4)
        self.assertEqual(len(mixed), 4)
        self.assertEqual(sum(1 for doc in mixed if doc["sourceClass"] == "independent"), 1)
        self.assertEqual(sum(1 for doc in mixed if doc["sourceClass"] == "curated"), 3)


class DatabaseImport(unittest.TestCase):
    def test_import_keeps_claims_private_and_visible_for_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            db_path = tmp / "catalogue.sqlite"
            atlas.database(db_path).close()
            body = "Derinkuyu contains a central ventilation shaft measuring 3 m by 2.8 m that connects several levels."
            report = v3.run(
                "Derinkuyu",
                docs=[source("https://example.org/a", "Derinkuyu", body)],
                flagship_home=tmp,
                cache_home=tmp / "cache",
                budget=v3.c2.Budget(max_passages=4, max_claims=4),
            )
            result = v3.db_import("Derinkuyu", report, path=db_path)
            self.assertGreaterEqual(result["runId"], 1)
            self.assertGreaterEqual(result["claims"], 1)
            with atlas.open_queue(db_path) as db:
                run = db.execute("select site,version,mode,sources,passages from research_runs where id=?",
                                 (result["runId"],)).fetchone()
                self.assertEqual(run, ("Derinkuyu", "curiosity_v3", "dry-run", report["usage"]["sources"], report["usage"]["passages"]))
                origins = {row[0] for row in db.execute("select origin from claims")}
                self.assertEqual(origins, {"curiosity_v3"})
                self.assertEqual([r[0] for r in db.execute("select status from claims")], ["pending"])
                self.assertEqual(db.execute("select count(*) from research_run_claims where run_id=?",
                                            (result["runId"],)).fetchone()[0], result["claims"])
            # Private claims do not enter the public library until a human approves them.
            with atlas.open_queue(db_path) as db:
                atlas.core.attach(db, db_path)
                self.assertEqual(atlas.library_page(db, "Derinkuyu", "Research")["total"], 0)

    def test_import_rejects_unknown_site(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            db_path = tmp / "catalogue.sqlite"
            atlas.database(db_path).close()
            report = {"site": "Not A Site", "mode": "dry-run", "usage": {}, "tokens": {},
                      "sources": [], "accepted": []}
            with self.assertRaises(ValueError):
                v3.db_import("Not A Site", report, path=db_path)



class EventDiscovery(unittest.TestCase):
    def test_event_run_sends_every_side_to_discovery_and_extraction(self):
        body = "Younger Dryas cooling began abruptly and its cause is debated. " * 6
        terms = ["impact", "impact criticism", "impact alternative explanation"]
        with tempfile.TemporaryDirectory() as tmp, \
                patch("paleoscope.curiosity_v3.tavily_discover", return_value=[]) as tavily, \
                patch.object(v3.c2, "discover_sources", return_value=[]) as openalex, \
                patch.object(v3.c2, "request_model", return_value=[]) as model:
            tmp = Path(tmp)
            report = v3.run("Younger Dryas", send=True, discover=True, tavily=True, event=True, terms=terms,
                            docs=[source("https://example.org/yd", "Younger Dryas", body)],
                            flagship_home=tmp, cache_home=tmp / "cache",
                            budget=v3.c2.Budget(max_passages=2, max_calls=1))
        queries = ["Younger Dryas impact", "Younger Dryas impact criticism",
                   "Younger Dryas impact alternative explanation"]
        self.assertEqual(tavily.call_args.kwargs["queries"], queries)
        self.assertEqual(openalex.call_args_list[0].kwargs["queries"], queries)
        self.assertTrue(model.call_args.kwargs["event"])
        self.assertEqual(report["discoveryQueries"], queries)

    def test_site_run_passes_no_event_arguments(self):
        body = "Derinkuyu contains a central ventilation shaft measuring 3 m by 2.8 m. " * 4
        with tempfile.TemporaryDirectory() as tmp, \
                patch("paleoscope.curiosity_v3.tavily_discover", return_value=[]) as tavily, \
                patch.object(v3.c2, "request_model", return_value=[]) as model:
            tmp = Path(tmp)
            report = v3.run("Derinkuyu", send=True, tavily=True,
                            docs=[source("https://example.org/a", "Derinkuyu", body)],
                            flagship_home=tmp, cache_home=tmp / "cache",
                            budget=v3.c2.Budget(max_passages=2, max_calls=1))
        self.assertNotIn("queries", tavily.call_args.kwargs)
        self.assertNotIn("terms", tavily.call_args.kwargs)
        self.assertNotIn("event", model.call_args.kwargs)
        self.assertNotIn("discoveryQueries", report)

    def test_site_questions_are_searched_first_with_site_extraction(self):
        body = "The Red Pyramid is built of reddish limestone and its casing was removed. " * 4
        with tempfile.TemporaryDirectory() as tmp, \
                patch("paleoscope.curiosity_v3.tavily_discover", return_value=[]) as tavily, \
                patch.object(v3.c2, "discover_sources", return_value=[]) as openalex, \
                patch.object(v3.c2, "request_model", return_value=[]) as model:
            tmp = Path(tmp)
            report = v3.run("Red Pyramid", send=True, discover=True, tavily=True, questions=["red coating"],
                            docs=[source("https://example.org/rp", "Red Pyramid", body)],
                            flagship_home=tmp, cache_home=tmp / "cache",
                            budget=v3.c2.Budget(max_passages=2, max_calls=1))
        self.assertEqual(tavily.call_args.kwargs["queries"], ["Red Pyramid red coating"])
        self.assertEqual(openalex.call_args_list[0].kwargs["queries"], ["Red Pyramid red coating"])
        self.assertNotIn("event", model.call_args.kwargs)
        self.assertEqual(report["questionQueries"], ["Red Pyramid red coating"])
        self.assertNotIn("discoveryQueries", report)

    def test_site_question_passages_are_read_first(self):
        wiki = source("https://en.wikipedia.org/wiki/Red_Pyramid", "Red Pyramid",
                      " ".join(f"The Red Pyramid chamber {n} has a corbelled roof 12 m high with eleven steps." for n in range(9)),
                      kind="article")
        report_page = source("https://example.org/ammonia", "Red Pyramid smell",
                             "Visitors to the Red Pyramid report a strong ammonia smell in the third chamber.")
        docs = v3.c2.dedupe_sources([wiki, report_page])
        passages, _ = v3.c2.select_passages("Red Pyramid", docs, focus=v3.focus_words("ammonia smell in the chambers"))
        self.assertIn("ammonia", passages[0]["text"])
        with tempfile.TemporaryDirectory() as tmp, patch.object(v3.c2, "run", return_value={"accepted": [], "usage": {}}) as core:
            try:
                v3.run("Red Pyramid", questions=["ammonia smell in the chambers"], docs=[report_page],
                       flagship_home=Path(tmp), cache_home=Path(tmp) / "cache")
            except Exception:
                pass
        self.assertEqual(core.call_args.kwargs["focus"], ("ammonia", "smell", "chambers"))


if __name__ == "__main__":
    unittest.main()
