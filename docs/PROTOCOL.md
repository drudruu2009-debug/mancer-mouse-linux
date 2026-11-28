# Protocol Reverse Engineering: Holtek / E-Signal 04d9:a09e

This document outlines the protocol reverse engineering findings for gaming mice using VID `0x04D9` and PID `0xA09E`.

## USB Interfaces & Endpoints

The mouse exposes multiple USB HID interfaces:
1. **Interface 0 (`hidrawX`):** Standard mouse input endpoint (X/Y relative movements, standard buttons, wheel).
2. **Interface 1 (`hidrawY`):** Vendor-specific configuration interface for DPI stages, RGB lighting, macro bindings, and polling rate.

## Handshake & Cipher Authentication

Configuration changes sent via Feature Reports on Interface 1 require a handshake packet authenticated with a vendor cipher.

### Holtek EncodeSecrecy_V11
- Key structure: 7-byte secret derived from ASCII `"oNgtEng"` with nibble swapping:
  ```python
  KEY_V11 = [0xF6, 0xE4, 0x76, 0x47, 0x54, 0xE6, 0x76]
  ```
- Handshake packet sent using `HIDIOCSFEATURE` on Report ID `0x01`.
- The controller validates the sequence before allowing configuration writes (payload commands for LED, brightness, DPI).

### Communication via ioctl
Commands are communicated directly to the kernel `hidraw` device node using standard Linux ioctls:
- `HIDIOCSFEATURE`: Send configuration packet
- `HIDIOCGFEATURE`: Read current state / verify negotiation
