# -*- coding: utf-8 -*-
"""Limpiador de metadatos EXIF/GPS y conversor/optimizador de imágenes a WebP/PNG/AVIF."""
import base64
import io
from PIL import Image, ImageOps


def optimizar_imagen_bytes(
    raw_bytes: bytes,
    calidad: int = 82,
    max_ancho: int | None = None,
    formato: str = "webp",
) -> dict:
    if not raw_bytes:
        raise ValueError("La imagen recibida está vacía.")

    peso_original = len(raw_bytes)
    fmt = (formato or "webp").lower().strip()
    if fmt not in ("webp", "png", "avif"):
        raise ValueError("Formato no soportado. Usa 'webp', 'png' o 'avif'.")

    calidad = max(1, min(100, int(calidad)))

    with Image.open(io.BytesIO(raw_bytes)) as img:
        img = ImageOps.exif_transpose(img)
        exif_detectado = bool(img.info.get("exif") or img.getexif())

        # Reconstruir píxeles en imagen nueva para eliminar 100 % de EXIF/GPS/cámara/XMP
        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            limpia = img.convert("RGBA")
        else:
            limpia = img.convert("RGB")

        if max_ancho and max_ancho > 0 and limpia.width > max_ancho:
            ratio = max_ancho / float(limpia.width)
            nuevo_alto = max(1, int(round(limpia.height * ratio)))
            limpia = limpia.resize((max_ancho, nuevo_alto), Image.Resampling.LANCZOS)

        buf = io.BytesIO()
        save_kwargs = {}
        if fmt == "webp":
            save_kwargs = {"format": "WEBP", "quality": calidad, "method": 4}
        elif fmt == "png":
            save_kwargs = {"format": "PNG", "optimize": True}
        elif fmt == "avif":
            save_kwargs = {"format": "AVIF", "quality": calidad}

        try:
            limpia.save(buf, **save_kwargs)
        except Exception:
            # Fallback a WEBP si AVIF no está compilado en el entorno
            fmt = "webp"
            buf = io.BytesIO()
            limpia.save(buf, format="WEBP", quality=calidad, method=4)

        out_bytes = buf.getvalue()
        peso_final = len(out_bytes)
        ahorro = round((1.0 - (peso_final / peso_original)) * 100.0, 2) if peso_original else 0.0

        return {
            "formato": fmt,
            "ancho": limpia.width,
            "alto": limpia.height,
            "exif_eliminado": True,
            "tenia_exif_previo": exif_detectado,
            "peso_original_bytes": peso_original,
            "peso_final_bytes": peso_final,
            "ahorro_porcentaje": ahorro,
            "mime_type": f"image/{fmt}",
            "imagen_base64": base64.b64encode(out_bytes).decode("ascii"),
            "_raw_bytes": out_bytes,
        }


def decodificar_base64_imagen(data_b64: str) -> bytes:
    txt = (data_b64 or "").strip()
    if "," in txt and txt.startswith("data:"):
        txt = txt.split(",", 1)[1]
    return base64.b64decode(txt, validate=True)
