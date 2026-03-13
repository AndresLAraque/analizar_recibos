from __future__ import annotations

import io
import json
import re
from pathlib import Path
from typing import Optional
import sys
import shutil
import subprocess

try:
    import streamlit as st
except Exception:  # pragma: no cover - interactive only
    raise

try:
    from PIL import Image
except Exception:  # pragma: no cover
    raise

# pytesseract is optional; if not available we still show raw image and ask user to install
try:
    import pytesseract
    _HAS_TESSERACT = True
except Exception:
    pytesseract = None
    _HAS_TESSERACT = False

# Ensure the 'src' directory (parent of this package) is on sys.path so
# `import recibos` works when running this file directly (e.g. via
# `streamlit run src/recibos/streamlit_app.py`).
_src_dir = str(Path(__file__).resolve().parents[1])
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

try:
    from recibos import parse_datetime, parse_total
except ModuleNotFoundError:
    # Last-resort: load the package module directly from its __init__.py
    import importlib.util

    init_path = Path(_src_dir) / "recibos" / "__init__.py"
    spec = importlib.util.spec_from_file_location("recibos", str(init_path))
    recibos_mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(recibos_mod)
    parse_datetime = recibos_mod.parse_datetime
    parse_total = recibos_mod.parse_total


PRICE_RE = re.compile(r"(\d+[.,]\d{2})")


def ocr_image_to_text(image: Image.Image, lang: Optional[str] = None) -> str:
    if not _HAS_TESSERACT:
        return ""
    args = {}
    if lang:
        args['lang'] = lang
    return pytesseract.image_to_string(image, **args)


def extract_from_text(text: str) -> dict:
    lines = [l.strip() for l in text.splitlines() if l.strip()]

    shop_name = None
    items = []
    total_price = None
    date = None
    time = None

    # Heuristic: first non-empty line is shop name (often)
    if lines:
        shop_name = lines[0]

    # find date/time anywhere
    for l in lines:
        d, t = parse_datetime(l)
        if d and not date:
            date = d
        if t and not time:
            time = t

    # collect lines that look like items (contain price) or look like grocery lines
    for l in lines:
        # skip the shop name line
        if l == shop_name:
            continue
        if PRICE_RE.search(l):
            items.append(l)
        else:
            # loose heuristic: lines with all caps and words might be items
            if re.search(r"\b\d+\b", l):
                items.append(l)

    # find explicit lines mentioning total
    for l in reversed(lines):
        if re.search(r"total|subtotal|amount due|amount", l, flags=re.IGNORECASE):
            # try to extract price from this line
            m = PRICE_RE.search(l)
            if m:
                try:
                    total_price = float(m.group(1).replace(',', '.'))
                except Exception:
                    total_price = None
            break

    # fallback: take max price seen
    if total_price is None:
        prices = []
        for l in lines:
            for m in PRICE_RE.findall(l):
                try:
                    prices.append(float(m.replace(',', '.')))
                except Exception:
                    continue
        if prices:
            total_price = max(prices)

    return {
        "shop_name": shop_name,
        "items": items,
        "total_price": total_price,
        "date": date,
        "time": time,
        "raw_text": text,
    }


def save_extraction(key: str, entry: dict, out_path: Path) -> None:
    data = {}
    if out_path.exists():
        try:
            data = json.loads(out_path.read_text(encoding='utf-8'))
        except Exception:
            data = {}
    data[key] = entry
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


def main():
    st.title("Extractor de recibos — Upload y OCR")

    st.sidebar.header("Opciones")
    lang = st.sidebar.text_input("pytesseract language (e.g. eng, spa)", value="eng")
    show_raw = st.sidebar.checkbox("Mostrar texto OCR", value=True)
    save_output = st.sidebar.checkbox("Guardar extracción en extraction.json", value=False)
    # allow user to specify tesseract executable path if it's not on PATH
    tesseract_path = st.sidebar.text_input("Tesseract executable path (optional)", value="")
    image_width = st.sidebar.slider("Image display width", min_value=200, max_value=1200, value=700)
    st.sidebar.markdown("---")
    st.sidebar.subheader("Preprocesado (OpenCV)")
    scale = st.sidebar.slider("Escalar imagen (factor)", min_value=1.0, max_value=3.0, value=1.0, step=0.1)
    binarize = st.sidebar.selectbox("Binarización", options=["none", "otsu", "adaptive"], index=0)
    denoise = st.sidebar.checkbox("Denoise (median)", value=False)
    sharpen = st.sidebar.checkbox("Sharpen", value=False)
    st.sidebar.markdown("---")
    st.sidebar.subheader("OCR options")
    psm = st.sidebar.selectbox("Tesseract PSM", options=[3,4,6,7,11,12], index=2)
    oem = st.sidebar.selectbox("Tesseract OEM", options=[0,1,2,3], index=1)
    use_easyocr_if_missing = st.sidebar.checkbox("Usar EasyOCR si Tesseract falta", value=True)
    show_intermediate = st.sidebar.checkbox("Mostrar imagen preprocesada", value=False)
    # Button to test the provided or auto-detected tesseract executable
    if st.sidebar.button("Probar ruta de Tesseract"):
        # determine candidate
        candidate = None
        if tesseract_path:
            p = Path(tesseract_path)
            if p.exists():
                # If user pointed to a directory, look for tesseract.exe inside
                if p.is_dir():
                    exe_candidate = p / "tesseract.exe"
                    if exe_candidate.exists():
                        candidate = str(exe_candidate)
                    else:
                        # maybe user provided folder without exe
                        st.sidebar.warning(f"La ruta indicada es un directorio y no contiene 'tesseract.exe': {tesseract_path}")
                else:
                    # if user provided a file path but not the exe, try appending
                    if p.suffix.lower() != ".exe":
                        alt = p.with_name("tesseract.exe")
                        if alt.exists():
                            candidate = str(alt)
                        else:
                            candidate = str(p)
                    else:
                        candidate = str(p)
            else:
                st.sidebar.error(f"Ruta indicada no encontrada: {tesseract_path}")

        if not candidate:
            candidate = shutil.which("tesseract")

        if not candidate:
            # check common Windows locations
            for cp in [r"C:\Program Files\Tesseract-OCR\tesseract.exe", r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"]:
                if Path(cp).exists():
                    candidate = cp
                    break

        if not candidate:
            st.sidebar.error("No se encontró tesseract.exe. Instala Tesseract o pega la ruta completa en el campo de arriba.")
        else:
            try:
                proc = subprocess.run([candidate, "--version"], capture_output=True, text=True, timeout=5)
                if proc.returncode == 0:
                    st.sidebar.success(f"Tesseract encontrado: {candidate}")
                    st.sidebar.text_area("tesseract --version", proc.stdout + proc.stderr, height=120)
                else:
                    st.sidebar.error(f"tesseract devolvió código {proc.returncode}")
                    st.sidebar.text_area("Salida", proc.stdout + proc.stderr, height=120)
            except OSError as e:
                # WinError 5 (Access is denied) and other OS errors
                st.sidebar.error(f"Error ejecutando tesseract: {e} (errno={getattr(e, 'winerror', getattr(e, 'errno', None))})")
                # If on Windows, try to fetch ACL info with PowerShell to help diagnosis
                try:
                    ps_cmd = [
                        "powershell",
                        "-NoProfile",
                        "-Command",
                        f"Get-Acl -Path '{candidate}' | Format-List -Property *"
                    ]
                    acl = subprocess.run(ps_cmd, capture_output=True, text=True, timeout=5)
                    if acl.returncode == 0 and acl.stdout.strip():
                        st.sidebar.text_area("Get-Acl (permissions)", acl.stdout, height=200)
                    else:
                        # show stderr or note unavailability
                        st.sidebar.text_area("Get-Acl (error)", acl.stderr or "No output", height=120)
                except Exception:
                    # ignore errors fetching ACL
                    pass
            except Exception as e:
                st.sidebar.error(f"Error ejecutando tesseract: {e}")

    uploaded = st.file_uploader("Sube una imagen de recibo (jpg/png)", type=["jpg", "jpeg", "png", "tif", "tiff"], accept_multiple_files=False)
    if not uploaded:
        st.info("Sube o arrastra una imagen para comenzar")
        if not _HAS_TESSERACT:
            st.warning("pytesseract no está instalado o no se detectó Tesseract. Instala pytesseract y el binario tesseract para OCR.")
        return

    # read image
    image_data = uploaded.read()
    image = Image.open(io.BytesIO(image_data)).convert("RGB")
    st.image(image, caption=getattr(uploaded, 'name', 'uploaded'), width=image_width)

    text = ""
    # Preprocess and enhanced OCR helpers
    try:
        import numpy as np
    except Exception:
        np = None

    def preprocess_image(pil_img: Image.Image, scale: float = 1.0, binarize_mode: str = "none", denoise_flag: bool = False, sharpen_flag: bool = False) -> Image.Image:
        try:
            if _HAS_CV2 and np is not None:
                arr = np.array(pil_img)
                img = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
                if scale != 1.0:
                    h, w = img.shape[:2]
                    img = cv2.resize(img, (int(w*scale), int(h*scale)), interpolation=cv2.INTER_CUBIC)
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                if denoise_flag:
                    gray = cv2.medianBlur(gray, 3)
                if binarize_mode == 'otsu':
                    _, gray = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                elif binarize_mode == 'adaptive':
                    gray = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)
                if sharpen_flag:
                    kernel = np.array([[0,-1,0],[-1,5,-1],[0,-1,0]])
                    gray = cv2.filter2D(gray, -1, kernel)
                rgb = cv2.cvtColor(gray, cv2.COLOR_GRAY2RGB)
                return Image.fromarray(rgb)
            else:
                img = pil_img.copy()
                if scale != 1.0:
                    w, h = img.size
                    img = img.resize((int(w*scale), int(h*scale)), Image.BICUBIC)
                img = img.convert('L')
                if denoise_flag and hasattr(Image, 'Filter'):
                    img = img.filter(Image.Filter.MedianFilter(size=3))
                if binarize_mode == 'otsu':
                    img = img.point(lambda p: 255 if p > 128 else 0)
                return img.convert('RGB')
        except Exception:
            return pil_img

    def perform_ocr(pil_img: Image.Image, lang: Optional[str] = None, psm_val: int = 6, oem_val: int = 1):
        raw = ""
        words_conf = []
        t_available = False
        if _HAS_TESSERACT:
            try:
                t_available = bool(getattr(pytesseract, 'pytesseract', None) and getattr(pytesseract.pytesseract, 'tesseract_cmd', None))
            except Exception:
                t_available = False

        if t_available:
            conf = f"--oem {oem_val} --psm {psm_val}"
            try:
                raw = pytesseract.image_to_string(pil_img, lang=lang, config=conf) if lang else pytesseract.image_to_string(pil_img, config=conf)
            except Exception:
                raw = ""
            try:
                data = pytesseract.image_to_data(pil_img, output_type=pytesseract.Output.DICT)
                for i, txt in enumerate(data.get('text', [])):
                    if txt.strip():
                        confv = data.get('conf', [])[i]
                        try:
                            confv = float(confv)
                        except Exception:
                            confv = None
                        words_conf.append((txt, confv))
            except Exception:
                pass
            return raw, words_conf

        if _HAS_EASYOCR:
            try:
                langs = [lang] if lang else ['en']
                reader = easyocr.Reader(langs, gpu=False)
                if np is not None:
                    arr = np.array(pil_img)
                    res = reader.readtext(arr)
                else:
                    res = reader.readtext(pil_img)
                parts = []
                for bbox, txt, confv in res:
                    parts.append(txt)
                    words_conf.append((txt, float(confv)))
                raw = "\n".join(parts)
                return raw, words_conf
            except Exception:
                return "", []

        return "", []
    # Prepare tesseract executable path if provided or auto-detect
    if _HAS_TESSERACT:
        # If user provided a path, prefer it
        t_exec = None
        if tesseract_path:
            p = Path(tesseract_path)
            if p.exists():
                t_exec = str(p)
            else:
                st.warning(f"Tesseract path provided but not found: {tesseract_path}")

        if not t_exec:
            # try to find in PATH
            t = shutil.which("tesseract")
            if t:
                t_exec = t
        # also check common Windows installation locations
        if not t_exec:
            common_paths = [
                r"C:\Program Files\Tesseract-OCR\tesseract.exe",
                r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
            ]
            for cp in common_paths:
                if Path(cp).exists():
                    t_exec = cp
                    break

        if t_exec:
            try:
                pytesseract.pytesseract.tesseract_cmd = t_exec
            except Exception:
                # older/newer pytesseract might expose attribute differently; ignore
                pass

        if not (tesseract_path or shutil.which("tesseract")) and not t_exec:
            st.warning("Tesseract no está instalado o no está en PATH. Instala el binario tesseract y/o proporciona su ruta en la barra lateral para habilitar OCR.")

        # Prepare preprocessed image
        pre_img = preprocess_image(image, scale=scale, binarize_mode=binarize, denoise_flag=denoise, sharpen_flag=sharpen)
        if show_intermediate:
            st.subheader("Imagen preprocesada")
            st.image(pre_img, width=image_width)

        # Buttons: explicit OCR run and quick total-extract
        ocr_clicked = st.button("Ejecutar OCR con configuración")
        total_clicked = st.button("Extraer total (zona inferior)")

        # Decide whether to auto-run OCR: if tesseract binary exists, run automatically unless user prefers manual
        auto_run = bool(t_exec) or (_HAS_EASYOCR and use_easyocr_if_missing)

        if ocr_clicked or auto_run:
            with st.spinner("Ejecutando OCR ..."):
                try:
                    text, words_conf = perform_ocr(pre_img, lang=lang, psm_val=psm, oem_val=oem)
                except Exception as e:
                    st.error(f"Error during OCR: {e}")
                    text = ""
                    words_conf = []

                if words_conf:
                    st.subheader("Palabras detectadas (ejemplo)")
                    # show first 50 words with confidences
                    st.table([{"text": w, "conf": c} for w, c in words_conf[:50]])

        elif total_clicked:
            # crop bottom 25% for total detection
            w, h = image.size
            crop_box = (0, int(h*0.7), w, h)
            region = image.crop(crop_box)
            pre_region = preprocess_image(region, scale=scale, binarize_mode=binarize, denoise_flag=denoise, sharpen_flag=sharpen)
            st.image(pre_region, caption="Región analizada (inferior)", width=image_width)
            # run OCR with price-focused config using pytesseract if available, else fallback
            price_text, _ = perform_ocr(pre_region, lang=lang, psm_val=7, oem_val=oem)
            # attempt to extract price
            m = PRICE_RE.search(price_text)
            price_val = float(m.group(1).replace(',', '.')) if m else None
            st.write({"detected_price_text": price_text, "price_value": price_val})
            text = price_text
        else:
            text = ""
    else:
        st.warning("OCR no disponible: pytesseract no está instalado en el entorno. Instala pytesseract y el binario tesseract para habilitar OCR.")

    result = extract_from_text(text)

    if show_raw:
        st.subheader("Texto extraído (OCR)")
        st.text_area("raw", value=result['raw_text'], height=200)

    st.subheader("Campos extraídos")
    st.write({
        "shop_name": result["shop_name"],
        "items_count": len(result["items"]),
        "total_price": result["total_price"],
        "date": result["date"],
        "time": result["time"],
    })

    # Link to download Tesseract (UB Mannheim builds) and helper script
    st.markdown("---")
    st.markdown("### Instalación de Tesseract")
    st.markdown("Si no quieres instalar Tesseract manualmente, puedes descargar una build precompilada (UB-Mannheim). [Abrir página de descargas](https://digi.bib.uni-mannheim.de/tesseract/)")
    if st.button("Mostrar instrucciones de instalación (PowerShell)"):
        st.code("scripts/install_tesseract.ps1", language='powershell')

    # Allow export of the current extraction as CSV
    try:
        if result and (result.get('items') or result.get('total_price') is not None or result.get('shop_name')):
            import csv

            csv_buffer = io.StringIO()
            writer = csv.writer(csv_buffer)
            # header
            writer.writerow(["image", "shop_name", "total_price", "date", "time", "items"])
            items_joined = " | ".join(result.get('items', [])) if result.get('items') else ''
            writer.writerow([getattr(uploaded, 'name', 'uploaded_image'), result.get('shop_name'), result.get('total_price'), result.get('date'), result.get('time'), items_joined])
            csv_data = csv_buffer.getvalue()
            st.download_button("Descargar CSV de extracción", data=csv_data, file_name="extraction.csv", mime="text/csv")
    except Exception:
        # safe fallback: ignore CSV export errors
        pass

    if st.button("Mostrar items"):
        st.write(result["items"])

    if save_output:
        out_path = Path.cwd() / "extraction.json"
        key = getattr(uploaded, 'name', 'uploaded_image')
        save_extraction(key, {k: v for k, v in result.items() if k != 'raw_text'}, out_path)
        st.success(f"Guardado en {out_path}")


if __name__ == '__main__':
    main()
