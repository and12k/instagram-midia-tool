from pathlib import Path

from midia.nomes import NomeadorArquivos


def test_normaliza_nome_simples() -> None:
    nomeador = NomeadorArquivos()
    assert nomeador.normalizar_asset("Asset 1 - Instagram Vídeo") == "asset-1-instagram-video"


def test_normaliza_lista_de_tags() -> None:
    nomeador = NomeadorArquivos(padrao="video")
    assert (
        nomeador.normalizar_asset("[Imagem, Foto do Post, Ação]")
        == "[imagem, foto-do-post, acao]"
    )


def test_nome_vazio_usa_padrao() -> None:
    assert NomeadorArquivos(padrao="video").normalizar_asset("  ") == "video"


def test_nome_livre_incrementa_quando_arquivo_existe(tmp_path: Path) -> None:
    nomeador = NomeadorArquivos()
    (tmp_path / "casa.jpg").write_bytes(b"x")
    (tmp_path / "casa-2.jpg").write_bytes(b"x")
    assert nomeador.nome_livre(tmp_path, "casa", "jpg") == tmp_path / "casa-3.jpg"


def test_nome_do_link_remove_extensao_e_normaliza() -> None:
    nomeador = NomeadorArquivos(padrao="video")
    assert (
        nomeador.nome_do_link("https://site.com/pasta/Meu%20Vídeo.MP4?x=1")
        == "meu-video"
    )
