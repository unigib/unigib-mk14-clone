#!/usr/bin/env python3
"""Convert supported parts of a KiCad netlist to a SimulIDE 1.x draft."""

import argparse
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

TOKEN = re.compile(r'\s*(?:(\()|(\))|"((?:\\.|[^"\\])*)"|([^\s()]+))')


def parse_sexpr(text):
    root = []
    stack = [root]
    position = 0
    while position < len(text):
        match = TOKEN.match(text, position)
        if not match:
            if text[position:].strip():
                raise ValueError(f"Invalid netlist syntax at character {position}")
            break
        position = match.end()
        opening, closing, quoted, atom = match.groups()
        if opening:
            child = []
            stack[-1].append(child)
            stack.append(child)
        elif closing:
            if len(stack) == 1:
                raise ValueError("Unexpected closing parenthesis")
            stack.pop()
        elif quoted is not None:
            stack[-1].append(re.sub(r'\\(["\\])', r'\1', quoted))
        else:
            stack[-1].append(atom)
    if len(stack) != 1 or len(root) != 1 or root[0][0] != "export":
        raise ValueError("Expected one complete KiCad export")
    return root[0]


def children(expression, name):
    return [entry for entry in expression[1:] if isinstance(entry, list) and entry and entry[0] == name]


def field(expression, name):
    matches = children(expression, name)
    if len(matches) != 1 or len(matches[0]) < 2:
        raise ValueError(f"Expected {name} in {expression[0]}")
    return matches[0][1]


def read_netlist(text):
    root = parse_sexpr(text)
    components_section = children(root, "components")
    nets_section = children(root, "nets")
    if len(components_section) != 1 or len(nets_section) != 1:
        raise ValueError("Netlist must contain components and nets")
    components = {}
    for comp in children(components_section[0], "comp"):
        ref = field(comp, "ref")
        if ref in components:
            raise ValueError(f"Duplicate component: {ref}")
        source = children(comp, "libsource")
        if len(source) != 1:
            raise ValueError(f"Missing library source for {ref}")
        components[ref] = (field(comp, "value"), field(source[0], "part"))
    nets = []
    for net in children(nets_section[0], "net"):
        name, code = field(net, "name"), field(net, "code")
        nodes = [(field(node, "ref"), field(node, "pin"))
                 for node in children(net, "node")]
        nets.append((code, name, nodes))
    if not components or not nets:
        raise ValueError("Netlist contains no components or nets")
    return components, nets


def format_value(value, kind):
    value = value.strip().replace("µ", "u").replace("μ", "u")
    if kind == "Resistor":
        match = re.fullmatch(r"(\d+)([rRkKmM])(\d*)", value)
        if match:
            whole, unit, fraction = match.groups()
            number = whole + ("." + fraction if fraction else "")
            return number + {"r": " Ω", "k": " kΩ", "m": " MΩ"}[unit.lower()]
        if re.fullmatch(r"\d+(?:\.\d+)?", value):
            return value + " Ω"
    else:
        match = re.fullmatch(r"(\d+)([pnum])(\d+)", value, re.I)
        if match:
            return f"{match[1]}.{match[3]} {match[2].lower()}F"
        match = re.fullmatch(r"(\d+(?:\.\d+)?)([pnum]?)(?:F)?", value, re.I)
        if match:
            return f"{match[1]} {match[2].lower()}F"
    raise ValueError(f"Unsupported {kind} value: {value}")


def model_for(value, part):
    if part == "R-EU_0204_7":
        return "Resistor", {"Resistance": format_value(value, "Resistor")}, {"1": ("lPin", -16, 0), "2": ("rPin", 16, 0)}
    if part in {"22PF-PTH-2.54MM-200V-5%", "CNP-C035-055X025",
                "0.1UF-KIT-EZ-50V-20%", "CP-TT025-070", "CP-TT025-050"}:
        pins = {"1": ("lPin", -16, 0), "2": ("rPin", 16, 0),
                "+": ("lPin", -16, 0), "-": ("rPin", 16, 0)}
        return "Capacitor", {"Capacitance": format_value(value, "Capacitor")}, pins
    if part == "BC547":
        return "BJT", {"PNP": "false", "Gain": "100"}, {
            "1": ("emiter", 8, 16), "2": ("base", -16, 0), "3": ("collector", 8, -16)}
    if part == "DIODE-1N4148":
        return "Diode", {}, {"A": ("lPin", -16, 0), "C": ("rPin", 16, 0)}
    if part == "LED5MM":
        return "Led", {"Color": "Red", "Grounded": "false"}, {
            "A": ("lPin", -16, 0), "C": ("rPin", 16, 0)}
    if part == "10-XX":
        return "Push", {"Norm_Close": "false", "Poles": "1"}, {
            "1": ("pinP0", -16, 0), "2": ("pinP0", -16, 0),
            "3": ("switch0pinN", 16, 0), "4": ("switch0pinN", 16, 0)}
    if part == "PIC16F877P":
        pins = {"1": ("MCLR", -8, 8)}
        for i in range(6):
            pins[str(2 + i)] = (f"PORTA{i}", -8, 16 + 8 * i)
        for i in range(3):
            pins[str(8 + i)] = (f"PORTE{i}", -8, 64 + 8 * i)
        for i in range(4):
            pins[str(15 + i)] = (f"PORTC{i}", -8, 120 + 8 * i)
            pins[str(23 + i)] = (f"PORTC{i + 4}", 56, 144 - 8 * i)
        for i in range(2):
            pins[str(19 + i)] = (f"PORTD{i}", -8, 152 + 8 * i)
            pins[str(21 + i)] = (f"PORTD{i + 2}", 56, 160 - 8 * i)
        for i in range(4):
            pins[str(27 + i)] = (f"PORTD{i + 4}", 56, 112 - 8 * i)
        for i in range(8):
            pins[str(33 + i)] = (f"PORTB{i}", 56, 64 - 8 * i)
        return "MCU", {"Frequency": "20 MHz", "Rst_enabled": "true"}, pins
    return None


def common_item(circuit, kind, uid, ref, x, y, properties):
    attrs = {"itemtype": kind, "CircId": uid, "mainComp": "false",
             "Show_id": "true", "Show_Val": "true", "Pos": f"{x},{y}",
             "rotation": "0", "hflip": "1", "vflip": "1", "label": ref,
             "idLabPos": "-16,-24", "labelrot": "0",
             "valLabPos": "-16,20", "valLabRot": "0"}
    ET.SubElement(circuit, "item", {**attrs, **properties})


def convert(text, firmware):
    components, nets = read_netlist(text)
    circuit = ET.Element("circuit", {"version": "1.1.0-SR1", "rev": "2005",
        "stepSize": "1000000", "stepsPS": "1000000", "NLsteps": "100000",
        "reaStep": "1000000", "animate": "0"})
    converted = {}
    warnings = []
    connected = {}
    parents = {code: code for code, _, _ in nets}

    def representative(code):
        while parents[code] != code:
            code = parents[code]
        return code

    for code, name, nodes in nets:
        if name.startswith("unconnected-") or len(nodes) < 2:
            continue
        for ref, pin in nodes:
            if (ref, pin) in connected:
                raise ValueError(f"{ref} pin {pin} appears on multiple nets")
            connected[ref, pin] = (code, name)

    # The imported 10-XX symbol ties pins 1/2 and 3/4 together internally.
    for ref, (_, part) in components.items():
        if part != "10-XX":
            continue
        for first, second in (("1", "2"), ("3", "4")):
            if (ref, first) in connected and (ref, second) in connected:
                a = representative(connected[ref, first][0])
                b = representative(connected[ref, second][0])
                if a != b:
                    parents[b] = a
                    warnings.append(
                        f"{ref}: joined {connected[ref, first][1]} and "
                        f"{connected[ref, second][1]} through switch terminal {first}/{second}"
                    )

    for index, (ref, (value, part)) in enumerate(components.items(), 1):
        try:
            model = model_for(value, part)
        except ValueError as exc:
            warnings.append(f"{ref}: {exc}")
            continue
        if model is None:
            warnings.append(f"{ref}: unsupported {part} ({value})")
            continue
        kind, props, pins = model
        x, y = (index % 5) * 280, (index // 5) * 240
        uid = f'{"p16F877" if kind == "MCU" else kind}-{index}'
        if kind == "MCU":
            props.update({"Program": str(firmware), "Auto_Load": "true"})
        common_item(circuit, kind, uid, ref, x, y, props)
        converted[ref] = (uid, x, y, pins)

    connector_count = 0
    missing = []
    used = {}
    for code, name, nodes in nets:
        if name.startswith("unconnected-") or len(nodes) < 2:
            continue
        if name == "GND":
            common_item(circuit, "Ground", "Ground-1", "GND", -160, 0, {})
            common_item(circuit, "Tunnel", "Tunnel-GND", "", -128, -16,
                        {"Name": f"KICAD_NET_{representative(code)}", "IsBus": "false"})
            ET.SubElement(circuit, "item", {"itemtype": "Connector",
                "uid": "Connector-GND", "startpinid": "Ground-1-Gnd",
                "endpinid": "Tunnel-GND-pin", "pointList": "-160,-16,-128,-16"})
        for ref, pin in nodes:
            comp = converted.get(ref)
            if not comp or pin not in comp[3]:
                missing.append(f"{name}: {ref} pin {pin}")
                continue
            uid, x, y, pins = comp
            pin_name, dx, dy = pins[pin]
            endpoint = f"{uid}-{pin_name}"
            net_code = representative(code)
            if endpoint in used:
                if used[endpoint] != net_code:
                    raise ValueError(f"{ref}: mapped pin {pin_name} belongs to different nets")
                continue
            used[endpoint] = net_code
            px, py = x + dx, y + dy
            tx = px - 32 if dx < 0 else px + 32
            connector_count += 1
            tunnel = f"Tunnel-{connector_count}"
            common_item(circuit, "Tunnel", tunnel, "", tx, py,
                        {"Name": f"KICAD_NET_{net_code}", "IsBus": "false"})
            ET.SubElement(circuit, "item", {"itemtype": "Connector",
                "uid": f"Connector-{connector_count}", "startpinid": endpoint,
                "endpinid": f"{tunnel}-pin", "pointList": f"{px},{py},{tx},{py}"})

    if not connector_count:
        raise ValueError("No connections could be mapped; refusing to write output")
    return circuit, warnings, missing, connector_count


def serialize_circuit(circuit):
    # SimulIDE's circuit loader recognizes item tags only at the start of a line.
    ET.indent(circuit, space="")
    return ET.tostring(circuit, encoding="unicode") + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    base = Path(__file__).resolve().parent
    parser.add_argument("netlist", nargs="?", type=Path, default=base / "unigib-mk14-clone.net")
    parser.add_argument("-o", "--output", type=Path, default=base / "unigib-mk14-clone-wired.sim1")
    parser.add_argument("-f", "--firmware", type=Path,
                        default=base.parent / "firmware" / "PIC14_280723" / "PIC14_280723.HEX")
    args = parser.parse_args()
    try:
        if not args.firmware.is_file():
            raise ValueError(f"Firmware not found: {args.firmware}")
        circuit, warnings, missing, count = convert(args.netlist.read_text(encoding="utf-8"), args.firmware.resolve())
        with args.output.open("x", encoding="utf-8", newline="\n") as output:
            output.write(serialize_circuit(circuit))
    except (OSError, ValueError) as exc:
        print(f"Conversion failed: {exc}", file=sys.stderr)
        return 1
    print(f"Created {args.output} with {count} connections.")
    print("WARNING: Draft only; not a validated or complete simulation.")
    for warning in warnings:
        print(f"Conversion note: {warning}")
    for warning in missing:
        print(f"Unmapped connection: {warning}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
