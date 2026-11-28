# Mancer Mouse Linux Controller (`04d9:a09e`)

Userspace RGB, DPI, and polling rate controller & protocol driver for gaming mice based on Holtek / E-Signal USB controllers (e.g. Mancer, OEM gaming mice) on Linux.

No Windows proprietary software required. Works directly over Linux `hidraw` with automatic cipher verification.

---

## ✨ Features

- **RGB Lighting Control:** Custom colors (`#RRGGBB`), brightness levels, and effects (Steady, Breathing, Off).
- **DPI Adjustment:** Change DPI stages on the fly.
- **Protocol Reverse Engineering:** Implements Holtek `EncodeSecrecy_V11` 7-byte cipher negotiation on Interface 1 (`hidraw`) with fallback support.
- **Rootless Operation:** Includes `udev` rules so you can run the tool without `sudo`.

---

## 🎮 Supported Hardware

- **Vendor ID:** `0x04D9` (Holtek Semiconductor, Inc.)
- **Product ID:** `0xA09E` (Gaming Mouse / E-Signal OEM)
- Compatible models: Mancer mice using the Holtek HT68FB560 / E-Signal solution.

---

## 🚀 Quick Start

### 1. Requirements

- Python 3.8+ (standard library only, no external pip dependencies needed).
- Linux kernel with `hidraw` support enabled (standard on Ubuntu, Debian, Fedora, Arch, etc.).

### 2. Configure udev rules (Optional, recommended for rootless use)

Copy the included udev rule so your user account can access the mouse device node:

```bash
sudo cp udev/99-mancer-mouse.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules && sudo udevadm trigger
```

*Note: You may need to unplug and replug the mouse once for permissions to apply.*

### 3. Usage Examples

Check available features and status:
```bash
./mancer_ctl.py --help
```

Set static color:
```bash
./mancer_ctl.py --color "#FF0055" --effect steady
```

Set breathing effect with custom speed and brightness:
```bash
./mancer_ctl.py --color "#00E5FF" --effect breathing --brightness 80
```

Set DPI stage:
```bash
./mancer_ctl.py --dpi 1600
```

---

## 🔬 Protocol & Technical Notes

For details on how the USB HID feature reports, the nibble-swapped `EncodeSecrecy_V11` cipher, and interface handshakes work, see [docs/PROTOCOL.md](docs/PROTOCOL.md).

---

## 📄 License

MIT License. See [LICENSE](LICENSE) for details.
