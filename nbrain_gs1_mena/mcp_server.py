"""MCP Server (JSON-RPC 2.0 over stdio) for NBrain MENA GS1 Pharma (SFDA RSD / Tatmeen / EDA) & Egypt Nafeza ACID."""
from __future__ import annotations

import json
import sys
from typing import Any

from .engine import (
    build_epcis2_pharma_event,
    validate_egypt_nafeza_acid,
    validate_mena_pharma_pack,
    verify_gs1_identifier,
)

TOOLS = [
    {
        "name": "validate_mena_pharma_pack",
        "description": "Parse and validate a 2D GS1 DataMatrix pharmaceutical pack (AI 01 GTIN-14, AI 17 YYMMDD expiry incl. DD=00 rule, AI 10 Batch, AI 21 Serial) against Saudi SFDA RSD, UAE MoHAP Tatmeen, or Egypt EDA.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "raw_scan": {"type": "string", "description": "HRI '(01)...(17)...(10)...(21)...' or raw FNC1 GS1 string."},
                "regime": {"type": "string", "enum": ["SFDA_RSD", "UAE_TATMEEN", "EGYPT_EDA"], "default": "SFDA_RSD"},
                "reference_date": {"type": "string", "description": "Optional YYYY-MM-DD date override."},
            },
            "required": ["raw_scan"],
        },
    },
    {
        "name": "build_epcis2_pharma_event",
        "description": "Generate a GS1 EPCIS 2.0 JSON-LD ObjectEvent (SGTIN / SGLN URIs) for Saudi SFDA RSD or UAE Tatmeen reporting.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "raw_scan": {"type": "string"},
                "action_type": {"type": "string", "enum": ["ACCEPT", "DISPATCH", "DISPENSE", "DECOMMISSION"], "default": "DISPENSE"},
                "sender_gln": {"type": "string", "default": "6281000000013"},
                "receiver_gln": {"type": "string"},
                "regime": {"type": "string", "default": "SFDA_RSD"},
            },
            "required": ["raw_scan"],
        },
    },
    {
        "name": "validate_egypt_nafeza_acid",
        "description": "Validate Egypt Customs Nafeza 19-digit ACID & 9-digit Importer Tax ID and generate IATA Air Waybill OCI & CargoX envelope metadata.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "acid_number": {"type": "string"},
                "importer_tax_id": {"type": "string"},
                "exporter_country_iso2": {"type": "string", "default": "DE"},
                "exporter_reg_number": {"type": "string", "default": "DE-HRB-44112"},
            },
            "required": ["acid_number", "importer_tax_id"],
        },
    },
    {
        "name": "verify_gs1_identifier",
        "description": "Verify GS1 Modulo-10 check digit and MENA GS1 country prefix for GTIN-8/12/13/14, GLN-13, or SSCC-18.",
        "inputSchema": {
            "type": "object",
            "properties": {"code": {"type": "string"}},
            "required": ["code"],
        },
    },
]


def handle_rpc(req: dict[str, Any]) -> dict[str, Any] | None:
    method = req.get("method")
    rid = req.get("id")
    params = req.get("params") or {}
    if method == "notifications/initialized":
        return None
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "nbrain-gs1-pharma-supply-mena", "version": "1.0.0"},
            },
        }
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            if name == "validate_mena_pharma_pack":
                res: Any = validate_mena_pharma_pack(args["raw_scan"], args.get("regime", "SFDA_RSD"), args.get("reference_date"))
            elif name == "build_epcis2_pharma_event":
                res = build_epcis2_pharma_event(**args)
            elif name == "validate_egypt_nafeza_acid":
                res = validate_egypt_nafeza_acid(**args)
            elif name == "verify_gs1_identifier":
                res = verify_gs1_identifier(args["code"])
            else:
                raise ValueError(f"Unknown tool: {name}")
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False, indent=2)}]}}
        except Exception as exc:
            return {"jsonrpc": "2.0", "id": rid, "result": {"isError": True, "content": [{"type": "text", "text": str(exc)}]}}
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def main() -> None:
    if "--help" in sys.argv:
        print("NBrain MENA GS1 Pharma (SFDA RSD / Tatmeen / EDA) & Egypt Nafeza ACID MCP Server. https://nbra.in")
        return
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        resp = handle_rpc(json.loads(line))
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
