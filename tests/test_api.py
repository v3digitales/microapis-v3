# -*- coding: utf-8 -*-
"""Batería de tests automáticos para MicroAPIs V3."""
import base64
import io
import os
from fastapi.testclient import TestClient
from PIL import Image
from app.main import app

client = TestClient(app)


def _crear_jpeg_con_exif() -> bytes:
    img = Image.new("RGB", (640, 480), color=(24, 110, 180))
    exif = Image.Exif()
    exif[271] = "Canon"       # Make
    exif[272] = "EOS R6"      # Model
    exif[305] = "Firmware 1"  # Software
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif, quality=95)
    return buf.getvalue()


def test_landing_y_health():
    r_root = client.get("/")
    assert r_root.status_code == 200
    assert "MicroAPIs_V3" in r_root.text

    r_health = client.get("/health")
    assert r_health.status_code == 200
    assert r_health.json()["ok"] is True


def test_rapidapi_proxy_secret_middleware(monkeypatch):
    monkeypatch.setenv("RAPIDAPI_PROXY_SECRET", "secreto-super-seguro")
    r_fail = client.get("/api/v1/subvenciones-bdns")
    assert r_fail.status_code == 403

    r_ok = client.get(
        "/api/v1/subvenciones-bdns",
        headers={"X-RapidAPI-Proxy-Secret": "secreto-super-seguro"},
    )
    assert r_ok.status_code == 200


def test_validar_fiscal_reales_y_falsos():
    # DNI válido + IBAN válido (CaixaBank)
    r1 = client.post(
        "/api/v1/validar-fiscal-es",
        json={"documento": "12345678Z", "iban": "ES9121000418450200051332"},
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["valido"] is True
    assert d1["detalles"]["documento"]["tipo"] == "DNI/NIF"
    assert d1["detalles"]["iban"]["detalles"]["entidad_bancaria"] == "CaixaBank"

    # CIF válido S.L. Madrid (B85905495) + NIE válido (X1234567L)
    r_cif = client.post("/api/v1/validar-fiscal-es", json={"documento": "B85905495"})
    assert r_cif.status_code == 200
    assert r_cif.json()["valido"] is True
    assert "Madrid" in r_cif.json()["detalles"]["documento"]["detalles"]["provincia_fiscal"]

    r_nie = client.post("/api/v1/validar-fiscal-es", json={"documento": "X1234567L"})
    assert r_nie.status_code == 200
    assert r_nie.json()["valido"] is True

    # NUSS válido (281234567840 -> 2812345678 % 97 = 40)
    r_nuss = client.post("/api/v1/validar-fiscal-es", json={"documento": "281234567840"})
    assert r_nuss.status_code == 200
    assert r_nuss.json()["valido"] is True
    assert r_nuss.json()["detalles"]["documento"]["tipo"] == "NUSS/NAF"

    # DNI e IBAN falsos
    r_bad = client.post(
        "/api/v1/validar-fiscal-es",
        json={"documento": "12345678A", "iban": "ES0021000418450200051332"},
    )
    assert r_bad.status_code == 200
    assert r_bad.json()["valido"] is False
    assert len(r_bad.json()["errores"]) == 2


def test_optimizar_imagen_elimina_exif_y_convierte_webp():
    jpeg_bytes = _crear_jpeg_con_exif()

    # Prueba multipart/form-data
    r = client.post(
        "/api/v1/optimizar-imagen",
        files={"file": ("foto.jpg", jpeg_bytes, "image/jpeg")},
        data={"calidad": "80", "max_ancho": "320", "formato": "webp"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["exif_eliminado"] is True
    assert body["tenia_exif_previo"] is True
    assert body["ancho"] == 320
    assert body["alto"] == 240
    assert body["formato"] == "webp"

    webp_bytes = base64.b64decode(body["imagen_base64"])
    with Image.open(io.BytesIO(webp_bytes)) as out_img:
        assert len(out_img.getexif()) == 0

    # Prueba JSON Base64
    b64_in = base64.b64encode(jpeg_bytes).decode("ascii")
    r_json = client.post(
        "/api/v1/optimizar-imagen",
        json={"imagen_base64": b64_in, "calidad": 75, "formato": "webp"},
    )
    assert r_json.status_code == 200
    assert r_json.json()["ok"] is True


def test_subvenciones_bdns():
    r = client.get("/api/v1/subvenciones-bdns?palabra_clave=digital&limit=5")
    assert r.status_code == 200
    data = r.json()
    assert data["ok"] is True
    assert data["limite"] == 5
    assert isinstance(data["resultados"], list)
    assert len(data["resultados"]) >= 1
