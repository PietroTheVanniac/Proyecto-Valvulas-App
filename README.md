# Tablero e Inspector Técnico de Válvulas Check – METOR S.A.

Aplicación web en **Streamlit** para auditar, consultar y actualizar el inventario maestro de válvulas check (`Planta I` y `Planta II`), cruzar documentación técnica e interactuar mediante una consola de ingeniería asistida por IA.

---

## Estructura del proyecto

```text
app_registro_metor/
├── streamlit_app.py              # Entrada principal (st.navigation)
├── requirements.txt              # Dependencias Python
├── .streamlit/
│   ├── config.toml               # Tema corporativo METOR
│   └── secrets.toml.example      # Plantilla para API keys locales
├── app_pages/
│   ├── dashboard.py              # Tablero gerencial (KPIs, brechas, gráficos Altair)
│   ├── consola_ordenes.py        # Consola de órdenes con asistente IA y memoria de sesión
│   ├── registro.py               # Edición controlada sobre Excel maestro
│   ├── visor_pdf.py              # Visor de planos P&ID y hojas de datos
│   └── buscador_z.py             # Buscador sobre índice documental local
└── core/
    ├── inventory.py              # Carga y clasificación del inventario Excel
    ├── command_engine.py         # Motor de órdenes + integración REST con APIs de IA
    ├── agents.py                 # Enrutamiento Planta I / Planta II y búsqueda de evidencia
    ├── indexer.py                # Indexador SQLite (z_index.db, excluido del repo)
    └── cache_helpers.py          # Caché Streamlit y utilidades UI
```

---

## Ejecución local

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

> **Nota:** El archivo Excel maestro (`Inventario_Valvulas_Check_METOR_v5_final.xlsx`) y la base local `z_index.db` están excluidos en `.gitignore` para no exponer datos operativos en GitHub.

---

## Instrucciones para conectar o añadir una API (Google AI Studio / Gemini)

Esta aplicación usa **`urllib.request`** (biblioteca estándar de Python, sin SDKs obligatorios) en `core/command_engine.py` para conectarse a APIs de IA y combinar la respuesta del modelo con la evidencia verificada del inventario.

### Opción A: Usar tu clave gratuita de Google AI Studio (ya soportado)

1. Entra a [Google AI Studio](https://aistudio.google.com/apikey) y crea una API Key gratuita (`AIza...`).
2. Configúrala de cualquiera de estas 3 formas:
   - **En la app (solo sesión):** abre el botón **Motor IA** en `Consola de Órdenes`, selecciona `Google Gemini (Gratis)` (o `Auto (detectar)`) y pega tu `API Key`.
   - **Archivo de secretos:** copia `.streamlit/secrets.toml.example` a `.streamlit/secrets.toml` y coloca `GEMINI_API_KEY = "tu_clave"`.
   - **Variable de entorno:**
     ```powershell
     $env:GEMINI_API_KEY="tu_clave"
     streamlit run streamlit_app.py
     ```

### Opción B: Cómo pedirle a Google AI Studio que añada o cambie la API

Si importas este repositorio en **Google AI Studio** (o usas un asistente de código sobre este repo), los puntos exactos donde vive la integración son:

1. **`core/command_engine.py`**:
   - `resolve_llm_status(provider, session_api_key)`: detecta qué proveedor está activo (`Auto (detectar)`, `IA Gratuita (Sin clave)`, `Google Gemini (Gratis)`, `Groq (Gratis)`, `Ollama (Local)`, `Solo Motor Local`).
   - `_call_gemini_rest(api_key, sys_prompt, prompt)`: realiza la petición `POST` a:
     `https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}`
     (actualmente prueba `gemini-2.5-flash` y `gemini-2.0-flash`).
   - `_try_llm_synthesis(...)`: construye el `prompt` con el historial reciente (`history[-4:]`) y la evidencia local (`grounded_context`), y llama al proveedor seleccionado.
   - `process_engineering_order(...)`: orquesta el análisis local y luego invoca `_try_llm_synthesis(...)` (si falla o no hay red, cae automáticamente al **Motor Razonador Local**).

2. **`app_pages/consola_ordenes.py`**:
   - Popover **`Motor IA`** (líneas 14–36): selector de proveedor (`st.selectbox` con key `session_llm_provider`) y campo `st.text_input(..., type="password", key="session_gemini_key")`.

3. **Si deseas usar el SDK oficial `google-genai` en lugar de REST**:
   - Agrega `google-genai>=1.0.0` a `requirements.txt`.
   - Reemplaza `_call_gemini_rest` en `core/command_engine.py` usando `from google import genai` y `client = genai.Client(api_key=api_key)`.
   - Mantén el fallback al **Motor Razonador Local** cuando no exista `GEMINI_API_KEY` o falle la red.
