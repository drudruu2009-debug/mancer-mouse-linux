# Protocolo HID observado: Mancer Lead C1 (`04d9:a09e`)

## Como a captura foi feita

O configurador oficial do pacote `MCR-LDC1-RGB01` foi executado em uma cópia isolada. Uma DLL substituta registrou os buffers entregues a `SetHIDFeature` e `SetHIDFeature_1` e respondeu ao aplicativo sem encaminhar os relatórios ao mouse. Assim foi possível mudar os modos na interface e registrar os dados sem alterar o dispositivo durante a captura.

Os wrappers originais chamam `HidD_SetFeature` com o ponteiro e o tamanho recebidos. Não há transformação criptográfica nesses wrappers. Os arquivos analisados têm estes hashes SHA-256:

| Arquivo | SHA-256 |
|---|---|
| `MouseDriver.exe` | `11eea4928d71222404d717d5371ecd943c4da17050e4dffe80ebcf6342149666` |
| `HIDAPI.dll` | `06592fb803fcbfc22727bef73c057224a73e0e0aa21f13c4cb07476c1269a985` |
| `hiddll.dll` | `f367a117e6c0497399182e79a790cc099af03775081145b9f3a9605d2bb526fd` |

O pacote ZIP usado tem SHA-256 `767f14a7996b64be673d7e19e784f6591dc7d46f6865f8a195b5398cac8be0bb`. O executável e as DLLs coincidem com os binários analisados anteriormente.

## Interfaces e relatórios

- Interface 0: relatório Feature vendor-specific sem Report ID, 64 bytes de payload. O buffer `hidraw` começa por `00`, total de 65 bytes.
- Interface 1: Feature Report com ID `01` e 7 bytes de payload, total de 8 bytes no buffer `hidraw`.
- Nos testes deste computador, `input0` mapeou para `/dev/hidraw0` e `input1` para `/dev/hidraw1`. O script encontra as interfaces pelo VID/PID e pelo caminho do input, sem depender desses números.

## Remapeamento de botões

As funções ficam no bloco 4, em pares de bytes do buffer de 65 bytes. O clique esquerdo ocupa os índices 33–34; o configurador oficial o bloqueia e o mapeador mantém essa proteção. Os botões 2–7 ocupam os índices 35–46, dois bytes por botão:

| Botão | Posição | Índices no buffer | Função original |
|---:|---|---:|---|
| 1 | Clique esquerdo | 33–34 | Fixo (`F0 00`) |
| 2 | Botão direito | 35–36 | Clique direito (`F1 00`) |
| 3 | Rodinha | 37–38 | Clique do meio (`F2 00`) |
| 4 | Lateral, voltar | 39–40 | Voltar (`F3 00`) |
| 5 | Lateral, avançar | 41–42 | Avançar (`F4 00`) |
| 6 | DPI | 43–44 | Alternar DPI (`05 03`) |
| 7 | Iluminação | 45–46 | Trocar modo de luz (`0A 03`) |

Os códigos foram registrados ao escolher cada função no configurador oficial isolado. O bloco 5 não contém o mapa de botões; ele guarda os dados do perfil, incluindo as cores dos estágios DPI.

| Função | Código | Função | Código |
|---|---|---|---|
| Desativado | `00 00` | Clique esquerdo | `F0 00` |
| Clique direito | `F1 00` | Clique do meio | `F2 00` |
| Voltar | `F3 00` | Avançar | `F4 00` |
| Rolar para cima | `E8 00` | Rolar para baixo | `E9 00` |
| Alternar DPI | `05 03` | Aumentar DPI | `03 03` |
| Diminuir DPI | `04 03` | Trocar modo de luz | `0A 03` |

O app e o CLI podem remapear os botões 2–7. No Lead C1, atribuir `Aumentar DPI` (`03 03`) ao botão 7 deixou o cursor mais rápido. Depois do teste, restaurei `Trocar modo de luz` (`0A 03`) nesse botão. As funções de teclado, macros e atalhos exibidas em outros menus do programa oficial ainda não estão incluídas: não temos uma captura confiável de seus códigos. O controlador reaplica o mapa salvo ao trocar de efeito, para que os dados do Wave não troquem silenciosamente as funções dos botões laterais.

## Sequência de gravação observada

Cada clique em Apply gerou sete chamadas SET, sempre nesta ordem:

| Etapa | Interface | Comprimento | Bytes |
|---|---|---:|---|
| Preparação | 1 | 8 | `01 AA CC EE DD 00 01 03` |
| Preparação | 1 | 8 | `01 AA CC EE DD 02 00 00` |
| Perfil inicial | 0 | 65 | `00 00 03 05 F0 81 F0` seguido por 58 bytes `00` |
| Seleção do bloco 4 | 1 | 8 | `01 AA CC EE DD 04 00 00` |
| Dados do bloco 4 | 0 | 65 | Tabela do perfil; modo nos índices 11–13 do buffer completo |
| Seleção do bloco 5 | 1 | 8 | `01 AA CC EE DD 05 00 00` |
| Dados do bloco 5 | 0 | 65 | Tabela capturada, igual nos cinco modos testados |

O Report ID inicial dos blocos 4 e 5 é `00`. As tabelas completas usadas pelo controlador estão em `mancer_ctl.py`. O programa parte dos dados capturados e altera os campos necessários para o modo, DPI e mapa de botões escolhidos; os demais bytes são preservados.

## Modos vistos no aplicativo

Os bytes abaixo são os valores observados nos índices 11–13 do buffer de 65 bytes do bloco 4. O nome vem da opção selecionada na interface oficial.

| Opção | Bytes |
|---|---|
| Off | `00 00 00` |
| Standard | `01 FF 02` |
| Breathing DPI | `02 01 02` |
| Cycle Breathing | `02 01 03` |
| Neon | `03 10 00` |

No slider Neon, a posição máxima mudou o segundo byte de `10` para `01`. Ainda não mapeamos a escala completa, então ela não é exposta como parâmetro.

O pacote contém controles genéricos de cor e opções fixa/cíclica ocultos no layout padrão deste modelo. Na cópia instrumentada, a paleta mudou o valor local de `77, 255, 38` para `100, 216, 74`. Ao aplicar Standard com cada cor, o bloco HID 4 manteve os mesmos três bytes de modo (`01 FF 02`), e os demais relatórios também não mudaram. Isso mostra que, nesse caminho e nesse efeito, o seletor altera o perfil local, mas a cor não segue para o mouse.

O resultado combina com a documentação do Lead C1, que lista cinco modos RGB e não descreve ajuste de cor personalizada: [página do produto](https://mancer.com.br/p/mouse-gamer-mancer-lead-c1-rgb-12400dpi-7-botoes-preto-mcr-ldc1-rgb01/) e [manual](https://drivers.pichau.com.br/mancer/manual/MCR-LDC1-RGB01.pdf). Esses dados não provam que nenhum comando RGB exista, mas não há base para expor cor personalizada no controlador.

Também comparei o pacote oficial do 2E MG315, cujo software declara o mesmo VID/PID `04D9:A09E` e sensor 3327. O `MouseDriver.exe`, `HIDAPI.dll`, `hiddll.dll`, `DuiLib.dll` e `Data.ini` têm hashes idênticos aos arquivos do pacote Mancer analisado. A página oficial do MG315 oferece esse software v1.0 para download: [2E MG315](https://2egaming.com/product/2e-gaming-mouse-mg315-black/). Isso confirma que os dois instaladores usam o mesmo configurador OEM; não é uma implementação alternativa de comandos RGB.

Por fim, capturei a versão oficial do configurador EvoFox Ghost Air, que também declara `04D9:A09E` e usa uma variante diferente do executável. No modo Neon, mudar a paleta de `208, 44, 44` para `173, 78, 78` deixou os blocos HID 4 e 5 idênticos. O modo Wave usa o prefixo `01 AA 04 FD 06 00 01 03` e um bloco 4 próprio. A captura foi feita com a DLL substituta. A página oficial descreve o software como controlador de iluminação: [EvoFox Ghost Air](https://support.amkette.com/software/ghost-air-software/).

### Seletores de modo do EvoFox

Capturei os seis modos no configurador isolado, com uma DLL que registra os relatórios e não os encaminha ao mouse. O primeiro relatório de oito bytes muda conforme a opção; os marcadores dos blocos 4 e 5 e os respectivos blocos de 65 bytes permaneceram iguais nas seis capturas. Esses blocos refletem o perfil Wave que já estava carregado na interface, portanto a tabela confirma os seletores enviados pelo programa, mas não prova que o Lead C1 aceite todos eles.

| Modo no EvoFox | Relatório seletor (8 bytes) |
|---|---|
| Off | `01 AA 00 FD 00 00 01 03` |
| DPI normally on | `01 AA 01 FD 00 00 01 03` |
| DPI Breathing | `01 AA 02 FD 02 00 01 03` |
| Cycle Breathing | `01 AA 03 FD 02 00 01 03` |
| Wave | `01 AA 04 FD 06 00 01 03` |
| Neon | `01 AA 05 FD 06 00 01 03` |

O primeiro teste híbrido de Neon usou o prefixo estimado `01 AA 05 FF 06 00 01 03` e não mudou a iluminação. Depois da captura, enviei o seletor exato `01 AA 05 FD 06 00 01 03` junto com o bloco 4 Neon do Mancer e o bloco 5 Mancer. Os cinco `HIDIOCSFEATURE` retornaram os comprimentos esperados, e o usuário confirmou que a iluminação mudou.

Também enviei o seletor EvoFox DPI Breathing (`01 AA 02 FD 02 00 01 03`) com o bloco 4 Mancer (`02 01 02` nos índices 11–13) e o bloco 5 Mancer. Os cinco relatórios foram aceitos, e o usuário confirmou que a luz passou a pulsar.

Para Cycle Breathing, usei o seletor EvoFox `01 AA 03 FD 02 00 01 03`, os bytes Mancer `02 01 03` no bloco 4 e o bloco 5 Mancer. Os cinco relatórios foram aceitos; o usuário confirmou que a iluminação passou a alternar as cores.

O seletor `DPI normally on` (`01 AA 01 FD 00 00 01 03`) com os bytes Standard do Mancer (`01 FF 02`) deixou o LED fixo. Já o seletor Off (`01 AA 00 FD 00 00 01 03`) com os bytes Off (`00 00 00`) apagou a iluminação. Os cinco relatórios foram aceitos nos dois testes.

## Perfil Wave reproduzido

Após a captura, enviei ao Lead C1 a sequência Wave do EvoFox, mantendo os dados do bloco 5 capturados do Mancer:

| Etapa | Interface | Comprimento | Conteúdo |
|---|---|---:|---|
| Seleção do perfil | 1 | 8 | `01 AA 04 FD 06 00 01 03` |
| Seleção do bloco 4 | 1 | 8 | `01 AA 00 00 00 04 00 00` |
| Perfil Wave | 0 | 65 | `WAVE_PROFILE_BLOCK_4` em `mancer_ctl.py` |
| Seleção do bloco 5 | 1 | 8 | `01 AA 00 00 00 05 00 00` |
| Dados do perfil (bloco 5) | 0 | 65 | `PROFILE_BLOCK_5` do Mancer |

O resultado visual confirmou o efeito Wave nesta unidade; isso não confirma RGB personalizado nem os outros modos do Mancer. O comando correspondente é `./mancer_ctl.py --effect wave`.

## Perfil Neon híbrido reproduzido

O perfil Neon usa o seletor EvoFox capturado (`01 AA 05 FD 06 00 01 03`), os bytes Neon do bloco 4 Mancer (`03 10 00` nos índices 11–13) e o bloco 5 Mancer. Os cinco relatórios foram aceitos por `HIDIOCSFEATURE`, e o usuário confirmou que a iluminação mudou. O comando é `./mancer_ctl.py --effect neon`.

## Perfil DPI Breathing híbrido reproduzido

O perfil DPI Breathing usa o seletor EvoFox capturado (`01 AA 02 FD 02 00 01 03`), os bytes de pulsação do bloco 4 Mancer (`02 01 02` nos índices 11–13) e o bloco 5 Mancer. Os cinco relatórios foram aceitos por `HIDIOCSFEATURE`, e o usuário confirmou o efeito pulsante. O comando é `./mancer_ctl.py --effect breathing-dpi`.

## Perfil Cycle Breathing híbrido reproduzido

O perfil Cycle Breathing usa o seletor EvoFox capturado (`01 AA 03 FD 02 00 01 03`), os bytes do modo no bloco 4 Mancer (`02 01 03` nos índices 11–13) e o bloco 5 Mancer. Os cinco relatórios foram aceitos por `HIDIOCSFEATURE`, e o usuário confirmou o ciclo de cores. O comando é `./mancer_ctl.py --effect cycle-breathing`.

## Perfis Standard e Off híbridos reproduzidos

`standard` usa o seletor EvoFox DPI normally on (`01 AA 01 FD 00 00 01 03`) com os bytes Mancer `01 FF 02`; a luz ficou fixa. `off` usa o seletor EvoFox Off (`01 AA 00 FD 00 00 01 03`) com os bytes Mancer `00 00 00`; a luz apagou. Ambos preservam o bloco 5 Mancer e usam os comandos `./mancer_ctl.py --effect standard` e `./mancer_ctl.py --effect off`.

## Níveis de DPI e cores por estágio

### DPI

O bloco 4 guarda oito bytes de DPI consecutivos, nos índices 25–32 do buffer de 65 bytes. O perfil capturado usa unidades de 100 DPI: o valor `08` na etapa 1 corresponde a 800 DPI. Enviei `0C` na mesma posição, mantendo os outros níveis, e o usuário confirmou que o cursor ficou mais rápido em 1200 DPI. Essa é a confirmação física do formato; os outros sete níveis ainda não foram comparados individualmente no mouse.

O configurador oficial limita o controle a 200–12 400 DPI, em passos de 100. A captura do dispositivo contém `7E` em dois estágios (12 600 pela escala observada), acima desse limite. O app preserva esses bytes se os estágios não forem alterados, mas limita novos valores a 12 400 DPI.

O GET continua retornando `EPIPE`, então não há leitura do perfil atual. O controlador salva DPI, cores e mapa de botões em `~/.config/mancer-mouse-linux/profile.json` (ou em `$XDG_CONFIG_HOME/mancer-mouse-linux/profile.json`) para que a próxima gravação não reverta os outros ajustes. Ele também guarda o último modo enviado, que o app restaura ao abrir. Mudanças feitas por outro programa não podem ser detectadas.

### Cores por estágio

O pacote oficial guarda as cores RGB dos oito estágios em `profile.bin`, a partir do offset `0xD0`, com quatro bytes por cor: R, G, B e um byte de preenchimento. O relatório HID do bloco 5 compacta os mesmos valores em tripletos consecutivos, começando no índice 25 do buffer de 65 bytes; a etapa `n` fica nos índices `25 + 3(n - 1)` até `27 + 3(n - 1)`.

Confirmei o empacotamento na cópia isolada do configurador OEM, usando uma DLL de captura que não encaminha comandos ao mouse. Ao trocar a cor da etapa 1 para `#11C9ED`, o bloco 5 mudou os índices 25–27 para `11 C9 ED`, e `profile.bin` mudou em `0xD0–0xD2`. Na etapa 2, a cor `#214365` mudou os índices 28–30 e o offset `0xD4–0xD6`. O bloco 5 Mancer capturado já traz oito tripletos nesse formato: `#FF0000`, `#0000FF`, `#00FF00`, `#FFFF00`, `#FF00FF`, `#00FFFF`, `#FFFFFF` e `#FF8000`.

O controlador aceita `--dpi-color ETAPA=#RRGGBB` e a janela DPI permite escolher a cor de cada estágio. No Lead C1 físico, a etapa 1 verde apareceu no modo Wave. A mesma cor ficou vermelha em Standard e DPI Breathing; por isso, o app seleciona Wave ao aplicar uma cor por estágio. Essa configuração é separada da paleta geral da página de iluminação, que não alterou os relatórios HID nas capturas anteriores. Os outros sete estágios ainda não foram confirmados fisicamente.

## O que foi validado

O script encontra os dois nós HID e envia os relatórios com os comprimentos capturados. Os seletores EvoFox exatos funcionaram para os seis modos e tiveram confirmação visual do usuário. O retorno bem-sucedido do `ioctl` comprova o transporte USB; a observação do usuário confirma o efeito físico. A etapa 1 passou de 800 para 1200 DPI e o cursor ficou mais rápido. A cor verde da etapa 1 apareceu no modo Wave; em Standard, DPI Breathing, Cycle Breathing e Neon, permaneceu vermelha. Os códigos de remapeamento foram capturados no configurador isolado, e o envio foi confirmado no mouse com o botão 7 configurado para Aumentar DPI. As demais ações ainda precisam de confirmação física individual.

## Intensidade, velocidade e cor

O slider Intensity altera o quarto byte do seletor, diretamente de `00` a `FF` (0 a 255). Na captura do configurador, os extremos e o meio produziram `00`, `80` e `FF`. A opção `--intensity` reproduz essa escala nos modos `standard`, `neon` e `wave`. No mouse, intensidade 128 ficou visivelmente abaixo de 255.

O slider Pulsation altera o quinto byte. A captura isolada mostrou estas escalas:

| Modo | Lento | Médio | Rápido |
|---|---:|---:|---:|
| DPI Breathing | `01` | `02` | `04` |
| Cycle Breathing | `01` | `02` | `04` |
| Neon | `07` | `06` | `05` |
| Wave | `0C` | `06` | `05` |

`--speed slow|medium|fast` usa esses valores. A velocidade lenta e rápida foi comparada fisicamente em DPI Breathing e Neon; em ambos, o modo rápido pulsou mais depressa.

Na página de iluminação, os campos e a paleta RGB salvaram a escolha local, mas não mudaram os relatórios HID. Essa paleta geral continua sem um caminho conhecido. As cores dos níveis de DPI usam campos diferentes no bloco 5, descritos acima.

O GET ainda retorna `EPIPE` nesta máquina. Essa consulta não é necessária para reproduzir os SET capturados. O código antigo de cifra V11 e os opcodes curtos `0x09`–`0x0C` foram removidos do caminho de escrita: não aparecem como protocolo confirmado nas capturas.

## Uso

```bash
./mancer_gui.py
./mancer_ctl.py --describe
./mancer_ctl.py --probe
./mancer_ctl.py --effect standard
./mancer_ctl.py --effect standard --intensity 128
./mancer_ctl.py --effect breathing-dpi --speed fast
./mancer_ctl.py --dpi 1=1200
./mancer_ctl.py --dpi-color "1=#00FF00"
./mancer_ctl.py --button 6=scroll-up --button 7=dpi-down
./mancer_ctl.py --effect off
./mancer_ctl.py --effect breathing-dpi
./mancer_ctl.py --effect cycle-breathing
./mancer_ctl.py --effect neon
./mancer_ctl.py --effect wave
```

Todos os seis modos enviam a sequência de cinco chamadas descrita acima. O script localiza as interfaces pelo VID/PID. Se o usuário sem privilégios não puder abrir os nós, aplique as regras udev incluídas no repositório e reconecte o mouse.

## Lacunas restantes

- Semântica dos demais bytes do perfil e associação exata a opções avançadas.
- Leitura de retorno do dispositivo; o GET ainda retorna `EPIPE` nesta máquina.
- Confirmação física das cores dos sete estágios restantes, dos outros sete níveis de DPI e das demais ações de remapeamento.
- Paleta geral de RGB, polling rate, macros e gravação de firmware.
