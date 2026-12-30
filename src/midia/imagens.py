"""Validação, detecção de formato e conversão de imagens."""

from __future__ import annotations

import hashlib
import io

from PIL import Image, UnidentifiedImageError

from .erros import ErroImagem
from .modelos import ImagemProcessada, OpcoesImagem

EXTENSAO_POR_FORMATO = {
    "JPEG": "jpg",
    "PNG": "png",
    "WEBP": "webp",
    "GIF": "gif",
    "BMP": "bmp",
}
FORMATOS_DE_SAIDA = ("original", "jpg", "png")


class ProcessadorImagem:
    """Confere se os bytes são uma imagem e prepara o arquivo final.

    - O formato é detectado pelo conteúdo (Pillow), não pela extensão da URL.
    - Formatos não suportados para salvar direto (ex.: AVIF, TIFF) viram PNG.
    - Ao converter para JPG, transparência é colocada sobre fundo branco.
    """

    def processar(
        self, dados: bytes, opcoes: OpcoesImagem | None = None
    ) -> ImagemProcessada:
        opcoes = opcoes or OpcoesImagem()
        if opcoes.formato not in FORMATOS_DE_SAIDA:
            raise ErroImagem(f"formato de saída inválido: {opcoes.formato!r}")
        if opcoes.min_lado < 0:
            raise ErroImagem("min_lado não pode ser negativo")

        try:
            img = Image.open(io.BytesIO(dados))
            img.load()
        except (
            UnidentifiedImageError,
            OSError,
            ValueError,
            Image.DecompressionBombError,
        ) as exc:
            raise ErroImagem("o conteúdo baixado não é uma imagem válida") from exc

        if opcoes.min_lado and min(img.size) < opcoes.min_lado:
            raise ErroImagem(
                f"imagem pequena demais ({img.size[0]}x{img.size[1]}; "
                f"mínimo {opcoes.min_lado}px no menor lado)"
            )

        formato_original = (img.format or "PNG").upper()
        if opcoes.formato == "original":
            alvo = (
                formato_original
                if formato_original in EXTENSAO_POR_FORMATO
                else "PNG"
            )
        else:
            alvo = "JPEG" if opcoes.formato == "jpg" else "PNG"

        if alvo == formato_original:
            saida = dados
        else:
            saida = self._converter(img, alvo)

        return ImagemProcessada(
            dados=saida,
            extensao=EXTENSAO_POR_FORMATO[alvo],
            largura=img.size[0],
            altura=img.size[1],
            formato_original=formato_original,
            sha256=hashlib.sha256(saida).hexdigest(),
        )

    def _converter(self, img: Image.Image, alvo: str) -> bytes:
        buffer = io.BytesIO()
        if alvo == "JPEG":
            self._para_rgb(img).save(
                buffer, format="JPEG", quality=95, optimize=True
            )
        else:
            convertida = img
            if convertida.mode not in ("RGB", "RGBA", "L", "LA", "P"):
                convertida = convertida.convert("RGBA")
            convertida.save(buffer, format="PNG", optimize=True)
        return buffer.getvalue()

    @staticmethod
    def _para_rgb(img: Image.Image) -> Image.Image:
        if img.mode in ("RGBA", "LA", "P"):
            rgba = img.convert("RGBA")
            fundo = Image.new("RGB", rgba.size, (255, 255, 255))
            fundo.paste(rgba, mask=rgba.split()[-1])
            return fundo
        if img.mode != "RGB":
            return img.convert("RGB")
        return img
