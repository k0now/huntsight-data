# huntsight-data

Popularity data for [Huntsight](https://github.com/k0now/huntsight): every
site in the Chrome UX Report (CrUX) ranked below the top 1M, from the public
CrUX dataset on BigQuery. Updated monthly by a GitHub Action; the `data`
branch holds the latest month only.

## Format

`shards/xyz.gz`, where `xyz` is the first 3 hex characters of
`sha256(site)` and `site` is the host without a leading `www.`. Each file is
gzipped text:

```
#202610
example.org,5
example.net,50
```

Ranks are CrUX magnitude buckets: 5 = top 5M, 10 = top 10M, 50 = top 50M.
Huntsight fetches one shard per lookup, so the site being checked is never
sent anywhere, only the shard number it shares with about 4,000 others.

The top 1M comes from [zakird/crux-top-lists](https://github.com/zakird/crux-top-lists).

## Data license

CrUX data is published by Google under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Code: MIT.
