# -*- coding: utf-8 -*-
"""MicroAPIs V3 — Suite comercial de Micro-APIs en FastAPI lista para RapidAPI Hub."""
import os
import time
from collections import defaultdict
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from app.services.fiscal_es import validar_documento_es, validar_iban_es
from app.services.imagen_opt import decodificar_base64_imagen, optimizar_imagen_bytes
from app.services.subvenciones_bdns import obtener_subvenciones

APP_VERSION = "1.0.0"
RATE_LIMIT_RPM = int(os.environ.get("RATE_LIMIT_RPM", "120"))
_RATE_BUCKETS: dict[str, list[float]] = defaultdict(list)

DESCRIPTION_OPENAPI = """
Suite comercial de Micro-APIs de alto valor en España (**v3digitales**) preparada para **RapidAPI Hub**.

### Endpoints incluidos / Included Endpoints
- **Validador Fiscal y Bancario España** (`POST /api/v1/validar-fiscal-es`): Validación oficial matemática de DNI/NIF, NIE, CIF, NUSS/NAF e IBAN español (módulo 97 + entidad bancaria). / *Spanish Tax ID, SSN & IBAN mathematical validator.*
- **Limpiador de Privacidad EXIF y Conversor WebP** (`POST /api/v1/optimizar-imagen`): Elimina el 100 % de metadatos EXIF/GPS, redimensiona y convierte a WebP/PNG/AVIF. / *100% EXIF/GPS privacy stripper & WebP optimizer.*
- **Radar de Subvenciones y Ayudas España (BDNS)** (`GET /api/v1/subvenciones-bdns`): Consulta estructurada y cacheada (6h) de ayudas públicas filtrable por palabra clave y comunidad. / *Structured Spanish public grants & subsidies radar.*
""".strip()

app = FastAPI(
    title="MicroAPIs V3 — Spain Fiscal, Privacy Image & BDNS Grants API",
    description=DESCRIPTION_OPENAPI,
    version=APP_VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def rapidapi_security_and_ratelimit(request: Request, call_next):
    path = request.url.path
    # 1. Rate-limiting ligero en memoria para endpoints de API
    if path.startswith("/api/"):
        ip = request.client.host if request.client else "unknown"
        ahora = time.time()
        ventana = [t for t in _RATE_BUCKETS[ip] if ahora - t < 60.0]
        if len(ventana) >= RATE_LIMIT_RPM:
            return JSONResponse(
                status_code=429,
                content={
                    "ok": False,
                    "error": "rate_limit_exceeded",
                    "detalle": f"Límite de {RATE_LIMIT_RPM} peticiones/minuto superado.",
                },
            )
        ventana.append(ahora)
        _RATE_BUCKETS[ip] = ventana

        # 2. Verificación opcional de RapidAPI Proxy Secret
        proxy_secret = os.environ.get("RAPIDAPI_PROXY_SECRET", "").strip()
        if proxy_secret:
            header_secret = request.headers.get("X-RapidAPI-Proxy-Secret", "")
            if header_secret != proxy_secret:
                return JSONResponse(
                    status_code=403,
                    content={
                        "ok": False,
                        "error": "forbidden_proxy_secret",
                        "detalle": "Cabecera X-RapidAPI-Proxy-Secret ausente o inválida.",
                    },
                )

    return await call_next(request)


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"ok": False, "error": "http_error", "detalle": exc.detail},
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={"ok": False, "error": "validation_error", "detalle": exc.errors()},
    )


class ValidarFiscalRequest(BaseModel):
    documento: Optional[str] = Field(
        default=None,
        description="DNI/NIF, NIE, CIF o Número de la Seguridad Social (NUSS/NAF) español.",
        examples=["B85905495"],
    )
    iban: Optional[str] = Field(
        default=None,
        description="IBAN español (ES + 22 dígitos).",
        examples=["ES9121000418450200051332"],
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {"documento": "B85905495", "iban": "ES9121000418450200051332"},
                {"documento": "X1234567L"},
            ]
        }
    }


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def landing_page():
    secret_activo = bool(os.environ.get("RAPIDAPI_PROXY_SECRET", "").strip())
    modo_sec = "RapidAPI Proxy Secret ACTIVO" if secret_activo else "Modo Desarrollo Local (sin Proxy Secret)"
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>MicroAPIs V3 · Suite Comercial FastAPI</title>
  <style>
    :root {{
      --bg: #0A0F1A; --surface: #111827; --border: #1F2937;
      --ink: #F3F4F6; --muted: #9CA3AF; --accent: #22D3EE; --ok: #10B981;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0; background: var(--bg); color: var(--ink);
      font-family: ui-sans-serif, system-ui, -apple-system, sans-serif; line-height: 1.55;
    }}
    .wrap {{ max-width: 960px; margin: 0 auto; padding: 36px 20px; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, monospace; }}
    .top {{ display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; border-bottom: 1px solid var(--border); padding-bottom: 18px; }}
    .pill {{ font-size: 0.78rem; padding: 4px 10px; border-radius: 999px; background: rgba(16,185,129,0.12); color: var(--ok); border: 1px solid rgba(16,185,129,0.3); }}
    h1 {{ font-size: 2rem; margin: 22px 0 8px; letter-spacing: -0.02em; }}
    p.lead {{ color: var(--muted); max-width: 65ch; margin: 0 0 22px; }}
    .actions {{ display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 28px; }}
    .btn {{
      padding: 10px 16px; border-radius: 7px; font-weight: 600; text-decoration: none; font-size: 0.9rem;
      border: 1px solid var(--border); color: var(--ink); background: var(--surface);
    }}
    .btn-primary {{ background: var(--accent); color: #06202A; border-color: var(--accent); }}
    .grid {{ display: grid; gap: 14px; }}
    .card {{ background: var(--surface); border: 1px solid var(--border); border-radius: 8px; padding: 18px; }}
    .method {{ font-size: 0.76rem; font-weight: 700; padding: 3px 8px; border-radius: 4px; background: rgba(34,211,238,0.12); color: var(--accent); margin-right: 8px; }}
    .card h2 {{ font-size: 1.05rem; margin: 0 0 6px; }}
    .card p {{ margin: 0; color: var(--muted); font-size: 0.9rem; }}
  </style>
</head>
<body>
  <main class="wrap">
    <div class="top">
      <strong class="mono" style="font-size:1.1rem;">MicroAPIs_V3 <span style="color:var(--muted);">v{APP_VERSION}</span></strong>
      <span class="pill mono">HEALTH: ONLINE · {modo_sec}</span>
    </div>
    <h1>Suite Comercial de Micro-APIs en España</h1>
    <p class="lead">Servicios REST de baja latencia construidos con FastAPI, listos para monetizar en RapidAPI Hub y desplegar en Render o Koyeb.</p>
    <div class="actions">
      <a class="btn btn-primary" href="/docs">Documentación Swagger (/docs)</a>
      <a class="btn" href="/openapi.json">Esquema OpenAPI (/openapi.json)</a>
      <a class="btn" href="/health">Healthcheck JSON (/health)</a>
    </div>
    <section class="grid">
      <article class="card">
        <h2><span class="method mono">POST</span><span class="mono">/api/v1/validar-fiscal-es</span></h2>
        <p>Validación matemática oficial de DNI/NIF, NIE, CIF (tipo societario y provincia), NUSS/NAF e IBAN español (módulo 97 + entidad bancaria).</p>
      </article>
      <article class="card">
        <h2><span class="method mono">POST</span><span class="mono">/api/v1/optimizar-imagen</span></h2>
        <p>Limpieza total de metadatos EXIF/GPS/cámara, redimensionado proporcional y conversión a WebP/PNG/AVIF vía multipart o Base64.</p>
      </article>
      <article class="card">
        <h2><span class="method mono">GET</span><span class="mono">/api/v1/subvenciones-bdns</span></h2>
        <p>Radar paginado de convocatorias y ayudas públicas en España con caché de 6 horas y filtros por palabra clave y comunidad autónoma.</p>
      </article>
    </section>
  </main>
</body>
</html>"""


@app.get("/health", tags=["Sistema"])
def healthcheck():
    """Estado operativo del servicio / Service healthcheck."""
    return {
        "ok": True,
        "servicio": "MicroAPIs_V3",
        "version": APP_VERSION,
        "rapidapi_proxy_secret_activo": bool(os.environ.get("RAPIDAPI_PROXY_SECRET", "").strip()),
    }


@app.post(
    "/api/v1/validar-fiscal-es",
    tags=["Fiscal y Bancario España"],
    summary="Validador de DNI/NIE/CIF/NUSS e IBAN español",
)
def endpoint_validar_fiscal(payload: ValidarFiscalRequest):
    """
    Valida matemáticamente documentos fiscales/laborales españoles (DNI/NIF, NIE, CIF, NUSS/NAF)
    y cuentas IBAN españolas (`ES` + 22 dígitos con módulo 97 e identificación de banco).
    """
    if not payload.documento and not payload.iban:
        raise HTTPException(
            status_code=400,
            detail="Debes enviar al menos 'documento' o 'iban' en el cuerpo JSON.",
        )

    resultado_doc = validar_documento_es(payload.documento) if payload.documento else None
    resultado_iban = validar_iban_es(payload.iban) if payload.iban else None

    errores = []
    if resultado_doc and not resultado_doc["valido"]:
        errores.append(resultado_doc["error"])
    if resultado_iban and not resultado_iban["valido"]:
        errores.append(resultado_iban["error"])

    valido_global = len(errores) == 0
    tipo_resumen = []
    if resultado_doc and resultado_doc.get("tipo"):
        tipo_resumen.append(resultado_doc["tipo"])
    if resultado_iban:
        tipo_resumen.append("IBAN_ES")

    return {
        "ok": True,
        "valido": valido_global,
        "tipo": "+".join(tipo_resumen) if tipo_resumen else None,
        "detalles": {
            "documento": resultado_doc,
            "iban": resultado_iban,
        },
        "errores": errores,
    }


@app.post(
    "/api/v1/optimizar-imagen",
    tags=["Privacidad e Imagen"],
    summary="Limpiador de EXIF/GPS y conversor a WebP/PNG/AVIF",
)
async def endpoint_optimizar_imagen(
    request: Request,
    file: Optional[UploadFile] = File(default=None, description="Archivo de imagen (multipart/form-data)"),
    calidad: int = Form(default=82, ge=1, le=100),
    max_ancho: Optional[int] = Form(default=None, ge=16, le=8000),
    formato: str = Form(default="webp"),
    descarga_directa: bool = Form(default=False),
):
    """
    Elimina el 100 % de metadatos EXIF/GPS/cámara y convierte la imagen a WebP/PNG/AVIF.
    Admite subida `multipart/form-data` (`file`) o cuerpo `application/json` con `imagen_base64`.
    """
    raw_bytes = None
    content_type = (request.headers.get("content-type") or "").lower()

    if "application/json" in content_type:
        try:
            body = await request.json()
        except Exception:
            raise HTTPException(status_code=400, detail="Cuerpo JSON inválido.")
        b64 = body.get("imagen_base64")
        if not b64:
            raise HTTPException(status_code=400, detail="Falta el campo 'imagen_base64' en el JSON.")
        calidad = int(body.get("calidad", 82))
        max_ancho = body.get("max_ancho")
        if max_ancho is not None:
            max_ancho = int(max_ancho)
        formato = body.get("formato", "webp")
        descarga_directa = bool(body.get("descarga_directa", False))
        try:
            raw_bytes = decodificar_base64_imagen(b64)
        except Exception:
            raise HTTPException(status_code=400, detail="El campo 'imagen_base64' no es Base64 válido.")
    elif file is not None:
        raw_bytes = await file.read()
    else:
        raise HTTPException(
            status_code=400,
            detail="Envía un archivo en 'file' (multipart/form-data) o un JSON con 'imagen_base64'.",
        )

    try:
        res = optimizar_imagen_bytes(
            raw_bytes=raw_bytes,
            calidad=calidad,
            max_ancho=max_ancho,
            formato=formato,
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception:
        raise HTTPException(status_code=400, detail="No se pudo procesar la imagen proporcionada.")

    out_bytes = res.pop("_raw_bytes")
    if descarga_directa:
        return Response(
            content=out_bytes,
            media_type=res["mime_type"],
            headers={
                "Content-Disposition": f'attachment; filename="imagen_limpia.{res["formato"]}"',
                "X-Exif-Stripped": "true",
                "X-Savings-Percent": str(res["ahorro_porcentaje"]),
            },
        )

    return {"ok": True, **res}


@app.get(
    "/api/v1/subvenciones-bdns",
    tags=["Subvenciones España"],
    summary="Radar estructurado de ayudas y subvenciones públicas (BDNS)",
)
def endpoint_subvenciones_bdns(
    palabra_clave: str = Query(default="", description="Palabra clave (ej: digital, empleo, moves)"),
    comunidad: str = Query(default="", description="Comunidad Autónoma o 'Nacional'"),
    limit: int = Query(default=10, ge=1, le=50, description="Resultados por página"),
    page: int = Query(default=1, ge=1, description="Número de página"),
):
    """
    Devuelve convocatorias y ayudas públicas en España en formato JSON paginado,
    con caché en memoria de 6 horas y respaldo resiliente.
    """
    datos = obtener_subvenciones(
        palabra_clave=palabra_clave,
        comunidad=comunidad,
        limit=limit,
        page=page,
    )
    return {"ok": True, **datos}
