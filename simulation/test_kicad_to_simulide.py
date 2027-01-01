import unittest
from pathlib import Path

from kicad_to_simulide import convert, format_value, read_netlist, serialize_circuit


NETLIST = r'''
(export (version "E")
 (components
  (comp (ref "R1") (value "4k7") (libsource (lib "x") (part "R-EU_0204_7")))
  (comp (ref "C17") (value "10-XX") (libsource (lib "x") (part "10-XX")))
  (comp (ref "Q1") (value "BC547") (libsource (lib "x") (part "BC547")))
  (comp (ref "U1") (value "PIC16F877P") (libsource (lib "x") (part "PIC16F877P")))
  (comp (ref "LED1") (value "display") (libsource (lib "x") (part "5082-7441"))))
 (nets
  (net (code "1") (name "GND") (node (ref "Q1") (pin "1")) (node (ref "R1") (pin "1")))
  (net (code "2") (name "signal") (node (ref "U1") (pin "33")) (node (ref "R1") (pin "2")) (node (ref "LED1") (pin "6")))
  (net (code "3") (name "switch") (node (ref "C17") (pin "2")) (node (ref "Q1") (pin "2")))
  (net (code "4") (name "unused") (node (ref "C17") (pin "1")))
  (net (code "5") (name "unused2") (node (ref "C17") (pin "4")))))
'''


class ConverterTests(unittest.TestCase):
    def test_connectivity_and_unsupported_pins(self):
        components, nets = read_netlist(NETLIST)
        self.assertEqual(len(components), 5)
        self.assertEqual(len(nets), 5)
        circuit, warnings, missing, count = convert(NETLIST, Path("firmware.hex"))
        items = circuit.findall("item")
        self.assertEqual(count, 6)
        self.assertTrue(any("LED1" in warning for warning in warnings))
        self.assertTrue(any("LED1 pin 6" in warning for warning in missing))
        self.assertTrue(any(item.get("itemtype") == "Push" and item.get("label") == "C17" for item in items))
        connectors = [item for item in items if item.get("itemtype") == "Connector"]
        pins = {item.get("startpinid"): item.get("endpinid") for item in connectors}
        self.assertIn("p16F877-4-PORTB0", pins)
        self.assertIn("BJT-3-emiter", pins)
        self.assertIn("Ground-1-Gnd", pins)
        tunnel_names = {item.get("CircId"): item.get("Name") for item in items if item.get("itemtype") == "Tunnel"}
        self.assertEqual(tunnel_names[pins["p16F877-4-PORTB0"].removesuffix("-pin")], "KICAD_NET_2")
        self.assertEqual(tunnel_names[pins["Resistor-1-rPin"].removesuffix("-pin")], "KICAD_NET_2")
        self.assertEqual(len(pins), len(connectors))

    def test_rejects_empty_or_invalid_netlists(self):
        for text in ("", "(export (components) (nets))", "(export (nets)"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                read_netlist(text)

    def test_items_start_at_column_zero_for_simulide_loader(self):
        circuit, _, _, _ = convert(NETLIST, Path("firmware.hex"))
        lines = serialize_circuit(circuit).splitlines()
        item_lines = [line for line in lines if "<item " in line]
        self.assertTrue(item_lines)
        self.assertTrue(all(line.startswith("<item ") for line in item_lines))

    def test_switch_common_pins_merge_nets(self):
        source = NETLIST.replace(
            '(net (code "3") (name "switch") (node (ref "C17") (pin "2")) (node (ref "Q1") (pin "2")))',
            '(net (code "3") (name "switch") (node (ref "C17") (pin "3")) (node (ref "Q1") (pin "2")))',
        ).replace(
            '(net (code "5") (name "unused2") (node (ref "C17") (pin "4")))',
            '(net (code "5") (name "other") (node (ref "C17") (pin "4")) (node (ref "Q1") (pin "3")))',
        )
        circuit, _, _, _ = convert(source, Path("firmware.hex"))
        items = circuit.findall("item")
        tunnels = {item.get("CircId"): item.get("Name") for item in items if item.get("itemtype") == "Tunnel"}
        pins = {item.get("startpinid"): item.get("endpinid").removesuffix("-pin")
                for item in items if item.get("itemtype") == "Connector"}
        self.assertEqual(tunnels[pins["BJT-3-base"]], tunnels[pins["BJT-3-collector"]])
        self.assertEqual(tunnels[pins["Push-2-switch0pinN"]], tunnels[pins["BJT-3-base"]])

    def test_engineering_values(self):
        self.assertEqual(format_value("4k7", "Resistor"), "4.7 kΩ")
        self.assertEqual(format_value("4n7", "Capacitor"), "4.7 nF")
        with self.assertRaises(ValueError):
            format_value("10-XX", "Capacitor")


if __name__ == "__main__":
    unittest.main()
