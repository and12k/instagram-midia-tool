import json
import subprocess
from pathlib import Path

import pytest

from midia import ffmpeg
from midia.erros import ErroFerramenta, ErroVideo

SAIDA_OK = json.dumps(
    {
        "streams": [
            {"codec_type": "video", "codec_name": "vp9", "width": 960, "height": 1706},
            {"codec_type": "audio", "codec_name": "aac"},
        ],
        "format": {"duration": "26.469297"},
    }
)


def test_interpretar_ffprobe_devolve_dados_do_video() -> None:
    info = ffmpeg.interpretar_ffprobe(SAIDA_OK)
    assert (info.largura, info.altura) == (960, 1706)
    assert info.duracao_segundos == 26.469
    assert (info.codec_video, info.codec_audio) == ("vp9", "aac")
    assert info.tem_audio is True


def test_video_sem_audio_e_recusado() -> None:
    saida = json.dumps(
        {
            "streams": [
                {"codec_type": "video", "codec_name": "vp9", "width": 640, "height": 360}
            ],
            "format": {"duration": "5.0"},
        }
    )
    with pytest.raises(ErroVideo, match="sem faixa de áudio"):
        ffmpeg.interpretar_ffprobe(saida)


def test_localizar_binario_usa_pasta_padrao(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("MIDIA_FFMPEG", raising=False)
    monkeypatch.delenv("MIDIA_FFMPEG_DIR", raising=False)
    monkeypatch.setattr(ffmpeg.shutil, "which", lambda nome: None)
    monkeypatch.setattr(ffmpeg, "pasta_binarios_padrao", lambda: tmp_path)
    exe = tmp_path / ("ffmpeg.exe" if ffmpeg.os.name == "nt" else "ffmpeg")
    exe.write_bytes(b"x")
    assert ffmpeg.localizar_binario("ffmpeg") == str(exe)


def test_localizar_binario_ausente_explica_como_resolver(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("MIDIA_FFMPEG", raising=False)
    monkeypatch.delenv("MIDIA_FFMPEG_DIR", raising=False)
    monkeypatch.setattr(ffmpeg.shutil, "which", lambda nome: None)
    monkeypatch.setattr(ffmpeg, "pasta_binarios_padrao", lambda: tmp_path)
    with pytest.raises(ErroFerramenta, match="MIDIA_FFMPEG"):
        ffmpeg.localizar_binario("ffmpeg")


def test_validar_video_chama_ffprobe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ffmpeg, "localizar_binario", lambda nome: "ffprobe-fake")
    visto: dict[str, object] = {}

    def fake_run(comando, **kwargs):
        visto["comando"] = comando
        return subprocess.CompletedProcess(comando, 0, stdout=SAIDA_OK, stderr="")

    monkeypatch.setattr(ffmpeg.subprocess, "run", fake_run)
    info = ffmpeg.validar_video(tmp_path / "video.mp4")
    assert info.largura == 960
    assert visto["comando"][0] == "ffprobe-fake"
