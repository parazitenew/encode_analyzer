#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Analyseur de presets d'encodage x264 / x265  (tkinter, aucune dépendance externe)

Collez dans le champ :
  - les lignes "Writing library" + "Encoding settings" de MediaInfo, ou
  - un NFO MediaInfo complet.

1) Détecte l'encodeur + sa version, identifie le preset (ultrafast -> placebo)
   avec le tableau correspondant à la version, et signale : medium et plus lent = OK,
   fast et plus rapide = REFUSÉ. Les paramètres sont pondérés (ref, bframes, me,
   subme, rd, b-adapt, rc-lookahead... pèsent plus que sao, signhide...).
2) Estime si l'encodage vient d'un diffuseur / d'une plateforme VOD ou d'un amateur / groupe,
   avec une confiance (forte / faible / indéterminée) et les indices décisifs.
   - Les indices qui décrivent la même chose (ABR, VBV, GOP de 2 s, GOP fixe...) sont
     regroupés en familles plafonnées (« profil streaming » : 2 points max).
   - « Diffuseur » n'est affiché qu'avec au moins un indice fort (bibliothèque commerciale,
     HRD, AUD, sliced_threads, entrelacé, strict-cbr).
   - Familles supplémentaires : « conformité diffusion » (HRD, AUD, slices, sliced_threads,
     intra_refresh : plafond 2,5, donc jamais « forte » à lui seul) et « valeurs par défaut »
     (plafond 1,5). strict-cbr est rattaché au profil streaming.

Tableaux de presets : x265 3.3 / 3.5 / 4.1 (docs officielles) et x264 (identiques core 123 -> 164).
Pour une autre version x265, le tableau le plus proche est utilisé et signalé « approximatif ».
Pour ajouter une version : voir x265_table().
"""
import re
import tkinter as tk
from tkinter import ttk, scrolledtext

PRESETS = ["ultrafast", "superfast", "veryfast", "faster", "fast",
           "medium", "slow", "slower", "veryslow", "placebo"]
MEDIUM = PRESETS.index("medium")


def R(s):
    return [float(x) for x in s.split()]


# ----------------------------------------------------------------------------
# TABLEAUX DE PRESETS
# ----------------------------------------------------------------------------
def x265_table(ver):
    """ver : '3.3' / '3.5' (identiques) ou '4.1'."""
    t = {
        "ctu": R("32 32 64 64 64 64 64 64 64 64"),
        "min-cu-size": R("16 8 8 8 8 8 8 8 8 8"),
        "bframes": R("3 3 4 4 4 4 4 8 8 8"),
        "b-adapt": R("0 0 0 0 0 2 2 2 2 2"),
        "rc-lookahead": R("5 10 15 15 15 20 25 40 40 60"),
        "scenecut": R("0 40 40 40 40 40 40 40 40 40"),
        "ref": R("1 1 2 2 3 3 4 5 5 5"),
        "me": R("0 1 1 1 1 1 3 3 3 3"),            # 0 dia, 1 hex, 2 umh, 3 star
        "merange": R("57 57 57 57 57 57 57 57 57 92"),
        "subme": R("0 1 1 2 2 2 3 4 4 5"),
        "rect": R("0 0 0 0 0 0 1 1 1 1"),
        "amp": R("0 0 0 0 0 0 0 1 1 1"),
        "limit-modes": R("0 0 0 0 0 0 1 1 0 0"),
        "rskip": R("1 1 1 1 1 1 1 1 1 0"),
        "fast-intra": R("1 1 1 1 1 0 0 0 0 0"),
        "sao": R("0 0 1 1 1 1 1 1 1 1"),
        "signhide": R("0 1 1 1 1 1 1 1 1 1"),
        "weightp": R("0 0 1 1 1 1 1 1 1 1"),
        "weightb": R("0 0 0 0 0 0 0 1 1 1"),
        "aq-mode": R("0 0 2 2 2 2 2 2 2 2"),
        "cutree": R("1 1 1 1 1 1 1 1 1 1"),
        "rd": R("2 2 2 2 2 3 4 6 6 6"),
        "rdoq-level": R("0 0 0 0 0 0 2 2 2 2"),
        "tu-intra-depth": R("1 1 1 1 1 1 1 3 3 4"),
        "tu-inter-depth": R("1 1 1 1 1 1 1 3 3 4"),
        "limit-tu": R("0 0 0 0 0 0 0 4 0 0"),
        "limit-refs": R("0 0 3 3 3 3 3 1 0 0"),
        "max-merge": R("2 2 2 2 2 2 3 4 5 5"),
        "early-skip": R("1 1 1 1 0 1 0 0 0 0"),
        "b-intra": R("0 0 0 0 0 0 0 1 1 1"),
    }
    if ver == "4.1":  # medium change dans la doc 4.1
        t["limit-refs"][MEDIUM] = 1
        t["max-merge"][MEDIUM] = 3
        t["b-intra"][MEDIUM] = 1
    return t


def x264_table():
    return {
        "ref": R("1 1 1 2 2 3 5 8 16 16"),
        "bframes": R("0 3 3 3 3 3 3 3 8 16"),
        "b_adapt": R("0 1 1 1 1 1 2 2 2 2"),
        "me": R("0 0 1 1 1 1 2 2 2 4"),            # 0 dia, 1 hex, 2 umh, 3 esa, 4 tesa
        "subme": R("0 1 2 4 6 7 8 9 10 11"),
        "trellis": R("0 0 0 1 1 1 2 2 2 2"),
        "rc_lookahead": R("0 40 10 20 30 40 50 60 60 60"),
        "weightp": R("0 1 1 1 1 2 2 2 2 2"),
        "weightb": R("0 1 1 1 1 1 1 1 1 1"),
        "mbtree": R("0 0 0 1 1 1 1 1 1 1"),
        "aq": R("0 1 1 1 1 1 1 1 1 1"),
        "cabac": R("0 1 1 1 1 1 1 1 1 1"),
        "8x8dct": R("0 1 1 1 1 1 1 1 1 1"),
        "mixed_ref": R("0 0 0 0 1 1 1 1 1 1"),
        "direct": R("1 1 1 1 1 1 3 3 3 3"),
        "me_range": R("16 16 16 16 16 16 16 16 24 24"),
        "fast_pskip": R("1 1 1 1 1 1 1 1 1 0"),
        "analyse": R("0 1 2 2 2 2 2 3 3 3"),       # niveau de partitions
        "deblock": R("0 1 1 1 1 1 1 1 1 1"),
        "scenecut": R("0 40 40 40 40 40 40 40 40 40"),
    }


# Poids : >= 3 = critique pour la qualité, 2 = important, < 2 = mineur
W265 = {"ref": 3, "bframes": 3, "b-adapt": 3, "me": 3, "subme": 3, "rd": 3,
        "rc-lookahead": 2, "rdoq-level": 2, "rect": 2, "amp": 2, "weightp": 2,
        "aq-mode": 2, "cutree": 2, "max-merge": 1.5, "fast-intra": 1.5,
        "weightb": 1.5, "limit-refs": 1, "limit-modes": 1, "rskip": 1,
        "early-skip": 1, "b-intra": 1, "sao": 1, "signhide": 1,
        "tu-intra-depth": 1, "tu-inter-depth": 1, "ctu": 1, "min-cu-size": 1,
        "merange": 1, "limit-tu": 0.5, "scenecut": 0.5}
UP265 = {"ref", "bframes", "b-adapt", "rc-lookahead", "me", "subme", "rd",
         "rdoq-level", "rect", "amp", "max-merge", "weightp", "weightb",
         "b-intra", "sao", "signhide", "aq-mode", "cutree", "tu-intra-depth",
         "tu-inter-depth", "merange", "ctu"}
DOWN265 = {"limit-refs", "fast-intra", "early-skip", "rskip", "min-cu-size"}

W264 = {"ref": 3, "bframes": 3, "b_adapt": 3, "me": 3, "subme": 3, "trellis": 3,
        "rc_lookahead": 2, "weightp": 2, "mbtree": 2, "analyse": 2,
        "weightb": 1.5, "aq": 1.5, "cabac": 1, "8x8dct": 1, "direct": 1,
        "me_range": 1, "mixed_ref": 0.5, "fast_pskip": 0.5, "deblock": 0.5,
        "scenecut": 0.5}
UP264 = {"ref", "bframes", "b_adapt", "me", "subme", "trellis", "rc_lookahead",
         "weightp", "weightb", "mbtree", "aq", "cabac", "8x8dct", "mixed_ref",
         "direct", "me_range", "analyse"}
DOWN264 = {"fast_pskip"}

ME265 = {0: "dia", 1: "hex", 2: "umh", 3: "star", 4: "sea", 5: "full"}
ME264 = {0: "dia", 1: "hex", 2: "umh", 3: "esa", 4: "tesa"}
ANALYSE_LBL = {0: "aucune", 1: "intra seul", 2: "standard", 3: "toutes"}


# ----------------------------------------------------------------------------
# PARSING
# ----------------------------------------------------------------------------
def parse_input(text):
    text = text.replace("```", "")
    libs = re.findall(r"(?im)^\s*Writing library\s*:\s*(.+?)\s*$", text)
    lib = next((l for l in libs if re.search(r"x26[45]", l, re.I)), None)
    if lib is None:
        m = re.search(r"(?im)^\s*(x265\s+\d[^\n]*|x264\s+core[^\n]*)", text)
        lib = m.group(1).strip() if m else None
    m = re.search(r"(?im)^\s*Encoding settings\s*:\s*(.+?)\s*$", text)
    settings = m.group(1) if m else None
    if settings is None:  # paramètres collés sans libellé
        cands = [l.strip() for l in text.splitlines()
                 if l.count(" / ") > 5 and "=" in l]
        settings = max(cands, key=len) if cands else None

    def field(name):
        found = re.findall(r"(?im)^\s*" + re.escape(name) + r"\s*:\s*(.+?)\s*$", text)
        return found[0] if found else None

    info = {k: field(k) for k in ["Complete name", "Format", "Writing application",
                                  "Encoded by", "Title", "Encoded date",
                                  "Bit rate", "Bits/(Pixel*Frame)", "Width", "Height",
                                  "Frame rate"]}
    info["is_nfo"] = bool(re.search(r"(?im)^\s*(General|Video)\s*$", text))
    info["lib"] = lib
    info["settings"] = settings
    return info


def detect_encoder(lib, settings):
    if lib:
        m = re.search(r"x265\s+(\d+)\.(\d+)", lib, re.I)
        if m:
            return "x265", (int(m.group(1)), int(m.group(2)))
        m = re.search(r"x264\s+core\s+(\d+)", lib, re.I)
        if m:
            return "x264", int(m.group(1))
        if "x265" in lib.lower():
            return "x265", None
        if "x264" in lib.lower():
            return "x264", None
    if settings:
        if "ctu=" in settings or "frame-threads" in settings:
            return "x265", None
        if "cabac=" in settings:
            return "x264", None
    return None, None


def parse_settings(s):
    d = {}
    for tok in s.split(" / "):
        tok = tok.strip()
        if not tok:
            continue
        if "=" in tok:
            k, v = tok.split("=", 1)
            d[k.strip()] = v.strip()
        else:
            d[tok] = True
    return d


def _num(v):
    m = re.match(r"-?\d+(\.\d+)?", str(v))
    return float(m.group(0)) if m else None


def get_val(d, name, enc):
    """Valeur numérique d'un paramètre (None si absent)."""
    if name in d:
        v = d[name]
        if v is True:
            return 1.0
        if name == "me":
            names = {"dia": 0, "hex": 1, "umh": 2, "star": 3, "sea": 4, "full": 5,
                     "esa": 3, "tesa": 4}
            if str(v).lower() in names:
                return float(names[str(v).lower()])
        if name == "analyse":
            m = re.match(r"0x([0-9a-f]+):0x([0-9a-f]+)", str(v), re.I)
            if not m:
                return None
            intra, inter = int(m.group(1), 16), int(m.group(2), 16)
            if inter & 0x20:
                return 3.0
            if (inter & 0x110) == 0x110:
                return 2.0
            return 1.0 if (intra or inter) else 0.0
        if name == "rskip":
            n = _num(v)
            return None if n is None else (1.0 if n > 0 else 0.0)
        return _num(v)
    if "no-" + name in d:
        return 0.0
    return None


def fmt(name, v, enc):
    if v is None:
        return "—"
    if name == "me":
        return ME265.get(int(v), str(v)) if enc == "x265" else ME264.get(int(v), str(v))
    if name == "analyse":
        return ANALYSE_LBL.get(int(v), str(v))
    return str(int(v)) if float(v).is_integer() else str(round(v, 2))


# ----------------------------------------------------------------------------
# ANALYSE QUALITÉ / PRESET
# ----------------------------------------------------------------------------
def x265_candidates(ver):
    if ver is None:
        return ["3.5", "4.1"], "version x265 inconnue : tableaux 3.5 et 4.1 testés"
    if ver < (3, 3):
        return ["3.5"], "version antérieure à 3.3 : tableau 3.3 utilisé (approximatif)"
    if ver == (3, 3):
        return ["3.5"], "tableau x265 3.3 (identique 3.5)"
    if ver < (4, 1):
        return ["3.5", "4.1"], ("tableaux 3.5 et 4.1 testés (builds 3.4 à 4.0, "
                                "le code peut suivre les valeurs de la 4.1)")
    if ver == (4, 1):
        return ["4.1"], "tableau x265 4.1"
    return ["4.1"], "version postérieure à 4.1 : tableau 4.1 utilisé (approximatif)"


def analyze_quality(enc, ver, settings):
    d = parse_settings(settings)
    if enc == "x265":
        weights, up, down = W265, UP265, DOWN265
        cands, note = x265_candidates(ver)
        tables = {("x265 " + c): x265_table(c) for c in cands}
    else:
        weights, up, down = W264, UP264, DOWN264
        tables = {"x264": x264_table()}
        note = "tableau x264 (identique du core 123 au core 164)"
        if isinstance(ver, int) and (ver < 123 or ver > 164):
            note = "core hors 123-164 : tableau x264 standard (approximatif)"
    actual = {p: get_val(d, p, enc) for p in weights}

    best = None
    for name, t in tables.items():
        scores = []
        for i in range(10):
            got = tot = 0.0
            for p, w in weights.items():
                a = actual[p]
                if a is None or p not in t:
                    continue
                tot += w
                if abs(a - t[p][i]) < 1e-6:
                    got += w
            scores.append(got / tot if tot else 0.0)
        top = max(scores)
        if best is None or top > best[0] + 1e-9:
            best = (top, scores.index(top), name, scores)
    conf, idx, tname, scores = best
    table = tables[tname]

    rows, deficits = [], []
    for p, w in sorted(weights.items(), key=lambda kv: -kv[1]):
        a = actual[p]
        if a is None or p not in table:
            continue
        med, det = table[p][MEDIUM], table[p][idx]
        if abs(a - med) < 1e-6:
            status = "="
        elif (p in up and a > med) or (p in down and a < med):
            status = "plus fort que medium"
        elif (p in up and a < med) or (p in down and a > med):
            status = "PLUS FAIBLE que medium"
            deficits.append((p, a, med, w))
        else:
            status = "différent"
        rows.append((p, fmt(p, a, enc), fmt(p, med, enc), fmt(p, det, enc), w, status))

    tot_w = sum(w for p, w in weights.items() if actual[p] is not None and p in table)
    d_w = sum(w for _, _, _, w in deficits)
    crit = [x for x in deficits if x[3] >= 3]
    ratio = d_w / tot_w if tot_w else 0

    if idx < MEDIUM and conf >= 0.75:
        level, text = "bad", f"REFUSÉ — preset « {PRESETS[idx]} » (plus rapide que medium)"
    elif len(crit) >= 2 or ratio > 0.25:
        level, text = "bad", "REFUSÉ — réglages nettement plus faibles que medium"
    elif deficits:
        level, text = "warn", "À VÉRIFIER — certains réglages sont sous le niveau medium"
    elif conf >= 0.75:
        level, text = "ok", f"ACCEPTÉ — preset « {PRESETS[idx]} »" + (" (ou équivalent)" if idx == MEDIUM else "")
    else:
        level, text = "ok", f"ACCEPTÉ — niveau ≥ medium (preset proche de « {PRESETS[idx]} », personnalisé)"
    return {"level": level, "text": text, "idx": idx, "conf": conf, "table": tname,
            "note": note, "rows": rows, "deficits": deficits, "scores": scores,
            "d": d, "ratio": ratio}


# ----------------------------------------------------------------------------
# ORIGINE : DIFFUSEUR / PLATEFORME  vs  AMATEUR / GROUPE
# ----------------------------------------------------------------------------
PRO_LIB = re.compile(r"elemental|harmonic|ateme|telestream|vantage|mediakind|envivio|"
                     r"bitmovin|mediaconvert|brightcove|zencoder|titan|kakadu|ericsson|"
                     r"vitec|thomson|beamr|mux", re.I)
MOD_LIB = re.compile(r"mod\s+by|\bt?mod\b|\[mod|patman|jpsdr|asuna|yuuki", re.I)

# Familles d'indices qui décrivent la même chose : leur total est plafonné.
FAMILIES = {
    "streaming": ("profil streaming", 2.0),     # ABR, VBV, GOP 2 s, GOP fixe, scenecut=0...
    "conteneur": ("conteneur / nommage", 2.0),  # Matroska, mkvmerge, nom de release
    # HRD, AUD, slices, sliced_threads, intra_refresh : un seul choix de configuration
    # (« sortie conforme diffusion / faible latence »). Plafond < STRONG_GAP : ce cluster
    # seul ne suffit jamais à afficher une confiance « forte ».
    "diffusion": ("conformité diffusion", 2.5),
    # Réglages laissés par défaut : un seul signal, compté une seule fois.
    "defauts": ("valeurs par défaut", 1.5),
}
CRF_DEFAULT = {"x264": 23.0, "x265": 28.0}
STRONG_GAP = 3.0   # écart de score pour une confiance forte
WEAK_GAP = 1.5     # écart minimal pour pencher d'un côté


def _family_scores(ind, camp):
    """Somme des poids d'un camp, chaque famille étant plafonnée."""
    total, fam_sum = 0.0, {}
    for i in ind:
        if i["camp"] != camp:
            continue
        if i["fam"]:
            fam_sum[i["fam"]] = fam_sum.get(i["fam"], 0.0) + i["w"]
        else:
            total += i["w"]
    capped = {}
    for f, s in fam_sum.items():
        cap = FAMILIES[f][1]
        capped[f] = (min(s, cap), s)
        total += min(s, cap)
    return total, capped


def analyze_origin(enc, ver, q, info):
    d = q["d"] if q else {}
    ind = []

    def add(camp, w, t, fort, fam):
        ind.append({"camp": camp, "w": w, "t": t, "fort": fort, "fam": fam})

    def pro(w, t, fort=False, fam=None):
        add("DIFFUSEUR", w, t, fort, fam)

    def ama(w, t, fort=False, fam=None):
        add("AMATEUR", w, t, fort, fam)

    lib = info.get("lib") or ""
    rc = str(d.get("rc", "")).lower()

    # ---- bibliothèque -------------------------------------------------------
    if PRO_LIB.search(lib):
        pro(4, f"Bibliothèque d'encodage professionnelle : {lib}", fort=True)
    if MOD_LIB.search(lib):
        ama(2.5, f"Build modifié (« Mod by ») : {lib}", fort=True)
    elif "[Windows]" in lib:
        ama(0.5, "Build Windows (StaxRip / MeGUI / HandBrake...)")

    # ---- contrôle de débit --------------------------------------------------
    if rc == "crf":
        crf = _num(d.get("crf", ""))
        dflt = CRF_DEFAULT.get(enc)
        if crf is not None and not float(crf).is_integer():
            ama(2.5, f"CRF fractionnaire ({crf}) : valeur ajustée à la main", fort=True)
        elif crf is not None and dflt is not None and abs(crf - dflt) > 1e-6:
            ama(2, f"CRF choisi à la main ({crf:g}, défaut {dflt:g})")
        else:
            ama(1, f"Contrôle de débit CRF ({d.get('crf', '?')})")
    elif rc in ("abr", "cbr", "2pass", "vbr", "2-pass"):
        pro(1.5, f"Contrôle de débit {rc.upper()}", fam="streaming")

    if "zones" in d:
        ama(2.5, f"zones={d['zones']} : réglage scène par scène", fort=True)

    # ---- spécifique encodeur ------------------------------------------------
    tuned = []
    if enc == "x265":
        if "hrd" in d:
            pro(2, "HRD activé (flux de diffusion conforme)", fort=True, fam="diffusion")
        if "aud" in d:
            pro(2, "Access Unit Delimiters (aud) activés", fort=True, fam="diffusion")
        if "strict-cbr" in d:  # même signal que ABR/CBR + VBV
            pro(2, "strict-cbr activé", fort=True, fam="streaming")
        if "repeat-headers" in d:
            pro(1, "repeat-headers activé (segments HLS/DASH)", fam="streaming")
        vm = _num(d.get("vbv-maxrate", 0)) or 0
        if "no-hrd" in d and "no-aud" in d:
            ama(0.5, "no-hrd / no-aud : valeurs par défaut x265", fam="defauts")
        sl = _num(d.get("slices", 1)) or 1
        if sl > 1:
            pro(1, f"{int(sl)} slices par image", fam="diffusion")
        if "no-open-gop" in d:
            pro(1, "GOP fermé (open-gop désactivé)", fam="streaming")
        for k, dv in (("psy-rd", 2.0), ("aq-strength", 1.0), ("qcomp", 0.6)):
            v = _num(d.get(k)) if k in d else None
            if v is not None and abs(v - dv) > 1e-6:
                tuned.append(f"{k}={v:g}")
        if d.get("deblock") not in (None, "0:0"):
            tuned.append(f"deblock={d['deblock']}")
    else:
        nh = str(d.get("nal_hrd", "none")).lower()
        aud_on = str(d.get("aud", "0")) == "1"
        if nh in ("vbr", "cbr"):
            pro(2.5, f"nal_hrd={nh} (flux broadcast)", fort=True, fam="diffusion")
        elif "nal_hrd" in d and not aud_on:
            ama(0.5, "nal_hrd=none sans aud : valeurs par défaut x264", fam="defauts")
        if aud_on:
            pro(2, "Access Unit Delimiters (aud=1)", fort=True, fam="diffusion")
        if str(d.get("sliced_threads", "0")) == "1":
            pro(2, "sliced_threads (encodage faible latence / live)", fort=True,
                fam="diffusion")
        if str(d.get("interlaced", "0")) not in ("0", "False"):
            pro(2, f"Flux entrelacé ({d.get('interlaced')}) : typique broadcast TV", fort=True)
        if str(d.get("intra_refresh", "0")) == "1":
            pro(1, "intra_refresh (live)", fam="diffusion")
        vm = _num(d.get("vbv_maxrate", 0)) or 0
        pr = str(d.get("psy_rd", "1.00:0.00"))
        if pr not in ("1.00:0.00", "1.0:0.0"):
            tuned.append(f"psy_rd={pr}")
        aq = str(d.get("aq", "1:1.00"))
        if aq not in ("1:1.00", "0:0.00"):
            tuned.append(f"aq={aq}")
        dbk = str(d.get("deblock", "1:0:0"))
        if dbk not in ("1:0:0", "0:0:0"):
            tuned.append(f"deblock={dbk}")

    if vm > 0 and rc == "crf":
        pro(0.5, f"CRF plafonné par VBV (maxrate {int(vm)}) : compatibilité matériel",
            fam="streaming")
    elif vm > 0:
        pro(1.5, f"VBV contraint (maxrate {int(vm)} kb/s)", fam="streaming")

    if tuned:
        ama(2, "Réglages psy / aq / deblock modifiés à la main : " + ", ".join(tuned), fort=True)

    # ---- GOP ----------------------------------------------------------------
    kf = _num(d.get("keyint", "")) if "keyint" in d else None
    kmin = _num(d.get("min-keyint", d.get("keyint_min", ""))) \
        if ("min-keyint" in d or "keyint_min" in d) else None
    sc = _num(d.get("scenecut", "")) if "scenecut" in d else None
    if kf is not None:
        if kf == 250:
            ama(1, "keyint=250 (valeur par défaut)", fam="defauts")
        # 240 et 300 (10 s) retirés : valeurs courantes côté amateur (HandBrake, etc.)
        elif kf in (48, 50, 60, 96, 100, 120, 144, 192, 288):
            pro(1.5, f"keyint={int(kf)} : GOP aligné sur 2 à 12 s", fam="streaming")
        if kmin is not None and kf and kmin == kf:
            pro(1.5, "GOP fixe (min-keyint = keyint)", fam="streaming")
    if sc == 0:
        pro(1.5, "scenecut=0 (GOP fixe, alignement des segments)", fam="streaming")

    # ---- réglages restés au preset medium par défaut ------------------------
    if (q and q["idx"] == MEDIUM and q["conf"] >= 0.95 and not q["deficits"]
            and not tuned and "zones" not in d):
        ama(1, "Réglages identiques au preset medium par défaut (aucun réglage métier)",
            fam="defauts")

    # ---- infos NFO ----------------------------------------------------------
    if info.get("Encoded by"):
        ama(2, f"Champ « Encoded by » renseigné : {info['Encoded by']}", fort=True)
    wa = info.get("Writing application") or ""
    if "mkvmerge" in wa.lower():
        ama(1.5, f"Mux via mkvmerge ({wa.split('(')[0].strip()})", fam="conteneur")
    fmt_ = (info.get("Format") or "").lower()
    if fmt_ == "matroska":
        ama(1, "Conteneur Matroska (les plateformes livrent MP4/TS)", fam="conteneur")
    elif "transport" in fmt_ or fmt_ in ("mpeg-ts", "bdav"):
        pro(1, "Conteneur MPEG-TS (capture/flux de diffusion)")
    name = info.get("Complete name") or info.get("Title") or ""
    if re.search(r"-[A-Za-z0-9]{2,12}(\.\w{2,4})?$", name) and \
            re.search(r"x26[45]|WEB|BluRay|HDTV", name, re.I):
        ama(1, f"Nom de release au format P2P/scène : {name}", fam="conteneur")

    # ---- scores et verdict --------------------------------------------------
    p, p_fam = _family_scores(ind, "DIFFUSEUR")
    a, a_fam = _family_scores(ind, "AMATEUR")
    strong_p = [i for i in ind if i["camp"] == "DIFFUSEUR" and i["fort"]]
    strong_a = [i for i in ind if i["camp"] == "AMATEUR" and i["fort"]]
    diff = p - a

    def top(camp, n=3):
        lst = [i for i in ind if i["camp"] == camp]
        lst.sort(key=lambda i: (not i["fort"], -i["w"]))
        return lst[:n]

    reason = ""
    if strong_p and diff >= STRONG_GAP and not strong_a:
        level, conf, side = "pro", "forte", "DIFFUSEUR"
    elif strong_p and diff >= WEAK_GAP:
        level, conf, side = "pro_low", "faible", "DIFFUSEUR"
        reason = ("Indices amateur forts présents aussi." if strong_a
                  else "Écart modéré entre les deux camps.")
    elif strong_a and -diff >= STRONG_GAP and not strong_p:
        level, conf, side = "ama", "forte", "AMATEUR"
    elif a >= 2 and -diff >= WEAK_GAP:
        level, conf, side = "ama_low", "faible", "AMATEUR"
        reason = ("Indices diffuseur forts présents aussi." if strong_p
                  else "Aucun indice amateur fort : seulement des valeurs par défaut / indices faibles.")
    else:
        level, conf, side = "unk", "indéterminée", None
        if not ind:
            reason = "Aucun indice exploitable dans les paramètres."
        elif diff >= WEAK_GAP and not strong_p:
            reason = ("Seulement des indices faibles côté diffuseur (profil streaming) : "
                      "un groupe peut aussi encoder en ABR/VBV avec GOP fixe.")
        elif strong_p and strong_a:
            reason = "Indices forts contradictoires dans les deux camps."
        else:
            reason = f"Écart trop faible (diffuseur {p:.1f} / amateur {a:.1f})."

    if side == "DIFFUSEUR":
        text = "PROBABLE DIFFUSEUR / PLATEFORME VOD"
        decisive = top("DIFFUSEUR")
    elif side == "AMATEUR":
        text = "PROBABLE ENCODAGE AMATEUR / GROUPE"
        decisive = top("AMATEUR")
    else:
        text = "ORIGINE INDÉTERMINÉE — l'appli ne peut pas trancher"
        decisive = top("DIFFUSEUR", 1) + top("AMATEUR", 1)

    caps = []
    for camp_fam in (p_fam, a_fam):
        for f, (kept, raw) in camp_fam.items():
            if raw > kept + 1e-9:
                caps.append(f"« {FAMILIES[f][0]} » plafonné à {kept:g} (au lieu de {raw:g})")

    return {"level": level, "text": text, "conf": conf, "reason": reason,
            "decisive": decisive, "caps": caps, "pro": p, "ama": a, "ind": ind}


# ----------------------------------------------------------------------------
# INTERFACE
# ----------------------------------------------------------------------------
COLORS = {"ok": "#2e7d32", "warn": "#ef6c00", "bad": "#c62828", "none": "#616161",
          "pro": "#1565c0", "pro_low": "#5c8fcf", "ama": "#6a1b9a", "ama_low": "#9c6bb5",
          "unk": "#616161"}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Analyseur de presets d'encodage x264 / x265")
        self.geometry("1050x820")
        self.minsize(900, 650)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)

        top = ttk.Frame(self, padding=8)
        top.grid(row=0, column=0, sticky="ew")
        top.columnconfigure(0, weight=1)
        ttk.Label(top, text="Collez les paramètres d'encodage (Writing library + Encoding settings) "
                            "ou un NFO MediaInfo complet :").grid(row=0, column=0, sticky="w")
        self.inp = scrolledtext.ScrolledText(top, height=9, wrap="char", font=("Consolas", 9))
        self.inp.grid(row=1, column=0, sticky="ew", pady=4)
        btns = ttk.Frame(top)
        btns.grid(row=2, column=0, sticky="w")
        ttk.Button(btns, text="Analyser (Ctrl+Entrée)", command=self.run).pack(side="left", padx=(0, 6))
        ttk.Button(btns, text="Coller + analyser", command=self.paste_run).pack(side="left", padx=(0, 6))
        ttk.Button(btns, text="Effacer", command=self.clear).pack(side="left")
        self.bind("<Control-Return>", lambda e: self.run())
        self.inp.bind("<<Paste>>", lambda e: self.after(80, self.run))

        ban = ttk.Frame(self, padding=(8, 0))
        ban.grid(row=1, column=0, sticky="ew")
        ban.columnconfigure((0, 1), weight=1, uniform="b")
        ttk.Label(ban, text="1) PRESET / QUALITÉ", font=("Segoe UI", 9, "bold")).grid(row=0, column=0, sticky="w")
        ttk.Label(ban, text="2) ORIGINE DE L'ENCODAGE", font=("Segoe UI", 9, "bold")).grid(row=0, column=1, sticky="w", padx=(8, 0))
        self.q_lbl = tk.Label(ban, text="En attente…", bg=COLORS["none"], fg="white",
                              font=("Segoe UI", 13, "bold"), wraplength=480, height=3)
        self.q_lbl.grid(row=1, column=0, sticky="ew", pady=3)
        self.o_lbl = tk.Label(ban, text="En attente…", bg=COLORS["none"], fg="white",
                              font=("Segoe UI", 13, "bold"), wraplength=480, height=3)
        self.o_lbl.grid(row=1, column=1, sticky="ew", pady=3, padx=(8, 0))
        self.q_sub = ttk.Label(ban, text="", wraplength=480, justify="left")
        self.q_sub.grid(row=2, column=0, sticky="nw")
        self.o_sub = ttk.Label(ban, text="", wraplength=480, justify="left")
        self.o_sub.grid(row=2, column=1, sticky="nw", padx=(8, 0))

        self.bar = tk.Canvas(self, height=34, highlightthickness=0)
        self.bar.grid(row=2, column=0, sticky="ew", padx=8, pady=(6, 0))

        nb = ttk.Notebook(self)
        nb.grid(row=3, column=0, sticky="nsew", padx=8, pady=8)
        self.t_prob = scrolledtext.ScrolledText(nb, wrap="word", font=("Segoe UI", 10))
        nb.add(self.t_prob, text="Problèmes")
        self.tv = self._tree(nb, ("Paramètre", "Fichier", "Medium", "Preset détecté", "Poids", "Statut"),
                             (150, 110, 110, 130, 60, 220))
        nb.add(self.tv.master, text="Détail des paramètres")
        self.tv2 = self._tree(nb, ("Camp", "Force", "Poids", "Famille", "Indice"),
                              (100, 60, 50, 140, 560))
        nb.add(self.tv2.master, text="Indices d'origine")
        self.t_info = scrolledtext.ScrolledText(nb, wrap="word", font=("Consolas", 9))
        nb.add(self.t_info, text="Infos extraites")
        self.tv.tag_configure("bad", background="#ffcdd2")
        self.tv.tag_configure("good", background="#c8e6c9")
        self.tv2.tag_configure("DIFFUSEUR", background="#bbdefb")
        self.tv2.tag_configure("AMATEUR", background="#e1bee7")
        self.t_prob.tag_configure("bad", foreground="#c62828")
        self.t_prob.tag_configure("warn", foreground="#ef6c00")

    def _tree(self, parent, cols, widths):
        f = ttk.Frame(parent)
        tv = ttk.Treeview(f, columns=cols, show="headings")
        for c, w in zip(cols, widths):
            tv.heading(c, text=c)
            tv.column(c, width=w, anchor="w")
        sb = ttk.Scrollbar(f, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        tv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        return tv

    def clear(self):
        self.inp.delete("1.0", "end")
        self.reset()

    def reset(self):
        for l in (self.q_lbl, self.o_lbl):
            l.config(text="En attente…", bg=COLORS["none"])
        self.q_sub.config(text="")
        self.o_sub.config(text="")
        self.bar.delete("all")
        self.t_prob.delete("1.0", "end")
        self.t_info.delete("1.0", "end")
        self.tv.delete(*self.tv.get_children())
        self.tv2.delete(*self.tv2.get_children())

    def paste_run(self):
        try:
            txt = self.clipboard_get()
        except tk.TclError:
            return
        self.inp.delete("1.0", "end")
        self.inp.insert("1.0", txt)
        self.run()

    def draw_bar(self, q):
        self.bar.delete("all")
        self.update_idletasks()
        w = max(self.bar.winfo_width(), 600)
        cell = w / 10
        for i, p in enumerate(PRESETS):
            x0 = i * cell
            col = "#ef9a9a" if i < MEDIUM else "#a5d6a7"
            if i == q["idx"]:
                col = "#c62828" if i < MEDIUM else "#2e7d32"
            self.bar.create_rectangle(x0 + 1, 2, x0 + cell - 1, 32, fill=col, outline="")
            self.bar.create_text(x0 + cell / 2, 17, text=p,
                                 fill="white" if i == q["idx"] else "black",
                                 font=("Segoe UI", 9, "bold" if i == q["idx"] else "normal"))

    def run(self):
        text = self.inp.get("1.0", "end")
        self.reset()
        if not text.strip():
            return
        info = parse_input(text)
        enc, ver = detect_encoder(info["lib"], info["settings"])
        self.t_info.insert("end", "\n".join(
            f"{k:22}: {v}" for k, v in info.items() if v and k not in ("is_nfo", "settings")))
        if info["settings"]:
            self.t_info.insert("end", f"\n\nEncoding settings ({len(info['settings'])} car.) extraits.")

        if not enc or not info["settings"]:
            self.q_lbl.config(text="Aucun paramètre x264 / x265 trouvé", bg=COLORS["none"])
            if info["is_nfo"]:
                self.o_lbl.config(text="Pas de ré-encodage détecté : flux natif probable "
                                       "(WEB-DL / diffuseur)\nConfiance : faible",
                                  bg=COLORS["pro_low"])
                self.o_sub.config(text="Aucune ligne « Encoding settings » dans le NFO : "
                                       "rien à analyser côté paramètres.")
            return

        q = analyze_quality(enc, ver, info["settings"])
        vtxt = (f"x265 {ver[0]}.{ver[1]}" if enc == "x265" and ver else
                f"x264 core {ver}" if enc == "x264" and ver else enc)
        self.q_lbl.config(text=q["text"], bg=COLORS[q["level"]])
        self.q_sub.config(text=f"{vtxt} — {q['note']}\nCorrespondance avec le preset détecté : {q['conf']*100:.0f} % "
                               f"(table : {q['table']})")
        self.draw_bar(q)

        if q["deficits"]:
            for p, a, med, w in sorted(q["deficits"], key=lambda x: -x[3]):
                lvl = "critique" if w >= 3 else "important" if w >= 2 else "mineur"
                self.t_prob.insert("end",
                                   f"• {p} = {fmt(p, a, enc)} (medium : {fmt(p, med, enc)}) — {lvl}\n",
                                   "bad" if w >= 3 else "warn")
        elif q["level"] == "ok":
            self.t_prob.insert("end", "Aucun problème détecté.")
        if q["level"] == "bad" and q["idx"] < MEDIUM:
            self.t_prob.insert("end", f"\n• Preset détecté : {PRESETS[q['idx']]} (< medium)\n", "bad")

        for p, a, med, det, w, st in q["rows"]:
            tag = "bad" if st.startswith("PLUS FAIBLE") else "good" if st.startswith("plus fort") else ""
            self.tv.insert("", "end", values=(p, a, med, det, w, st), tags=(tag,) if tag else ())

        o = analyze_origin(enc, ver, q, info)
        self.o_lbl.config(text=f"{o['text']}\nConfiance : {o['conf']}", bg=COLORS[o["level"]])
        lines = [f"Score diffuseur : {o['pro']:.1f}  |  amateur : {o['ama']:.1f}"]
        if o["reason"]:
            lines.append(o["reason"])
        if o["decisive"]:
            lines.append("Indices décisifs :")
            lines += [f"  • [{'fort' if i['fort'] else 'faible'}] {i['t']}" for i in o["decisive"]]
        lines += [f"  ({c})" for c in o["caps"]]
        self.o_sub.config(text="\n".join(lines))
        for i in sorted(o["ind"], key=lambda i: (i["camp"], not i["fort"], -i["w"])):
            fam = FAMILIES[i["fam"]][0] if i["fam"] else ""
            self.tv2.insert("", "end", values=(i["camp"], "fort" if i["fort"] else "faible",
                                               i["w"], fam, i["t"]), tags=(i["camp"],))


if __name__ == "__main__":
    App().mainloop()