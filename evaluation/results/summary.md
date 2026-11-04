# Evaluation summary

Generated: 2026-12-06 11:21 UTC  
Computer: Darwin arm64, Python 3.9.6

Catalog: 200 books. Sample: 60 books, 150 queries (60 correct + 60 misspelled + 30 for books the library does not have), 300 searches.

## Results by query type and method

| Query type | Method | n | Success@1 | Success@3 | 95% CI (Success@3) | Zero results | Wrong first result | Mean results shown | Mean time (ms) |
|---|---|---|---|---|---|---|---|---|---|
| correct | Exact search | 60 | 60 (100.0%) | 60 (100.0%) | 94.0% to 100.0% | 0 (0.0%) | 0 (0.0%) | 1.03 | 0.009 |
| correct | Typo-tolerant search | 60 | 60 (100.0%) | 60 (100.0%) | 94.0% to 100.0% | 0 (0.0%) | 0 (0.0%) | 1.03 | 0.008 |
| misspelled | Exact search | 60 | 0 (0.0%) | 0 (0.0%) | 0.0% to 6.0% | 60 (100.0%) | 0 (0.0%) | 0.00 | 0.005 |
| misspelled | Typo-tolerant search | 60 | 53 (88.3%) | 53 (88.3%) | 77.8% to 94.2% | 7 (11.7%) | 0 (0.0%) | 0.95 | 6.594 |

## Books the library does not have (right answer: no results)

| Method | n | False matches (some book shown) | Mean results shown |
|---|---|---|---|
| Exact search | 30 | 0 (0.0%) | 0.00 |
| Typo-tolerant search | 30 | 1 (3.3%) | 0.20 |

## Misspelled queries: Success@3 by kind of mistake

| Kind of mistake | n | Exact search | Typo-tolerant search | Without the swap rule |
|---|---|---|---|---|
| missing letter | 12 | 0 (0.0%) | 11 (91.7%) | 11 (91.7%) |
| extra letter | 12 | 0 (0.0%) | 12 (100.0%) | 12 (100.0%) |
| wrong letter | 12 | 0 (0.0%) | 12 (100.0%) | 12 (100.0%) |
| swapped letters | 12 | 0 (0.0%) | 12 (100.0%) | 7 (58.3%) |
| two mistakes | 12 | 0 (0.0%) | 6 (50.0%) | 4 (33.3%) |

## McNemar's test: misspelled queries (outcome: Success@3)

| | Typo-tolerant succeeded | Typo-tolerant failed |
|---|---|---|
| Exact succeeded | 0 | 0 |
| Exact failed | 53 | 7 |

b = 0, c = 53; chi-square (continuity corrected) = 51.019, df = 1, p < .001; exact binomial p < .001.

## McNemar's test: correct queries (outcome: Success@3)

| | Typo-tolerant succeeded | Typo-tolerant failed |
|---|---|---|
| Exact succeeded | 60 | 0 |
| Exact failed | 0 | 0 |

The methods never disagreed (b + c = 0), so there is no evidence of a difference (p = 1).

## Sensitivity analysis: typo-tolerant search with different settings

| Setting | Rule | Misspelled Success@1 | Misspelled Success@3 | Wrong first result | Correct Success@3 | False matches (absent books) |
|---|---|---|---|---|---|---|
| ShelfFinder default | 1 change in 4-7 letter words, 2 in longer words; a swap counts as 1 | 53 (88.3%) | 53 (88.3%) | 0 (0.0%) | 60 (100.0%) | 1 (3.3%) |
| Without the swap rule | Same limits, but a swap counts as 2 changes (plain Levenshtein) | 46 (76.7%) | 46 (76.7%) | 0 (0.0%) | 60 (100.0%) | 1 (3.3%) |
| Strict limit | At most 1 change in any word of 4+ letters | 47 (78.3%) | 47 (78.3%) | 0 (0.0%) | 60 (100.0%) | 1 (3.3%) |
| Loose limit | Up to 2 changes in any word of 4+ letters | 59 (98.3%) | 59 (98.3%) | 0 (0.0%) | 60 (100.0%) | 2 (6.7%) |

## Searches that did not place the intended book in the top three

(Exact search on misspelled queries is not listed: it fails by design.)

| Query | Kind | Method | Typed query | Intended book | Rank | Reason |
|---|---|---|---|---|---|---|
| Q010 | misspelled (two mistakes) | Typo-tolerant search | god smao things | The God of Small Things | not found | "smao" is 2 changes from "small", but a 4-letter word is allowed only 1 |
| Q020 | misspelled (two mistakes) | Typo-tolerant search | rich dad pofo | Rich Dad Poor Dad | not found | "pofo" is 2 changes from "poor", but a 4-letter word is allowed only 1 |
| Q030 | misspelled (two mistakes) | Typo-tolerant search | powrd habit | The Power of Habit | not found | "powrd" is 2 changes from "power", but a 5-letter word is allowed only 1 |
| Q040 | misspelled (two mistakes) | Typo-tolerant search | javascript good pzrtrs | JavaScript: The Good Parts | not found | "pzrtrs" is 2 changes from "parts", but a 6-letter word is allowed only 1 |
| Q080 | misspelled (two mistakes) | Typo-tolerant search | great gatdy | The Great Gatsby | not found | "gatdy" is 2 changes from "gatsby", but a 5-letter word is allowed only 1 |
| Q090 | misspelled (two mistakes) | Typo-tolerant search | algorithm design nanal | The Algorithm Design Manual | not found | "nanal" is 2 changes from "manual", but a 5-letter word is allowed only 1 |
| Q092 | misspelled (missing letter) | Typo-tolerant search | eep work | Deep Work | not found | "eep" is 1 changes from "deep", but a 3-letter word is allowed only 0 |

## Books the library does not have, but a book was shown anyway

| Query | Method | Typed query | Book searched for | First result shown | Results |
|---|---|---|---|---|---|
| Q143 | Typo-tolerant search | martian | The Martian | Clean Architecture | 6 |
