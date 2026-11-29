#!/usr/bin/env python3
"""Control captured Mancer Lead C1 lighting profiles over Linux hidraw."""

import argparse
import fcntl
import glob
import os
import sys
import time
from pathlib import Path

VID, PID = 0x04D9, 0xA09E


def _ioc(dir_bits, magic, nr, size):
    return (dir_bits << 30) | (size << 16) | (ord(magic) << 8) | nr


def HIDIOCSFEATURE(length):
    return _ioc(3, "H", 0x06, length)


def HIDIOCGFEATURE(length):
    return _ioc(3, "H", 0x07, length)


# Exact reports captured from the Mancer configurator's SetHIDFeature calls.
# The vendor wrapper forwards these buffers directly to HidD_SetFeature.
REPORT_PREFIX = bytes.fromhex("01 aa cc ee dd 00 01 03")
REPORT_START = bytes.fromhex("01 aa cc ee dd 02 00 00")
PROFILE_INIT = bytes.fromhex(
    "00 00 03 05 f0 81 f0" + " 00" * 58
)
PROFILE_MARKER_4 = bytes.fromhex("01 aa cc ee dd 04 00 00")
PROFILE_MARKER_5 = bytes.fromhex("01 aa cc ee dd 05 00 00")
PROFILE_BLOCK_4 = bytes.fromhex(
    "00 d0 02 0a 0a 19 19 06 02 fa 03 00 00 00 3c 09 "
    "09 0a e2 19 19 01 1e 0f 01 08 10 18 30 60 7e 7e 7c f0 "
    "00 f1 00 f2 00 14 00 f4 00 05 03 0a 03 00 04 03 03 04 "
    "03 00 00 00 00 00 00 00 00 e8 00 e9 00"
)
PROFILE_BLOCK_5 = bytes.fromhex(
    "00 ff 00 00 00 ff 00 00 00 ff ff ff 00 ff 00 ff 00 ff "
    "ff ff 80 00 ff ff ff ff 00 00 00 00 ff 00 ff 00 ff ff "
    "00 ff 00 ff 00 ff ff ff ff ff ff 80 00 06 e0 19 e0 1b "
    "e0 07 e3 08 e3 09 e3 3d e2 00 00"
)

# EvoFox Wave and Neon use different selectors from the Mancer profiles.
# These hybrids keep the Mancer button map (block 5) unchanged.
WAVE_PREFIX = bytes.fromhex("01 aa 04 fd 06 00 01 03")
NEON_PREFIX = bytes.fromhex("01 aa 05 fd 06 00 01 03")
WAVE_PROFILE_BLOCK_4 = bytes.fromhex(
    "00 d0 02 0a 0a 19 19 07 02 fa 03 02 03 02 3c 09 09 0a "
    "e2 19 19 01 1e e0 01 09 12 24 37 4a 4a 91 8c f0 00 f1 00 "
    "f2 00 f4 00 f3 00 05 03 09 03 09 03 03 03 04 03 00 00 00 "
    "00 00 00 00 00 e8 00 e9 00"
)

# Values observed in the official app's 64-byte profile block 4, at offsets
# 10..12 (the ioctl buffer includes its leading zero byte).
EFFECT_FIELDS = {
    "off": (0x00, 0x00, 0x00),
    "standard": (0x01, 0xFF, 0x02),
    "breathing-dpi": (0x02, 0x01, 0x02),
    "cycle-breathing": (0x02, 0x01, 0x03),
    "neon": (0x03, 0x10, 0x00),
}


def find_mouse_hidraw():
    nodes = {}
    for path in sorted(glob.glob("/dev/hidraw*")):
        name = os.path.basename(path)
        uevent = Path(f"/sys/class/hidraw/{name}/device/uevent")
        if not uevent.exists():
            continue
        data = uevent.read_text(errors="ignore").upper()
        if f"0000{VID:04X}:0000{PID:04X}" not in data:
            continue
        if "/INPUT0" in data:
            nodes["profile"] = path
        elif "/INPUT1" in data:
            nodes["control"] = path
    return nodes


def parse_report_descriptor(data):
    state = {"size": 0, "count": 0, "id": 0, "page": None}
    reports = {}
    pos = 0
    while pos < len(data):
        prefix = data[pos]
        pos += 1
        if prefix == 0xFE:
            if pos + 2 > len(data):
                raise ValueError("descritor truncado em long item")
            length = data[pos]
            pos += 2 + length
            if pos > len(data):
                raise ValueError("payload de long item truncado")
            continue
        size = (0, 1, 2, 4)[prefix & 3]
        kind, tag = (prefix >> 2) & 3, (prefix >> 4) & 15
        if pos + size > len(data):
            raise ValueError("descritor HID truncado")
        value = int.from_bytes(data[pos:pos + size], "little") if size else 0
        pos += size
        if kind == 1:
            if tag == 0:
                state["page"] = value
            elif tag == 7:
                state["size"] = value
            elif tag == 8:
                state["id"] = value
            elif tag == 9:
                state["count"] = value
        elif kind == 0 and tag in (8, 9, 11):
            report_kind = {8: "Input", 9: "Output", 11: "Feature"}[tag]
            key = (report_kind, state["id"])
            entry = reports.setdefault(key, {"bits": 0, "pages": set()})
            entry["bits"] += state["size"] * state["count"]
            if state["page"] is not None:
                entry["pages"].add(state["page"])
    return reports


def cmd_describe(nodes):
    for label, path in sorted(nodes.items()):
        desc = Path(f"/sys/class/hidraw/{os.path.basename(path)}/device/report_descriptor")
        print(f"\n=== {label}: {path} ===")
        try:
            reports = parse_report_descriptor(desc.read_bytes())
        except (OSError, ValueError) as exc:
            print(f"descritor indisponível: {exc}")
            continue
        for (kind, report_id), info in sorted(reports.items()):
            payload = (info["bits"] + 7) // 8
            pages = ",".join(f"0x{page:04X}" for page in sorted(info["pages"]))
            print(f"{kind}: ID=0x{report_id:02X}, payload={payload} B, ioctl={payload + 1} B, Usage Page={pages}")


def cmd_probe(nodes):
    print(f"Dispositivos 04d9:a09e: {nodes}")
    path = nodes.get("control")
    if path:
        fd = os.open(path, os.O_RDWR | os.O_NONBLOCK)
        try:
            for marker in (0x04, 0x05):
                buf = bytearray([1, 0xAA, 0xCC, 0xEE, 0xDD, marker, 0, 0])
                try:
                    ret = fcntl.ioctl(fd, HIDIOCGFEATURE(len(buf)), buf, True)
                    print(f"GET marker=0x{marker:02X} ret={ret} data={buf.hex(' ')}")
                except OSError as exc:
                    print(f"GET marker=0x{marker:02X} erro={exc}")
        finally:
            os.close(fd)


def _set_feature(fd, report):
    buf = bytearray(report)
    ret = fcntl.ioctl(fd, HIDIOCSFEATURE(len(buf)), buf, True)
    if ret != len(buf):
        raise OSError(f"ioctl retornou {ret}, esperado {len(buf)}")
    print(f"SET len={ret}: {buf.hex(' ')}")
    time.sleep(0.015)


def apply_effect(nodes, effect):
    control = nodes.get("control")
    profile = nodes.get("profile")
    if not control or not profile:
        raise RuntimeError("interfaces HID de controle/perfil não foram encontradas")

    fd_control = os.open(control, os.O_RDWR | os.O_NONBLOCK)
    fd_profile = os.open(profile, os.O_RDWR | os.O_NONBLOCK)
    try:
        if effect in ("wave", "neon"):
            prefix = WAVE_PREFIX if effect == "wave" else NEON_PREFIX
            block4 = bytearray(
                WAVE_PROFILE_BLOCK_4 if effect == "wave" else PROFILE_BLOCK_4
            )
            if effect == "neon":
                block4[11:14] = bytes(EFFECT_FIELDS["neon"])

            _set_feature(fd_control, prefix)
            _set_feature(fd_control, bytes.fromhex("01 aa 00 00 00 04 00 00"))
            _set_feature(fd_profile, block4)
            _set_feature(fd_control, bytes.fromhex("01 aa 00 00 00 05 00 00"))
            _set_feature(fd_profile, PROFILE_BLOCK_5)
            return

        block4 = bytearray(PROFILE_BLOCK_4)
        block4[11:14] = bytes(EFFECT_FIELDS[effect])
        _set_feature(fd_control, REPORT_PREFIX)
        _set_feature(fd_control, REPORT_START)
        _set_feature(fd_profile, PROFILE_INIT)
        _set_feature(fd_control, PROFILE_MARKER_4)
        _set_feature(fd_profile, block4)
        _set_feature(fd_control, PROFILE_MARKER_5)
        _set_feature(fd_profile, PROFILE_BLOCK_5)
    finally:
        os.close(fd_profile)
        os.close(fd_control)


def main():
    parser = argparse.ArgumentParser(description="Controlador de iluminação do Mancer Lead C1 (04d9:a09e)")
    parser.add_argument("--describe", action="store_true", help="Mostra os relatórios HID disponíveis")
    parser.add_argument("--probe", action="store_true", help="Tenta as consultas GET observadas no app oficial")
    parser.add_argument(
        "--effect",
        choices=(*EFFECT_FIELDS, "wave"),
        help="Aplica modo Mancer ou perfil Wave/Neon do EvoFox, confirmado no mouse",
    )
    args = parser.parse_args()
    if not (args.describe or args.probe or args.effect):
        parser.error("informe --describe, --probe ou --effect")

    nodes = find_mouse_hidraw()
    if not nodes:
        print("ERRO: mouse 04d9:a09e não encontrado", file=sys.stderr)
        return 1
    if args.describe:
        cmd_describe(nodes)
    if args.probe:
        cmd_probe(nodes)
    if args.effect:
        try:
            apply_effect(nodes, args.effect)
        except (OSError, RuntimeError) as exc:
            print(f"ERRO ao aplicar {args.effect}: {exc}", file=sys.stderr)
            return 2
        print(f"Modo '{args.effect}' enviado usando a sequência capturada do configurador correspondente.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
