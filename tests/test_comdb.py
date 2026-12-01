import unittest

from com_cleaner import comdb


class ReservedNumbersTest(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(comdb.reserved_numbers(bytes(32)), set())

    def test_bit_positions(self):
        # Byte 0: Bit 0 = COM1, Bit 2 = COM3; Byte 1: Bit 3 = COM12
        db = bytes([0b0000_0101, 0b0000_1000]) + bytes(30)
        self.assertEqual(comdb.reserved_numbers(db), {1, 3, 12})

    def test_last_bit(self):
        db = bytes(31) + bytes([0b1000_0000])
        self.assertEqual(comdb.reserved_numbers(db), {256})


class BuildComdbTest(unittest.TestCase):
    def test_roundtrip(self):
        numbers = {1, 3, 6, 9, 14, 16, 200}
        self.assertEqual(comdb.reserved_numbers(comdb.build_comdb(numbers)), numbers)

    def test_minimum_length(self):
        self.assertEqual(comdb.build_comdb([]), bytes(32))
        self.assertEqual(len(comdb.build_comdb([1], length=4)), 32)

    def test_keeps_longer_length(self):
        self.assertEqual(len(comdb.build_comdb([1], length=64)), 64)

    def test_grows_for_high_numbers(self):
        db = comdb.build_comdb([300])
        self.assertEqual(len(db), 38)
        self.assertEqual(comdb.reserved_numbers(db), {300})

    def test_ignores_invalid(self):
        self.assertEqual(comdb.reserved_numbers(comdb.build_comdb([0, -3, 2])), {2})


class RegFileTest(unittest.TestCase):
    def test_format(self):
        text = comdb.to_reg_file(bytes([0x05, 0xFF]))
        self.assertTrue(text.startswith("Windows Registry Editor Version 5.00\r\n"))
        self.assertIn("[HKEY_LOCAL_MACHINE\\SYSTEM\\CurrentControlSet\\Control\\COM Name Arbiter]", text)
        self.assertIn('"ComDB"=hex:05,ff', text)

    def test_backup_file_bytes(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            path = comdb.backup_comdb(bytes([0x05]) + bytes(31), Path(tmp))
            raw = path.read_bytes()
        self.assertTrue(raw.startswith(b"\xff\xfe"))  # UTF-16-LE-BOM für regedit
        text = raw.decode("utf-16")
        self.assertNotIn("\r\r\n", text)
        self.assertEqual(text.splitlines()[3][:17], '"ComDB"=hex:05,00')

    def test_format_numbers(self):
        self.assertEqual(comdb.format_numbers([12, 3]), "COM3, COM12")
        self.assertEqual(comdb.format_numbers([]), "–")


if __name__ == "__main__":
    unittest.main()
