# Mancer Mouse Linux Controller (`04d9:a09e`)

> [!WARNING]
> **Status do Projeto: Em Desenvolvimento Ativo (WIP / Experimental)**  
> Este projeto é fruto de engenharia reversa do protocolo USB HID e ainda não está finalizado. Algumas funcionalidades avançadas ainda estão sendo mapeadas a partir dos binários oficiais.

Controlador em espaço de usuário (Linux) para mouses gamer baseados nos chips Holtek / E-Signal (`04d9:a09e`), como o **Mancer Lead C1** (`MCR-LDC1-RGB01`).

Permite configurar iluminação e perfis diretamente via interface `hidraw` do Linux, sem depender do software proprietário de Windows.

---

## 🚦 Status de Implementação

| Funcionalidade | Status | Detalhes |
|---|---|---|
| **Cifra Holtek `EncodeSecrecy_V11`** | ✅ Implementado | Handshake e criptografia de comandos de 7 bytes funcionando |
| **Iluminação RGB Básica** | ✅ Implementado | Cores estáticas (`#RRGGBB`), modos (steady, breathing) e brilho |
| **Seleção de Estágio de DPI** | ✅ Implementado | Alterna entre os estágios pré-configurados (1 a 7) |
| **Ajuste Fino de DPI (Valores Custom)** | ⏳ Em Progresso | Mapeamento dos opcodes para gravar valores exatos (ex: 800, 1600) |
| **Ajuste de Polling Rate** | ⏳ Em Progresso | 125Hz, 250Hz, 500Hz, 1000Hz |
| **Remapeamento de Botões / Macros** | ⏳ Planejado | Análise das tabelas de bind do software oficial em andamento |
| **Regras udev (Acesso sem root)** | ✅ Implementado | Permite executar comandos sem necessidade de `sudo` |

---

## 🎮 Hardware Alvo

- **Vendor ID:** `0x04D9` (Holtek Semiconductor, Inc.)
- **Product ID:** `0xA09E` (Gaming Mouse / E-Signal OEM)
- Modelo de referência: **Mancer Lead C1 RGB** (`MCR-LDC1-RGB01`)

---

## 🚀 Como Testar

### 1. Pré-requisitos

- Python 3.8+ (apenas biblioteca padrão, sem dependências externas).
- Kernel Linux com suporte a `hidraw` ativo.

### 2. Configurar permissões udev (Recomendado)

Para executar os comandos sem precisar de `sudo`:

```bash
sudo cp udev/99-mancer-mouse.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules && sudo udevadm trigger
```

*(Desconecte e reconecte o mouse após aplicar a regra).*

### 3. Exemplos de Comandos (WIP)

Ver ajuda e parâmetros:
```bash
./mancer_ctl.py --help
```

Alterar cor e efeito:
```bash
./mancer_ctl.py --color "#FF0055" --effect steady
./mancer_ctl.py --color "#00E5FF" --effect breathing --brightness high
```

Trocar estágio de DPI:
```bash
./mancer_ctl.py --dpi 2
```

Rodar ciclo de demonstração RGB:
```bash
./mancer_ctl.py --demo
```

---

## 🔬 Protocolo e Detalhes Técnicos

A documentação detalhada sobre a cifra de transposição de nibbles, descritores HID e os feature reports da Interface 1 está disponível em [docs/PROTOCOL.md](docs/PROTOCOL.md).

---

## 📄 Licença

MIT License.
