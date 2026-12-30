# The one real run of the 2D covariance, 30 December 2026

Both steps ran once, from main 27c7edca5af0719adee95a9bf862054d1b7c5264, with exit code 0. All checks passed, also the comparisons 2a and 2b of the run periods' truths. When this was committed, nobody had opened a result.
The results stay on our machine, in a closed folder, until the director or Joseph opens them. They are PRELIMINARY.

| File | sha256 |
|---|---|
| `covariance/cov2d.npz` | ed453afd8f73f60103114e8cb296db9898dbb15027003e8287da107a1fcd1f2e |
| `covariance/readout.json` | 7531fb3372a5d4372f4919d53b6d94e7d5ab37738397d70130096c83892ea032 |
| `covariance/SUMMARY.md` | bdf9af4ca66a1abd35c392df155c91bf05abf5b4c0079e312832e30491dc81d7 |
| `vectors/A.npz` | a94dd1727ae4a538d10208e36291a8294d782153b1f35c83809d180243315c51 |
| `vectors/B.npz` | 604a535e487ab426d26f323bde9feb9f8a6a935d39cab2f64603ed6c44623c84 |
| `vectors/vectors.json` | e93ed4dcc9f26cdd52d0fdea175e71dc0833c80b409727c295c5d820a217f61b |
| sums of version 2's event file, from `truth_sums.py` | 53b17d8acefce1b56c47078e7be8ecff6bed7faf9fe300676a47d9047e33806b |

`covariance-inputs.json.txt` and `vectors-inputs.json.txt` name every input with its sha256: 2,000 replicas, the run periods, and version 2's scale factors carried over by the bound rule (bd7453b7).
