import subprocess
from pathlib import Path

import pytest

from midia import baixador as modulo
from midia.baixador import BaixadorVideoYtDlp
from midia.configuracao import SELETOR_FORMATO
from midia.erros import ErroDownload, ErroExtracao


def test_baixar_monta_comando_com_impersonacao_e_devolve_arquivo_final(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(modulo, "localizar_binario", lambda nome: str(tmp_path / "bin" / "ffmpeg.exe"))
    visto: dict[str, object] = {}

    def fake_run(comando, **kwargs):
        visto["comando"] = comando
        (tmp_path / "video.f1.mp4").write_bytes(b"intermediario")
        (tmp_path / "video.mp4").write_bytes(b"video+audio final")
        return subprocess.CompletedProcess(comando, 0, stdout="", stderr="")

    monkeypatch.setattr(modulo.subprocess, "run", fake_run)

    resultado = BaixadorVideoYtDlp(impersonar="chrome").baixar(
        "https://www.instagram.com/reel/abc/", tmp_path
    )

    assert resultado == tmp_path / "video.mp4"
    comando = visto["comando"]
    assert "-f" in comando and SELETOR_FORMATO in comando
    assert "--merge-output-format" in comando and "mp4" in comando
    assert "--impersonate" in comando
    assert comando[comando.index("--impersonate") + 1] == "chrome"
    assert comando[-1] == "https://www.instagram.com/reel/abc/"


def test_baixar_sem_arquivo_gerado_e_erro(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(modulo, "localizar_binario", lambda nome: "ffmpeg")
    monkeypatch.setattr(
        modulo.subprocess,
        "run",
        lambda comando, **kwargs: subprocess.CompletedProcess(comando, 0, stdout="", stderr=""),
    )
    with pytest.raises(ErroDownload, match="sem gerar arquivo"):
        BaixadorVideoYtDlp().baixar("https://www.instagram.com/reel/abc/", tmp_path)


def test_erro_do_ytdlp_vira_erro_extracao_legivel(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(modulo, "localizar_binario", lambda nome: "ffmpeg")
    monkeypatch.setattr(
        modulo.subprocess,
        "run",
        lambda comando, **kwargs: subprocess.CompletedProcess(
            comando,
            1,
            stdout="",
            stderr="\x1b[0;31mERROR:\x1b[0m [Instagram] abc: There is no video in this post\n",
        ),
    )
    with pytest.raises(ErroExtracao, match="There is no video in this post"):
        BaixadorVideoYtDlp().baixar("https://www.instagram.com/p/abc/", tmp_path)


def test_url_invalida_e_recusada(tmp_path: Path) -> None:
    with pytest.raises(ErroDownload, match="URL inválida"):
        BaixadorVideoYtDlp().baixar("instagram.com/reel/abc", tmp_path)
