# Mancer Mouse Linux Controller (`04d9:a09e`)

Controlador Linux para o Mancer Lead C1 RGB (`MCR-LDC1-RGB01`). O projeto reproduz os cinco modos capturados do configurador Mancer e inclui um perfil Wave de outro configurador OEM que teve resultado visual confirmado neste mouse.

## Progresso do projeto

**Progresso geral: 81%** (81,25% pela soma ponderada, arredondado).

`████████████████▎░░░` 81%

O total é calculado pela contribuição de cada etapa: peso no projeto × percentual concluído. Assim, os avanços menores atualizam a barra geral.

| Etapa | Peso | Concluído | Soma no total |
|---|---:|---:|---:|
| Identificação do mouse, interfaces HID e diagnóstico | 15% | 100% | 15 pp |
| Captura do configurador oficial e decodificação dos relatórios | 25% | 100% | 25 pp |
| Controlador Linux para os cinco modos de iluminação | 25% | 100% | 25 pp |
| Replay no mouse físico | 15% | 75% | 11,25 pp |
| Investigação de RGB personalizado e escala dos sliders | 10% | 50% | 5 pp |
| DPI, macros e polling rate | 10% | 0% | 0 pp |

O perfil `Wave` mudou a iluminação em um teste físico do Lead C1. Os modos Mancer `Off`, `Neon` e `Standard` ainda não alteraram o LED, que permanecia vermelho após esses testes. Por isso, o replay físico está em 75%: um efeito está confirmado, mas os demais e outras variantes ainda precisam de validação. Os detalhes e limites estão em [`docs/PROTOCOL.md`](docs/PROTOCOL.md).

## Modos disponíveis

```bash
./mancer_ctl.py --effect off
./mancer_ctl.py --effect standard
./mancer_ctl.py --effect breathing-dpi
./mancer_ctl.py --effect cycle-breathing
./mancer_ctl.py --effect neon
./mancer_ctl.py --effect wave
```

Os cinco modos Mancer enviam os sete relatórios usados pelo botão Apply do programa oficial. `wave` envia cinco relatórios capturados do EvoFox Ghost Air, com o bloco de botões Mancer preservado. A implementação usa os dois relatórios Feature: o de 8 bytes na interface 1 e o de 65 bytes na interface 0.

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

A captura mostrou os bytes reais enviados pelo configurador para Off, Standard, Breathing DPI, Cycle Breathing e Neon. O perfil Wave do configurador EvoFox também foi confirmado visualmente no mouse pelo usuário. A documentação do protocolo e os limites conhecidos estão em [`docs/PROTOCOL.md`](docs/PROTOCOL.md).

Os controles de RGB personalizado e a escala completa dos sliders seguem sem protocolo confirmado. DPI, macros e polling rate também não foram decodificados. O controlador não usa a hipótese antiga da cifra V11.

## Licença

MIT.
