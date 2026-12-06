# NBrain MENA GS1 Pharmaceutical Track-and-Trace (`SFDA RSD`, `UAE Tatmeen`, `Egypt EDA`) & Egypt `Nafeza` 19-Digit ACID + MCP

**Engineered by [Eng. Nadeem Mohamed Badr Eldin](https://nadeembadr.com) at [NBrain (`nbra.in`)](https://nbra.in)**.

## Core Capabilities
1. **GS1 DataMatrix 2D Barcode Parser (`FNC1` / `` & HRI `(01)...`)** — Decodes `AI (01)` GTIN-14, `AI (17)` YYMMDD Expiry (including the official GS1 `DD=00` leap-year-aware end-of-month rule), `AI (10)` Batch/Lot, `AI (21)` Unique Serial Number, `AI (00)` SSCC-18, and `AI (410/414)` GLN-13.
2. **Saudi SFDA `RSD` (Rasad), UAE MoHAP `Tatmeen` & Egypt `EDA` Validation** — Blocks expired or check-digit-corrupted packs before pharmacy dispensing and builds **GS1 EPCIS 2.0 JSON-LD** (`SGTIN` / `SGLN` URIs).
3. **Egypt Customs `Nafeza` 19-Digit ACID & IATA `OCI` Segment Generator** — Validates 19-digit ACID declarations, 9-digit Egyptian Importer Tax IDs, and CargoX/IATA Air Waybill `OCI/EG/IMP/M/...` segments.
4. **Built-in Model Context Protocol (`MCP`) Server** — Ready for Claude Code, Cline, Cursor, Docker MCP Toolkit, and Antigravity.

## Run Unit Tests
```bash
python -m unittest discover -s tests -v
```
