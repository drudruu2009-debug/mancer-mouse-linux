# Mancer Mouse Linux Controller (`04d9:a09e`)

Controlador Linux para o Mancer Lead C1 RGB (`MCR-LDC1-RGB01`). O CLI e o app desktop combinam os seletores do EvoFox com os dados de perfil do Mancer. Os seis modos de iluminação tiveram resposta visual confirmada neste mouse. O app também permite ajustar os oito estágios de DPI, escolher suas cores no modo Wave e remapear os botões 2 a 7.

O launcher também ajusta os oito níveis de DPI e a cor RGB de cada estágio. No mouse, a etapa 1 passou de 800 para 1200 DPI e deixou o cursor mais rápido. A cor verde da etapa 1 também apareceu no modo Wave; nos modos Fixo e Pulsação DPI, ela continuou vermelha.

## Progresso do projeto

**Progresso geral: 93%** (92,8% pela soma ponderada, arredondado).

`██████████████████▌░` 93%

O total é calculado pela contribuição de cada etapa: peso no projeto × percentual concluído. Assim, os avanços menores atualizam a barra geral.

| Etapa | Peso | Concluído | Soma no total |
|---|---:|---:|---:|
| Identificação do mouse, interfaces HID e diagnóstico | 14% | 100% | 14 pp |
| Captura do configurador oficial e decodificação dos relatórios | 22% | 100% | 22 pp |
| Controlador Linux para os seis modos de iluminação | 23% | 100% | 23 pp |
| Replay no mouse físico | 13% | 100% | 13 pp |
| Cores RGB por estágio | 7% | 90% | 6,3 pp |
| Paleta geral de RGB | 2% | 75% | 1,5 pp |
| Oito níveis de DPI | 6% | 50% | 3 pp |
| Mapeador dos botões 2–7 | 10% | 100% | 10 pp |
| Macros e polling rate | 3% | 0% | 0 pp |

Os seis modos tiveram confirmação visual no Lead C1: Off apagou a luz; Standard deixou o LED fixo; DPI Breathing pulsou; Cycle Breathing alternou as cores; Neon e Wave também mudaram a iluminação. Os detalhes e os limites do protocolo estão em [`docs/PROTOCOL.md`](docs/PROTOCOL.md).

## Modos disponíveis

Abra a interface gráfica para escolher o efeito e ajustar brilho e velocidade:

```bash
./mancer_gui.py
```

Ela usa Tkinter, que acompanha o Python. Em Debian e Ubuntu, instale `python3-tk` se necessário.
A tela reúne efeitos, brilho e velocidade num visual inspirado no launcher da Mancer. A prévia é ilustrativa: o protocolo atual não permite ler o estado do LED.

![Interface do Mancer Light Control](docs/mancer-gui.png)

Na aba DPI, cada estágio tem um controle numérico, um slider e um seletor de cor:

![Controles de DPI e cores por estágio](docs/mancer-dpi.png)

Na aba **Botões**, escolha entre cliques, navegação lateral, rolagem, funções de DPI, troca do modo de luz ou desativação. Os botões 2 a 7 são remapeáveis; o clique esquerdo permanece fixo. **Padrão** seleciona as funções originais antes de aplicar.

![Mapeador dos botões do Mancer Lead C1](docs/mancer-buttons.png)

Se preferir, use o terminal:

```bash
./mancer_ctl.py --effect off
./mancer_ctl.py --effect standard
./mancer_ctl.py --effect breathing-dpi
./mancer_ctl.py --effect cycle-breathing
./mancer_ctl.py --effect neon
./mancer_ctl.py --effect wave
```

Os seis comandos usam seletores capturados do EvoFox Ghost Air e os dados de perfil e o mapeamento de botões do Mancer. `wave` usa também o bloco 4 Wave capturado do EvoFox. `--intensity` ajusta o brilho de 0 a 255 em `standard`, `neon` e `wave`; `--speed` oferece `slow`, `medium` e `fast` em `breathing-dpi`, `cycle-breathing`, `neon` e `wave`.

```bash
./mancer_ctl.py --effect standard --intensity 128
./mancer_ctl.py --effect breathing-dpi --speed slow
./mancer_ctl.py --dpi 1=1200 --dpi 2=1600
./mancer_ctl.py --dpi-color "1=#00FF00"
./mancer_ctl.py --button 6=scroll-up --button 7=dpi-down
```

A intensidade 128 ficou visivelmente mais fraca que 255. A mudança de velocidade de lenta para rápida foi confirmada em DPI Breathing e Neon. O comando `--dpi` aceita as etapas de 1 a 8, entre 200 e 12 400 DPI, em passos de 100. `--dpi-color` usa `ETAPA=#RRGGBB`; sem `--effect`, ele aplica o modo Wave, no qual a mudança de cor da etapa 1 foi confirmada. Se você usar apenas `--dpi`, o controlador mantém o último modo aplicado.

O app guarda localmente os valores de DPI, as cores, o mapa de botões e o último modo enviado em `~/.config/mancer-mouse-linux/profile.json` (ou no diretório definido por `XDG_CONFIG_HOME`). O mouse retorna `EPIPE` nas consultas de leitura, então a tela não consegue detectar alterações feitas por outro programa. As cores por estágio já estão no painel de DPI; a paleta geral continua sem um comando RGB confirmado. A implementação envia cinco relatórios Feature: os de 8 bytes pela interface 1 e os de 65 bytes pela interface 0.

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

Os seis modos, as escalas de intensidade e velocidade, os níveis de DPI, as cores por estágio e os códigos básicos de remapeamento estão mapeados. A etapa 1 ficou mais rápida em 1200 DPI, e sua cor verde apareceu no modo Wave. As cores por estágio não mudaram o LED nos modos Fixo e Pulsação DPI; a paleta geral também não alterou os relatórios nas capturas. O botão 7 foi remapeado para Aumentar DPI e deixou o cursor mais rápido; depois do teste, restaurei sua função original. Macros e polling rate seguem sem protocolo decodificado. O controlador não usa a hipótese antiga da cifra V11.

## Licença

MIT.
