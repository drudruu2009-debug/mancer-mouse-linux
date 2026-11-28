# Mancer Mouse Linux Controller (`04d9:a09e`)

> [!WARNING]
> **Status do Projeto: Em Desenvolvimento (WIP / Experimental)**  
> Este projeto é uma ferramenta de engenharia reversa para controlar mouses Mancer no Linux sem precisar do software do Windows. Funções básicas de LED e DPI já funcionam; macros e polling rate ainda estão em desenvolvimento.

---

## 🎮 Modelos Compatíveis

- **Mouse:** Mancer Lead C1 RGB (`MCR-LDC1-RGB01`) e mouses OEM equivalentes com chip Holtek (`04d9:a09e`).

---

## 🚦 O que já funciona?

- ✅ Mudar cor do LED para qualquer cor (#Hexadecimal)
- ✅ Efeitos de luz: estático (`steady`) ou respirando (`breathing`)
- ✅ Níveis de brilho: desligado, fraco, médio e forte
- ✅ Trocar estágio de DPI (1 ao 7)
- ⏳ *Em desenvolvimento:* Customizar os valores exatos de DPI (ex: 800, 1600), polling rate e botões laterais.

---

## 🛠️ Passo a Passo de Instalação (Muito Simples)

Você não precisa compilar nada nem instalar bibliotecas pesadas. O script usa apenas o Python padrão do Linux.

### Passo 1: Baixar o projeto
Abra o seu terminal e rode:
```bash
git clone https://github.com/drudruu2009-debug/mancer-mouse-linux.git
cd mancer-mouse-linux
```

---

### Passo 2: Dar permissão para rodar sem `sudo` (Recomendado)
Por padrão, o Linux não deixa programas comuns mexerem direto nos dispositivos USB sem permissão de administrador (`sudo`). 

Para poder usar o script direto sem digitar senha toda vez, copie a regra com este comando:
```bash
sudo cp udev/99-mancer-mouse.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules && sudo udevadm trigger
```

> **Dica:** Depois de rodar os dois comandos acima, **desconecte o mouse da porta USB e conecte novamente** para o Linux aplicar a permissão.

---

## 🎯 Como Usar (Exemplos Práticos)

Dentro da pasta do projeto (`mancer-mouse-linux`), execute:

### 1. Testar se o mouse está conectado e respondendo:
```bash
./mancer_ctl.py --demo
```
*(O mouse vai passar por várias cores automaticamente: vermelho, verde, azul, roxo, etc.)*

### 2. Mudar a cor do LED:
Basta colocar o código hexadecimal da cor que você quer:
```bash
# Deixar Vermelho
./mancer_ctl.py --color "#FF0000" --effect steady

# Deixar Ciano / Azul Claro
./mancer_ctl.py --color "#00E5FF" --effect steady

# Deixar Roxo com efeito respirando (pulsando)
./mancer_ctl.py --color "#8A2BE2" --effect breathing
```

### 3. Ajustar o brilho:
Opções disponíveis: `off` (desligado), `low` (fraco), `medium` (médio), `high` (forte):
```bash
# Desligar o LED completamente
./mancer_ctl.py --brightness off

# Brilho máximo
./mancer_ctl.py --brightness high
```

### 4. Mudar o estágio de DPI:
Escolha um número de 1 a 7:
```bash
./mancer_ctl.py --dpi 2
```

---

## ❓ Problemas Comuns

- **"ERRO: Mouse 04d9:a09e nao encontrado!"**
  - Verifique se o mouse está plugado. Rode `lsusb` no terminal e procure por uma linha com `04d9:a09e`.
- **"Permission denied" ao rodar:**
  - Você esqueceu do Passo 2 ou não tirou e colocou o mouse da porta USB. Como teste rápido, tente rodar com `sudo ./mancer_ctl.py --demo`.

---

## 📄 Licença
Distribuído sob a licença MIT.
