import pytest

from midia.erros import ErroImagem
from midia.imagens import ProcessadorImagem
from midia.modelos import OpcoesImagem


def test_mantem_jpeg_original(imagem_jpeg_bytes: bytes) -> None:
    resultado = ProcessadorImagem().processar(imagem_jpeg_bytes)
    assert resultado.extensao == "jpg"
    assert (resultado.largura, resultado.altura) == (120, 80)
    assert resultado.dados == imagem_jpeg_bytes


def test_converte_png_para_jpg(imagem_png_bytes: bytes) -> None:
    resultado = ProcessadorImagem().processar(
        imagem_png_bytes, OpcoesImagem(formato="jpg")
    )
    assert resultado.extensao == "jpg"
    assert resultado.formato_original == "PNG"
    assert resultado.dados.startswith(b"\xff\xd8")


def test_conteudo_invalido_e_recusado() -> None:
    with pytest.raises(ErroImagem, match="não é uma imagem válida"):
        ProcessadorImagem().processar(b"<html>nao e imagem</html>")


def test_min_lado_rejeita_imagem_pequena(imagem_jpeg_bytes: bytes) -> None:
    with pytest.raises(ErroImagem, match="pequena demais"):
        ProcessadorImagem().processar(
            imagem_jpeg_bytes, OpcoesImagem(min_lado=100)
        )


def test_formato_invalido_e_recusado(imagem_jpeg_bytes: bytes) -> None:
    with pytest.raises(ErroImagem, match="formato de saída inválido"):
        ProcessadorImagem().processar(
            imagem_jpeg_bytes, OpcoesImagem(formato="gif")
        )
