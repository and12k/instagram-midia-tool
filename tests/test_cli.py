import json
from pathlib import Path

import pytest

from midia import cli
from midia.modelos import OpcoesImagem, PedidoAsset, ResultadoAsset, StatusAsset


def test_sem_argumentos_obrigatorios_retorna_erro(capsys) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main(["baixar"])
    assert exc.value.code == 2
    assert "informe --nome, --url e --destino" in capsys.readouterr().err


def test_lote_e_campos_inline_juntos_dao_erro(tmp_path: Path, capsys) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main(["baixar", "--lote", str(tmp_path / "lote.json"), "--nome", "casa"])
    assert exc.value.code == 2
    assert "não os dois juntos" in capsys.readouterr().err


def test_lote_com_item_faltando_campo(tmp_path: Path, capsys) -> None:
    lote = tmp_path / "lote.json"
    lote.write_text(
        json.dumps([{"nome": "casa", "url": "https://instagram.com/p/abc/"}]),
        encoding="utf-8",
    )
    with pytest.raises(SystemExit) as exc:
        cli.main(["baixar", "--lote", str(lote)])
    assert exc.value.code == 2
    assert "destino" in capsys.readouterr().err


class ServicoFalso:
    def __init__(self, resultados: dict[str, ResultadoAsset]) -> None:
        self.resultados = resultados
        self.pedidos: list[PedidoAsset] = []

    def baixar_um(self, pedido: PedidoAsset) -> ResultadoAsset:
        self.pedidos.append(pedido)
        return self.resultados[pedido.url]


def test_cli_baixa_reel_e_imagem(monkeypatch, tmp_path: Path, capsys) -> None:
    destino = tmp_path / "Assets"
    pedido_video = PedidoAsset("asset 1 - Instagram vídeo", "https://instagram.com/reel/a/", destino)
    pedido_imagem = PedidoAsset("asset 1 - Instagram image", "https://instagram.com/p/b/", destino)
    servico = ServicoFalso(
        {
            pedido_video.url: ResultadoAsset(
                pedido=pedido_video,
                status=StatusAsset.BAIXADO,
                arquivo=destino / "asset-1-instagram-video.mp4",
                largura=960,
                altura=1706,
                tamanho_bytes=3 * 1024 * 1024,
                duracao_segundos=26.5,
                codec_video="vp9",
                codec_audio="aac",
            ),
            pedido_imagem.url: ResultadoAsset(
                pedido=pedido_imagem,
                status=StatusAsset.BAIXADO,
                arquivo=destino / "asset-1-instagram-image.jpg",
                largura=1080,
                altura=1297,
                tamanho_bytes=138164,
            ),
        }
    )
    visto: dict[str, object] = {}

    def fake_criar_servico(historico, opcoes_imagem):
        visto["opcoes"] = opcoes_imagem
        return servico

    monkeypatch.setattr(cli, "_criar_servico", fake_criar_servico)

    codigo = cli.main(
        [
            "baixar",
            "--nome",
            "asset 1 - Instagram vídeo",
            "--url",
            "https://instagram.com/reel/a/",
            "--destino",
            str(destino),
            "--formato",
            "jpg",
            "--historico",
            str(tmp_path / "h.jsonl"),
        ]
    )
    assert codigo == 0
    saida = capsys.readouterr().out
    assert "OK asset-1-instagram-video.mp4  960x1706  26.5s  (vp9/aac)  3.0 MB" in saida
    assert visto["opcoes"] == OpcoesImagem(formato="jpg", min_lado=0)

    codigo = cli.main(
        [
            "baixar",
            "--nome",
            "asset 1 - Instagram image",
            "--url",
            "https://instagram.com/p/b/",
            "--destino",
            str(destino),
            "--historico",
            str(tmp_path / "h.jsonl"),
        ]
    )
    assert codigo == 0
    saida = capsys.readouterr().out
    assert "OK asset-1-instagram-image.jpg  1080x1297  135 KB" in saida
    assert "Concluído: 1 baixado(s), 0 repetido(s), 0 falha(s)" in saida


def test_cli_baixa_lote_json(monkeypatch, tmp_path: Path, capsys) -> None:
    destino = tmp_path / "Assets"
    lote = tmp_path / "lote.json"
    lote.write_text(
        json.dumps(
            [
                {"nome": "a", "url": "https://instagram.com/reel/a/", "destino": str(destino)},
                {"nome": "b", "url": "https://instagram.com/p/b/", "destino": str(destino)},
            ]
        ),
        encoding="utf-8",
    )
    servico = ServicoFalso(
        {
            "https://instagram.com/reel/a/": ResultadoAsset(
                pedido=PedidoAsset("a", "https://instagram.com/reel/a/", destino),
                status=StatusAsset.BAIXADO,
                arquivo=destino / "a.mp4",
                largura=960,
                altura=1706,
                tamanho_bytes=100,
                duracao_segundos=2.0,
                codec_video="vp9",
                codec_audio="aac",
            ),
            "https://instagram.com/p/b/": ResultadoAsset(
                pedido=PedidoAsset("b", "https://instagram.com/p/b/", destino),
                status=StatusAsset.BAIXADO,
                arquivo=destino / "b.jpg",
                largura=1080,
                altura=1297,
                tamanho_bytes=100,
            ),
        }
    )
    monkeypatch.setattr(cli, "_criar_servico", lambda historico, opcoes: servico)

    codigo = cli.main(["baixar", "--lote", str(lote), "--historico", str(tmp_path / "h.jsonl")])

    assert codigo == 0
    saida = capsys.readouterr().out
    assert "[1/2]" in saida and "[2/2]" in saida
    assert "Concluído: 2 baixado(s), 0 repetido(s), 0 falha(s)" in saida


def test_cli_retorna_1_quando_um_asset_falha(monkeypatch, tmp_path: Path, capsys) -> None:
    destino = tmp_path / "Assets"
    pedido = PedidoAsset("ruim", "https://instagram.com/p/ruim/", destino)
    servico = ServicoFalso(
        {
            pedido.url: ResultadoAsset(
                pedido=pedido, status=StatusAsset.FALHA, mensagem="post privado"
            )
        }
    )
    monkeypatch.setattr(cli, "_criar_servico", lambda historico, opcoes: servico)

    codigo = cli.main(
        [
            "baixar",
            "--nome",
            "ruim",
            "--url",
            pedido.url,
            "--destino",
            str(destino),
            "--historico",
            str(tmp_path / "h.jsonl"),
        ]
    )

    assert codigo == 1
    saida = capsys.readouterr().out
    assert "[falha] ruim: post privado" in saida
    assert "Concluído: 0 baixado(s), 0 repetido(s), 1 falha(s)" in saida
