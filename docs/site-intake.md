# Site research handoff v1

Report UTF-8 pipe-delimited files with the exact headers below. Use one line per record, no embedded pipes. Reuse the same display name across files. Work in a private staging directory. Never write into the live database.

- **sites.psv** — `name|country|lat|lon|age|debated|finds|summary|note|source|scope|form`. One distinct archaeological site per row. Country is Türkiye, Egypt, Peru, United Kingdom, Japan or Cambodia for this round. Decimal WGS84 latitude then longitude at a public site. No modern town centroids, private findspots, alternative names of an existing site or individual structures already represented under a complex. Positive approximate calendar age in the atlas convention (roughly years before 2000), debated 0 or 1. Comma-separated physical finds, original site-specific description, one useful editorial observation or caveat, direct HTTPS source for the named site, scope prehistoric or historic, an existing megalithic filter value for form or leave it empty. For undated leads leave age blank and use scope lead. Keep leads separate from accepted rows.
- **features.psv** — `site|symbols|observation|url`. At least one row per new site. Use space-separated exact glyph keys below. Only combine features directly supported by the same cited observation. Describe surviving physical evidence, avoid attributing purpose. Supply a direct HTTPS citation. Additional rows on existing sites use their exact catalogue names. Never assign carbon based on a general date.
- **phases.psv** — `site|subject|status|young|old|basis|evidence|source|counter|response`. Every dated addition needs a specific phase. Use reference for the main phase and reuse for a distinct later one. Integer younger age first, older age second. Equal bounds for a point. State dating basis, original date or period and what was dated in the evidence text. Include a direct HTTPS citation. Leave the last two fields empty unless a sourced counterargument exists. Never silently convert raw radiocarbon measurements or infer continuous occupation.
- **wiki.psv** — `name|title`. Exact English Wikipedia article title for Wikidata resolution. Flag ambiguous IDs, missing or conflicting coordinates and weak references separately. The coordinator checks item, revision, location and duplicates. Gazetteer identity alone cannot substantiate dates or finds.
- **review.psv** — `name|issue|url`. Put uncertain associations, conflicting evidence, exclusions and unresolved records here. Never fill gaps by guessing. Report totals by country, accepted rows, additions to existing sites and outstanding flags on handoff.

Use original prose. Prefer excavator, heritage agency, museum or scholarly sources. Do not copy articles, images or restricted assets. Retain record-level attribution for dataset imports.

## Allowed physical feature keys
arcsaw ashlar bead boss carbon cave ceramic channel chisel circle column core cyclopean dolmen facade fieldstone hole house jewel layered layers masonry megablock menhir midden mudbrick outcrop painting petro pigment point pound pyramid quarry relief remains reuse sawcut shaft shipwreck sky statue steppyr submerged tell tool tower tpillar track trapdoor tumulus under waterworks

## Six-country review

| Country | Added | Total |
| --- | ---: | ---: |
| Türkiye | 20 | 48 |
| Peru | 24 | 25 |
| Egypt | 26 | 29 |
| Japan | 23 | 24 |
| Cambodia | 17 | 17 |
| United Kingdom | 24 | 30 |

The other 27 sites bring the catalogue to 200. Each new site has a dated phase and a cited feature observation. The selection includes younger megalithic and monumental sites. The age applies to the named evidence, which may predate the visible stonework. The atlas uses rounded ages for exploration. Preserve the source calendar wording for comparison with formal BP dates based on 1950.

Three Luna agents proposed candidates. Venice DeepSeek reviewed extracts in two passes for accepted additions. The pilot and review batches used about 561,000 reported tokens across 288 successful requests. This is a usage count, not a billing estimate. Model output is provisional. The review excluded aliases, town coordinates and wrong-country matches, and checked date order against source wording. Many citations are secondary and need excavation-level follow-up.

For the next batch, resolve candidates with [individual Wikidata records](https://www.wikidata.org/wiki/Wikidata:Data_access). Check identifiers against the whole gazetteer and nearby sites against the map, including parent complexes. Retain the item revision and public coordinates only after review. Stage the editorial rows separately. Run the tests on a temporary database before updating the preview. Keep source text, model output and downloaded media out of the shipped extract.
