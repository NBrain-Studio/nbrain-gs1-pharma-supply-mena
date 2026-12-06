"""Deterministic GS1 DataMatrix (AI 01/17/10/21/00/414/714), EPCIS 2.0 JSON-LD,
and Egypt Customs Nafeza 19-Digit ACID / IATA OCI Compliance Engine.

Covers:
- Saudi Food and Drug Authority (SFDA) RSD / Rasad Drug Track & Trace (GS1 Prefix 628)
- UAE Ministry of Health and Prevention (MoHAP) Tatmeen (GS1 Prefix 629)
- Egyptian Drug Authority (EDA) & Egypt Nafeza National Single Window 19-digit ACID (GS1 Prefix 622)

Author: Eng. Nadeem Mohamed Badr Eldin (https://nadeembadr.com | https://nbra.in)
License: MIT
"""
from __future__ import annotations

import calendar
import re
import uuid
from datetime import date, datetime, timezone
from typing import Any

GS1_MENA_PREFIXES: dict[str, str] = {
    "622": "Egypt (GS1 Egypt)",
    "628": "Saudi Arabia (GS1 Saudi Arabia)",
    "629": "United Arab Emirates (GS1 UAE)",
    "625": "Jordan (GS1 Jordan)",
    "627": "Kuwait (GS1 Kuwait)",
    "608": "Bahrain (GS1 Bahrain)",
    "630": "Qatar (GS1 Qatar)",
    "607": "Oman (GS1 Oman)",
    "611": "Morocco (GS1 Morocco)",
    "619": "Tunisia (GS1 Tunisia)",
}

# GS1 AI Table: (label, fixed_total_len_including_ai_or_None_if_variable, max_val_len)
AI_SPECS: dict[str, tuple[str, int | None, int]] = {
    "00": ("SSCC (Serial Shipping Container Code)", 20, 18),
    "01": ("GTIN (Global Trade Item Number)", 16, 14),
    "11": ("Production Date (YYMMDD)", 8, 6),
    "17": ("Expiration Date (YYMMDD)", 8, 6),
    "10": ("Batch or Lot Number", None, 20),
    "21": ("Serial Number", None, 20),
    "30": ("Variable Count of Items", None, 8),
    "410": ("Ship-To / Deliver-To GLN", 16, 13),
    "414": ("Physical Location GLN", 16, 13),
    "710": ("National Healthcare Reimbursement Number (NHRN)", None, 20),
    "714": ("National Healthcare Reimbursement Number (NHRN)", None, 20),
}

GS1_AI82_PATTERN = re.compile(r"^[!\x22%&'()*+,\-./0-9:;<=>?A-Z_a-z]{1,20}$")


def gs1_mod10_check_digit(body_digits: str) -> int:
    """Calculate the standard GS1 Modulo-10 check digit (weights 3, 1 from right to left) over body_digits."""
    if not body_digits or not body_digits.isdigit():
        raise ValueError("GS1 identifier body must contain digits only.")
    total = 0
    for rev_idx, ch in enumerate(reversed(body_digits)):
        weight = 3 if (rev_idx % 2 == 0) else 1
        total += int(ch) * weight
    return (10 - (total % 10)) % 10


def verify_gs1_identifier(code: str) -> dict[str, Any]:
    """Validate GTIN-8, GTIN-12, GTIN-13 (GLN), GTIN-14, or SSCC-18 Modulo-10 check digit and GS1 country prefix."""
    clean = re.sub(r"[\s\-]", "", (code or "").strip())
    if len(clean) not in (8, 12, 13, 14, 18) or not clean.isdigit():
        return {
            "valid": False,
            "normalized": clean,
            "length": len(clean),
            "expected_check_digit": None,
            "error": "GS1 identifier must be 8, 12, 13 (GLN/EAN-13), 14 (GTIN-14), or 18 (SSCC-18) digits.",
        }
    expected = gs1_mod10_check_digit(clean[:-1])
    actual = int(clean[-1])
    gtin14_norm = clean.zfill(14) if len(clean) <= 14 else clean
    prefix3 = gtin14_norm[1:4] if len(clean) == 14 else clean[:3]
    return {
        "valid": actual == expected,
        "normalized": clean,
        "length": len(clean),
        "actual_check_digit": actual,
        "expected_check_digit": expected,
        "gs1_prefix": prefix3,
        "mena_origin": GS1_MENA_PREFIXES.get(prefix3),
    }


def parse_gs1_expiry_yymmdd(yymmdd: str) -> dict[str, Any]:
    """Parse GS1 AI (17) YYMMDD date, supporting the official GS1 DD='00' last-day-of-month rule."""
    if not re.fullmatch(r"\d{6}", yymmdd or ""):
        return {"valid": False, "iso_date": None, "error": "Expiry AI (17) must be exactly 6 digits (YYMMDD)."}
    yy = int(yymmdd[:2])
    mm = int(yymmdd[2:4])
    dd = int(yymmdd[4:6])
    year = 2000 + yy if yy <= 79 else 1900 + yy
    if mm < 1 or mm > 12:
        return {"valid": False, "iso_date": None, "error": f"Invalid month {mm:02d} in YYMMDD '{yymmdd}'."}
    max_day = calendar.monthrange(year, mm)[1]
    actual_day = max_day if dd == 0 else dd
    if actual_day < 1 or actual_day > max_day:
        return {"valid": False, "iso_date": None, "error": f"Invalid day {dd:02d} for {year}-{mm:02d} (max {max_day})."}
    dt = date(year, mm, actual_day)
    return {
        "valid": True,
        "iso_date": dt.isoformat(),
        "end_of_month_rule_applied": dd == 0,
    }


def parse_gs1_datamatrix(raw_scan: str) -> dict[str, Any]:
    """Parse either Human-Readable Interpretation '(01)...(17)...(10)...(21)...'
    or raw FNC1 scanner stream (with optional ']d2' symbology prefix and '\x1d' / '<GS>' group separators)."""
    s = (raw_scan or "").strip()
    if not s:
        raise ValueError("Empty GS1 DataMatrix input.")
    for sym in ("]d2", "]C1", "]Q3", "]e0"):
        if s.startswith(sym):
            s = s[len(sym) :]
            break
    s = s.replace("<GS>", "").replace("{GS}", "").replace("␝", "")

    elements: dict[str, str] = {}
    ordered: list[dict[str, Any]] = []

    if s.startswith("(") and ")" in s:
        # HRI parenthesized format
        tokens = re.findall(r"\((\d{2,4})\)([^()]+)", s)
        if not tokens:
            raise ValueError("Malformed HRI parenthesized GS1 string.")
        for ai, val in tokens:
            val_clean = val.strip("")
            elements[ai] = val_clean
            spec = AI_SPECS.get(ai, (f"AI ({ai})", None, 90))
            ordered.append({"ai": ai, "label": spec[0], "value": val_clean})
    else:
        # Raw FNC1 / GS1 element string
        idx = 0
        n = len(s)
        while idx < n:
            if s[idx] == "":
                idx += 1
                continue
            matched_ai = None
            for ai_len in (2, 3, 4):
                cand = s[idx : idx + ai_len]
                if cand in AI_SPECS:
                    matched_ai = cand
                    break
            if matched_ai is None:
                raise ValueError(f"Unrecognized GS1 Application Identifier at offset {idx}: '{s[idx:idx+4]}'")
            label, fixed_total, max_vlen = AI_SPECS[matched_ai]
            val_start = idx + len(matched_ai)
            if fixed_total is not None:
                vlen = fixed_total - len(matched_ai)
                if val_start + vlen > n:
                    raise ValueError(f"Truncated fixed-length AI ({matched_ai}) at offset {idx}")
                val = s[val_start : val_start + vlen]
                idx = val_start + vlen
            else:
                gs_pos = s.find("", val_start)
                if gs_pos == -1:
                    val = s[val_start:]
                    idx = n
                else:
                    val = s[val_start:gs_pos]
                    idx = gs_pos + 1
                if len(val) > max_vlen:
                    raise ValueError(f"Variable AI ({matched_ai}) length {len(val)} exceeds GS1 max {max_vlen}")
            elements[matched_ai] = val
            ordered.append({"ai": matched_ai, "label": label, "value": val})

    return {"elements": elements, "ordered": ordered}


def validate_mena_pharma_pack(
    raw_scan: str,
    regime: str = "SFDA_RSD",
    reference_date: str | None = None,
) -> dict[str, Any]:
    """Validate a 2D pharmaceutical GS1 DataMatrix pack against Saudi SFDA RSD, UAE MoHAP Tatmeen, or Egypt EDA."""
    reg = (regime or "SFDA_RSD").strip().upper()
    if reg not in ("SFDA_RSD", "UAE_TATMEEN", "EGYPT_EDA"):
        raise ValueError("Unsupported regime. Choose SFDA_RSD, UAE_TATMEEN, or EGYPT_EDA.")

    try:
        parsed = parse_gs1_datamatrix(raw_scan)
    except ValueError as exc:
        return {"valid": False, "regime": reg, "errors": [str(exc)], "warnings": [], "parsed": None}

    el = parsed["elements"]
    errors: list[str] = []
    warnings: list[str] = []

    for req_ai, req_name in (("01", "GTIN-14"), ("17", "Expiry Date YYMMDD"), ("10", "Batch/Lot"), ("21", "Unique Serial Number")):
        if req_ai not in el or not el[req_ai]:
            errors.append(f"[{reg}] Missing mandatory GS1 AI ({req_ai}) — {req_name}.")

    gtin_info = None
    if "01" in el:
        gtin_info = verify_gs1_identifier(el["01"])
        if len(el["01"]) != 14 or not gtin_info["valid"]:
            errors.append(
                f"[{reg}] AI (01) GTIN-14 '{el['01']}' failed GS1 Modulo-10 check (expected check digit {gtin_info.get('expected_check_digit')})."
            )

    exp_info = None
    is_expired = False
    if "17" in el:
        exp_info = parse_gs1_expiry_yymmdd(el["17"])
        if not exp_info["valid"]:
            errors.append(f"[{reg}] {exp_info['error']}")
        else:
            ref_dt = date.fromisoformat(reference_date) if reference_date else datetime.now(timezone.utc).date()
            exp_dt = date.fromisoformat(exp_info["iso_date"])
            if exp_dt < ref_dt:
                is_expired = True
                errors.append(f"[{reg}] Pharmaceutical pack is EXPIRED ({exp_info['iso_date']} < {ref_dt.isoformat()}) — block dispensing!")
            elif (exp_dt - ref_dt).days <= 90:
                warnings.append(f"[{reg}] Pack expires within 90 days ({exp_info['iso_date']}).")

    for var_ai in ("10", "21"):
        if var_ai in el and not GS1_AI82_PATTERN.match(el[var_ai]):
            errors.append(f"[{reg}] AI ({var_ai}) value '{el[var_ai]}' violates GS1 AI Table 82 character/20-char limits.")

    return {
        "valid": len(errors) == 0,
        "regime": reg,
        "is_expired": is_expired,
        "gtin_check": gtin_info,
        "expiry_check": exp_info,
        "batch_lot": el.get("10"),
        "serial_number": el.get("21"),
        "errors": errors,
        "warnings": warnings,
        "ordered_elements": parsed["ordered"],
    }


def build_epcis2_pharma_event(
    raw_scan: str,
    action_type: str = "DISPENSE",
    sender_gln: str = "6281000000013",
    receiver_gln: str | None = None,
    regime: str = "SFDA_RSD",
) -> dict[str, Any]:
    """Generate a GS1 EPCIS 2.0 JSON-LD ObjectEvent for Saudi SFDA RSD or UAE Tatmeen reporting."""
    val = validate_mena_pharma_pack(raw_scan, regime=regime)
    if not val["valid"] and not val["gtin_check"]:
        raise ValueError(f"Cannot build EPCIS 2.0 event from invalid GS1 scan: {val['errors']}")
    gtin = dict((x["ai"], x["value"]) for x in val["ordered_elements"])["01"]
    serial = val["serial_number"]
    indicator = gtin[0]
    company_prefix = gtin[1:8]
    item_ref = indicator + gtin[8:13]
    sgtin_urn = f"urn:epc:id:sgtin:{company_prefix}.{item_ref}.{serial}"

    biz_step_map = {
        "ACCEPT": ("receiving", "in_progress"),
        "DISPATCH": ("shipping", "in_transit"),
        "DISPENSE": ("dispensing", "dispensed"),
        "DECOMMISSION": ("destroying", "destroyed"),
    }
    biz_step, disposition = biz_step_map.get(action_type.upper(), ("dispensing", "dispensed"))
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    event: dict[str, Any] = {
        "@context": ["https://ref.gs1.org/standards/epcis/2.0.0/epcis-context.jsonld"],
        "type": "EPCISDocument",
        "schemaVersion": "2.0",
        "creationDate": now_iso,
        "epcisBody": {
            "eventList": [
                {
                    "type": "ObjectEvent",
                    "eventID": f"urn:uuid:{uuid.uuid4()}",
                    "eventTime": now_iso,
                    "eventTimeZoneOffset": "+03:00" if regime == "SFDA_RSD" else "+04:00",
                    "epcList": [sgtin_urn],
                    "action": "OBSERVE",
                    "bizStep": biz_step,
                    "disposition": disposition,
                    "readPoint": {"id": f"urn:epc:id:sgln:{sender_gln[:7]}.{sender_gln[7:12]}.0"},
                    "ilmd": {
                        "lotNumber": val["batch_lot"],
                        "itemExpirationDate": val["expiry_check"]["iso_date"] if val["expiry_check"] else None,
                    },
                }
            ]
        },
    }
    if receiver_gln:
        event["epcisBody"]["eventList"][0]["destinationList"] = [
            {"type": "owning_party", "destination": f"urn:epc:id:sgln:{receiver_gln[:7]}.{receiver_gln[7:12]}.0"}
        ]
    return event


def validate_egypt_nafeza_acid(
    acid_number: str,
    importer_tax_id: str,
    exporter_country_iso2: str = "CN",
    exporter_reg_number: str = "EXP-998877",
) -> dict[str, Any]:
    """Validate Egypt Customs Nafeza 19-digit ACID, 9-digit Egyptian Importer Tax ID,
    and generate mandatory IATA Air Waybill / Sea CargoX OCI lines."""
    clean_acid = re.sub(r"[\s\-]", "", (acid_number or "").strip())
    clean_tax = re.sub(r"[\s\-]", "", (importer_tax_id or "").strip())
    cc = (exporter_country_iso2 or "").strip().upper()
    exp_reg = re.sub(r"[^A-Za-z0-9\-]", "", (exporter_reg_number or "").strip())

    errors: list[str] = []
    if not re.fullmatch(r"\d{19}", clean_acid):
        errors.append("Egypt Nafeza ACID number must contain exactly 19 numeric digits.")
    if not re.fullmatch(r"\d{9}", clean_tax):
        errors.append("Egyptian Importer Tax Registration Number must contain exactly 9 numeric digits (NNN-NNN-NNN).")
    if not re.fullmatch(r"[A-Z]{2}", cc) or cc == "EG":
        errors.append("Foreign Exporter Country must be a valid non-EG 2-letter ISO 3166-1 alpha-2 code.")
    if len(exp_reg) < 3:
        errors.append("Foreign Exporter Registration ID on CargoX must be at least 3 alphanumeric characters.")

    iata_oci_lines = [
        f"OCI/EG/IMP/M/{clean_acid}",
        f"OCI/EG/CNE/T/{clean_tax}",
        f"OCI/{cc}/SHP/T/{exp_reg}",
    ]
    return {
        "valid": len(errors) == 0,
        "acid_19": clean_acid,
        "importer_tax_id_formatted": f"{clean_tax[:3]}-{clean_tax[3:6]}-{clean_tax[6:]}" if len(clean_tax) == 9 else clean_tax,
        "exporter_country": cc,
        "iata_awb_oci_segment": "\n".join(iata_oci_lines),
        "cargox_envelope_metadata": {
            "acid": clean_acid,
            "importer_vat": clean_tax,
            "exporter_country": cc,
            "exporter_id": exp_reg,
        },
        "errors": errors,
    }
