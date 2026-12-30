import pytest

from midia.erros import ErroDownload, ErroImagem
from midia.fontes import FonteImagemInstagram, extrair_codigo_post


class RespostaFalsa:
    def __init__(self, status_code=200, content=b"img", content_type="image/jpeg", url="https://cdn/x.jpg"):
        self.status_code = status_code
        self.content = content
        self.headers = {"content-type": content_type}
        self.url = url


class SessaoFalsa:
    def __init__(self, resposta=None, erro=None):
        self.resposta = resposta
        self.erro = erro
        self.chamadas: list[dict] = []

    def get(self, url, **kwargs):
        self.chamadas.append({"url": url, **kwargs})
        if self.erro:
            raise self.erro
        return self.resposta


@pytest.mark.parametrize(
    "url, esperado",
    [
        ("https://www.instagram.com/reel/DhhNsKxBI_F/?jplx=OXZvanZoNDQ5a3o1", "DhhNsKxBI_F"),
        ("https://www.instagram.com/p/Dhh-yvLI79B/?bqrl=b2lxY3ZmemFjNTZ5", "Dhh-yvLI79B"),
        ("https://instagram.com/reels/abc123/", "abc123"),
        ("https://www.instagram.com/tv/XYZ_9/", "XYZ_9"),
        ("https://www.instagram.com/perfil/", None),
        ("https://www.youtube.com/watch?v=abc", None),
        ("não é url", None),
    ],
)
def test_extrair_codigo_post(url: str, esperado: str | None) -> None:
    assert extrair_codigo_post(url) == esperado


def test_baixar_usa_endpoint_publico_size_l() -> None:
    sessao = SessaoFalsa(resposta=RespostaFalsa())
    fonte = FonteImagemInstagram(sessao=sessao)

    resposta = fonte.baixar("https://www.instagram.com/p/Dhh-yvLI79B/?bqrl=x")

    assert resposta.dados == b"img"
    assert resposta.url_final == "https://cdn/x.jpg"
    chamada = sessao.chamadas[0]
    assert chamada["url"] == "https://www.instagram.com/p/Dhh-yvLI79B/media/?size=l"
    assert chamada["impersonate"] == "chrome"
    assert chamada["allow_redirects"] is True


def test_link_sem_codigo_de_post_e_recusado() -> None:
    fonte = FonteImagemInstagram(sessao=SessaoFalsa())
    with pytest.raises(ErroImagem, match="código do post"):
        fonte.baixar("https://www.instagram.com/perfil/")


def test_http_diferente_de_200_vira_erro_download() -> None:
    sessao = SessaoFalsa(resposta=RespostaFalsa(status_code=404))
    with pytest.raises(ErroDownload, match="HTTP 404"):
        FonteImagemInstagram(sessao=sessao).baixar("https://www.instagram.com/p/abc/")


def test_resposta_que_nao_e_imagem_vira_erro_download() -> None:
    sessao = SessaoFalsa(resposta=RespostaFalsa(content_type="text/html"))
    with pytest.raises(ErroDownload, match="não devolveu uma imagem"):
        FonteImagemInstagram(sessao=sessao).baixar("https://www.instagram.com/p/abc/")


def test_erro_de_rede_vira_erro_download() -> None:
    sessao = SessaoFalsa(erro=RuntimeError("sem conexão"))
    with pytest.raises(ErroDownload, match="falha de rede"):
        FonteImagemInstagram(sessao=sessao).baixar("https://www.instagram.com/p/abc/")
