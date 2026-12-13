# Recommendation evaluation (2026-12-13)

Queries: 17 labeled (14 known, 3 held-out), 6 expected-empty. Cleaned products: 99.
Ablations included: yes.

## Results

| System | All P@5 | All Recall@10 | All nDCG@10 | All MRR | Known P@5 | Known Recall@10 | Known nDCG@10 | Known MRR | Held-out P@5 | Held-out Recall@10 | Held-out nDCG@10 | Held-out MRR | Empty-correct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| placeholder | 0.1412 | 0.0639 | 0.1788 | 0.5000 | 0.1571 | 0.0697 | 0.1948 | 0.5357 | 0.0667 | 0.0370 | 0.1044 | 0.3333 | 1.0000 |
| bm25 | 0.5412 | 0.3399 | 0.5166 | 0.7402 | 0.6000 | 0.3572 | 0.5650 | 0.8274 | 0.2667 | 0.2593 | 0.2907 | 0.3333 | 1.0000 |
| dense | 0.4824 | 0.2995 | 0.4638 | 0.7516 | 0.5143 | 0.3300 | 0.5107 | 0.8175 | 0.3333 | 0.1574 | 0.2449 | 0.4444 | 0.8333 |
| hybrid | 0.7647 | 0.4722 | 0.6678 | 0.8725 | 0.8571 | 0.4960 | 0.7252 | 0.9643 | 0.3333 | 0.3611 | 0.4001 | 0.4444 | 1.0000 |
| hybrid_no_category | 0.4118 | 0.2120 | 0.4054 | 0.7941 | 0.4857 | 0.2494 | 0.4699 | 0.8929 | 0.0667 | 0.0370 | 0.1044 | 0.3333 | 1.0000 |
| hybrid_no_penalties | 0.6471 | 0.4272 | 0.6162 | 0.8725 | 0.7143 | 0.4493 | 0.6663 | 0.9643 | 0.3333 | 0.3241 | 0.3825 | 0.4444 | 1.0000 |
| hybrid_no_mmr | 0.7176 | 0.4925 | 0.6936 | 0.8647 | 0.8000 | 0.5306 | 0.7663 | 0.9643 | 0.3333 | 0.3148 | 0.3542 | 0.4000 | 1.0000 |
| hybrid_no_lexical | 0.7647 | 0.4906 | 0.6745 | 0.8971 | 0.8571 | 0.5184 | 0.7327 | 1.0000 | 0.3333 | 0.3611 | 0.4027 | 0.4167 | 1.0000 |
| hybrid_no_manual_boosts | 0.5176 | 0.2908 | 0.4974 | 0.8725 | 0.5714 | 0.3194 | 0.5514 | 0.9643 | 0.2667 | 0.1574 | 0.2457 | 0.4444 | 1.0000 |

## Unknown-query similarity

| Query | Resolved occasion | matched_by | Dense top-1 | Dense top-3 |
| --- | --- | --- | --- | --- |
| baby naming ceremony | Baby Shower | semantic | Baby Shower & Newborn Gifts (0.4377) | Baby Shower & Newborn Gifts (0.4377); Housewarming Gifts (0.3090); Seasonal Gift Cards (0.2655) |
| new job congratulations | Gift | none | Health & Fitness Gifts (0.1654) | Health & Fitness Gifts (0.1654); Open When Letters (0.1587); Baby Shower & Newborn Gifts (0.1550) |
| apology gift | Thank You | semantic | Gift Boxes (0.3324) | Gift Boxes (0.3324); Engagement Gift (0.3297); Gift Sets & Bundles (0.3284) |
| xyzzy | Gift | none | Xylophones (0.2339) | Xylophones (0.2339); Soft toys & Plushies (0.1226); White chocolates (0.1093) |
| asdf | Gift | none | Straigh fit Kurtis (0.2239) | Straigh fit Kurtis (0.2239); Rosegold watch (0.1878); Metallic Gold Watch (0.1816) |
| asdfgh | Gift | none | Straigh fit Kurtis (0.2903) | Straigh fit Kurtis (0.2903); Silver Layered Nacklace (0.1768); Metallic Gold Watch (0.1690) |
| qwerty | Gift | none | Open When Letters (0.1566) | Open When Letters (0.1566); Keychain plushies (0.1518); Xylophones (0.1209) |
| lorem ipsum dolor | Gift | none | FLORIA Perfume (0.2126) | FLORIA Perfume (0.2126); WOODÉ Perfume (0.2075); FRESÉ Solid Perfume (0.2054) |
| blah blah | Gift | none | White chocolates (0.1118) | White chocolates (0.1118); Multicolor Choker Necklace (0.1043); WOODÉ Perfume (0.0997) |

## Tuning grid

| W_LEX | MMR_LAMBDA | UNKNOWN_MIN_SIMILARITY | Known P@5 | Known nDCG@10 | Known MRR | Held-out P@5 | Held-out nDCG@10 | Held-out MRR | Empty-correct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.20 | 0.25 | 0.35 | 0.8000 | 0.6964 | 0.9286 | 0.2667 | 0.3707 | 0.4167 | 1.0000 |
| 0.20 | 0.25 | 0.30 | 0.8000 | 0.6964 | 0.9286 | 0.2667 | 0.3707 | 0.4167 | 1.0000 |
| 0.20 | 0.25 | 0.27 | 0.8000 | 0.6964 | 0.9286 | 0.2667 | 0.3707 | 0.4167 | 1.0000 |
| 0.20 | 0.10 | 0.35 | 0.8286 | 0.7063 | 0.9286 | 0.2667 | 0.3791 | 0.4167 | 1.0000 |
| 0.20 | 0.10 | 0.30 | 0.8286 | 0.7063 | 0.9286 | 0.2667 | 0.3791 | 0.4167 | 1.0000 |
| 0.20 | 0.10 | 0.27 | 0.8286 | 0.7063 | 0.9286 | 0.2667 | 0.3791 | 0.4167 | 1.0000 |
| 0.10 | 0.25 | 0.35 | 0.7857 | 0.6993 | 0.9643 | 0.2667 | 0.3517 | 0.4167 | 1.0000 |
| 0.10 | 0.25 | 0.30 | 0.7857 | 0.6993 | 0.9643 | 0.2667 | 0.3517 | 0.4167 | 1.0000 |
| 0.10 | 0.25 | 0.27 | 0.7857 | 0.6993 | 0.9643 | 0.2667 | 0.3517 | 0.4167 | 1.0000 |
| 0.10 | 0.10 | 0.35 | 0.8286 | 0.7222 | 0.9643 | 0.2000 | 0.3420 | 0.3889 | 1.0000 |
| 0.10 | 0.10 | 0.30 | 0.8286 | 0.7222 | 0.9643 | 0.2000 | 0.3420 | 0.3889 | 1.0000 |
| 0.10 | 0.10 | 0.27 | 0.8286 | 0.7222 | 0.9643 | 0.2000 | 0.3420 | 0.3889 | 1.0000 |
| 0.05 | 0.25 | 0.35 | 0.7714 | 0.7019 | 0.9643 | 0.4000 | 0.3672 | 0.4444 | 1.0000 |
| 0.05 | 0.25 | 0.30 | 0.7714 | 0.7019 | 0.9643 | 0.4000 | 0.3672 | 0.4444 | 1.0000 |
| 0.05 | 0.25 | 0.27 | 0.7714 | 0.7019 | 0.9643 | 0.4000 | 0.3672 | 0.4444 | 1.0000 |
| 0.05 | 0.10 | 0.35 | 0.8571 | 0.7252 | 0.9643 | 0.3333 | 0.4001 | 0.4444 | 1.0000 |
| 0.05 | 0.10 | 0.30 | 0.8571 | 0.7252 | 0.9643 | 0.3333 | 0.4001 | 0.4444 | 1.0000 |
| 0.05 | 0.10 | 0.27 | 0.8571 | 0.7252 | 0.9643 | 0.3333 | 0.4001 | 0.4444 | 1.0000 |
| 0.00 | 0.25 | 0.35 | 0.8143 | 0.7111 | 1.0000 | 0.4000 | 0.3975 | 0.4167 | 1.0000 |
| 0.00 | 0.25 | 0.30 | 0.8143 | 0.7111 | 1.0000 | 0.4000 | 0.3975 | 0.4167 | 1.0000 |
| 0.00 | 0.25 | 0.27 | 0.8143 | 0.7111 | 1.0000 | 0.4000 | 0.3975 | 0.4167 | 0.8333 |
| 0.00 | 0.10 | 0.35 | 0.8571 | 0.7327 | 1.0000 | 0.3333 | 0.4027 | 0.4167 | 1.0000 |
| 0.00 | 0.10 | 0.30 | 0.8571 | 0.7327 | 1.0000 | 0.3333 | 0.4027 | 0.4167 | 1.0000 |
| 0.00 | 0.10 | 0.27 | 0.8571 | 0.7327 | 1.0000 | 0.3333 | 0.4027 | 0.4167 | 0.8333 |

## Settings used

```json
{
  "ablation_overrides": {
    "hybrid_no_category": {
      "w_category": 0.0
    },
    "hybrid_no_lexical": {
      "w_lex": 0.0
    },
    "hybrid_no_manual_boosts": {
      "category_boosts": "ignored"
    },
    "hybrid_no_mmr": {
      "category_repeat_penalty": 0.0,
      "mmr_lambda": 0.0
    },
    "hybrid_no_penalties": {
      "conflict_penalty": 1.0,
      "named_other_penalty": 1.0
    }
  },
  "auto_category_cap": 0.6,
  "candidate_pool": 30,
  "category_repeat_penalty": 0.08,
  "conflict_penalty": 0.35,
  "dense_ceil": 0.7,
  "dense_floor": 0.2,
  "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
  "evaluation_k": 10,
  "low_quality_penalty": 0.9,
  "min_final_score": 0.25,
  "mmr_lambda": 0.1,
  "named_other_penalty": 0.6,
  "out_of_stock_penalty": 0.7,
  "pinecone_key_configured": false,
  "tuning_grid": {
    "mmr_lambda": [
      0.25,
      0.1
    ],
    "unknown_min_similarity": [
      0.35,
      0.3,
      0.27
    ],
    "w_lex": [
      0.2,
      0.1,
      0.05,
      0.0
    ]
  },
  "unknown_min_similarity": 0.35,
  "vector_backend": "faiss",
  "w_category": 0.3,
  "w_dense": 0.35,
  "w_lex": 0.05,
  "w_title": 0.15
}
```

## Unmatched labeled titles

None.

## Tuning decision

The selected defaults are `W_LEX=0.05` and `MMR_LAMBDA=0.10`; `UNKNOWN_MIN_SIMILARITY` remains `0.35`. They were selected on the same 17 labeled queries (14 known and 3 held-out) used in this report, so these results are optimistic and should be validated on a separate test set. Compared with the previous values (`W_LEX=0.20`, `MMR_LAMBDA=0.25`), known-query P@5 increased from 0.8000 to 0.8571, nDCG@10 from 0.6964 to 0.7252, and MRR from 0.9286 to 0.9643. Held-out P@5 increased from 0.2667 to 0.3333, nDCG@10 from 0.3707 to 0.4001, and MRR from 0.4167 to 0.4444.

The unknown threshold stays at `0.35`: junk queries peak at approximately `0.29`, while a real held-out unknown occasion scores approximately `0.44`.

## Limitations

- Small hand-labelled set.
- Labels were written by the project author.
- Catalog of 99 products.
