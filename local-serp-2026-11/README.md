# Local Google results by city and device

How much do the city and the device change Google's local pack and top 10? This folder holds the 125 responses, the scripts and the results.

Disclosure: cloro makes the API that collected this data.

## Method

- Date: 25 November 2026.
- Queries: "dentist near me", "plumber", "coffee shop", "pizza near me", "personal injury lawyer".
- All requests set the country to US.

| Set | Requests | What it holds |
|---|---:|---|
| `raw/A` | 50 | 5 queries, 5 cities (New York, Chicago, Houston, Denver, Seattle), desktop and mobile |
| `raw/B` | 50 | The same requests as A, sent again about 3 minutes later |
| `raw/N` | 15 | 5 queries in Manhattan, Brooklyn and Jersey City, desktop |
| `raw/C` | 10 | 5 queries with only the country set, desktop and mobile |

The overlap of two lists is the number of shared items divided by the length of the longer list. The local pack is matched by Google place ID and the top 10 by URL.

## Results

| Comparison | Pairs | Local pack overlap | Top 10 URL overlap | Top 10 domain overlap |
|---|---:|---:|---:|---:|
| Same request, about 3 minutes later | 50 | 91% | 82% | 87% |
| Desktop and mobile, same city | 25 | 99% | 68% | 74% |
| Manhattan, Brooklyn, Jersey City, New York | 30 | 2% | 24% | 51% |
| City and city | 100 | 0% | 2% | 31% |
| Country only and city | 50 | 2% | 2% | 22% |

## Check the figures

You need Python 3.9 or later. You do not need an API key.

```
python3 analyze.py
```

The script reads `raw/` and `resolved.json`. It prints the figures and writes `pairs.csv` (one row for each compared pair) and `summary.json`.

## Run the experiment again

You need a cloro API key. Your results will be different, because Google's results change.

```
mv raw raw-2026-11-25
export CLORO_API_KEY=your-key
python3 fetch.py
python3 resolve.py
python3 analyze.py
```

`resolve.py` finds the destination of results that Google returned only as redirect links.

## The misspelled city

`misspelled-city/` holds one more response, for "plumber" with the location `Denvr,Colorado,United States`. The API returned HTTP 200 and charged the request. The local pack had two Colorado plumbers and one with no address. The top 10 had plumbers in Atlanta and Ohio. This response is not one of the 125, and `analyze.py` does not read it.

## Changes to the raw data

We replaced the email addresses in the result snippets (12 places) with `[email redacted]`. The figures do not use the snippets. The rest of each response is as the API returned it.
