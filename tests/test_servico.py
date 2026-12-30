from pathlib import Path

from midia.erros import ErroDownload, ErroExtracao
from midia.historico import HistoricoDownloads
from midia.imagens import ProcessadorImagem
from midia.modelos import (
    OpcoesImagem,
    PedidoAsset,
    RespostaDownload,
    StatusAsset,
    VideoInfo,
)
from midia.nomes import NomeadorArquivos
from midia.servico import ServicoDownloads


class BaixadorFalso:
    def __init__(self, respostas: dict[str, bytes | Exception]) -> None:
        self.respostas = respostas

    def baixar(self, url: str, pasta_temp: Path) -> Path:
        valor = self.respostas[url]
        if isinstance(valor, Exception):
            raise valor
        destino = pasta_temp / "video.mp4"
        destino.write_bytes(valor)
        return destino


class FonteFalsa:
    def __init__(self, respostas: dict[str, bytes | Exception]) -> None:
        self.respostas = respostas
        self.chamadas: list[str] = []

    def baixar(self, url: str) -> RespostaDownload:
        self.chamadas.append(url)
        valor = self.respostas[url]
        if isinstance(valor, Exception):
            raise valor
        return RespostaDownload(dados=valor, url_final="https://cdn/imagem.jpg", referer="")


def _validador(caminho: Path) -> VideoInfo:
    return VideoInfo(
        largura=960,
        altura=1706,
        duracao_segundos=26.469,
        codec_video="vp9",
        codec_audio="aac",
    )


def _servico(
    tmp_path: Path,
    baixador: BaixadorFalso,
    fonte: FonteFalsa,
    opcoes_imagem: OpcoesImagem | None = None,
) -> ServicoDownloads:
    return ServicoDownloads(
        baixador=baixador,
        validador=_validador,
        fonte_imagem=fonte,
        processador=ProcessadorImagem(),
        nomeador=NomeadorArquivos(padrao="video"),
        historico=HistoricoDownloads(tmp_path / "historico.jsonl"),
        opcoes_imagem=opcoes_imagem,
    )


def test_baixa_reel_com_video_e_audio(tmp_path: Path) -> None:
    baixador = BaixadorFalso({"https://ig/reel/a": b"video-1"})
    fonte = FonteFalsa({})
    servico = _servico(tmp_path, baixador, fonte)
    destino = tmp_path / "Assets"

    resultado = servico.baixar_um(
        PedidoAsset("Asset 1 - Instagram vídeo", "https://ig/reel/a", destino)
    )

    assert resultado.status is StatusAsset.BAIXADO
    assert resultado.arquivo == destino / "asset-1-instagram-video.mp4"
    assert (resultado.largura, resultado.altura) == (960, 1706)
    assert resultado.duracao_segundos == 26.469
    assert resultado.codec_audio == "aac"
    assert fonte.chamadas == []
    registro = HistoricoDownloads(tmp_path / "historico.jsonl").carregar()[0]
    assert registro["tipo"] == "video"
    assert sorted(p.name for p in destino.iterdir()) == ["asset-1-instagram-video.mp4"]


def test_post_sem_video_cai_para_imagem(tmp_path: Path, imagem_jpeg_bytes: bytes) -> None:
    baixador = BaixadorFalso(
        {"https://ig/p/a": ErroExtracao("yt-dlp: There is no video in this post")}
    )
    fonte = FonteFalsa({"https://ig/p/a": imagem_jpeg_bytes})
    servico = _servico(tmp_path, baixador, fonte)
    destino = tmp_path / "Assets"

    resultado = servico.baixar_um(
        PedidoAsset("Asset 1 - Instagram image", "https://ig/p/a", destino)
    )

    assert resultado.status is StatusAsset.BAIXADO
    assert resultado.arquivo == destino / "asset-1-instagram-image.jpg"
    assert (resultado.largura, resultado.altura) == (120, 80)
    assert resultado.duracao_segundos is None
    assert fonte.chamadas == ["https://ig/p/a"]
    registro = HistoricoDownloads(tmp_path / "historico.jsonl").carregar()[0]
    assert registro["tipo"] == "imagem"
    assert registro["url_final"] == "https://cdn/imagem.jpg"


def test_imagem_repetida_e_pulada(tmp_path: Path, imagem_jpeg_bytes: bytes) -> None:
    erro = ErroExtracao("sem vídeo")
    baixador = BaixadorFalso({"https://ig/p/a": erro, "https://ig/p/b": erro})
    fonte = FonteFalsa(
        {"https://ig/p/a": imagem_jpeg_bytes, "https://ig/p/b": imagem_jpeg_bytes}
    )
    servico = _servico(tmp_path, baixador, fonte)
    destino = tmp_path / "Assets"

    servico.baixar_um(PedidoAsset("foto", "https://ig/p/a", destino))
    segundo = servico.baixar_um(PedidoAsset("outra", "https://ig/p/b", destino))

    assert segundo.status is StatusAsset.REPETIDO
    assert segundo.arquivo == destino / "foto.jpg"
    assert sorted(p.name for p in destino.iterdir()) == ["foto.jpg"]


def test_video_repetido_e_pulado(tmp_path: Path) -> None:
    baixador = BaixadorFalso({"https://ig/reel/a": b"video-1"})
    servico = _servico(tmp_path, baixador, FonteFalsa({}))
    destino = tmp_path / "Assets"

    servico.baixar_um(PedidoAsset("casa", "https://ig/reel/a", destino))
    segundo = servico.baixar_um(PedidoAsset("outro", "https://ig/reel/a", destino))

    assert segundo.status is StatusAsset.REPETIDO
    assert segundo.arquivo == destino / "casa.mp4"


def test_converte_imagem_para_jpg(tmp_path: Path, imagem_png_bytes: bytes) -> None:
    baixador = BaixadorFalso({"https://ig/p/a": ErroExtracao("sem vídeo")})
    fonte = FonteFalsa({"https://ig/p/a": imagem_png_bytes})
    servico = _servico(
        tmp_path, baixador, fonte, OpcoesImagem(formato="jpg")
    )
    destino = tmp_path / "Assets"

    resultado = servico.baixar_um(PedidoAsset("foto", "https://ig/p/a", destino))

    assert resultado.status is StatusAsset.BAIXADO
    assert resultado.arquivo == destino / "foto.jpg"
    assert resultado.arquivo.read_bytes().startswith(b"\xff\xd8")


def test_falha_em_video_e_imagem_junta_as_duas_mensagens(tmp_path: Path) -> None:
    baixador = BaixadorFalso(
        {"https://ig/p/a": ErroExtracao("yt-dlp: There is no video in this post")}
    )
    fonte = FonteFalsa({"https://ig/p/a": ErroDownload("HTTP 404: post não encontrado")})
    servico = _servico(tmp_path, baixador, fonte)
    destino = tmp_path / "Assets"

    resultado = servico.baixar_um(PedidoAsset("x", "https://ig/p/a", destino))

    assert resultado.status is StatusAsset.FALHA
    assert "There is no video in this post" in resultado.mensagem
    assert "HTTP 404" in resultado.mensagem
    assert list(destino.iterdir()) == []


def test_falha_em_um_item_nao_interrompe_o_lote(tmp_path: Path) -> None:
    baixador = BaixadorFalso(
        {
            "https://ig/reel/boa": b"video-1",
            "https://ig/reel/ruim": ErroExtracao("erro"),
        }
    )
    fonte = FonteFalsa({"https://ig/reel/ruim": ErroDownload("falhou")})
    servico = _servico(tmp_path, baixador, fonte)
    destino = tmp_path / "Assets"

    resumo = servico.baixar_varios(
        [
            PedidoAsset("boa", "https://ig/reel/boa", destino),
            PedidoAsset("ruim", "https://ig/reel/ruim", destino),
        ]
    )

    assert resumo.baixados == 1
    assert resumo.falhas == 1
    assert (destino / "boa.mp4").exists()
