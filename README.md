# LRC Studio

Aplicativo desktop **local e offline** para criar arquivos `.lrc` (letras sincronizadas ou sem sincronia) com interface em português.

- **Sem sincronia:** informe o título e a letra; o app monta `[ti:Título]` + as linhas da letra.
- **Sincronizado:** informe o título e a letra, carregue um áudio e marque cada troca de verso enquanto a música toca dentro do próprio app.
- **Biblioteca e edição:** guarda os `.lrc` salvos, vincula áudios e permite reabrir um arquivo existente no Estúdio para editar a letra, adicionar sincronização ou ajustar apenas um trecho sem perder as marcações restantes.
- **Aparência e acessibilidade:** tamanhos de fonte e cores configuráveis para interface/menus, editor de letras, leitor de versos e prévia `.lrc`, com presets prontos (incluindo **Letras grandes (4K)**) e aplicação ao vivo.

Tudo roda no seu computador: nenhum dado é enviado para a internet. Arquivos novos só são gravados no destino escolhido no diálogo de salvar; ao editar um arquivo pela Biblioteca, apenas aquele próprio arquivo é atualizado ao clicar em **Salvar alterações**.

## Como executar

### Instalação em um clique (Windows 10/11 e Linux)

O instalador verifica o sistema operacional, instala o que estiver faltando (Python, bibliotecas do sistema, PySide6 e PyInstaller), gera o executável compatível com o sistema e cria o ícone **LRC Studio** na Área de Trabalho (e no Menu Iniciar / menu de aplicativos).

É preciso ter internet na primeira vez (para baixar dependências) e espaço em disco para o executável.

#### Windows 10/11 (64 bits)

Dê dois cliques em **`instalar.bat`** na pasta `lrc-studio/`.

- Se o Python 3.10+ não estiver instalado, o instalador tenta instalá-lo pelo `winget` ou pelo instalador oficial do Python 3.12 (sem exigir administrador).
- Cria/reaproveita o `.venv`, instala PySide6 e PyInstaller e gera `dist\LRC Studio.exe`.
- Copia o executável para `%LOCALAPPDATA%\Programs\LRC Studio\LRC Studio.exe` e cria os atalhos **LRC Studio** na Área de Trabalho e no Menu Iniciar.
- Se o LRC Studio estiver aberto durante uma atualização, o instalador fecha o app para substituir o executável.

#### Linux (Zorin OS, Ubuntu, Debian, Fedora, Arch e derivados)

Dê permissão de execução (só é necessário uma vez) e depois dê dois cliques em **`instalar.sh`** escolhendo **Executar como programa**, ou rode no terminal:

```bash
cd lrc-studio
chmod +x instalar.sh
./instalar.sh
```

- Detecta a distribuição e instala pelo gerenciador de pacotes (`apt`, `dnf`, `pacman` ou `zypper`) o Python, o `venv` e as bibliotecas gráficas do Qt (`libxcb-cursor0`, `libxkbcommon-x11-0`, `libegl1`, `libgl1` etc.), pedindo a senha do `sudo` quando necessário.
- Se a distribuição tiver só Python anterior ao 3.10 (por exemplo, Zorin 16/Ubuntu 20.04), baixa automaticamente um Python 3.12 na pasta do usuário usando o `uv`.
- Cria/reaproveita o `.venv`, instala PySide6 e PyInstaller e gera `dist/LRC Studio`.
- Instala o executável em `~/.local/opt/lrc-studio/lrc-studio` e cria o atalho **LRC Studio** na Área de Trabalho (`LRC Studio.desktop`) e no menu de aplicativos.

> **Se o arquivo `instalar.sh` não abrir com dois cliques** (alguns gerenciadores de arquivos abrem scripts no editor), use `bash instalar.sh` no terminal ou clique com o botão direito → **Executar como programa**. Se você for subir o projeto para o GitHub pelo Windows, rode `git add --chmod=+x instalar.sh` antes do commit para guardar a permissão de execução no Git.

> **Windows 7/8:** não é compatível com a tecnologia atual do LRC Studio (Python 3.10+ e Qt 6/PySide6 exigem Windows 10 ou 11 de 64 bits). O `instalar.bat` detecta o Windows 7/8 e mostra um aviso claro em vez de tentar instalar. Se o notebook com Windows 7 for de 64 bits, uma alternativa é instalar o Zorin OS nele e usar o instalador do Linux.

### Executável pronto (Windows)

Se a pasta `dist/` já tiver sido gerada (veja [Como gerar o executável](#como-gerar-o-executável)) ou depois de rodar o instalador, basta abrir o atalho **LRC Studio** na Área de Trabalho ou:

```
dist\LRC Studio.exe
```

Também é possível usar `iniciar.bat` ou `run.ps1`, que preferem o `.venv` do projeto e, na falta dele, abrem o executável.

### A partir do código-fonte

Requisitos: **Python 3.10 ou superior** (testado com Python 3.12 no Windows).

```powershell
cd lrc-studio
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m lrcstudio
```

Ou, depois de instalar as dependências, dê dois cliques em `iniciar.bat` (ou execute `powershell -ExecutionPolicy Bypass -File run.ps1`).

## Como usar

### Modo sem sincronia

1. Digite o **título da música**.
2. Cole ou digite a **letra** — uma linha por verso; linhas em branco e espaços extras são ignorados.
3. A prévia ao lado mostra exatamente o conteúdo do arquivo e o nome sugerido (`Título.lrc`). O botão **Copiar** copia a prévia.
4. Clique em **Salvar .lrc**, escolha onde salvar. Se você digitar um nome sem extensão, o app acrescenta `.lrc` automaticamente.

Exemplo gerado:

```lrc
[ti:Evidências]
Quando eu digo que deixei de te amar
É porque eu te amo demais
```

### Título automático pelo nome do áudio

No modo **Sincronizado**, ao lado de **Título da música** aparece a chavinha **Usar nome do áudio** (no modo sem sincronia ela fica oculta e o campo de título é sempre editável):

- **Desligada (padrão):** você digita qualquer título no campo.
- **Ligada:** o texto que você digitou é apagado, o campo fica bloqueado para edição e passa a mostrar o nome do arquivo de áudio, sem a extensão (por exemplo, `Evidências.mp3` → `Evidências`). Se você trocar o áudio, o título muda junto.
- Ao desligar a chavinha, o campo volta a ser editável mantendo o nome atual, pronto para você digitar outro título.
- Se nenhum áudio estiver carregado quando a chavinha for ligada, o campo fica vazio e bloqueado com o aviso “Escolha um áudio para usar o nome como título.”; assim que um áudio for carregado, o título é preenchido automaticamente.
- Clicar no texto **Usar nome do áudio** funciona do mesmo jeito que clicar na chavinha.
- Ao passar para **Sem sincronia**, a chavinha some e o campo é desbloqueado mantendo o nome que estava preenchido; ao voltar para **Sincronizado**, ela reaparece desligada.

### Modo sincronizado

1. Preencha o título (ou ligue a chavinha **Usar nome do áudio**) e a letra.
2. Escolha **Sincronizado** no topo.
3. Escolha um arquivo de áudio pelo botão **Escolher áudio** (ou arraste o arquivo para a janela).
4. Pressione **P** (ou o botão de play) para tocar e use **Espaço** a cada troca de verso. Cada toque marca o próximo verso pendente no tempo atual da música.
5. Ao terminar, clique em **Salvar .lrc**. Se ainda faltar algum verso, o app avisa quantos faltam.

O arquivo gerado inclui o tempo de cada verso no formato `[mm:ss.xx]` e a duração do áudio em `[length:mm:ss]`:

```lrc
[ti:Evidências]
[length:00:12]
[00:00.60]Quando eu digo que deixei de te amar
[00:00.91]É porque eu te amo demais
```

Detalhes do modo sincronizado:

- A marcação usa o tempo do áudio em reprodução; pausado, usa a posição atual (inclusive após arrastar a barra de progresso).
- **Não é possível marcar um verso em um tempo anterior ao último verso marcado** — o botão e o indicador explicam o motivo. O mesmo tempo do último verso é permitido.
- **Desfazer** (ou `Ctrl+Z`) remove apenas a última marcação; **Recomeçar** remove todas.
- Ao criar um `.lrc` novo, alterar a letra de forma que os versos mudem (ou trocar o áudio) reinicia as marcações, com um aviso. Inserir ou remover linhas em branco e espaços não altera os versos e preserva as marcações. Ao editar um arquivo existente pela Biblioteca, as marcações já existentes são mantidas ao alterar a letra ou trocar o áudio (veja [Editar um `.lrc` existente](#editar-um-lrc-existente)).
- A velocidade de reprodução pode ser ajustada em `0,75x`, `1,0x`, `1,25x` ou `1,5x`.

### Biblioteca

O botão **Ir para biblioteca** no cabeçalho abre uma tela separada que guarda os caminhos dos `.lrc` salvos pelo app (o botão vira **Ir para estúdio** para voltar; o Estúdio continua do jeito que estava).

- **Salvamento automático:** todo `.lrc` salvo no Estúdio entra na Biblioteca com o caminho completo. Nos arquivos sincronizados, o nome e o caminho completo do áudio usado como base também ficam registrados.
- **Lista e prévia:** cada item mostra o nome da música, o nome do arquivo, se é **Sincronizado** ou **Sem sincronia**, o áudio base (quando sincronizado) e as tags. Ao selecionar, o painel da direita mostra o conteúdo do `.lrc`, a pasta onde ele está e um resumo de versos/caracteres.
- **Busca e filtros:** pesquise por título, nome do arquivo, áudio, tag ou letra (a busca ignora acentos e maiúsculas) e filtre por **Todos os arquivos / Sincronizados / Sem sincronia** e por tag. **Limpar filtros** desfaz tudo de uma vez.
- **Tags:** digite tags separadas por vírgula no campo **Tags** (ex.: `forró, 90s, favorita`) e clique em **Aplicar** (ou pressione Enter). Elas ficam salvas e aparecem como filtros.
- **Adicionar outros LRCs:** inclui na Biblioteca arquivos `.lrc` que já existem no computador, sem precisar salvar de novo. Se o `.lrc` for sincronizado e houver um áudio com o mesmo nome na mesma pasta, o app registra esse áudio automaticamente; arquivos repetidos não são duplicados.
- **Editar no Estúdio:** abre o `.lrc` selecionado no Estúdio para edição, sem criar um arquivo novo. Veja os detalhes abaixo.
- **Remover:** tira o item apenas da Biblioteca — o arquivo `.lrc` continua salvo no computador. Use **Abrir pasta** para localizá-lo no Explorer.
- **Arquivo movido ou apagado:** ao abrir o app (ou entrar na Biblioteca), se algum caminho salvo não existir mais, o item é removido da tela e um aviso aparece: *“Parece que o arquivo ‘…’ foi movido ou apagado e saiu da Biblioteca.”*

A lista da Biblioteca fica guardada localmente nas preferências do usuário (`QSettings`) e não altera nem move seus arquivos.

### Editar um `.lrc` existente

Na Biblioteca, selecione um arquivo e clique em **Editar no Estúdio**. O botão de salvar vira **Salvar alterações** e grava exatamente no mesmo arquivo (sem abrir o diálogo de salvar e sem criar outro `.lrc`). O botão **Novo arquivo**, que aparece no topo do Estúdio durante a edição, sai do modo de edição e volta para um arquivo em branco.

- **Arquivo sincronizado:** todos os tempos já existentes são carregados de uma vez, sem precisar marcar tudo de novo. Se o áudio vinculado estiver salvo na Biblioteca (ou houver um áudio com o mesmo nome ao lado do `.lrc`), ele é carregado automaticamente; se não existir, o Estúdio avisa e você escolhe o áudio pelo botão **Escolher áudio** (ou arrastando). O vínculo com o áudio fica salvo na Biblioteca assim que você o escolhe.
- **Ajustar um verso só:** clique em um verso já marcado. O áudio pula para o tempo atual dele e o botão principal vira **Remarcar verso N**. Toque a música até o ponto certo e pressione `Espaço` (ou clique no botão) para aplicar o tempo atual só àquele verso; os demais continuam iguais. O novo tempo precisa ficar entre o verso anterior e o próximo (o app explica quando não cabe). Clique no verso de novo para desmarcá-lo.
- **Remarcar um trecho:** com um verso selecionado, clique em **Remarcar daqui**. As marcações daquele verso em diante são apagadas e os versos anteriores são mantidos; o áudio volta para o início do trecho para você marcar novamente com `Espaço`.
- **Arquivo sem sincronia:** abra no Estúdio, mude para **Sincronizado**, escolha o áudio, marque os versos e clique em **Salvar alterações**. O próprio arquivo sem sincronia ganha os tempos e a duração, mantendo título, letra e tags.
- **Alterar letra ou áudio:** durante a edição, mudar o texto dos versos ou trocar o áudio não apaga as marcações existentes; elas continuam alinhadas aos versos. Se você acrescentar versos novos, só eles ficam pendentes para marcar. Se apagar versos marcados, as marcações correspondentes a eles são removidas.
- **Metadados preservados:** tags extras do arquivo original (como `[ar:Artista]` e `[al:Álbum]`) e a duração `[length]` são mantidas ao salvar a edição, mesmo que você ainda não tenha vinculado um áudio. Ao vincular um áudio, a duração passa a ser a do áudio carregado.

### Aparência e acessibilidade (incluindo monitores 4K)

O botão **Aparência** no cabeçalho (disponível tanto no Estúdio quanto na Biblioteca) abre o painel de personalização visual. As mudanças aparecem na hora, com prévia dentro do próprio painel; **Aplicar** salva as preferências e **Cancelar** desfaz o que foi alterado nessa janela.

- **Geral:** presets `Padrão escuro`, `Letras grandes (4K)`, `Alto contraste` e `Tema claro`; tamanho da fonte da interface e menus; cores do fundo da janela, cartões e abas, campos e menus suspensos, bordas, texto principal, texto secundário e cor de destaque (botões, foco e seleção).
- **Editor de letras:** tamanho da fonte e cores de fundo e do texto do campo onde a letra é digitada.
- **Leitor de letras:** tamanho da fonte dos versos e cores separadas para letra ainda não marcada, letra do verso atual, letra já marcada, fundo do leitor, fundo do verso atual, fundo do verso selecionado, destaque do verso atual/seleção e destaque dos versos marcados (tempo e ✓).
- **Prévia `.lrc`:** tamanho da fonte, fundo e cor do texto da prévia do arquivo.
- **Restaurar padrão:** volta às cores e aos tamanhos originais.

Os tamanhos vão de 10 a 30 px (interface e menus), 10 a 44 px (editor), 10 a 48 px (leitor) e 10 a 36 px (prévia). O preset **Letras grandes (4K)** já aumenta todos de uma vez; os controles do player e do leitor (tempo, velocidade, botões, colunas de tempo/ícone e espaçamento dos versos) crescem junto para evitar cortes e melhorar a leitura em monitores de alta resolução. As preferências ficam guardadas localmente nas configurações do usuário (`QSettings`) e são restauradas na próxima abertura do app.

### Atalhos do modo sincronizado

Os atalhos valem quando o foco **não** está em um campo de texto:

| Tecla | Ação |
| --- | --- |
| `Espaço` | Marcar o próximo verso (ou remarcar o verso selecionado) |
| `P` | Tocar / pausar |
| `←` / `→` | Voltar / avançar 5 segundos |
| `Home` | Voltar ao início |
| `Ctrl+Z` | Desfazer a última marcação |

### Formatos de áudio aceitos

`MP3`, `FLAC`, `WAV`, `OGG`, `M4A`, `MP4`, `AAC`, `OPUS` e `WMA`. A reprodução usa o QtMultimedia (backend FFmpeg incluído no PySide6); MP3, FLAC, WAV, OGG e M4A foram testados com áudio real. Em arquivos `MP4`, o app usa a faixa de áudio do vídeo (o vídeo em si não é exibido), então também é possível sincronizar letras com clipes ou vídeos MP4.

## Sobre o arquivo `.lrc`

- Gravado em **UTF-8 sem BOM**, com quebras de linha `\n`.
- O título é escrito em `[ti:...]`; um `]` no título vira `)` para não quebrar o marcador.
- Ao editar um arquivo existente, metadados extras reconhecidos (`[ar:...]`, `[al:...]`, `[offset:...]` etc.) são preservados; linhas com vários tempos `[mm:ss.xx][mm:ss.yy]` são abertas como versos repetidos, um por tempo.
- Nomes de arquivo sugeridos preservam acentos, trocam caracteres inválidos do Windows (`\ / : * ? " < > |`) por espaço e evitam nomes reservados (`CON`, `NUL` etc.).
- A gravação é atômica (arquivo temporário na mesma pasta e depois substituição), evitando arquivos `.lrc` pela metade em caso de erro.
- A última pasta usada para salvar e para escolher áudio é lembrada entre execuções.

## Testes

O projeto tem 153 testes automatizados (núcleo, gravação de arquivos, Biblioteca, edição de `.lrc`, aparência personalizada e interface com player simulado):

```powershell
cd lrc-studio
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest
```

Os testes de interface usam a plataforma `offscreen` do Qt (configurada em `tests/conftest.py`), então não abrem janelas.

## Como gerar o executável

O instalador (`instalar.bat` / `instalar.sh`) já faz tudo automaticamente. Para gerar o executável manualmente depois de preparar o ambiente de desenvolvimento (`requirements-dev.txt` ou `requirements-build.txt`):

**Windows:**

```powershell
cd lrc-studio
powershell -ExecutionPolicy Bypass -File scripts\build.ps1
```

**Linux:**

```bash
cd lrc-studio
./scripts/build_linux.sh
```

Os scripts geram `assets/icon.ico` / `assets/icon.png` a partir do logotipo desenhado no app (via `scripts/make_icon.py`) e empacotam tudo com PyInstaller em um único arquivo:

```
dist\LRC Studio.exe    # Windows
dist/LRC Studio        # Linux
```

O executável já inclui o Python, o PySide6 e os plugins de multimídia necessários. No Windows ele é `--windowed` (sem janela de console).

## Estrutura do projeto

```
lrc-studio/
├─ lrcstudio/
│  ├─ app.py              # criação do QApplication e entrada principal
│  ├─ __main__.py         # permite "python -m lrcstudio"
│  ├─ core/               # lógica pura, sem Qt (fácil de testar)
│  │  ├─ lyrics.py        # versos, título e nomes de arquivo seguros
│  │  ├─ lrc.py           # formatação dos arquivos com/sem sincronia
│  │  ├─ sync.py          # sessão de marcação (marcar, desfazer, ordem)
│  │  ├─ library.py       # parsing do .lrc, tags e Biblioteca em JSON
│  │  ├─ appearance.py    # preferências de aparência, validação e presets
│  │  └─ files.py         # gravação atômica em UTF-8
│  └─ ui/                 # interface PySide6
│     ├─ main_window.py   # janela principal, atalhos, salvar, arrastar/soltar
│     ├─ library_page.py  # tela da Biblioteca (lista, filtros, tags, prévia)
│     ├─ audio.py         # AudioPlayer sobre QMediaPlayer
│     ├─ audio_card.py    # cartão de seleção do áudio
│     ├─ appearance_dialog.py # painel de fontes, cores, presets e prévia ao vivo
│     ├─ verse_list.py    # lista de versos (pendente/atual/marcado)
│     ├─ widgets.py       # botões, seletor de modo, slider, toast e ícones dinâmicos
│     ├─ icons.py         # ícones SVG desenhados em tempo de execução
│     ├─ logo.py          # logotipo pintado com QPainter
│     └─ theme.py         # tema dinâmico: paleta, fontes e folha de estilo
├─ tests/                 # testes com pytest
├─ scripts/
│  ├─ make_icon.py        # gera assets/icon.ico e assets/icon.png
│  ├─ build.ps1           # empacota com PyInstaller no Windows
│  ├─ build_linux.sh      # empacota com PyInstaller no Linux
│  ├─ install_windows.ps1 # instalador do Windows (usado por instalar.bat)
│  └─ install_linux.sh    # instalador do Linux (usado por instalar.sh)
├─ assets/                # ícones do app
├─ lrc_studio.py          # ponto de entrada do PyInstaller
├─ instalar.bat           # instalador de um clique (Windows 10/11)
├─ instalar.sh            # instalador de um clique (Linux)
├─ iniciar.bat / run.ps1  # atalhos para abrir o app
├─ pyproject.toml
├─ requirements.txt
├─ requirements-build.txt # PySide6 + PyInstaller (usado pelos instaladores)
└─ requirements-dev.txt
```

## Observações

- Interface e mensagens em português do Brasil.
- O app não acessa a rede e não envia telemetria.
- Preferências (últimas pastas), a lista da Biblioteca e a aparência personalizada ficam no `QSettings` do usuário.
- Este projeto é independente e não interfere no `ImageBox` nem em outros projetos no computador.
