"""Orquestração do fluxo de download de assets do Instagram."""

from __future__ import annotations

import hashlib
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Callable, Iterable

from .erros import ErroDownload, ErroMidia
from .historico import HistoricoDownloads
from .imagens import ProcessadorImagem
from .modelos import (
    OpcoesImagem,
    PedidoAsset,
    RegistroDownload,
    ResultadoAsset,
    ResumoDownloads,
    StatusAsset,
    VideoInfo,
)
from .nomes import NomeadorArquivos

ValidadorVideo = Callable[[Path], VideoInfo]


class ServicoDownloads:
    """Decide se o link é vídeo (yt-dlp) ou imagem (fonte pública) e salva.

    Fluxo de cada pedido:
    1. tenta baixar como vídeo (melhor vídeo + melhor áudio, unidos com
       ffmpeg) numa pasta temporária dentro do destino;
    2. se o link não tiver vídeo, busca a imagem do post;
    3. valida o arquivo (ffprobe para vídeo, Pillow para imagem);
    4. vê se o mesmo SHA-256 já existe na pasta de destino;
    5. escolhe nome livre, grava o arquivo e registra no histórico.
    """

    def __init__(
        self,
        baixador,
        validador: ValidadorVideo,
        fonte_imagem,
        processador: ProcessadorImagem,
        nomeador: NomeadorArquivos,
        historico: HistoricoDownloads,
        opcoes_imagem: OpcoesImagem | None = None,
    ) -> None:
        self.baixador = baixador
        self.validador = validador
        self.fonte_imagem = fonte_imagem
        self.processador = processador
        self.nomeador = nomeador
        self.historico = historico
        self.opcoes_imagem = opcoes_imagem or OpcoesImagem()
        self._mapas: dict[Path, dict[str, str]] = {}

    def baixar_varios(self, pedidos: Iterable[PedidoAsset]) -> ResumoDownloads:
        return ResumoDownloads(
            resultados=tuple(self.baixar_um(pedido) for pedido in pedidos)
        )

    def baixar_um(self, pedido: PedidoAsset) -> ResultadoAsset:
        try:
            return self._baixar_um(pedido)
        except (ErroMidia, OSError) as exc:
            return ResultadoAsset(
                pedido=pedido,
                status=StatusAsset.FALHA,
                mensagem=str(exc) or type(exc).__name__,
            )

    def _baixar_um(self, pedido: PedidoAsset) -> ResultadoAsset:
        pasta = Path(pedido.destino).expanduser().resolve()
        pasta.mkdir(parents=True, exist_ok=True)
        pasta_temp = Path(tempfile.mkdtemp(prefix=".midia-tmp-", dir=pasta))
        try:
            try:
                arquivo = self.baixador.baixar(pedido.url, pasta_temp)
            except ErroDownload as erro_video:
                try:
                    return self._baixar_imagem(pedido, pasta)
                except ErroMidia as erro_imagem:
                    raise ErroMidia(
                        f"não foi possível baixar como vídeo ({erro_video}) "
                        f"nem como imagem ({erro_imagem})"
                    ) from erro_imagem
            return self._salvar_video(pedido, pasta, arquivo)
        finally:
            shutil.rmtree(pasta_temp, ignore_errors=True)

    def _salvar_video(
        self, pedido: PedidoAsset, pasta: Path, arquivo_baixado: Path
    ) -> ResultadoAsset:
        info = self.validador(arquivo_baixado)
        sha256 = _sha256(arquivo_baixado)
        mapa = self._mapa_da_pasta(pasta)

        existente = mapa.get(sha256)
        if existente and (pasta / existente).is_file():
            return ResultadoAsset(
                pedido=pedido,
                status=StatusAsset.REPETIDO,
                arquivo=pasta / existente,
                mensagem="vídeo repetido; já existe nesta pasta",
            )

        nome_base = self._nome_base(pedido)
        extensao = arquivo_baixado.suffix.lstrip(".").lower() or "mp4"
        destino = self.nomeador.nome_livre(pasta, nome_base, extensao)
        shutil.move(str(arquivo_baixado), str(destino))
        mapa[sha256] = destino.name

        tamanho = destino.stat().st_size
        self.historico.registrar(
            RegistroDownload(
                arquivo=str(destino),
                pasta=str(pasta),
                nome=destino.name,
                url=pedido.url,
                url_final=pedido.url,
                tipo="video",
                formato=extensao,
                largura=info.largura,
                altura=info.altura,
                tamanho_bytes=tamanho,
                sha256=sha256,
                baixado_em=datetime.now().isoformat(timespec="seconds"),
                duracao_segundos=info.duracao_segundos,
                codec_video=info.codec_video,
                codec_audio=info.codec_audio,
            )
        )
        return ResultadoAsset(
            pedido=pedido,
            status=StatusAsset.BAIXADO,
            arquivo=destino,
            largura=info.largura,
            altura=info.altura,
            tamanho_bytes=tamanho,
            duracao_segundos=info.duracao_segundos,
            codec_video=info.codec_video,
            codec_audio=info.codec_audio,
        )

    def _baixar_imagem(self, pedido: PedidoAsset, pasta: Path) -> ResultadoAsset:
        resposta = self.fonte_imagem.baixar(pedido.url)
        imagem = self.processador.processar(resposta.dados, self.opcoes_imagem)
        mapa = self._mapa_da_pasta(pasta)

        existente = mapa.get(imagem.sha256)
        if existente and (pasta / existente).is_file():
            return ResultadoAsset(
                pedido=pedido,
                status=StatusAsset.REPETIDO,
                arquivo=pasta / existente,
                mensagem="imagem repetida; já existe nesta pasta",
            )

        nome_base = self._nome_base(pedido)
        destino = self.nomeador.nome_livre(pasta, nome_base, imagem.extensao)
        destino.write_bytes(imagem.dados)
        mapa[imagem.sha256] = destino.name

        self.historico.registrar(
            RegistroDownload(
                arquivo=str(destino),
                pasta=str(pasta),
                nome=destino.name,
                url=pedido.url,
                url_final=resposta.url_final,
                tipo="imagem",
                formato=imagem.extensao,
                largura=imagem.largura,
                altura=imagem.altura,
                tamanho_bytes=len(imagem.dados),
                sha256=imagem.sha256,
                baixado_em=datetime.now().isoformat(timespec="seconds"),
            )
        )
        return ResultadoAsset(
            pedido=pedido,
            status=StatusAsset.BAIXADO,
            arquivo=destino,
            largura=imagem.largura,
            altura=imagem.altura,
            tamanho_bytes=len(imagem.dados),
        )

    def _nome_base(self, pedido: PedidoAsset) -> str:
        if pedido.nome.strip():
            return self.nomeador.normalizar_asset(pedido.nome)
        return self.nomeador.nome_do_link(pedido.url)

    def _mapa_da_pasta(self, pasta: Path) -> dict[str, str]:
        if pasta not in self._mapas:
            self._mapas[pasta] = self.historico.mapa_por_hash(pasta)
        return self._mapas[pasta]


def _sha256(caminho: Path) -> str:
    digest = hashlib.sha256()
    with caminho.open("rb") as arquivo:
        for bloco in iter(lambda: arquivo.read(1024 * 1024), b""):
            digest.update(bloco)
    return digest.hexdigest()
