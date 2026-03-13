# TestBanco — extracción de anotaciones

Este proyecto extrae información (tienda, líneas de items, total, fecha/hora) desde anotaciones XML
o desde imágenes de recibos usando OCR y heurísticas. El resultado principal es `extraction.json`.

Contenido relevante

- `src/recibos/__init__.py` — lógica central de extracción (`extract_annotations`).
- `src/recibos/cli.py` — CLI para ejecutar la extracción desde el XML.
- `src/recibos/streamlit_app.py` — interfaz Streamlit para subir imágenes y extraer datos (incluye
  preprocesado con OpenCV y fallback con EasyOCR si Tesseract no está disponible).
- `data/annotations.xml` — ejemplo/entrada por defecto para la extracción desde XML.
- `extraction.json` — salida generada por las herramientas.

Requisitos

- Python 3.8+ (se probó en 3.10+).
- Un entorno virtual recomendado (se asume `.venv` en la raíz del repo).
- Dependencias Python (ver `requirements.txt`).
- Para OCR con Tesseract: el binario del sistema `tesseract` (Windows: `tesseract.exe`).
  - Alternativa: EasyOCR (pure Python) puede usarse sin el binario, pero añade dependencias pesadas.

Instalación rápida (PowerShell, desde la raíz del repo)

1) Crear y activar un entorno virtual (si aún no lo tienes):

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

2) Instalar las dependencias Python (usa el python del venv si no activaste):

```powershell
# con venv activado
pip install -r requirements.txt

# o, sin activar el venv
C:/Users/Andres/Desktop/TestBanco/.venv/Scripts/python.exe -m pip install -r requirements.txt
```

Instalar Tesseract (recomendado para mejor rendimiento)

Nota: el binario Tesseract no se instala vía `pip`. Debes instalarlo en el sistema (Windows) o usar EasyOCR.

Opciones para Windows:

- Descargar el instalador/build precompilado (recomendado):
  - UB Mannheim (builds para Windows): https://digi.bib.uni-mannheim.de/tesseract/
  - Descarga el instalador `.exe` adecuado y ejecútalo. Por defecto suele instalarse en
    `C:\Program Files\Tesseract-OCR\tesseract.exe`.
- Usar Chocolatey (si lo tienes):
  ```powershell
  choco install tesseract -y
  ```
- Usar winget (si lo tienes):
  ```powershell
  winget install --id=UB-Mannheim.Tesseract
  ```

Verificar la instalación de Tesseract

```powershell
# en la misma terminal (reinicia si acabas de cambiar PATH)
C:\> tesseract --version
# o con ruta completa si no está en PATH
C:\> & 'C:\Program Files\Tesseract-OCR\tesseract.exe' --version
```

Si `--version` devuelve información, el binario está instalado correctamente.

Ejecutar la aplicación Streamlit (interfaz visual)

```powershell
# desde la raíz del repo, con el venv activado
python -m streamlit run src/recibos/streamlit_app.py

# o, sin activar el venv
C:/Users/Andres/Desktop/TestBanco/.venv/Scripts/python.exe -m streamlit run src/recibos/streamlit_app.py
```

Uso de la UI Streamlit

- En la barra lateral puedes:
  - Pegar la ruta al `tesseract.exe` si no está en PATH.
  - Ajustar preprocesado (escalar, binarización, denoise, sharpen).
  - Probar la ruta de Tesseract con "Probar ruta de Tesseract".
  - Ejecutar OCR con la configuración o extraer el total de la región inferior.

Ejecutar la extracción desde XML (CLI)

```powershell
# desde la raíz del repo (con venv activado)
python -m src.recibos.cli

# o invocando el python del venv sin activarlo
C:/Users/Andres/Desktop/TestBanco/.venv/Scripts/python.exe -m src.recibos.cli
```

Ejecutar pruebas (pytest)

```powershell
# instalar deps si no lo hiciste
pip install -r requirements.txt
pytest -q
```

Notas y recomendaciones

- Si no deseas instalar un binario del sistema, instala `easyocr` y sus dependencias (ya está listado en `requirements.txt`),
  pero ten en cuenta que EasyOCR puede descargar modelos y requiere más espacio/CPU.
- Si la app muestra errores de permisos (WinError 5) al ejecutar `tesseract.exe`, prueba ejecutar el comando `tesseract --version`
  directamente en PowerShell para verificar; comprueba permisos del archivo con `Get-Acl` y revisa el antivirus/Defender.
- Para reproducibilidad, la app guarda la extracción en `extraction.json` si marcas la opción correspondiente en la UI.

¿Problemas con la instalación automática del instalador en Windows?

- Puedo añadir un script `scripts/install_tesseract.ps1` que descargue el instalador de UB‑Mannheim y lo lance (requiere permisos de administrador).
  Dime si quieres que lo incluya y lo ejecute por ti.

---

Si quieres que actualice el README con instrucciones específicas para Docker o cree el script de instalación automatizada, dímelo y lo preparo.

Path C:\Program Files\Tesseract-OCR\tesseract.exe
