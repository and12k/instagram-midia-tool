from datetime import datetime
from pathlib import Path

from midia.historico import HistoricoDownloads
from midia.modelos import RegistroDownload


def _registro(pasta: Path, arquivo: Path) -> RegistroDownload:
    return RegistroDownload(
        arquivo=str(arquivo),
        pasta=str(pasta),
        nome=arquivo.name,
        url="https://site/post",
        url_final="https://site/post",
        tipo="video",
        formato="mp4",
        largura=960,
        altura=1706,
        tamanho_bytes=10,
        sha256="abc",
        baixado_em=datetime.now().isoformat(timespec="seconds"),
        duracao_segundos=26.4,
        codec_video="vp9",
        codec_audio="aac",
    )


def test_mapa_por_hash_so_enxerga_arquivos_existentes_na_pasta(tmp_path: Path) -> None:
    historico = HistoricoDownloads(tmp_path / "downloads.jsonl")
    pasta_a = tmp_path / "a"
    pasta_b = tmp_path / "b"
    pasta_a.mkdir()
    pasta_b.mkdir()
    existente = pasta_a / "casa.mp4"
    existente.write_bytes(b"x")

    historico.registrar(_registro(pasta_a, existente))
    historico.registrar(_registro(pasta_a, pasta_a / "apagado.mp4"))
    historico.registrar(_registro(pasta_b, existente))

    assert historico.mapa_por_hash(pasta_a) == {"abc": "casa.mp4"}


def test_carregar_ignora_linhas_invalidas(tmp_path: Path) -> None:
    caminho = tmp_path / "downloads.jsonl"
    caminho.write_text('{"a": 1}\n\nnão é json\n', encoding="utf-8")
    assert HistoricoDownloads(caminho).carregar() == [{"a": 1}]
