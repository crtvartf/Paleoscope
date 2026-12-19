# Türkiye research comparison

19 December 2026 · [Research guide](research.md) · [Catalogue](../data/sites.psv)

**Finding a relevant passage was the first obstacle.** The original search sent a spider paper for Karain Cave and a medical coding paper for Troy. A ranked archaeological search plus a revised prompt produced reviewable observations for 13 of 20 sites. A manually selected second abstract for each of the seven misses raised coverage to 19. Only ten of the twenty sites yielded the specific finding used for comparison.

## Live results

The twenty sites were absent from the eight Türkiye records in the starting catalogue. I researched them separately using excavation reports, research papers, institutional records and museum catalogues. DeepSeek received a site identity and one passage at a time. It did not receive my notes or expected answers. Gemini Decision 2 checked the passage and each claim. No candidate was approved into the public Research collection.

| Measurement | Original first pass | Revised first pass | Targeted follow-up only |
| --- | ---: | ---: | ---: |
| Sites attempted | 20 | 20 | 7 |
| Abstracts sent to Venice | 18 | 20 | 7 |
| Completed checks on OpenRouter | 15 | 20 | 7 |
| Passage site score ≥ 0.85 | 4 | 18 | 7 |
| Candidates scored | 101 | 49 | 19 |
| Candidates eligible for human review | 0 | 22 | 11 |
| Sites with at least one eligible candidate | 0 | 13 | 6 |
| Median Venice request time | 13.55 s | 2.63 s | 1.99 s |
| Venice completion tokens | 44,425 | 6,629 | 2,081 |
| Approximate combined cost | $0.070 | $0.018 | $0.006 |

Across all passes, two negative controls and a separate verifier experiment, OpenRouter returned $0.0196 in usage costs. Venice reported token counts. At the [listed uncached rate](https://venice.ai/models/deepseek-v4-1-flash-uncensored) of $0.33 per million input and $1.32 per million output tokens, estimated Venice cost was $0.0833. **Total estimate $0.103** before caching or account adjustments. Times are individual HTTP request durations, excluding discovery and human selection. The harness allowed up to three concurrent passages. The regular CLI runs sequentially.

### What changed

- **Discovery.** Europe PMC returned 47 abstracts across 18 sites using quoted catalogue names and three search results per site. The first available abstract went to the models. Hacılar and Aktopraklık had none. The revised path considered 20 abstract records per site from [OpenAlex](https://github.com/J535D165/pyalex). It checked normalized names and archaeological terms in the actual abstract, skipped records flagged as retracted, and ranked by title match, DOI availability, early mention and length. It removed repeated titles, URLs and text within a query. One record per site went to the models.
- **Extraction.** Two original batches failed exact quotation checks. One exhausted 4,096 completion tokens. The revised Venice prompt asks for at most three concise claims and one hypothesis, keeps quotations in their original language and turns off extra reasoning for this extraction task. A bad quotation now discards the affected candidate. If no submitted quotation survives, the passage remains retryable. One candidate was discarded in the revised first pass.
- **Verification.** The original evidence question often treated the absence of a full paper as grounds to reject even attributed measurements. Holding the original 101 candidates and passage-level scores fixed, resubmitting claim checks with revised wording produced 15 eligible claims across four sites. The verifier now distinguishes a reported measurement from an inference about its cause. All numeric cutoffs stayed fixed. All ten hypotheses from the revised first pass and all three from follow-up were held. The study has no positive control for a valid hypothesis.
- **Namesakes.** Both versions held a Göbekli Tepe passage filed under Çayönü. The repeat added an end-of-abstract marker. In a separate challenge the revised models passed three claims from [Hacılar Büyük Höyük](https://be-ja.org/index.php/supplements/article/view/397) for Hacılar Höyük, a [different mound nearby](https://nek.istanbul.edu.tr/ekos/TEZ/ET001176.pdf#page=106). A local rule now withholds those claims even with high scores. In comparisons involving that pair or the two Boncuklu names, the quotation must identify the target. Replaying the two controls left zero of their six claims eligible. Other namesakes still need review.

## Site-by-site review

Site names link to the editorial sources. Numbers link to the agent’s abstracts and count eligible claims. A second number marks a human-selected follow-up. **Match** means at least one eligible observation captured the stated focus. **Other** means useful evidence on a different topic. **Caution** indicates a qualification or attribution problem. **Gap** means no claim cleared review. These are editorial judgments made after reading the results. Some sources overlap, so a match can be agreement about a single paper. It does not establish independent corroboration.

| Site | Editorial focus | Eligible | Comparison |
| --- | --- | ---: | --- |
| [Aşıklı Höyük](https://pmc.ncbi.nlm.nih.gov/articles/PMC6469938/) | Midden salts and animal management | [2](https://doi.org/10.1126/sciadv.aaw0038) | **Match** · Salt enrichment and herd management agree. Salt levels alone cannot give a herd count. |
| [Çayönü Tepesi](https://doi.org/10.1126/sciadv.abo3609) | Thirteen sampled people, 8500–7500 cal BCE | [0](https://doi.org/10.1080/00438243.1990.9980114) + [2](https://doi.org/10.1126/sciadv.abo3609) | **Match** · The architectural abstract yielded no eligible result. The follow-up recovered the dated DNA sample. |
| [Nevalı Çori](https://www.hoyuk.gov.tr/tam-metin/130/eng) | Paired T-pillars in square buildings | [2](https://doi.org/10.3406/mom.2008.2707) | **Other** · Dietary isotopes suggest reliance on plant foods. The architecture is missing. |
| [Boncuklu Höyük](https://doi.org/10.1017/s0959774316000767) | Possible early vessels | [2](https://doi.org/10.1017/s0959774316000767) | **Match** · The agent preserved uncertainty about the clay fragments. The house plan needs another source. |
| [Boncuklu Tarla](https://doi.org/10.15184/aqy.2024.28) | Labrets beside human remains | [2](https://doi.org/10.1086/714072) | **Other** · The architectural study yielded communal buildings and site chronology, with no ornament context. |
| [Körtik Tepe](https://www.hoyuk.gov.tr/tam-metin/130/eng) | Decorated vessels and burials | [1](https://doi.org/10.3406/paleo.2006.5193) | **Other** · The French abstract adds hunted fauna. The “Batman” label needs checking against the excavation report before mapping. |
| [Hallan Çemi](https://doi.org/10.3406/paleo.1998.4667) | Chipped stone and plant use | [1](https://doi.org/10.3406/paleo.1998.4667) | **Caution** · A regional argument about cereal use passed. It gives too little support for a claim of absence at this particular settlement. |
| [Karain Cave](https://doi.org/10.3406/paleo.1992.4576) | Calcite horizon between deposits | [0](https://doi.org/10.1086/jar.51.4.3630139) + [3](https://doi.org/10.3406/paleo.1992.4576) | **Match** · Follow-up correctly placed hearths above the dated crust and material below it. |
| [Üçağızlı Cave](https://pubmed.ncbi.nlm.nih.gov/23481346/) | Shell beads from Cave I | [2](https://doi.org/10.3906/zoo-0905-16) | **Other** · Rodent remains give landscape context. They do not date the ornaments. |
| [Hacılar Höyük](https://www.metmuseum.org/art/collection/search/325607) | Burnished and painted pottery | [1](https://doi.org/10.36891/anatolia.957797) | **Caution** · The Turkish paper calls the aceramic layers disputed. The eligible sentence lost that qualification. A separate namesake test failed too. |
| [Çukuriçi Höyük](https://doi.org/10.1017/s0066154616000016) | Repeated rebuilding on unstable fill | [0](https://doi.org/10.1553/978oeaw87332) + [1](https://doi.org/10.1017/s0066154616000016) | **Match** · The second source recovered three rebuilds. The first book summary fell below the site threshold. |
| [Ulucak Höyük](https://doi.org/10.4312/dp.47.6) | Pottery above a ceramic-free level | [2](https://doi.org/10.4312/dp.47.6) | **Match** · The agent retained both the basal distinction and the uncertain start of the pottery interval. |
| [Barcın Höyük](https://www.nit-istanbul.org/projects/barcn-hyk-excavations) | Milk residues on early sherds | [2](https://doi.org/10.2143/ana.39.0.2990784) | **Other** · Eleven determinations help date levels VIe and VId. Dairying was absent from this abstract. |
| [Aktopraklık Höyük](https://doi.org/10.7264/mvn48x42) | Abundant beads | [1](https://doi.org/10.7264/mvn48x42) | **Match** · Bead use agrees. Exchange and specialization are interpretations requiring separate evidence. |
| [Arslantepe](https://whc.unesco.org/en/list/1622/) | Adobe houses preceding monumental construction | [2](https://doi.org/10.2307/3642761) | **Other** · The study instead distinguishes later cultural phases VI A and VI B. |
| [Kültepe](https://whc.unesco.org/en/tentativelists/5905/) | Cuneiform archives at Kanesh | [0](https://doi.org/10.5913/2014192.ch12) + [1](https://doi.org/10.5913/2014192.ch01) | **Match** · Follow-up recovered the tablet assemblage and period. It cannot date the earliest occupation. |
| [Alaca Höyük](https://www.ankara.edu.tr/wp-content/uploads/sites/6/2021/12/Alaca-Hoyuk-Erken-Tunc-Cagi-Krali-Mezarlari-ve-Ikiz-Idoller.pdf#page=2) | Alternative interpretation of twin idols | [0](https://doi.org/10.1501/archv_0000000098) + [1](https://www.ankara.edu.tr/wp-content/uploads/sites/6/2021/12/Alaca-Hoyuk-Erken-Tunc-Cagi-Krali-Mezarlari-ve-Ikiz-Idoller.pdf#page=2) | **Match** · The second source linked the paired objects to a proposed furniture fitting, preserving attribution. |
| [Troy](https://whc.unesco.org/en/list/849/) | Early housing on Hisarlık | [0](https://doi.org/10.1017/s0066154613000021) + [0](https://doi.org/10.1093/oxfordhb/9780199873609.013.0063) | **Gap** · The architectural reconstruction failed support. The second overview gave no sufficiently grounded claim. Keep competing plans visible. |
| [Beycesultan](https://luwianstudies.org/sites/beycesultan/) | Early mudbrick rooms beneath later construction | [2](https://doi.org/10.2307/3642331) | **Other** · The 1958 report adds Level V excavation history. It offers little about the earlier rooms. |
| [Yumuktepe](https://doi.org/10.3406/anatv.2012.1274) | Fortification and copper working in Level XVI | [0](https://doi.org/10.4236/ad.2015.31002) + [3](https://doi.org/10.3406/anatv.2012.1274) | **Match** · A French follow-up separated Level XVI from the architecture of XV. The much earlier chipped stone sequence needs separate coverage. |

## What to adopt next

| Priority | GitHub project | Application and check |
| --- | --- | --- |
| 1 | [PaperQA2](https://github.com/Future-House/paper-qa) | Adopt iterative evidence retrieval. After an initial abstract, check for missing architecture, dated context, finds and counterevidence. Spend one additional search on the largest gap. Compare with the manual second pass above. |
| 2 | [GROBID](https://github.com/grobidOrg/grobid) | Parse permitted excavation PDFs offline and retain section, page and figure references. Test on a mixed-site report where the target only appears in a comparison table. Keep the service off the atlas server. |
| 3 | [Trafilatura](https://github.com/adbar/trafilatura) | Extract body text and attribution from approved museum and excavation pages. Cache by content hash, preserve the original URL and keep attribution warnings such as the unknown findspot of the Met vessel. |
| 4 | [Ragas faithfulness](https://github.com/vibrantlabsai/ragas/blob/main/docs/concepts/metrics/available_metrics/faithfulness.md) | Borrow claim-level evaluation. Label observation, interpretation, period and site separately. Include correct hypotheses, contradictory paragraphs and namesakes in a held-out country before changing thresholds. |
| 5 | [PyAlex](https://github.com/J535D165/pyalex) | The lightweight OpenAlex integration already reconstructs abstracts from word positions. Consider the client for citation traversal and pagination once larger batches justify a dependency. Count reports sharing a dataset as one evidence family. |

**Reproduction limits.** This is a pilot on one country, tuned on these examples. The first-pass comparison changes search pool, query, extraction and verification together. Only the verifier replay reuses the same candidates. Live rankings and model outputs can change. Six OpenAlex queries used extra context or alternate names, namely `Çayönü Neolithic`, `Karain Cave Paleolithic`, `Hacilar Anatolia pottery`, `Aktopraklık Neolithic`, `Kültepe Kanesh` and `Troy Anatolia Bronze Age`. Other queries used the catalogue name. Original source IDs, query results, private candidate records and per-call timings are retained locally under `local/turkiye/` and excluded from Git. The public atlas contains the separately written and cited catalogue records. Representative locations and their limitations are documented in the [data guide](data.md).
