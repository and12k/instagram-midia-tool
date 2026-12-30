"""Obtenção de imagens de posts do Instagram (sem login)."""

from __future__ import annotations

import re
from urllib.parse import urlparse

from curl_cffi import requests as creq

from .configuracao import ConfiguracaoImagem
from .erros import ErroDownload, ErroImagem
from .modelos import RespostaDownload

_PADRAO_POST = re.compile(r"/(?:p|reel|reels|tv)/([A-Za-z0-9_-]+)")


def extrair_codigo_post(url: str) -> str | None:
    """Extrai o código do post/reel de um link do Instagram."""
    partes = urlparse(url.strip())
    host = (partes.hostname or "").lower()
    if host != "instagram.com" and not host.endswith(".instagram.com"):
        return None
    encontrado = _PADRAO_POST.search(partes.path)
    return encontrado.group(1) if encontrado else None


class FonteImagemInstagram:
    """Busca a maior imagem pública de um post do Instagram.

    Usa o endpoint público /p/{código}/media/?size=l, que devolve a maior
    versão JPEG disponível sem login (normalmente 1080 px no lado maior).
    Para posts com carrossel, devolve a primeira imagem.
    """

    def __init__(
        self,
        configuracao: ConfiguracaoImagem | None = None,
        sessao=None,
    ) -> None:
        self.configuracao = configuracao or ConfiguracaoImagem()
        self.sessao = sessao or creq.Session()

    def baixar(self, url: str) -> RespostaDownload:
        codigo = extrair_codigo_post(url)
        if not codigo:
            raise ErroImagem(
                "não foi possível identificar o código do post do Instagram"
            )

        endpoint = f"https://www.instagram.com/p/{codigo}/media/?size=l"
        try:
            resposta = self.sessao.get(
                endpoint,
                impersonate="chrome",
                timeout=self.configuracao.timeout_segundos,
                allow_redirects=True,
                headers={"Referer": "https://www.instagram.com/"},
            )
        except Exception as exc:  # erros de rede do curl_cffi
            raise ErroDownload(
                f"falha de rede ao pedir a imagem ao Instagram: {exc}"
            ) from exc

        if resposta.status_code != 200:
            raise ErroDownload(
                f"HTTP {resposta.status_code}: o Instagram não entregou "
                "a imagem deste post"
            )

        tipo = resposta.headers.get("content-type", "")
        if not tipo.lower().startswith("image/"):
            raise ErroDownload(
                "o Instagram não devolveu uma imagem para este post"
            )

        if len(resposta.content) > self.configuracao.tamanho_maximo_bytes:
            raise ErroDownload("imagem maior que o limite configurado")

        return RespostaDownload(
            dados=resposta.content,
            url_final=str(resposta.url),
            referer="https://www.instagram.com/",
        )
