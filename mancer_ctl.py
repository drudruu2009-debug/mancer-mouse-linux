#!/usr/bin/env python3
"""
Linux RGB / DPI / Polling Controller & Protocol Analyzer for Holtek / E-Signal 04d9:a09e Gaming Mouse
Supports:
  1. Read-only Feature Report probing & automatic cipher verification on hidraw0 (64B) & hidraw1 (RID 0x01, 7B)
  2. Holtek EncodeSecrecy_V11 7-byte cipher ("oNgtEng" nibble-swapped) on Interface 1 Feature Report 0x01
  3. E-Signal 8-byte cipher key auto-extraction fallback
  4. Full RGB Color (#RRGGBB), Brightness, Breathing/Steady Effects, and DPI stage control!
"""
import argparse
import fcntl
import glob
import json
import os
import sys
import time
import re
from pathlib import Path

VID, PID = 0x04D9, 0xA09E

# Holtek EncodeSecrecy_V11 ("oNgtEng" nibble-swapped)
KEY_V11 = [0xF6, 0xE4, 0x76, 0x47, 0x54, 0xE6, 0x76]

# E-Signal V2 8-byte cipher constants (fallback inspection)
ADD_V2 = [0x25, -0x0A, -0x1C, 0x76, 0x47, 0x54, -0x1A, 0x76]


def _ioc(dir_bits, magic, nr, size):
    return (dir_bits << 30) | (size << 16) | (ord(magic) << 8) | nr

def HIDIOCSFEATURE(length): return _ioc(3, 'H', 0x06, length)
def HIDIOCGFEATURE(length): return _ioc(3, 'H', 0x07, length)
def HIDIOCGINPUT(length):   return _ioc(3, 'H', 0x0A, length)
def HIDIOCSOUTPUT(length):  return _ioc(3, 'H', 0x0B, length)


def scramble_v11(plain7: bytes) -> bytes:
    assert len(plain7) == 7
    b = [(plain7[i] + KEY_V11[i]) & 0xFF for i in range(7)]
    first = b[0]
    for i in range(6):
        b[i] = ((b[i + 1] >> 5) | ((b[i] << 3) & 0xFF)) & 0xFF
    b[6] = (((b[6] << 3) & 0xFF) | (first >> 5)) & 0xFF
    b[0], b[3] = b[3], b[0]
    b[2], b[6] = b[6], b[2]
    b[4], b[5] = b[5], b[4]
    return bytes(b)


def unscramble_v11(cipher7: bytes) -> bytes:
    assert len(cipher7) == 7
    b = list(cipher7)
    b[4], b[5] = b[5], b[4]
    b[2], b[6] = b[6], b[2]
    b[0], b[3] = b[3], b[0]
    r = [0] * 7
    for i in range(7):
        r[i] |= (b[i] >> 3) & 0xFF
        r[(i + 1) % 7] |= ((b[i] << 5) & 0xFF)
    return bytes((r[i] - KEY_V11[i]) & 0xFF for i in range(7))


def descramble_v2_q(cipher8: bytes) -> bytes:
    v = bytes((cipher8[i] - ADD_V2[i]) & 0xFF for i in range(8))
    x = int.from_bytes(v, "big")
    return (((x >> 3) | (x << 61)) & ((1 << 64) - 1)).to_bytes(8, "big")


def self_test():
    cases = [
        (bytes([0x03, 0x01, 0, 0, 0, 0, 0]), bytes([0x3A, 0x2B, 0xB7, 0xCF, 0x33, 0xA7, 0xB2])),
        (bytes([0x02, 0x01, 0, 0, 0, 0, 0]), bytes([0x3A, 0x2B, 0xB7, 0xC7, 0x33, 0xA7, 0xB2])),
        (bytes([0x04, 0x01, 0x40, 0, 0, 0, 0]), bytes([0x3A, 0x2D, 0xB7, 0xD7, 0x33, 0xA7, 0xB2])),
        (bytes([0x05, 0x01, 0, 0x06, 0, 0, 0]), bytes([0x6A, 0x2B, 0xB7, 0xDF, 0x33, 0xA7, 0xB2])),
        (bytes([0, 0, 0, 0, 0, 0, 0]), bytes([0x3A, 0x23, 0xB7, 0xB7, 0x33, 0xA7, 0xB2])),
    ]
    for plain, want in cases:
        got = scramble_v11(plain)
        assert got == want, f"Mismatch: {got.hex()} != {want.hex()}"
        assert unscramble_v11(got) == plain
    return True


def find_mouse_hidraw():
    nodes = {}
    for h in sorted(glob.glob("/dev/hidraw*")):
        base = os.path.basename(h)
        u = Path(f"/sys/class/hidraw/{base}/device/uevent")
        if u.exists():
            txt = u.read_text(errors="ignore")
            if "000004D9:0000A09E" in txt.upper():
                if "/input0" in txt:
                    nodes["if00_64b"] = h
                elif "/input1" in txt:
                    nodes["if01_rid1_7b"] = h
    return nodes


def cmd_probe(nodes):
    print(f"Dispositivos detectados para 04d9:a09e: {nodes}")
    # 1. Probe Interface 1 (Report ID 0x01, 7-byte Feature Report -> 8 bytes total)
    if "if01_rid1_7b" in nodes:
        p1 = nodes["if01_rid1_7b"]
        fd1 = os.open(p1, os.O_RDWR | os.O_NONBLOCK)
        print(f"\n=== Interface 1 ({p1}) — Feature Report RID=0x01 (8 bytes) ===")
        for rid in (0x01, 0x00, 0x02, 0x03, 0x07):
            for sz in (8, 9):
                buf = bytearray([rid] + [0x00] * (sz - 1))
                try:
                    ret = fcntl.ioctl(fd1, HIDIOCGFEATURE(sz), buf, True)
                    raw = bytes(buf[:ret])
                    extra = ""
                    if ret == 8 and rid in (0x01, 0x07):
                        dec = unscramble_v11(raw[1:8])
                        extra = f" | V11_unscrambled={dec.hex(' ')}"
                    elif ret == 9:
                        q = descramble_v2_q(raw[1:9])
                        extra = f" | V2_q={q.hex(' ')} ascii={q[1:7]!r}"
                    print(f"  GFEATURE(sz={sz}) rid=0x{rid:02X} -> ret={ret} raw={raw.hex(' ')}{extra}")
                except OSError as e:
                    print(f"  GFEATURE(sz={sz}) rid=0x{rid:02X} -> ERR {e.errno}: {e.strerror}")
        os.close(fd1)

    # 2. Probe Interface 0 (No Report ID, 64-byte Feature Report -> 65 bytes with leading 0x00)
    if "if00_64b" in nodes:
        p0 = nodes["if00_64b"]
        fd0 = os.open(p0, os.O_RDWR | os.O_NONBLOCK)
        print(f"\n=== Interface 0 ({p0}) — Feature Report 64 bytes ===")
        for sz in (64, 65, 8, 9):
            buf = bytearray([0x00] * sz)
            try:
                ret = fcntl.ioctl(fd0, HIDIOCGFEATURE(sz), buf, True)
                raw = bytes(buf[:ret])
                print(f"  GFEATURE(sz={sz:2d}) -> ret={ret:2d} head32={raw[:32].hex(' ')}")
                if ret > 32:
                    print(f"                     tail32={raw[32:65].hex(' ')}")
                if ret >= 8:
                    # Check if first 7 or bytes 1..8 unscramble cleanly with V11 or V2
                    u7_0 = unscramble_v11(raw[0:7])
                    u7_1 = unscramble_v11(raw[1:8]) if len(raw) >= 8 else b""
                    print(f"                     V11[0:7]={u7_0.hex(' ')} | V11[1:8]={u7_1.hex(' ')}")
            except OSError as e:
                print(f"  GFEATURE(sz={sz:2d}) -> ERR {e.errno}: {e.strerror}")
        os.close(fd0)


def send_v11_cmd(fd1, report_id: int, cmd: int, a: int = 0, b: int = 0, c: int = 0):
    plain = bytes([cmd, a, b, c, 0, 0, 0])
    enc = scramble_v11(plain)
    buf = bytearray([report_id]) + bytearray(enc)
    ret = fcntl.ioctl(fd1, HIDIOCSFEATURE(8), buf, True)
    time.sleep(0.015)
    return ret, plain, bytes(buf)


EFFECT_MAP = {"steady": 1, "slow": 2, "medium": 3, "fast": 4}
BRIGHT_MAP = {"off": 1, "low": 2, "medium": 3, "high": 4}


def parse_color(value: str):
    hx = value[1:] if value.startswith('#') else value
    if re.fullmatch(r'[0-9a-fA-F]{6}', hx) is None:
        raise argparse.ArgumentTypeError('Use 6 dígitos hexadecimais, por exemplo FF0088.')
    return tuple(bytes.fromhex(hx))


def main():
    assert self_test(), "Cipher V11 self-test failed!"
    parser = argparse.ArgumentParser(description="Mancer / Holtek 04d9:a09e RGB & DPI Controller")
    parser.add_argument("--self-test", action="store_true", help="Run cipher test vectors only")
    parser.add_argument("--probe", action="store_true", help="Read-only dump of hidraw0 and hidraw1 Feature Reports")
    parser.add_argument("--color", type=parse_color, metavar="RRGGBB", help="Cor RGB hexadecimal (ex.: FF0088)")
    parser.add_argument("--effect", choices=list(EFFECT_MAP.keys()), help="LED effect mode")
    parser.add_argument("--brightness", choices=list(BRIGHT_MAP.keys()), help="LED brightness level")
    parser.add_argument("--dpi", type=int, choices=range(1, 8), help="DPI stage (1..7)")
    parser.add_argument("--demo", action="store_true", help="Cycle RGB colors live on the mouse")
    args = parser.parse_args()
    requested_action = args.probe or args.color is not None or args.effect or args.brightness or args.dpi is not None or args.demo
    if not (args.self_test or requested_action):
        parser.error("informe uma ação: --probe, --color, --effect, --brightness, --dpi ou --demo")

    if args.self_test:
        print("Self-test EncodeSecrecy_V11 OK!")
        return

    nodes = find_mouse_hidraw()
    if not nodes:
        print("ERRO: Mouse 04d9:a09e nao encontrado!", file=sys.stderr)
        sys.exit(1)

    if args.probe:
        cmd_probe(nodes)
        return

    p1 = nodes.get("if01_rid1_7b")
    if p1 is None:
        print("ERRO: interface HID de controle não encontrada; use --probe para inspecionar.", file=sys.stderr)
        sys.exit(2)
    fd1 = os.open(p1, os.O_RDWR | os.O_NONBLOCK)
    try:
        if args.color:
            r, g, b = args.color
            hx = f"{r:02X}{g:02X}{b:02X}"
            # Note Holtek wire order: 0x0A, G, R, B!
            ret, plain, wire = send_v11_cmd(fd1, 0x01, 0x0A, g, r, b)
            print(f"[RGB] Cor #{hx} escrita no relatório HID! plain={plain.hex(' ')} -> scrambled={wire.hex(' ')} (ret={ret})")

        if args.effect:
            lvl = EFFECT_MAP[args.effect]
            ret, plain, wire = send_v11_cmd(fd1, 0x01, 0x0B, lvl, 0, 0)
            print(f"[EFFECT] {args.effect} (lvl={lvl}) escrito no relatório HID! plain={plain.hex(' ')} -> scrambled={wire.hex(' ')}")

        if args.brightness:
            lvl = BRIGHT_MAP[args.brightness]
            ret, plain, wire = send_v11_cmd(fd1, 0x01, 0x0C, lvl, 0, 0)
            print(f"[BRIGHTNESS] {args.brightness} (lvl={lvl}) enviado! plain={plain.hex(' ')} -> scrambled={wire.hex(' ')}")

        if args.dpi:
            ret, plain, wire = send_v11_cmd(fd1, 0x01, 0x09, args.dpi, 0, 0)
            print(f"[DPI] Stage {args.dpi} escrito no relatório HID! plain={plain.hex(' ')} -> scrambled={wire.hex(' ')}")

        if args.demo:
            send_v11_cmd(fd1, 0x01, 0x0B, 1, 0, 0)  # steady
            send_v11_cmd(fd1, 0x01, 0x0C, 4, 0, 0)  # high brightness
            palette = [
                ("Vermelho", 255, 0, 0),
                ("Verde",    0, 255, 0),
                ("Azul",     0, 0, 255),
                ("Roxo",     180, 0, 255),
                ("Ciano",    0, 255, 255),
                ("Laranja",  255, 60, 0),
                ("Branco",   255, 255, 255),
            ]
            for name, r, g, b in palette:
                send_v11_cmd(fd1, 0x01, 0x0A, g, r, b)
                print(f"  -> {name} ({r},{g},{b})", flush=True)
                time.sleep(0.7)
    finally:
        os.close(fd1)


if __name__ == "__main__":
    main()
