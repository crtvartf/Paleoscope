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
            from paleoscope import workspace
            ws = workspace.Workspace(db_path, tmp / "home")
            data = ws.site_claims("Derinkuyu")
            self.assertTrue(data["flagged"])
            self.assertTrue(all(item["screen"] for item in data["flagged"]))

    def test_import_rejects_unknown_site(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            db_path = tmp / "catalogue.sqlite"
            atlas.database(db_path).close()
            report = {"site": "Not A Site", "mode": "dry-run", "usage": {}, "tokens": {},
                      "sources": [], "accepted": []}
            with self.assertRaises(ValueError):
                v3.db_import("Not A Site", report, path=db_path)


if __name__ == "__main__":
    unittest.main()
