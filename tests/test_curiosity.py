import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from paleoscope import curiosity as c


def source(url, title, body, kind="excerpt"):
    return {"url": url, "title": title, "body": body, "kind": kind, "credit": "Test"}


class LedgerAndQueue(unittest.TestCase):
    def test_missing_proportions_stay_unknown(self):
        docs = [source("https://example.org/a", "Derinkuyu survey",
                       "Derinkuyu was excavated in 1963. The extent is unknown.")]
        ledger = c.extract_ledger("Derinkuyu", docs)
        for key, value in ledger["proportions"].items():
            self.assertIn("unknown", value, key)
        self.assertEqual(ledger["percentages"], [])
        self.assertTrue(ledger["mentions"])

    def test_sourced_percentage_is_reported_without_inventing_others(self):
        docs = [source("https://example.org/a", "Derinkuyu survey",
                       "About 10% of Derinkuyu has been excavated. The rest is unexcavated.")]
        ledger = c.extract_ledger("Derinkuyu", docs)
        self.assertEqual([item["value"] for item in ledger["percentages"]], ["10%"])
        self.assertIn("unknown", ledger["proportions"]["surveyed"])
        self.assertIn("unknown", ledger["proportions"]["published"])

    def test_queue_prioritizes_missing_obscure_probes(self):
        docs = [source("https://example.org/a", "Derinkuyu",
                       "Derinkuyu has tunnels, passages and ventilation shafts. "
                       "It was built in the Byzantine era.")]
        queue = c.build_curiosity_queue("Derinkuyu", docs)
        statuses = {item["name"]: item["status"] for item in queue}
        self.assertEqual(statuses["drill_core"], "missing")
        self.assertEqual(statuses["tool_marks"], "missing")
        self.assertEqual(statuses["local_archives"], "missing")
        self.assertEqual(statuses["underground_passages"], "unclaimed")
        self.assertEqual(queue[0]["name"], "local_archives")
        missing = {item["name"] for item in queue if item["status"] == "missing"}
        self.assertTrue({"drill_core", "tool_marks", "local_archives"} <= missing)
        self.assertGreater(queue[0]["priority"], queue[-1]["priority"])


class DedupeAndSpans(unittest.TestCase):
    def test_dedupe_by_url_title_and_body(self):
        docs = [
            source("https://example.org/a", "Derinkuyu report", "A body about Derinkuyu."),
            source("https://example.org/a/", "Different title", "A different body."),
            source("https://example.org/b", "Derinkuyu report", "Another body."),
            source("https://example.org/c", "Other title", "A body about Derinkuyu."),
            source("https://example.org/d", "Unique", "Unique text about Derinkuyu."),
        ]
        out = c.dedupe_sources(docs)
        self.assertEqual(len(out), 2)
        self.assertEqual([doc["url"] for doc in out],
                         ["https://example.org/a", "https://example.org/d"])

    def test_sentence_offsets_and_decimals(self):
        body = "The central shaft measures 3 m by 2.8 m. Next sentence follows here."
        spans = c.sentence_spans(body)
        self.assertEqual([text for _, _, text in spans],
                         ["The central shaft measures 3 m by 2.8 m.",
                          "Next sentence follows here."])
        for start, end, text in spans:
            self.assertEqual(body[start:end], text)
        self.assertIn("3 m by 2.8 m", spans[0][2])


class ExtractionAndValidation(unittest.TestCase):
    def test_claim_records_preserve_source_class(self):
        curated_body = ("Derinkuyu contains a central ventilation shaft measuring 3 m by 2.8 m "
                        "that connects several levels.")
        independent_body = ("The independent survey records a Derinkuyu ventilation shaft "
                            "roughly 55 m deep and a tunnel passage 2 m wide.")
        curated = source("https://doi.org/10.1/derinkuyu", "Derinkuyu study", curated_body)
        independent = source("https://independent.example/derinkuyu-field-notes",
                             "Derinkuyu field notes", independent_body)
        independent["sourceClass"] = "independent"
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            report = c.run(
                "Derinkuyu", docs=[curated, independent], flagship_home=tmp,
                cache_home=tmp / "cache",
                budget=c.Budget(max_passages=6, max_claims=4),
            )
        classes = {claim["sourceClass"] for claim in report["accepted"]}
        self.assertEqual(classes, {"curated", "independent"})

    def test_deterministic_claim_is_exact_quote(self):
        body = ("Derinkuyu contains a central ventilation shaft measuring 3 m by 2.8 m "
                "that connects several levels.")
        docs = c.dedupe_sources([source("https://example.org/a", "Derinkuyu", body)])
        passages, docs = c.select_passages("Derinkuyu", docs, max_passages=5)
        claims = c.deterministic_claims("Derinkuyu", passages, docs)
        self.assertEqual(len(claims), 1)
        claim = claims[0]
        self.assertEqual(claim["quote"], claim["claim"])
        self.assertIn(claim["quote"], docs[0]["body"])
        self.assertEqual(claim["origin"], "deterministic")
        self.assertEqual(claim["doc"], 0)

    def test_thesis_front_matter_is_not_a_claim(self):
        docs = c.dedupe_sources([source(
            "https://example.org/thesis.pdf", "Derinkuyu thesis",
            "The thesis was approved under the title JOINT ANALYSES IN THE UNDERGROUND CITIES. "
            "This thesis attempts to detect the ignimbrite units in the underground city of Derinkuyu."
        )])
        passages, docs = c.select_passages("Derinkuyu", docs, max_passages=5)
        claims = c.deterministic_claims("Derinkuyu", passages, docs)
        self.assertEqual(claims, [])
        ok, reasons = c.validate_claim({
            "claim": "The study is a Master of Science thesis submitted to the university.",
            "quote": "This thesis attempts to detect the ignimbrite units in the underground city of Derinkuyu.",
            "kind": "observation", "place": "Derinkuyu", "doc": 0,
        }, docs, "Derinkuyu")
        self.assertFalse(ok)
        self.assertIn("thesis metadata", reasons)

    def test_rejects_unrelated_and_namesake_passages(self):
        docs = c.dedupe_sources([
            source("https://example.org/a", "Luxor temple",
                   "The Luxor temple has a large column hall built by Amenhotep."),
            source("https://example.org/b", "Hacılar Höyük survey",
                   "This study compares Hacılar Büyük with the nearby settlement. "
                   "The houses were rebuilt in mudbrick."),
        ])
        unrelated = {
            "claim": "The Luxor temple has a large column hall built by Amenhotep.",
            "quote": "The Luxor temple has a large column hall built by Amenhotep.",
            "kind": "observation", "place": "Luxor", "doc": 0,
        }
        ok, reasons = c.validate_claim(unrelated, docs, "Derinkuyu")
        self.assertFalse(ok)
        self.assertIn("site identity not grounded near quote", reasons)

        namesake = {
            "claim": "The houses were rebuilt in mudbrick.",
            "quote": "The houses were rebuilt in mudbrick.",
            "kind": "observation", "place": "Hacılar Höyük", "doc": 1,
        }
        ok, reasons = c.validate_claim(namesake, docs, "Hacılar Höyük")
        self.assertFalse(ok)
        self.assertIn("ambiguous site identity", reasons)

    def test_held_record_keeps_confrontation_metadata(self):
        record = c.held_record({"claim": "x", "probe": "drill_core"}, ["quote not verbatim"])
        self.assertEqual(record["status"], "held")
        self.assertEqual(record["socialStatus"], "unreviewed")
        self.assertEqual(record["holdCodes"], ["quote_not_verbatim"])

    def test_budget_rejects_negative_bounds(self):
        for kwargs in (dict(max_passages=-1), dict(max_seconds=-1), dict(max_sources=-1),
                       dict(max_rounds=0), dict(max_qd_loops=-1), dict(max_sd_loops=-1)):
            with self.assertRaises(ValueError):
                c.Budget(**kwargs).validate()


class ModelPath(unittest.TestCase):
    def test_mocked_model_preserves_exact_quote_and_doc_index(self):
        body = ("Derinkuyu contains a central ventilation shaft measuring 3 m by 2.8 m "
                "that connects several levels. The shaft was sealed in later reuse.")
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            created = []
            def fake_model(site, passage, probe_name="", prior=()):
                created.append((site, probe_name, passage["doc"], passage["title"]))
                quote = passage["text"][:60]
                return [{
                    "claim": "The passage describes a sealed shaft and its reuse.",
                    "quote": quote,
                    "kind": "observation",
                    "place": "Shafts",
                }]
            with patch.object(c, "request_model", side_effect=fake_model) as call:
                report = c.run(
                    "Derinkuyu",
                    send=True,
                    docs=[source("https://example.org/a", "Derinkuyu", body)],
                    flagship_home=tmp, cache_home=tmp / "cache",
                    budget=c.Budget(max_passages=3, max_calls=1, max_claims=4),
                )
        self.assertEqual(call.call_count, 1)
        self.assertEqual(len(created), 1)
        self.assertGreaterEqual(report["usage"]["model_claims"], 0)
        model_claims = [item for item in report["accepted"] if item["origin"] == "model"]
        self.assertEqual(len(model_claims), 1)
        self.assertEqual(model_claims[0]["doc"], 0)
        self.assertIn(model_claims[0]["quote"], body)

    def test_invalid_model_payload_is_held_not_crashed(self):
        body = "Derinkuyu contains a central ventilation shaft measuring 3 m by 2.8 m."
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            with patch.object(c, "request_model", return_value=["not-a-dict"]):
                report = c.run(
                    "Derinkuyu", send=True,
                    docs=[source("https://example.org/a", "Derinkuyu", body)],
                    flagship_home=tmp, cache_home=tmp / "cache",
                    budget=c.Budget(max_passages=2, max_calls=1),
                )
        self.assertTrue(report["held"])
        self.assertTrue(all(item["status"] == "held" for item in report["held"]))


class LoopsAndBudgets(unittest.TestCase):
    def test_dry_run_makes_no_model_or_network_calls(self):
        docs = [source("https://example.org/a", "Derinkuyu",
                       "Derinkuyu has an unexcavated tunnel and a ventilation shaft. " * 6)]
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            with patch.object(c, "request_model") as model, \
                 patch.object(c, "discover_sources") as discover:
                report = c.run(
                    "Derinkuyu", docs=docs, flagship_home=tmp,
                    cache_home=tmp / "cache", discover=True,
                    budget=c.Budget(max_passages=4, max_claims=4),
                )
        model.assert_not_called()
        discover.assert_not_called()
        self.assertEqual(report["usage"]["calls"], 0)
        self.assertEqual(report["mode"], "dry-run")

    def test_loop_budgets_are_never_exceeded(self):
        docs = [source("https://example.org/a", "Derinkuyu",
                       "Derinkuyu may have an unknown tunnel extent. " * 12)]

        def fake_discover(site, probes, **kwargs):
            return [source("https://doi.org/10.1/new", "Derinkuyu new survey",
                           "A new drill core from Derinkuyu suggests a sealed chamber. " * 8,
                           kind="abstract")]

        def fake_model(site, passage, probe_name="", prior=()):
            return [{
                "claim": "A new drill core from Derinkuyu suggests a sealed chamber.",
                "quote": "A new drill core from Derinkuyu suggests a sealed chamber.",
                "kind": "interpretation", "place": "Derinkuyu",
            }]

        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            with patch.object(c, "discover_sources", side_effect=fake_discover), \
                 patch.object(c, "request_model", side_effect=fake_model):
                report = c.run(
                    "Derinkuyu", docs=docs, flagship_home=tmp,
                    cache_home=tmp / "cache", discover=True, send=True,
                    budget=c.Budget(max_rounds=9, max_passages=20, max_claims=20,
                                    max_calls=4, max_sd_loops=1, max_qd_loops=1),
                )
        self.assertLessEqual(report["loops"]["qd"], 1)
        self.assertLessEqual(report["loops"]["sd"], 1)
        self.assertEqual(report["usage"]["qd_loops"], report["loops"]["qd"])
        self.assertEqual(report["usage"]["sd_loops"], report["loops"]["sd"])

    def test_zero_sd_budget_stops_with_explicit_reason(self):
        docs = [source("https://example.org/a", "Derinkuyu",
                       "Derinkuyu may have an unknown tunnel extent. " * 12)]

        def fake_discover(site, probes, **kwargs):
            return [source("https://doi.org/10.1/new", "Derinkuyu survey",
                           "Derinkuyu may contain a sealed shaft and an unknown lower level. " * 8,
                           kind="abstract")]

        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            with patch.object(c, "discover_sources", side_effect=fake_discover), \
                 patch.object(c, "request_model", return_value=[]):
                report = c.run(
                    "Derinkuyu", docs=docs, flagship_home=tmp,
                    cache_home=tmp / "cache", discover=True, send=True,
                    budget=c.Budget(max_rounds=6, max_passages=12, max_claims=12,
                                    max_sd_loops=0, max_qd_loops=1),
                )
        self.assertEqual(report["stopReason"], "S->D budget")

    def test_zero_qd_budget_stops_with_explicit_reason(self):
        docs = [source("https://example.org/a", "Derinkuyu",
                       "The main central shaft measures roughly 3 m by 2.8 m. " * 8)]
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            with patch.object(c, "discover_sources", return_value=[]), \
                 patch.object(c, "request_model", return_value=[]):
                report = c.run(
                    "Derinkuyu", docs=docs, flagship_home=tmp,
                    cache_home=tmp / "cache", discover=True, send=True,
                    budget=c.Budget(max_rounds=6, max_passages=12, max_claims=12,
                                    max_sd_loops=1, max_qd_loops=0),
                )
        self.assertEqual(report["stopReason"], "Q->D budget")

    def test_stagnation_stops_repeated_rounds(self):
        docs = [source("https://example.org/a", "Derinkuyu",
                       "Derinkuyu has an unexcavated tunnel and unknown extent. " * 8)]

        def fake_discover(site, probes, **kwargs):
            return []

        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            with patch.object(c, "discover_sources", side_effect=fake_discover), \
                 patch.object(c, "request_model", return_value=[]):
                report = c.run(
                    "Derinkuyu", docs=docs, flagship_home=tmp,
                    cache_home=tmp / "cache", discover=True, send=True,
                    budget=c.Budget(max_rounds=6, max_passages=12, max_claims=12,
                                    max_sd_loops=2, max_qd_loops=2),
                )
        self.assertEqual(report["stopReason"], "stagnation")

    def test_hard_budget_stop_reasons(self):
        docs = [source("https://example.org/a", "Derinkuyu",
                       "Derinkuyu has an unexcavated tunnel and unknown extent. " * 8)]
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            report = c.run("Derinkuyu", docs=docs, flagship_home=tmp,
                           cache_home=tmp / "cache",
                           budget=c.Budget(max_passages=1, max_claims=24))
        self.assertEqual(report["usage"]["passages"], 1)
        self.assertEqual(report["stopReason"], "max passages")

        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            report = c.run("Derinkuyu", docs=docs, flagship_home=tmp,
                           cache_home=tmp / "cache",
                           budget=c.Budget(max_claims=1, max_passages=24))
        self.assertEqual(report["usage"]["claims"], 1)
        self.assertEqual(report["stopReason"], "max claims")

        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            report = c.run("Derinkuyu", docs=[], flagship_home=tmp,
                           cache_home=tmp / "cache")
        self.assertEqual(report["stopReason"], "no sources")


class DerinkuyuComparison(unittest.TestCase):
    def test_comparison_keys_and_deltas(self):
        old_docs = [source("https://en.wikipedia.org/wiki/Derinkuyu_underground_city",
                           "Derinkuyu underground city", "Old body about Derinkuyu.")]
        old_claims = [
            {"note": "Derinkuyu is a multi-level underground city near the modern town.",
             "place": "Derinkuyu"},
            {"note": "The main central shaft measures about 3 m by 2.8 m.",
             "place": "Derinkuyu"},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "Derinkuyu.json").write_text(json.dumps(old_docs))
            (tmp / "Derinkuyu.0.result").write_text(json.dumps({"claims": old_claims, "photos": []}))
            report = c.run(
                "Derinkuyu", flagship_home=tmp, cache_home=tmp / "cache",
                compare=True,
                budget=c.Budget(max_passages=6, max_claims=6),
            )
        comparison = report["comparison"]
        self.assertEqual(set(comparison["existing"]), {"claims", "sources", "probeSpecific", "unknownOrQualified", "topics"})
        self.assertEqual(set(comparison["new"]), {"claims", "sources", "probeSpecific", "unknownOrQualified", "topics"})
        self.assertEqual(set(comparison["delta"]), {"claims", "sources", "probeSpecific", "unknownOrQualified"})
        self.assertEqual(comparison["delta"]["claims"],
                         comparison["new"]["claims"] - comparison["existing"]["claims"])
        self.assertEqual(comparison["existing"]["claims"], 2)
        self.assertGreaterEqual(comparison["new"]["probeSpecific"], 0)
        self.assertIn("duplicatesAgainstExisting", comparison)
        self.assertIn("duplicateRatio", comparison)
        self.assertEqual(report["stopReason"], report["comparison"]["stopReason"])


if __name__ == "__main__":
    unittest.main()
