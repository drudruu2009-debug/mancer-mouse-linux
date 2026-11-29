#!/usr/bin/env python3
"""Control captured Mancer Lead C1 lighting profiles over Linux hidraw."""

import argparse
import fcntl
import glob
import json
import os
import sys
import tempfile
import time
from pathlib import Path

VID, PID = 0x04D9, 0xA09E


def _ioc(dir_bits, magic, nr, size):
    return (dir_bits << 30) | (size << 16) | (ord(magic) << 8) | nr


def HIDIOCSFEATURE(length):
    return _ioc(3, "H", 0x06, length)


def HIDIOCGFEATURE(length):
    return _ioc(3, "H", 0x07, length)


# Profile blocks captured from the Mancer configurator.
PROFILE_BLOCK_4 = bytes.fromhex(
    "00 d0 02 0a 0a 19 19 06 02 fa 03 00 00 00 3c 09 "
    "09 0a e2 19 19 01 1e 0f 01 08 10 18 30 60 7e 7e 7c f0 "
    "00 f1 00 f2 00 f3 00 f4 00 05 03 0a 03 00 04 03 03 04 "
    "03 00 00 00 00 00 00 00 00 e8 00 e9 00"
)
PROFILE_BLOCK_5 = bytes.fromhex(
    "00 ff 00 00 00 ff 00 00 00 ff ff ff 00 ff 00 ff 00 ff "
    "ff ff 80 00 ff ff ff ff 00 00 00 00 ff 00 ff 00 ff ff "
    "00 ff 00 ff 00 ff ff ff ff ff ff 80 00 06 e0 19 e0 1b "
    "e0 07 e3 08 e3 09 e3 3d e2 00 00"
)

# These EvoFox selectors work with the corresponding Mancer profile data.
# The eight RGB triplets in block 5 also hold the per-stage DPI colors.
WAVE_PREFIX = bytes.fromhex("01 aa 04 fd 06 00 01 03")
EVOFOX_PREFIXES = {
    "off": bytes.fromhex("01 aa 00 fd 00 00 01 03"),
    "breathing-dpi": bytes.fromhex("01 aa 02 fd 02 00 01 03"),
    "cycle-breathing": bytes.fromhex("01 aa 03 fd 02 00 01 03"),
    "neon": bytes.fromhex("01 aa 05 fd 06 00 01 03"),
    "standard": bytes.fromhex("01 aa 01 fd 00 00 01 03"),
}
SPEED_FIELDS = {
    "breathing-dpi": {"slow": 0x01, "medium": 0x02, "fast": 0x04},
    "cycle-breathing": {"slow": 0x01, "medium": 0x02, "fast": 0x04},
    "neon": {"slow": 0x07, "medium": 0x06, "fast": 0x05},
    "wave": {"slow": 0x0C, "medium": 0x06, "fast": 0x05},
}
INTENSITY_EFFECTS = {"standard", "neon", "wave"}
DPI_REPORT_START = 25
DPI_STAGE_COUNT = 8
DPI_COLOR_REPORT_START = 25
DPI_COLOR_REPORT_STRIDE = 3
DPI_MIN = 200
DPI_MAX = 12400
DPI_CAPTURE_MAX = 12600
DPI_STATE_VERSION = 1
# Button 1 (left click) occupies bytes 33–34 and is locked by the OEM app.
BUTTON_REPORT_START = 35
BUTTON_REPORT_STRIDE = 2
BUTTON_COUNT = 6
BUTTON_ACTIONS = {
    "off": bytes.fromhex("00 00"),
    "left-click": bytes.fromhex("f0 00"),
    "right-click": bytes.fromhex("f1 00"),
    "middle-click": bytes.fromhex("f2 00"),
    "backward": bytes.fromhex("f3 00"),
    "forward": bytes.fromhex("f4 00"),
    "scroll-up": bytes.fromhex("e8 00"),
    "scroll-down": bytes.fromhex("e9 00"),
    "dpi-cycle": bytes.fromhex("05 03"),
    "dpi-up": bytes.fromhex("03 03"),
    "dpi-down": bytes.fromhex("04 03"),
    "light-mode-switch": bytes.fromhex("0a 03"),
}
BUTTON_DEFAULTS = [
    # Physical buttons 2–7, captured from the official Mancer configurator.
    "right-click",
    "middle-click",
    "backward",
    "forward",
    "dpi-cycle",
    "light-mode-switch",
]
WAVE_PROFILE_BLOCK_4 = bytes.fromhex(
    "00 d0 02 0a 0a 19 19 07 02 fa 03 02 03 02 3c 09 09 0a "
    "e2 19 19 01 1e e0 01 09 12 24 37 4a 4a 91 8c f0 00 f1 00 "
    "f2 00 f3 00 f4 00 05 03 0a 03 09 03 03 03 04 03 00 00 00 "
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


def parse_intensity(value):
    try:
        intensity = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("use um número de 0 a 255") from exc
    if not 0 <= intensity <= 255:
        raise argparse.ArgumentTypeError("use um número de 0 a 255")
    return intensity


def parse_dpi_setting(value):
    try:
        stage_text, dpi_text = value.split("=", 1)
        stage = int(stage_text)
        dpi = int(dpi_text)
    except (ValueError, TypeError) as exc:
        raise argparse.ArgumentTypeError("use ETAPA=DPI, por exemplo 1=800") from exc
    if not 1 <= stage <= DPI_STAGE_COUNT:
        raise argparse.ArgumentTypeError("a etapa deve estar entre 1 e 8")
    if not DPI_MIN <= dpi <= DPI_MAX or dpi % 100:
        raise argparse.ArgumentTypeError("use um valor de 200 a 12400, em passos de 100 DPI")
    return stage - 1, dpi


def parse_dpi_color(value):
    try:
        stage_text, color_text = value.split("=", 1)
        stage = int(stage_text)
        color_text = color_text.removeprefix("#")
        if len(color_text) != 6:
            raise ValueError
        color = tuple(bytes.fromhex(color_text))
    except (ValueError, TypeError) as exc:
        raise argparse.ArgumentTypeError(
            "use ETAPA=#RRGGBB, por exemplo 1=#FF3B30"
        ) from exc
    if not 1 <= stage <= DPI_STAGE_COUNT:
        raise argparse.ArgumentTypeError("a etapa deve estar entre 1 e 8")
    return stage - 1, color


def parse_button_setting(value):
    try:
        button_text, action = value.split("=", 1)
        button = int(button_text)
        action = action.strip().lower()
    except (ValueError, TypeError) as exc:
        raise argparse.ArgumentTypeError(
            "use BOTÃO=FUNÇÃO, por exemplo 6=scroll-up"
        ) from exc
    if not 2 <= button <= BUTTON_COUNT + 1:
        raise argparse.ArgumentTypeError(
            "os botões remapeáveis vão de 2 a 7; o botão 1 fica como clique esquerdo"
        )
    if action not in BUTTON_ACTIONS:
        choices = ", ".join(BUTTON_ACTIONS)
        raise argparse.ArgumentTypeError(f"função desconhecida; opções: {choices}")
    return button - 2, action


def validate_dpi_settings(settings):
    if settings is None:
        return
    for stage, dpi in settings.items():
        if not 0 <= stage < DPI_STAGE_COUNT:
            raise RuntimeError("as etapas de DPI vão de 1 a 8")
        if not DPI_MIN <= dpi <= DPI_MAX or dpi % 100:
            raise RuntimeError("DPI deve ficar entre 200 e 12400, em passos de 100")


def validate_dpi_colors(settings):
    if settings is None:
        return
    for stage, color in settings.items():
        if not 0 <= stage < DPI_STAGE_COUNT:
            raise RuntimeError("as etapas de cor vão de 1 a 8")
        if (
            not isinstance(color, (tuple, list))
            or len(color) != 3
            or any(isinstance(channel, bool) or not isinstance(channel, int) or not 0 <= channel <= 255 for channel in color)
        ):
            raise RuntimeError("cada cor deve conter três canais RGB entre 0 e 255")


def validate_button_settings(settings):
    if settings is None:
        return
    for button, action in settings.items():
        if not 0 <= button < BUTTON_COUNT:
            raise RuntimeError(
                "os botões remapeáveis vão de 2 a 7; o botão 1 fica como clique esquerdo"
            )
        if action not in BUTTON_ACTIONS:
            raise RuntimeError(f"função de botão desconhecida: {action}")


def _dpi_state_path():
    config_home = os.environ.get("XDG_CONFIG_HOME")
    base = Path(config_home) if config_home else Path.home() / ".config"
    return base / "mancer-mouse-linux" / "profile.json"


def _read_profile_state():
    try:
        state = json.loads(_dpi_state_path().read_text(encoding="utf-8"))
        if isinstance(state, dict) and state.get("version") == DPI_STATE_VERSION:
            return state
    except (OSError, json.JSONDecodeError, TypeError):
        pass
    return {}


def last_effect():
    effect = _read_profile_state().get("last_effect")
    if effect in (*EVOFOX_PREFIXES, "wave"):
        return effect
    return "standard"


def dpi_stage_values():
    """Return the last locally sent DPI values, or the captured Mancer profile."""
    values = [value * 100 for value in PROFILE_BLOCK_4[DPI_REPORT_START:DPI_REPORT_START + DPI_STAGE_COUNT]]
    stored = _read_profile_state().get("dpi_stages")
    if not isinstance(stored, list) or len(stored) != DPI_STAGE_COUNT:
        return values
    for value in stored:
        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or not DPI_MIN <= value <= DPI_CAPTURE_MAX
            or value % 100
        ):
            return values
    return stored


def dpi_stage_colors():
    """Return the last locally sent RGB triplets, or the captured Mancer palette."""
    colors = [
        tuple(PROFILE_BLOCK_5[DPI_COLOR_REPORT_START + DPI_COLOR_REPORT_STRIDE * stage:
                              DPI_COLOR_REPORT_START + DPI_COLOR_REPORT_STRIDE * stage + 3])
        for stage in range(DPI_STAGE_COUNT)
    ]
    stored = _read_profile_state().get("dpi_colors")
    if not isinstance(stored, list) or len(stored) != DPI_STAGE_COUNT:
        return colors
    try:
        decoded = []
        for value in stored:
            if not isinstance(value, str):
                return colors
            value = value.removeprefix("#")
            if len(value) != 6:
                return colors
            decoded.append(tuple(bytes.fromhex(value)))
        return decoded
    except ValueError:
        return colors


def button_mappings():
    """Return the locally saved map for buttons 2–7, or the captured defaults."""
    stored = _read_profile_state().get("button_mappings")
    if (
        isinstance(stored, list)
        and len(stored) == BUTTON_COUNT
        and all(isinstance(action, str) and action in BUTTON_ACTIONS for action in stored)
    ):
        return stored
    return BUTTON_DEFAULTS.copy()


def _write_profile_state(state):
    state = dict(state)
    state["version"] = DPI_STATE_VERSION
    path = _dpi_state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent,
            prefix=".profile-", suffix=".tmp", delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
            json.dump(state, temporary)
            temporary.write("\n")
        os.replace(temporary_path, path)
    finally:
        if temporary_path and temporary_path.exists():
            temporary_path.unlink()


def _save_device_profile(values, colors, buttons=None):
    if len(values) != DPI_STAGE_COUNT:
        raise ValueError("o perfil deve conter oito etapas de DPI")
    if len(colors) != DPI_STAGE_COUNT:
        raise ValueError("o perfil deve conter oito cores de DPI")
    for value in values:
        if not DPI_MIN <= value <= DPI_CAPTURE_MAX or value % 100:
            raise ValueError("perfil local de DPI inválido")
    validate_dpi_colors(dict(enumerate(colors)))

    state = _read_profile_state()
    state["dpi_stages"] = values
    state["dpi_colors"] = ["#%02X%02X%02X" % color for color in colors]
    if buttons is not None:
        if len(buttons) != BUTTON_COUNT or any(action not in BUTTON_ACTIONS for action in buttons):
            raise ValueError("perfil local de botões inválido")
        state["button_mappings"] = buttons
    _write_profile_state(state)


def _save_last_effect(effect):
    state = _read_profile_state()
    state["last_effect"] = effect
    _write_profile_state(state)


def apply_effect(
    nodes, effect, intensity=None, speed=None, dpi_settings=None,
    dpi_color_settings=None, button_settings=None,
):
    control = nodes.get("control")
    profile = nodes.get("profile")
    if not control or not profile:
        raise RuntimeError("interfaces HID de controle/perfil não foram encontradas")
    if intensity is not None and effect not in INTENSITY_EFFECTS:
        raise RuntimeError(f"intensidade não está disponível para {effect}")
    if speed is not None and effect not in SPEED_FIELDS:
        raise RuntimeError(f"velocidade não está disponível para {effect}")
    if intensity is not None and not 0 <= intensity <= 255:
        raise RuntimeError("intensidade deve estar entre 0 e 255")
    if speed is not None and speed not in SPEED_FIELDS[effect]:
        raise RuntimeError(f"velocidade inválida para {effect}: {speed}")
    validate_dpi_settings(dpi_settings)
    validate_dpi_colors(dpi_color_settings)
    validate_button_settings(button_settings)
    if effect != "wave" and effect not in EVOFOX_PREFIXES:
        raise RuntimeError(f"modo desconhecido: {effect}")

    profile_state = _read_profile_state()
    dpi_values = dpi_stage_values()
    dpi_colors = dpi_stage_colors()
    button_values = button_mappings()
    for stage, dpi in (dpi_settings or {}).items():
        dpi_values[stage] = dpi
    for stage, color in (dpi_color_settings or {}).items():
        dpi_colors[stage] = tuple(color)
    for button, action in (button_settings or {}).items():
        button_values[button] = action

    fd_control = os.open(control, os.O_RDWR | os.O_NONBLOCK)
    try:
        fd_profile = os.open(profile, os.O_RDWR | os.O_NONBLOCK)
        try:
            prefix = bytearray(WAVE_PREFIX if effect == "wave" else EVOFOX_PREFIXES[effect])
            if intensity is not None:
                prefix[3] = intensity
            if speed is not None:
                prefix[4] = SPEED_FIELDS[effect][speed]
            block4 = bytearray(
                WAVE_PROFILE_BLOCK_4 if effect == "wave" else PROFILE_BLOCK_4
            )
            if effect in EVOFOX_PREFIXES:
                block4[11:14] = bytes(EFFECT_FIELDS[effect])
            block5 = bytearray(PROFILE_BLOCK_5)
            if dpi_settings or dpi_color_settings or "dpi_stages" in profile_state or "dpi_colors" in profile_state:
                for stage, dpi in enumerate(dpi_values):
                    block4[DPI_REPORT_START + stage] = dpi // 100
                for stage, color in enumerate(dpi_colors):
                    start = DPI_COLOR_REPORT_START + DPI_COLOR_REPORT_STRIDE * stage
                    block5[start:start + 3] = bytes(color)
            # Wave comes from another OEM profile and swaps two side buttons.
            # Always apply the Mancer map so lighting or DPI changes never
            # silently change button behavior.
            for button, action in enumerate(button_values):
                start = BUTTON_REPORT_START + BUTTON_REPORT_STRIDE * button
                block4[start:start + BUTTON_REPORT_STRIDE] = BUTTON_ACTIONS[action]

            _set_feature(fd_control, prefix)
            _set_feature(fd_control, bytes.fromhex("01 aa 00 00 00 04 00 00"))
            _set_feature(fd_profile, block4)
            _set_feature(fd_control, bytes.fromhex("01 aa 00 00 00 05 00 00"))
            _set_feature(fd_profile, block5)
        finally:
            os.close(fd_profile)
    finally:
        os.close(fd_control)

    try:
        if dpi_settings or dpi_color_settings or button_settings:
            _save_device_profile(
                dpi_values,
                dpi_colors,
                button_values if button_settings else None,
            )
        _save_last_effect(effect)
    except OSError as exc:
        return f"mouse atualizado, mas o estado local não foi salvo neste computador: {exc}"
    return None


def main():
    parser = argparse.ArgumentParser(
        description="Controlador de iluminação, DPI e botões do Mancer Lead C1 (04d9:a09e)"
    )
    parser.add_argument("--describe", action="store_true", help="Mostra os relatórios HID disponíveis")
    parser.add_argument("--probe", action="store_true", help="Tenta as consultas GET observadas no app oficial")
    parser.add_argument(
        "--effect",
        choices=(*EFFECT_FIELDS, "wave"),
        help="Aplica um dos seis modos confirmados fisicamente no mouse",
    )
    parser.add_argument(
        "--intensity",
        type=parse_intensity,
        help="Intensidade de 0 a 255 (standard, neon e wave)",
    )
    parser.add_argument(
        "--speed",
        choices=("slow", "medium", "fast"),
        help="Velocidade de pulsação (breathing-dpi, cycle-breathing, neon e wave)",
    )
    parser.add_argument(
        "--dpi",
        action="append",
        type=parse_dpi_setting,
        metavar="ETAPA=DPI",
        help="Configura uma etapa de DPI (1 a 8; de 200 a 12400, em passos de 100)",
    )
    parser.add_argument(
        "--dpi-color",
        action="append",
        type=parse_dpi_color,
        metavar="ETAPA=#RRGGBB",
        help="Configura a cor de um estágio DPI (1 a 8; visível no modo wave)",
    )
    parser.add_argument(
        "--button",
        action="append",
        type=parse_button_setting,
        metavar="BOTÃO=FUNÇÃO",
        help=(
            "Remapeia um botão de 2 a 7 (ex.: 6=scroll-up); "
            "o botão 1 permanece como clique esquerdo"
        ),
    )
    args = parser.parse_args()
    if not (args.describe or args.probe or args.effect or args.dpi or args.dpi_color or args.button):
        parser.error("informe --describe, --probe, --effect, --dpi, --dpi-color ou --button")

    nodes = find_mouse_hidraw()
    if not nodes:
        print("ERRO: mouse 04d9:a09e não encontrado", file=sys.stderr)
        return 1
    if args.describe:
        cmd_describe(nodes)
    if args.probe:
        cmd_probe(nodes)
    if args.effect or args.dpi or args.dpi_color or args.button:
        effect = args.effect or ("wave" if args.dpi_color else last_effect())
        dpi_settings = dict(args.dpi or [])
        dpi_color_settings = dict(args.dpi_color or [])
        button_settings = dict(args.button or [])
        try:
            warning = apply_effect(
                nodes, effect, args.intensity, args.speed,
                dpi_settings, dpi_color_settings, button_settings,
            )
        except (OSError, RuntimeError) as exc:
            print(f"ERRO ao aplicar {effect}: {exc}", file=sys.stderr)
            return 2
        print(f"Modo '{effect}' enviado usando a sequência capturada do configurador correspondente.")
        if dpi_settings:
            stages = ", ".join(f"{stage + 1}={dpi}" for stage, dpi in sorted(dpi_settings.items()))
            print(f"Etapas DPI enviadas: {stages}.")
        if dpi_color_settings:
            colors = ", ".join(
                f"{stage + 1}=#{color[0]:02X}{color[1]:02X}{color[2]:02X}"
                for stage, color in sorted(dpi_color_settings.items())
            )
            print(f"Cores DPI enviadas: {colors}.")
        if button_settings:
            buttons = ", ".join(
                f"{button + 2}={action}"
                for button, action in sorted(button_settings.items())
            )
            print(f"Botões enviados: {buttons}. O botão 1 permanece como clique esquerdo.")
        if warning:
            print(f"AVISO: {warning}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
