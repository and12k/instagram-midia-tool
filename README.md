# instagram-midia-tool

Ferramenta em Python para baixar **vídeos (Reels e posts com vídeo)** e
**imagens** do Instagram a partir do link, com nome de asset e pasta de
destino informados a cada pedido.

- Reels/vídeos: baixa sempre **vídeo + áudio** e escolhe a **melhor qualidade**
  pública disponível (preferindo MP4/AAC), **sem redimensionar**.
- Fotos: baixa a maior versão JPEG pública do post (normalmente 1080 px no
  lado maior).
- O código do projeto fica no OneDrive, mas **os assets não**: tudo é salvo na
  pasta de destino informada no pedido. O histórico de downloads fica no disco
  local, em `%LOCALAPPDATA%\midia-tools\downloads.jsonl`.

## Estrutura

```text
instagram-midia-tool/
├── pyproject.toml
├── README.md
├── main.py                  # atalho para rodar pelo PyCharm
├── src/midia/
│   ├── cli.py               # argumentos e saída no terminal
│   ├── configuracao.py      # seletor de formato, timeouts, caminhos
│   ├── modelos.py           # dataclasses do domínio
│   ├── nomes.py             # NomeadorArquivos
│   ├── historico.py         # HistoricoDownloads (JSONL)
│   ├── ffmpeg.py            # localiza ffmpeg/ffprobe e valida o vídeo
│   ├── baixador.py          # BaixadorVideoYtDlp (yt-dlp)
│   ├── imagens.py           # ProcessadorImagem (Pillow)
│   ├── fontes.py            # FonteImagemInstagram (endpoint público)
│   └── servico.py           # ServicoDownloads (orquestra o fluxo)
└── tests/                   # testes com pytest, sem acessar a internet
```

Cada classe tem uma responsabilidade:

| Classe | O que faz |
|---|---|
| `BaixadorVideoYtDlp` | Chama o yt-dlp com impersonação do Chrome, baixa melhor vídeo + melhor áudio e junta em MP4 com ffmpeg |
| `validar_video` | Usa o ffprobe para exigir faixa de vídeo e de áudio; devolve dimensões, duração e codecs |
| `FonteImagemInstagram` | Descobre o código do post e baixa a maior imagem pública via `/p/{código}/media/?size=l` |
| `ProcessadorImagem` | Valida com Pillow, descobre o formato real, converte (opcional) e calcula SHA-256 |
| `NomeadorArquivos` | Normaliza o nome do asset, extrai nome do link e evita sobrescrita (`-2`, `-3`...) |
| `HistoricoDownloads` | Lê/grava o JSONL e informa quais hashes já existem em cada pasta |
| `ServicoDownloads` | Tenta vídeo; se o post não tiver vídeo, busca a imagem; valida, deduplica e salva |

## Pré-requisitos

1. **FFmpeg** (inclui `ffmpeg.exe` e `ffprobe.exe`), necessário para juntar
   vídeo + áudio e validar o arquivo. A ferramenta procura nesta ordem:
   - variáveis `MIDIA_FFMPEG` / `MIDIA_FFPROBE` (caminho do executável) ou
     `MIDIA_FFMPEG_DIR` (pasta);
   - `ffmpeg` / `ffprobe` no `PATH`;
   - pasta local `%LOCALAPPDATA%\midia-tools\bin`.

   Nesta máquina eles já estão em `%LOCALAPPDATA%\midia-tools\bin`. Em outra
   máquina, instale com `winget install Gyan.FFmpeg` ou copie os dois `.exe`
   para essa pasta.

## Instalação (uma vez)

No terminal do PyCharm, com o `.venv` do projeto ativo:

```powershell
python -m pip install -e ".[dev]"
```

## Uso

### Um asset

```powershell
python -m midia baixar --nome "asset 1 - Instagram vídeo" --url "https://www.instagram.com/reel/DhhNsKxBI_F/" --destino "E:\AndVenturas\EngineeringVideos\Bruto\pasta_teste_midia_tool_kit"
```

Saída esperada (vídeo):

```text
Baixando 'asset 1 - Instagram vídeo': https://www.instagram.com/reel/DhhNsKxBI_F/
  OK asset-1-instagram-video.mp4  960x1706  26.5s  (vp9/aac)  3.6 MB  -> E:\...\pasta_teste_midia_tool_kit

Concluído: 1 baixado(s), 0 repetido(s), 0 falha(s)
```

Saída esperada (imagem):

```text
Baixando 'asset 1 - Instagram image': https://www.instagram.com/p/Dhh-yvLI79B/
  OK asset-1-instagram-image.jpg  1080x1297  135 KB  -> E:\...\pasta_teste_midia_tool_kit

Concluído: 1 baixado(s), 0 repetido(s), 0 falha(s)
```

### Vários assets (lote JSON)

Crie um arquivo, por exemplo `lote.json`:

```json
[
  {
    "nome": "asset 1 - Instagram vídeo",
    "url": "https://www.instagram.com/reel/DhhNsKxBI_F/",
    "destino": "E:\\AndVenturas\\EngineeringVideos\\Bruto\\pasta_teste_midia_tool_kit"
  },
  {
    "nome": "asset 1 - Instagram image",
    "url": "https://www.instagram.com/p/Dhh-yvLI79B/",
    "destino": "E:\\AndVenturas\\EngineeringVideos\\Bruto\\pasta_teste_midia_tool_kit"
  }
]
```

E rode:

```powershell
python -m midia baixar --lote lote.json
```

Também é aceito um objeto com a chave `itens` contendo a lista.

### Opções

| Opção | Para que serve |
|---|---|
| `--nome` | Nome do asset; aceita nome simples (`meu-reel`) ou lista de tags (`[video, meu-reel]`) |
| `--url` | Link do post, reel ou foto do Instagram |
| `--destino` | Pasta onde o arquivo será salvo; é criada se não existir |
| `--lote` | Caminho de um JSON com vários pedidos (substitui `--nome/--url/--destino`) |
| `--formato original\|jpg\|png` | Para posts de imagem: mantém o formato ou converte (padrão: `original`) |
| `--min-lado N` | Para posts de imagem: rejeita imagens com menos de N pixels no menor lado (padrão: `0`, desligado) |

## Regras de funcionamento

- **Como o tipo é decidido:** a ferramenta tenta primeiro baixar como vídeo
  (yt-dlp com `--impersonate chrome`). Se o post não tiver vídeo, busca a
  imagem pelo endpoint público do post.
- **Vídeo:** melhor vídeo + melhor áudio, preferindo MP4/AAC; o arquivo é
  apenas remuxado (sem redimensionar, sem recodificar o vídeo). Se o arquivo
  final vier sem faixa de áudio, o pedido falha e nada é salvo.
- **Imagem:** maior JPEG público disponível sem login (`size=l`), com formato
  real detectado pelo Pillow. Em carrossel, baixa a primeira imagem.
- **Nome do asset:** letras minúsculas, sem acentos, espaços viram hífen.
  - `Asset 1 - Instagram vídeo` vira `asset-1-instagram-video`
  - `[Imagem, Foto do Post]` vira `[imagem, foto-do-post]`
- **Mídia repetida:** o SHA-256 do arquivo final é comparado com o histórico
  daquela pasta de destino. Se o mesmo arquivo já existe e está no disco, o
  download é pulado.
- **Nome repetido com mídia diferente:** o novo arquivo recebe `-2`, `-3`...
- **Download em pasta temporária:** o yt-dlp baixa e junta as faixas dentro de
  uma pasta oculta temporária na própria pasta de destino; só o arquivo final
  validado é renomeado para o nome do asset. Em falha, a temporária é apagada.
- **Histórico:** `%LOCALAPPDATA%\midia-tools\downloads.jsonl` (compartilhado
  com os outros midia-tools), fora do OneDrive e fora da pasta de assets.

## Rodar os testes

```powershell
python -m pytest
```

Os testes usam fakes e não acessam a internet nem precisam de FFmpeg real.

## Ainda não faz

- posts privados ou conteúdo que exige login/cookies;
- carrosséis completos (baixa apenas a primeira imagem);
- stories, destaques e perfis inteiros;
- download só de áudio;
- aplicação automática das regras de tags da biblioteca (por enquanto o nome é
  apenas normalizado).
