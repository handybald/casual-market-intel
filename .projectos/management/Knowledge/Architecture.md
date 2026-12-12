---
type: knowledge
topic: architecture
project: causal-market-intel
---

# Architecture

Verified summary. Detail and status labels (IMPLEMENTED / SPECIFIED / CONCEPTUAL) are in
`docs/project/SCIENTIFIC_ARCHITECTURE.md`. Engineering detail is in `README.md`.

- **IMPLEMENTED:** data ingestion (MQL5 quarantined, Forex Factory forecasts, Alpaca SIP canonical
  bars, Massive validation, FRED/ALFRED validation) in `src/data/`, `scripts/`, `config/`; M2 event
  response layer; M3 information-decay code; M4-v2 acquisition, D14, AE2, S1 predictive core and S2
  inference core in `src/research/` (frozen tags).
- **SPECIFIED, not implemented:** M4-v2-S3 synthetic worlds (inherited, NS-b, NS-a, RE), exact
  conditional samplers, RNG key architecture and the O3 certification strategy. Gate C1 is required
  first.
- **CONCEPTUAL:** multi-agent domain layer, supervisor/fusion, product interfaces.
- Data in `data/` is git-ignored and licensed. Credentials live in `.env` (git-ignored).
