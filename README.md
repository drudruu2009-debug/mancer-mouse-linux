# Mancer Mouse Linux Controller (`04d9:a09e`)

Controlador Linux para o Mancer Lead C1 RGB (`MCR-LDC1-RGB01`). O CLI combina os seletores do EvoFox com os dados de perfil do Mancer. Os seis modos de iluminação tiveram resposta visual confirmada neste mouse.

## Progresso do projeto

**Progresso geral: 85%** (85% pela soma ponderada).

`█████████████████░░░` 85%

O total é calculado pela contribuição de cada etapa: peso no projeto × percentual concluído. Assim, os avanços menores atualizam a barra geral.

| Etapa | Peso | Concluído | Soma no total |
|---|---:|---:|---:|
| Identificação do mouse, interfaces HID e diagnóstico | 15% | 100% | 15 pp |
| Captura do configurador oficial e decodificação dos relatórios | 25% | 100% | 25 pp |
| Controlador Linux para os cinco modos de iluminação | 25% | 100% | 25 pp |
| Replay no mouse físico | 15% | 100% | 15 pp |
| Investigação de RGB personalizado e escala dos sliders | 10% | 50% | 5 pp |
| DPI, macros e polling rate | 10% | 0% | 0 pp |

Os seis modos tiveram confirmação visual no Lead C1: Off apagou a luz; Standard deixou o LED fixo; DPI Breathing pulsou; Cycle Breathing alternou as cores; Neon e Wave também mudaram a iluminação. Os detalhes e os limites do protocolo estão em [`docs/PROTOCOL.md`](docs/PROTOCOL.md).

## Modos disponíveis

```bash
./mancer_ctl.py --effect off
./mancer_ctl.py --effect standard
./mancer_ctl.py --effect breathing-dpi
./mancer_ctl.py --effect cycle-breathing
./mancer_ctl.py --effect neon
./mancer_ctl.py --effect wave
```

Os seis comandos usam seletores capturados do EvoFox Ghost Air e os dados de perfil e o mapeamento de botões do Mancer. `wave` usa também o bloco 4 Wave capturado do EvoFox. A implementação envia cinco relatórios Feature: os de 8 bytes pela interface 1 e os de 65 bytes pela interface 0.

## Requisitos e permissões

É necessário Python 3 e acesso de escrita aos nós `/dev/hidraw` do mouse. Para configurar as permissões udev:

```bash
sudo cp udev/99-mancer-mouse.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules
sudo udevadm trigger
```

Depois, desconecte e reconecte o mouse. O controlador localiza as interfaces pelo VID/PID e não presume que o dispositivo será sempre `hidraw0` ou `hidraw1`.

## Inspeção e consulta

```bash
# Listar os relatórios HID detectados
./mancer_ctl.py --describe

# Tentar os Feature GET identificados no configurador
./mancer_ctl.py --probe
```

O GET pode retornar `EPIPE` neste dispositivo; os modos de iluminação usam a sequência SET capturada e não dependem dessa consulta.

## Estado da engenharia reversa

A captura mostrou os bytes enviados pelo configurador Mancer para Off, Standard, Breathing DPI, Cycle Breathing e Neon. Registrei os seis seletores do EvoFox em uma sessão isolada e confirmei a resposta física dos seis modos ao combiná-los com os dados Mancer. A documentação do protocolo e os limites conhecidos estão em [`docs/PROTOCOL.md`](docs/PROTOCOL.md).

Os controles de RGB personalizado e a escala completa dos sliders seguem sem protocolo confirmado. DPI, macros e polling rate também não foram decodificados. O controlador não usa a hipótese antiga da cifra V11.

## Licença

MIT.
