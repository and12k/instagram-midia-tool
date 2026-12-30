"""Configuração comum dos testes (sem acesso à internet)."""

from __future__ import annotations

import io
import sys
from pathlib import Path

import pytest
from PIL import Image

RAIZ = Path(__file__).resolve().parents[1]
SRC = RAIZ / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


@pytest.fixture
def imagem_jpeg_bytes() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (120, 80), (200, 30, 30)).save(buffer, format="JPEG")
    return buffer.getvalue()


@pytest.fixture
def imagem_png_bytes() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGBA", (64, 48), (0, 120, 200, 255)).save(buffer, format="PNG")
    return buffer.getvalue()
