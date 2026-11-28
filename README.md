# Mancer Mouse Linux Controller (`04d9:a09e`)

> [!CAUTION]
> **Status: Protótipo / Engenharia Reversa em Aberto (Comandos Físicos Pendentes)**  
> O script atual conecta aos nós `/dev/hidraw`, mas **os comandos de LED/DPI ainda não surtem efeito físico no hardware**.  
> **Motivo técnico:** O firmware do mouse (`04d9:a09e`) descarta pacotes com a cifra genérica `EncodeSecrecy_V11` ("oNgtEng"). É necessário concluir a extração da cifra e opcodes reais a partir do driver oficial (`MouseDriver.bin` / `hiddll.dll`).

---

## 🎮 Modelos Alvo

- **Mouse:** Mancer Lead C1 RGB (`MCR-LDC1-RGB01`) e periféricos OEM equivalentes (chipset Holtek / E-Signal `04d9:a09e`).

---

## 🚦 Status de Desenvolvimento

| Recurso | Status | Observação |
|---|---|---|
| **Detecção de Dispositivo (`hidraw`)** | ✅ Funcionando | Mapeia corretamente `/dev/hidraw0` e `/dev/hidraw1` |
| **Regras udev (Execução sem root)** | ✅ Funcionando | Permissões liberadas para usuários comuns |
| **Handshake & Cifra Holtek Real** | ❌ Não validado | O mouse descarta pacotes da cifra atual `V11` |
| **Controle de Iluminação RGB** | ⏳ Bloqueado pela cifra | O comando é aceito pelo kernel, mas ignorado pelo firmware |
| **Configuração de DPI** | ⏳ Bloqueado pela cifra | Aguarda mapeamento dos opcodes do driver oficial |
| **Polling Rate & Macros** | ⏳ Planejado | Análise estática do binário em andamento |

---

## 🛠️ Passo a Passo de Instalação (Para Desenvolvedores / Testadores)

### 1. Clonar o repositório
```bash
git clone https://github.com/drudruu2009-debug/mancer-mouse-linux.git
cd mancer-mouse-linux
```

---

### 2. Configurar permissões de acesso ao hardware (`udev`)
No Linux, dispositivos de entrada em baixo nível exigem permissão. Para rodar sem precisar de `sudo`:

```bash
sudo cp udev/99-mancer-mouse.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules && sudo udevadm trigger
```

> **Atenção:** Desconecte e reconecte o mouse na porta USB para carregar as novas permissões.

---

## 🎯 Testes e Diagnóstico

```bash
# Inspecionar e sondar as interfaces hidraw
./mancer_ctl.py --probe

# Executar auto-teste das rotinas de cifra
./mancer_ctl.py --self-test
```

---

## 🔬 Próximos Passos (Roadmap de RE)

1. Desmontar e analisar a chamada a `SetHIDFeature` em `hiddll.dll` / `MouseDriver.bin` do pacote oficial MCR-LDC1.
2. Identificar a chave de criptografia ou função de embaralhamento proprietária do modelo.
3. Substituir `KEY_V11` e `scramble_v11` pelos opcodes validados em hardware.

---

## 📄 Licença
Distribuído sob licença MIT.
