"""recibos package: core extraction logic.

Exposes:
- extract_annotations(xml_path, out_path)

This module is intentionally lightweight and pure-python (stdlib only) so it
is easy to run in Docker or in a virtualenv.
"""
from __future__ import annotations

import re
import json
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple


def parse_datetime(text: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    if not text or not text.strip():
        return None, None
    text = text.strip()
    candidates = [
        "%m/%d/%y %H:%M:%S",
        "%m/%d/%Y %H:%M:%S",
        "%m-%d-%Y %I:%M%p",
        "%m-%d-%y %I:%M%p",
        "%d.%m.%y %H:%M",
        "%m/%d/%Y %H:%M",
        "%m/%d/%y %H:%M",
    ]

    txt = text
    # Heuristic tweaks
    if re.search(r"\d\.\d", txt):
        txt = txt.replace('.', ':')

    if re.search(r"\b(AM|PM)\b", txt, flags=re.IGNORECASE) and re.match(r".*:\d{2}(?:AM|PM)$", txt.replace(' ', '')):
        txt = re.sub(r"(\d{2})(AM|PM)$", r"\1:00\2", txt)

    for fmt in candidates:
        try:
            dt = datetime.strptime(txt, fmt)
            return dt.strftime("%Y%m%d"), dt.strftime("%H:%M:%S")
        except Exception:
            continue

    # Fallback regex extraction
    m_date = re.search(r"(\d{2})[\-/\.](\d{2})[\-/\.](\d{2,4})", text)
    m_time = re.search(r"(\d{1,2}:\d{2}(?::\d{2})?)", text)
    date_s = None
    time_s = None
    if m_date:
        mm, dd, yy = m_date.groups()
        if len(yy) == 2:
            yy = '20' + yy
        try:
            date_s = datetime.strptime(f"{yy}-{mm}-{dd}", "%Y-%m-%d").strftime("%Y%m%d")
        except Exception:
            date_s = None

    if m_time:
        t = m_time.group(1)
        if len(t.split(':')) == 2:
            t = t + ":00"
        try:
            time_s = datetime.strptime(t, "%H:%M:%S").strftime("%H:%M:%S")
        except Exception:
            time_s = None

    return date_s, time_s

def parse_total(text: Optional[str]) -> Optional[float]:
    if not text:
        return None
    txt = text.replace(',', '')
    m = re.search(r"(\d+\.\d{2})", txt)
    if m:
        try:
            return float(m.group(1))
        except Exception:
            return None
    m2 = re.search(r"(\d+)\b", txt)
    if m2:
        return float(m2.group(1))
    return None


def extract_annotations(xml_path: str | Path, out_path: str | Path) -> None:
    xml_path = Path(xml_path)
    out_path = Path(out_path)
    if not xml_path.exists():
        raise FileNotFoundError(f"annotations file not found: {xml_path}")

    tree = ET.parse(str(xml_path))
    root = tree.getroot()

    result: dict = {}

    for img in root.findall('image'):
        name = img.get('name')
        key = Path(name).name

        entry = {
            "shop_name": None,
            "items": [],
            "total_price": None,
            "date": None,
            "time": None,
        }

        for child in img:
            if child.tag != 'box':
                continue
            label = child.get('label')
            txt = None
            for a in child.findall('attribute'):
                if a.get('name') == 'text':
                    txt = (a.text or '').strip()
            if label == 'shop':
                entry['shop_name'] = txt
            elif label == 'item':
                if txt:
                    entry['items'].append(txt)
            elif label == 'total':
                entry['total_price'] = parse_total(txt)
            elif label == 'date_time':
                d, t = parse_datetime(txt)
                if d:
                    entry['date'] = d
                if t:
                    entry['time'] = t

        if (not entry['date'] or not entry['time']):
            for box in img.findall('box'):
                for a in box.findall('attribute'):
                    txt = (a.text or '').strip()
                    d, t = parse_datetime(txt)
                    if d and not entry['date']:
                        entry['date'] = d
                    if t and not entry['time']:
                        entry['time'] = t

        result[key] = entry

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open('w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)