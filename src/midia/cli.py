"""Interface de linha de comando do instagram-midia-tool."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .baixador import BaixadorVideoYtDlp
from .configuracao import caminho_historico_padrao
from .ffmpeg import validar_video
from .fontes import FonteImagemInstagram
from .historico import HistoricoDownloads
from .imagens import FORMATOS_DE_SAIDA, ProcessadorImagem
from .modelos import (
    OpcoesImagem,
    PedidoAsset,
    ResultadoAsset,
    ResumoDownloads,
    StatusAsset,
)
from .nomes import NomeadorArquivos
from .servico import ServicoDownloads


def _configurar_saida_utf8() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except (AttributeError, OSError, ValueError):
        pass


def _criar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="midia",
        description=(
            "Baixa vídeos (Reels e posts com vídeo) e imagens do Instagram "
            "na melhor qualidade pública disponível."
        ),
    )
    subparsers = parser.add_subparsers(dest="comando", required=True)

    baixar = subparsers.add_parser(
        "baixar",
        help="baixa um asset ou um lote de assets",
        description=(
            "Baixa um asset informando nome, link e pasta de destino, "
            "ou vários assets de uma vez usando um arquivo JSON de lote. "
            "Links de reel/vídeo são baixados com áudio; links de foto "
            "são baixados como imagem."
        ),
    )
    baixar.add_argument(
        "--nome",
        help=(
            "nome do asset; aceita nome simples (meu-reel) ou lista de tags "
            "da biblioteca ([video, meu-reel])"
        ),
    )
    baixar.add_argument("--url", help="link do post, reel ou foto do Instagram")
    baixar.add_argument(
        "--destino",
        help="pasta onde o asset será salvo (é criada se não existir)",
    )
    baixar.add_argument(
        "--lote",
        type=Path,
        help=(
            "arquivo JSON com uma lista de objetos {nome, url, destino}; "
            "use no lugar de --nome/--url/--destino"
        ),
    )
    baixar.add_argument(
        "--formato",
        choices=FORMATOS_DE_SAIDA,
        default="original",
        help="para posts de imagem: manter o formato ou converter para jpg/png (padrão: original)",
    )
    baixar.add_argument(
        "--min-lado",
        type=int,
        default=0,
        help="para posts de imagem: menor lado mínimo em pixels; 0 desliga (padrão: 0)",
    )
    baixar.add_argument(
        "--historico",
        type=Path,
        default=None,
        help=argparse.SUPPRESS,
    )
    return parser


def _carregar_pedidos(
    args: argparse.Namespace, parser: argparse.ArgumentParser
) -> list[PedidoAsset]:
    campos_inline = (args.nome, args.url, args.destino)

    if args.lote is not None:
        if any(valor is not None for valor in campos_inline):
            parser.error(
                "use --lote OU --nome/--url/--destino, não os dois juntos"
            )
        return _carregar_lote(args.lote, parser)

    if not all(valor is not None and str(valor).strip() for valor in campos_inline):
        parser.error(
            "informe --nome, --url e --destino (ou use --lote ARQUIVO.json)"
        )

    return [
        PedidoAsset(
            nome=str(args.nome).strip(),
            url=str(args.url).strip(),
            destino=Path(str(args.destino).strip()),
        )
    ]


def _carregar_lote(
    caminho: Path, parser: argparse.ArgumentParser
) -> list[PedidoAsset]:
    try:
        conteudo = caminho.read_text(encoding="utf-8-sig")
    except OSError as exc:
        parser.error(f"não foi possível ler o lote {caminho}: {exc}")

    try:
        dados = json.loads(conteudo)
    except json.JSONDecodeError as exc:
        parser.error(f"o lote {caminho} não é um JSON válido: {exc}")

    if isinstance(dados, dict):
        dados = dados.get("itens")
    if not isinstance(dados, list) or not dados:
        parser.error(
            "o lote deve ser uma lista JSON não vazia de objetos "
            "{nome, url, destino}"
        )

    pedidos: list[PedidoAsset] = []
    for indice, item in enumerate(dados, 1):
        if not isinstance(item, dict):
            parser.error(f"item {indice} do lote não é um objeto JSON")

        faltando = []
        for campo in ("nome", "url", "destino"):
            valor = item.get(campo)
            if valor is None or not str(valor).strip():
                faltando.append(campo)
        if faltando:
            parser.error(
                f"item {indice} do lote sem campo obrigatório: "
                + ", ".join(faltando)
            )

        pedidos.append(
            PedidoAsset(
                nome=str(item["nome"]).strip(),
                url=str(item["url"]).strip(),
                destino=Path(str(item["destino"]).strip()),
            )
        )
    return pedidos


def _criar_servico(
    historico_path: Path, opcoes_imagem: OpcoesImagem
) -> ServicoDownloads:
    return ServicoDownloads(
        baixador=BaixadorVideoYtDlp(impersonar="chrome"),
        validador=validar_video,
        fonte_imagem=FonteImagemInstagram(),
        processador=ProcessadorImagem(),
        nomeador=NomeadorArquivos(padrao="video"),
        historico=HistoricoDownloads(historico_path),
        opcoes_imagem=opcoes_imagem,
    )


def _formatar_tamanho(total: int) -> str:
    if total < 1024:
        return f"{total} B"
    if total < 1024 * 1024:
        return f"{total / 1024:.0f} KB"
    return f"{total / (1024 * 1024):.1f} MB"


def _imprimir_resultado(resultado: ResultadoAsset) -> None:
    if resultado.status is StatusAsset.BAIXADO and resultado.arquivo is not None:
        largura = resultado.largura or 0
        altura = resultado.altura or 0
        tamanho = _formatar_tamanho(resultado.tamanho_bytes or 0)
        if resultado.duracao_segundos is not None:
            codecs = (
                f"  ({resultado.codec_video}/{resultado.codec_audio})"
                if resultado.codec_video
                else ""
            )
            print(
                f"  OK {resultado.arquivo.name}  {largura}x{altura}  "
                f"{resultado.duracao_segundos:.1f}s{codecs}  {tamanho}  "
                f"-> {resultado.arquivo.parent}"
            )
        else:
            print(
                f"  OK {resultado.arquivo.name}  {largura}x{altura}  "
                f"{tamanho}  -> {resultado.arquivo.parent}"
            )
    elif resultado.status is StatusAsset.REPETIDO and resultado.arquivo is not None:
        print(f"  [pular] {resultado.arquivo.name}: {resultado.mensagem}")
    else:
        print(f"  [falha] {resultado.pedido.nome}: {resultado.mensagem}")


def _executar_baixar(
    args: argparse.Namespace, parser: argparse.ArgumentParser
) -> int:
    pedidos = _carregar_pedidos(args, parser)
    historico_path = args.historico or caminho_historico_padrao()
    opcoes_imagem = OpcoesImagem(formato=args.formato, min_lado=args.min_lado)
    servico = _criar_servico(historico_path, opcoes_imagem)

    resultados: list[ResultadoAsset] = []
    total = len(pedidos)
    for indice, pedido in enumerate(pedidos, 1):
        prefixo = f"[{indice}/{total}] " if total > 1 else ""
        print(f"{prefixo}Baixando {pedido.nome!r}: {pedido.url}")
        resultado = servico.baixar_um(pedido)
        _imprimir_resultado(resultado)
        resultados.append(resultado)

    resumo = ResumoDownloads(resultados=tuple(resultados))
    print(
        f"\nConcluído: {resumo.baixados} baixado(s), "
        f"{resumo.repetidos} repetido(s), {resumo.falhas} falha(s)"
    )
    return 0 if resumo.sucesso else 1


def main(argv: Sequence[str] | None = None) -> int:
    _configurar_saida_utf8()
    parser = _criar_parser()
    args = parser.parse_args(argv)

    if args.comando == "baixar":
        return _executar_baixar(args, parser)

    parser.error("comando inválido")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
