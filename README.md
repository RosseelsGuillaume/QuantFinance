# Quantitative finance case studies

Three self-contained proofs of concept, each with a notebook, a technical write-up (`doc.md`) and a documented test
suite (`TESTS.md`).

| Project | Topic | Status |
|---|---|---|
| [TrinomialTree](TrinomialTree/doc.md) | Hull-White trinomial tree on the EIOPA curve: callable/putable bonds, capped FRN, Bermudan swaptions, calibration, OAS, key-rate durations | done |
| [CarrMadan](CarrMadan/doc.md) | Carr-Madan FFT pricing and calibration of Black-Scholes, Heston and Bates on the S&P 500 surface: rates and dividends from put-call parity, no-arbitrage checks, Monte Carlo (QE) validation | done |
| PairTrading | Statistical arbitrage on equity pairs | planned |

`common/` holds what the projects share: plotly style, Yahoo Finance option chains, Monte Carlo engine.

```bash
uv sync
uv run pytest
uv run jupyter lab
```
