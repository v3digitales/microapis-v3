# MicroAPIs V3 — Suite Comercial en FastAPI para RapidAPI

Servicio backend de baja latencia listo para desplegar con 1 clic en **Render** o **Koyeb** y monetizar en **RapidAPI Hub**.

## Endpoints incluidos

1. `POST /api/v1/validar-fiscal-es` — Validador matemático oficial de **DNI/NIF**, **NIE**, **CIF** (tipo societario y provincia fiscal), **NUSS/NAF** (12 dígitos) e **IBAN español** (módulo 97 + entidad bancaria).
2. `POST /api/v1/optimizar-imagen` — Eliminación total de metadatos **EXIF/GPS/cámara**, redimensionado proporcional y conversión a **WebP / PNG / AVIF** (multipart o Base64).
3. `GET /api/v1/subvenciones-bdns` — Radar estructurado de convocatorias y ayudas públicas en España (caché 6h + respaldo resiliente).

---

## Despliegue gratuito con 1 clic en Render

1. Entra en [dashboard.render.com](https://dashboard.render.com/) → **New +** → **Blueprint** (o **Web Service**).
2. Conecta el repositorio `https://github.com/v3digitales/microapis-v3`.
3. Render detectará automáticamente `render.yaml` (`plan: free`, `healthCheckPath: /health`).
4. En **Environment Variables**, añade:
   - `RAPIDAPI_PROXY_SECRET`: pega el *Proxy Secret* que te entrega RapidAPI Studio en la pestaña **Security** (en local puedes dejarlo vacío para pruebas libres).
5. Haz clic en **Apply** y copia tu URL pública (ej. `https://microapis-v3.onrender.com`).

---

## Conexión en RapidAPI Studio y Planes de Precios

1. En [RapidAPI Studio](https://rapidapi.com/studio), pulsa **Add API Project** → **Import OpenAPI**.
2. Sube el archivo `openapi_rapidapi.json` incluido en la raíz de este repositorio (o apunta a `https://tu-app.onrender.com/openapi.json`).
3. En **Base URL**, introduce tu URL de Render (`https://microapis-v3.onrender.com`).
4. En **Security / Threat Protection**, activa **Require X-RapidAPI-Proxy-Secret** y copia ese secreto en Render como `RAPIDAPI_PROXY_SECRET`.
5. Configura tus planes de monetización recomendados en **Pricing**:
   - **BASIC (Free):** `0 $/mes` — `50 peticiones/mes` (para pruebas de desarrolladores).
   - **PRO:** `9,99 $/mes` — `5.000 peticiones/mes` (`0,002 $/req` adicional).
   - **ULTRA:** `29,99 $/mes` — `50.000 peticiones/mes` (ideal para SaaS, gestorías y e-commerce).

---

## Ejecución y tests en local

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
pytest -v
```
