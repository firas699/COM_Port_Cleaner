import json
import unittest

from com_cleaner.ports import ComPort, parse_pnp_json


def no_registry(_instance_id):
    return None


class ParsePnpJsonTest(unittest.TestCase):
    def test_empty_output(self):
        self.assertEqual(parse_pnp_json("", no_registry), [])
        self.assertEqual(parse_pnp_json("[]", no_registry), [])

    def test_single_object_is_accepted(self):
        text = json.dumps({"InstanceId": "USB\\X", "FriendlyName": "Adapter (COM7)",
                           "Present": False, "Status": "Unknown", "Manufacturer": "FTDI"})
        [port] = parse_pnp_json(text, no_registry)
        self.assertEqual(port.port_name, "COM7")
        self.assertEqual(port.number, 7)
        self.assertTrue(port.is_ghost)

    def test_registry_name_wins_and_sorting(self):
        text = json.dumps([
            {"InstanceId": "B", "FriendlyName": "Zwei (COM12)", "Present": True},
            {"InstanceId": "A", "FriendlyName": "Eins (COM99)", "Present": False},
            {"InstanceId": "C", "FriendlyName": "Ohne Nummer", "Present": True},
        ])
        lookup = {"A": "COM3"}.get
        result = parse_pnp_json(text, lookup)
        self.assertEqual([p.port_name for p in result], ["COM3", "COM12", None])
        self.assertIsNone(result[2].number)

    def test_missing_fields(self):
        text = json.dumps([{"InstanceId": "X", "FriendlyName": None, "Present": None,
                            "Status": None, "Manufacturer": None}])
        [port] = parse_pnp_json(text, no_registry)
        self.assertEqual(port.name, "X")
        self.assertTrue(port.is_ghost)
        self.assertEqual(port.manufacturer, "")


class ComPortTest(unittest.TestCase):
    def test_number_non_com(self):
        port = ComPort("id", "LPT", "LPT1", True, "OK", "")
        self.assertIsNone(port.number)


if __name__ == "__main__":
    unittest.main()
