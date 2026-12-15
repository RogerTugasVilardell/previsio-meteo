#!/usr/bin/env python3
"""Descarrega la predicció general del Meteocat i la deixa a punt per al visor de Nació.

Ús: python3 transforma.py [fitxer_local.json]

- Sense arguments, descarrega https://static-m.meteo.cat/content/opendata/dadesobertes_pg.json
- Escriu public/dades.js (window.NACIO_METEO={...}), public/dades.json i, si el fitxer
  original ha canviat, una còpia a public/historic/AAAAMMDD-HHMM.json.
- S'atura amb un error si l'estructura no és l'esperada: així no es publica res trencat
  i a GitHub Pages hi queda la darrera versió bona.
Només biblioteca estàndard.
"""
import email.utils
import hashlib
import json
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

URL = "https://static-m.meteo.cat/content/opendata/dadesobertes_pg.json"
AQUI = Path(__file__).resolve().parent
PUBLIC = AQUI / "public"
HISTORIC = PUBLIC / "historic"
SIMBOLS = json.loads((AQUI / "codis" / "simbols.json").read_text(encoding="utf-8"))
TENDENCIES = {"tg", "tx", "tn"}
TEXTOS = ["estatDelCel", "precipitacions", "temperatures", "visibilitat", "vent"]
POSICIO = re.compile(r"^\(\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\)$")


class ErrorDades(Exception):
    pass


def comprova(cond, missatge):
    if not cond:
        raise ErrorDades(missatge)


def descarrega():
    req = urllib.request.Request(URL, headers={"User-Agent": "previsio-meteo (GitHub Actions)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        cos = r.read()
        lm = r.headers.get("Last-Modified")
    modificat = email.utils.parsedate_to_datetime(lm).astimezone(timezone.utc) if lm else None
    return cos, modificat


def posicio(text):
    m = POSICIO.match(str(text).strip())
    comprova(m, f"posició il·legible: {text!r}")
    lon, lat = float(m.group(1)), float(m.group(2))
    comprova(-1.5 < lon < 4.5 and 39.5 < lat < 43.5, f"posició fora de Catalunya: {text!r}")
    return round(lon, 4), round(lat, 4)


def simbols(llista, tipus):
    sortida = []
    for s in llista or []:
        codi = s.get("codi")
        comprova(isinstance(codi, int), f"{tipus}: codi no numèric {codi!r}")
        if str(codi) not in SIMBOLS:
            print(f"AVÍS: codi {codi} ({tipus}) sense descripció", file=sys.stderr)
        sortida.append([codi, *posicio(s.get("posicio"))])
    return sortida


def vents(llista):
    sortida = []
    for v in llista or []:
        vel = str(v.get("velocitat", "")).strip().lower()
        variable = vel in ("var", "variable", "")
        direccio = None if variable else v.get("direccio")
        comprova(variable or isinstance(direccio, (int, float)), f"vent: direcció {direccio!r}")
        km = None if variable else int(vel)
        bf = [int(x) for x in re.findall(r"\d+", str(v.get("beaufort", "")))]
        sortida.append([direccio, km, bf[0] if bf else None, bf[-1] if bf else None, *posicio(v.get("posicio"))])
    return sortida


def moment(m):
    comprova(isinstance(m, dict), "falta el matí o la tarda")
    s = m.get("simbols") or {}
    tend = None
    for t in m.get("tendencies") or []:
        tipus = str(t.get("tipus", "")).strip()
        if tipus in TENDENCIES and t.get("valor") in (-1, 0, 1):
            tend = [tipus, t["valor"]]
    return {
        "tendencia": tend,
        "cel": simbols(s.get("estatDelCel"), "cel"),
        "mar": simbols(s.get("estatDelMar"), "mar"),
        "vent": vents(s.get("vent")),
    }


def transforma(cru):
    comprova(isinstance(cru, list) and cru, "el fitxer no és una llista de dies")
    dies = []
    for dia in cru:
        dp = str(dia.get("diaPredit", ""))
        comprova(re.match(r"^\d{8}", dp), f"diaPredit il·legible: {dp!r}")
        data = f"{dp[0:4]}-{dp[4:6]}-{dp[6:8]}"
        v = dia.get("versio") or {}
        var = v.get("variables") or {}
        dies.append({
            "data": data,
            "mati": moment(v.get("mati")),
            "tarda": moment(v.get("tarda")),
            "textos": {k: " ".join(str(var.get(k, "")).split()) for k in TEXTOS},
        })
    dies.sort(key=lambda d: d["data"])
    comprova(all(d["mati"]["cel"] or d["tarda"]["cel"] for d in dies), "hi ha dies sense cap símbol del cel")
    return dies


def main():
    if len(sys.argv) > 1:
        cos = Path(sys.argv[1]).read_bytes()
        modificat = datetime.fromtimestamp(Path(sys.argv[1]).stat().st_mtime, timezone.utc)
    else:
        cos, modificat = descarrega()
    cru = json.loads(cos.decode("utf-8"))
    dies = transforma(cru)
    ara = datetime.now(timezone.utc)
    dades = {
        "modificat": (modificat or ara).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "consultat": ara.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "simbols": SIMBOLS,
        "dies": dies,
    }
    PUBLIC.mkdir(parents=True, exist_ok=True)
    HISTORIC.mkdir(parents=True, exist_ok=True)
    compacte = json.dumps(dades, ensure_ascii=False, separators=(",", ":"))
    (PUBLIC / "dades.js").write_text("window.NACIO_METEO=" + compacte + ";\n", encoding="utf-8")
    (PUBLIC / "dades.json").write_text(json.dumps(dades, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    # Còpia de l'original només si ha canviat respecte de la darrera desada
    resum = hashlib.sha256(cos).hexdigest()
    marca = HISTORIC / "darrer.sha256"
    if not marca.exists() or marca.read_text().strip() != resum:
        nom = (modificat or ara).strftime("%Y%m%d-%H%M") + ".json"
        (HISTORIC / nom).write_bytes(cos)
        marca.write_text(resum + "\n")
        print(f"historic: {nom}")
    print(f"dies: {', '.join(d['data'] for d in dies)} · modificat {dades['modificat']}")


if __name__ == "__main__":
    try:
        main()
    except ErrorDades as e:
        sys.exit(f"ERROR de dades: {e}")
