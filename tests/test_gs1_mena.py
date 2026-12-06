import unittest
from nbrain_gs1_mena import (
    build_epcis2_pharma_event,
    gs1_mod10_check_digit,
    parse_gs1_datamatrix,
    validate_egypt_nafeza_acid,
    validate_mena_pharma_pack,
    verify_gs1_identifier,
)


class TestGs1PharmaMena(unittest.TestCase):
    def test_saudi_sfda_gtin14_and_fnc1_stream(self):
        body13 = "0628100000123"
        cd = gs1_mod10_check_digit(body13)
        gtin14 = f"{body13}{cd}"
        self.assertTrue(verify_gs1_identifier(gtin14)["valid"])
        self.assertIn("Saudi Arabia", verify_gs1_identifier(gtin14)["mena_origin"])

        # Raw FNC1 stream with ]d2 symbology identifier, variable AI (10) terminated by GS (\x1d), and DD=00 end-of-month rule
        raw = f"]d201{gtin14}1728020010LOT2026A21SN9988776655"
        res = validate_mena_pharma_pack(raw, regime="SFDA_RSD", reference_date="2026-12-06")
        self.assertTrue(res["valid"], res["errors"])
        self.assertEqual(res["expiry_check"]["iso_date"], "2028-02-29")  # 2028 is a leap year!
        self.assertEqual(res["batch_lot"], "LOT2026A")
        self.assertEqual(res["serial_number"], "SN9988776655")

        epcis = build_epcis2_pharma_event(raw, action_type="DISPENSE")
        self.assertEqual(epcis["schemaVersion"], "2.0")
        self.assertIn("urn:epc:id:sgtin:", epcis["epcisBody"]["eventList"][0]["epcList"][0])

    def test_expired_pack_blocked(self):
        body13 = "0629100000456"
        gtin14 = f"{body13}{gs1_mod10_check_digit(body13)}"
        hri = f"(01){gtin14}(17)250131(10)B1(21)SER1"
        res = validate_mena_pharma_pack(hri, regime="UAE_TATMEEN", reference_date="2026-12-06")
        self.assertFalse(res["valid"])
        self.assertTrue(res["is_expired"])

    def test_egypt_nafeza_acid_and_iata_oci(self):
        ok = validate_egypt_nafeza_acid("2026120600123456789", "100-200-300", "DE", "HRB8811")
        self.assertTrue(ok["valid"], ok["errors"])
        self.assertIn("OCI/EG/IMP/M/2026120600123456789", ok["iata_awb_oci_segment"])
        bad = validate_egypt_nafeza_acid("12345", "100200300", "EG", "X")
        self.assertFalse(bad["valid"])


if __name__ == "__main__":
    unittest.main()
