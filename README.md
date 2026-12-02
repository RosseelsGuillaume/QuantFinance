# Quantitative finance case studies

Three self-contained proofs of concept, each with a notebook, a technical write-up (`doc.md`) and a documented test
suite (`TESTS.md`).

| Project | Topic | Status |
|---|---|---|
| [TrinomialTree](TrinomialTree/doc.md) | Hull-White trinomial tree on the EIOPA curve: callable/putable bonds, capped FRN, Bermudan swaptions, calibration, OAS, key-rate durations | done |
| CarrMadan | Option pricing by FFT (Carr-Madan) | planned |
| PairTrading | Statistical arbitrage on equity pairs | planned |

`common/` holds what the projects share (plotly style).

```bash
uv sync
uv run pytest
uv run jupyter lab
```
