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

O Report ID inicial dos blocos 4 e 5 é `00`. As tabelas completas usadas pelo controlador estão em `mancer_ctl.py`. O programa preserva os bytes observados e troca apenas os três bytes do modo no bloco 4.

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

## Perfil Wave reproduzido

Após a captura, enviei ao Lead C1 a sequência Wave do EvoFox, mantendo o bloco 5 (mapeamento de botões) capturado do Mancer:

| Etapa | Interface | Comprimento | Conteúdo |
|---|---|---:|---|
| Seleção do perfil | 1 | 8 | `01 AA 04 FD 06 00 01 03` |
| Seleção do bloco 4 | 1 | 8 | `01 AA 00 00 00 04 00 00` |
| Perfil Wave | 0 | 65 | `WAVE_PROFILE_BLOCK_4` em `mancer_ctl.py` |
| Seleção do bloco 5 | 1 | 8 | `01 AA 00 00 00 05 00 00` |
| Mapeamento de botões | 0 | 65 | `PROFILE_BLOCK_5` do Mancer |

O resultado visual confirmou o efeito Wave nesta unidade; isso não confirma RGB personalizado nem os outros modos do Mancer. O comando correspondente é `./mancer_ctl.py --effect wave`.

## Perfil Neon híbrido reproduzido

O perfil Neon usa o seletor EvoFox capturado (`01 AA 05 FD 06 00 01 03`), os bytes Neon do bloco 4 Mancer (`03 10 00` nos índices 11–13) e o bloco 5 Mancer. Os cinco relatórios foram aceitos por `HIDIOCSFEATURE`, e o usuário confirmou que a iluminação mudou. O comando é `./mancer_ctl.py --effect neon`.

## O que foi validado

O script encontra os dois nós HID e envia os relatórios com os comprimentos capturados. `Off` e `Standard` do Mancer retornaram os comprimentos esperados em `HIDIOCSFEATURE`, mas não alteraram a iluminação. A primeira tentativa de Neon, com o prefixo estimado, também não teve efeito. Wave e Neon com o seletor EvoFox exato mudaram a iluminação, segundo a confirmação visual do usuário. O retorno bem-sucedido do `ioctl` comprova o transporte USB; a confirmação visual é a evidência de que esses dois perfis funcionaram.

O GET ainda retorna `EPIPE` nesta máquina. Essa consulta não é necessária para reproduzir os SET capturados. O código antigo de cifra V11 e os opcodes curtos `0x09`–`0x0C` foram removidos do caminho de escrita: não aparecem como protocolo confirmado nas capturas.

## Uso

```bash
./mancer_ctl.py --describe
./mancer_ctl.py --probe
./mancer_ctl.py --effect standard
./mancer_ctl.py --effect off
./mancer_ctl.py --effect breathing-dpi
./mancer_ctl.py --effect cycle-breathing
./mancer_ctl.py --effect neon
./mancer_ctl.py --effect wave
```

Os quatro comandos diretos do Mancer gravam o perfil completo porque o aplicativo oficial envia as sete chamadas em conjunto. `wave` e `neon` usam a sequência alternativa de cinco chamadas documentada acima. Se o usuário sem privilégios não puder abrir os nós, aplique as regras udev incluídas no repositório e reconecte o mouse.

## Lacunas restantes

- Codificação dos controles de cor personalizados.
- Escala completa dos sliders de intensidade/pulsação.
- Semântica dos demais bytes do perfil e associação exata a opções avançadas.
- Leitura de retorno do dispositivo e confirmação visual dos outros efeitos.
- DPI, polling rate, macros e gravação de firmware não foram capturados nem implementados.
