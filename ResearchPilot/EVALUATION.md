# Evaluation

`python scripts/evaluate.py` runs **30 test cases** through the real pipeline code on a **synthetic, fictional** corpus
(12 papers on two topics + 14 distractor records, one paywalled paper, one paper with an injected instruction). Ground truth is known by construction.

| Cases | Count | Measures |
|---|---|---|
| Retrieval queries | 10 | Precision@5, Recall@5, MRR (ranking 26 records) |
| Extraction | 6 | algorithm / dataset / accuracy value exact match |
| Evidence faithfulness | 5 | genuine quotes accepted, fabricated claims rejected |
| Citation correctness | 4 | complete vs empty references, out-of-range `[99]`, uncited factual sentence |
| Duplicate detection | 3 | same DOI, near-identical title, non-duplicate |
| Report completeness | 2 | all 11 sections present, #references = #papers; also unsupported-claim rate and workflow latency |

## Results actually measured in the build sandbox (rule-based extractor, lexical hashing embedder, no network)
precision@5 0.86 - recall@5 0.717 - MRR 0.925 - extraction 1.00 - faithfulness 1.00 - citation 1.00 - duplicates 1.00 - report completeness 1.00 -
unsupported report-sentence rate 0.014 - unsupported extracted-claim rate 0.005 - mean workflow latency 0.08 s.
(Retrieval recall@5 is capped at 5/6 = 0.833 per query because each topic has 6 relevant papers.)

## How to read these numbers
* They test **pipeline logic** (parsing, verification, dedup, reporting). Scores near 1.0 are expected on templated text and say **nothing** about how a real LLM performs on real papers, nor about live OpenAlex/arXiv/Crossref ranking.
* The 0.014 unsupported rate comes from a *derived* statement (the computed spread between divergent results) whose number is not literally in any paper - the verifier correctly flags derived numbers.
* To measure a real model: `python scripts/evaluate.py --ollama` (uses the configured model + the real embedder). Expect lower, more informative numbers. Results are saved to `data/eval_results.json` and shown on the Evaluation page.
* Not measured: human-judged summary quality, recall against real literature, OCR/scanned PDFs (unsupported).
