"""Atelier son (1.4.59) : les fonctions de base d'un éditeur de son façon Audacity, brique commune à PhilCut et PhilMusic.

Rien ici ne dépend du montage : un fichier de son, une liste de retouches, un rendu par FFmpeg.

- Non destructif : le fichier d'origine n'est jamais modifié. Les retouches sont une liste (couper, rendre muet, fondus,
  volume d'un passage, courbe de volume, normaliser, réduire le bruit, égaliseur, compresseur, gauche / droite, vitesse,
  hauteur). Le rendu est un nouveau fichier ; à côté de lui, « <rendu>.retouches.json » garde la source et la liste :
  on rouvre le rendu pour changer une retouche, dans PhilCut comme dans PhilMusic.
- Les temps des retouches sont ceux du fichier d'origine (une coupe ne décale pas les retouches déjà faites).
- Ordre du rendu : nettoyage (bruit, égaliseur, compresseur) → volumes (passages, courbe, muets) → coupes → fondus →
  gauche / droite → hauteur et vitesse ; « Normaliser » se fait en deux passes sur le son fini (mesure, puis gain).
"""
import json
import math
import os

from .langue import _

OPERATIONS = {
    "couper": _("Couper"), "muet": _("Rendre muet"), "fondu_entree": _("Fondu d'entrée"), "fondu_sortie": _("Fondu de sortie"),
    "gain": _("Volume du passage"), "courbe": _("Courbe de volume"), "normaliser": _("Normaliser"), "debruiter": _("Réduire le bruit"),
    "egaliseur": _("Egaliseur"), "compresseur": _("Compresseur"), "pan": _("Gauche / droite"), "vitesse": _("Vitesse"),
    "hauteur": _("Hauteur"),
}
BANDES = (60, 250, 1000, 4000, 12000)          # égaliseur : graves, bas médiums, médiums, présence, aigus (Hz)
UNIQUES = ("normaliser", "debruiter", "egaliseur", "compresseur", "pan", "vitesse", "hauteur", "courbe")   # une seule de chaque


# ------------------------------------------------------------------ retouches
def ajouter(retouches, op, **v):
    """Ajoute une retouche (les retouches « uniques » remplacent la précédente du même genre) ; renvoie la liste."""
    if op not in OPERATIONS:
        raise ValueError(op)
    r = [x for x in retouches if not (op in UNIQUES and x["op"] == op)]
    r.append(dict(v, op=op))
    return r


def libelle(x):
    """Une ligne lisible pour la liste des retouches."""
    op = x["op"]
    nom = OPERATIONS.get(op, op)
    if "a" in x and "b" in x:
        nom += f" {_tc(x['a'])} → {_tc(x['b'])}"
    if op == "gain":
        nom += f" : {float(x.get('db', 0)):+.1f} dB"
    elif op == "debruiter":
        nom += f" : {int(x.get('force', 12))}"
    elif op == "egaliseur":
        nom += " : " + " / ".join(f"{float(g):+.0f}" for g in x.get("gains") or [])
    elif op == "compresseur":
        nom += f" : {float(x.get('seuil', -20)):.0f} dB, {float(x.get('ratio', 3)):.1f}:1"
    elif op == "pan":
        nom += f" : {float(x.get('valeur', 0)):+.2f}"
    elif op == "vitesse":
        nom += f" : ×{float(x.get('facteur', 1)):.2f}"
    elif op == "hauteur":
        nom += f" : {float(x.get('demi_tons', 0)):+.1f}"
    elif op == "courbe":
        nom += f" : {len(x.get('points') or [])} point(s)"
    elif op == "normaliser":
        nom += f" : {float(x.get('crete', -1)):.0f} dB"
    return nom


def _tc(t):
    t = max(0.0, float(t))
    m, s = divmod(t, 60)
    return f"{int(m)}:{s:05.2f}".replace(".", ",")


def coupes(retouches):
    """Passages coupés, triés et fusionnés : [(a, b)] en temps d'origine."""
    zs = sorted((float(x["a"]), float(x["b"])) for x in retouches if x["op"] == "couper" and float(x["b"]) > float(x["a"]))
    out = []
    for a, b in zs:
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def duree_apres(retouches, duree):
    """Durée du rendu (coupes et vitesse comprises)."""
    d = max(0.0, duree - sum(b - a for a, b in coupes(retouches)))
    v = next((float(x.get("facteur", 1)) for x in retouches if x["op"] == "vitesse"), 1.0)
    return d / max(0.25, v)


def _db(g):
    return 10 ** (float(g) / 20.0)


def _expr_courbe(points):
    """Expression FFmpeg (gain linéaire selon t) d'une courbe de volume : segments entre points (t, dB)."""
    pts = sorted((float(t), float(g)) for t, g in points)
    if not pts:
        return "1"
    e = f"{_db(pts[-1][1]):.5f}"
    for (t0, g0), (t1, g1) in reversed(list(zip(pts, pts[1:]))):
        a, b = _db(g0), _db(g1)
        seg = f"({a:.5f}+({b - a:.5f})*(t-{t0:.4f})/{max(1e-3, t1 - t0):.4f})"
        e = f"if(lt(t,{t1:.4f}),{seg},{e})"
    return f"if(lt(t,{pts[0][0]:.4f}),{_db(pts[0][1]):.5f},{e})"


def filtres(retouches, duree, rubberband=None):
    """La chaîne de filtres FFmpeg (-af) qui applique les retouches à un son de `duree` secondes."""
    if rubberband is None:
        from . import moteur
        rubberband = moteur.filtre_disponible("rubberband")
    f = ["aresample=48000", "aformat=sample_fmts=fltp:channel_layouts=stereo"]
    par = {x["op"]: x for x in retouches if x["op"] in UNIQUES}
    if "debruiter" in par:
        f.append(f"afftdn=nr={max(1, min(40, int(par['debruiter'].get('force', 12))))}:nf=-30:tn=1")
    if "egaliseur" in par:
        for fr, g in zip(BANDES, par["egaliseur"].get("gains") or []):
            if abs(float(g)) >= 0.1:
                f.append(f"equalizer=f={fr}:t=o:w=1.2:g={float(g):.1f}")
    if "compresseur" in par:
        c = par["compresseur"]
        f.append(f"acompressor=threshold={float(c.get('seuil', -20)):.1f}dB:ratio={max(1.0, float(c.get('ratio', 3))):.2f}"
                 f":attack=10:release=150:makeup={max(1.0, float(c.get('gain', 2))):.1f}")
    for x in retouches:
        if x["op"] == "gain":
            f.append(f"volume={_db(x.get('db', 0)):.5f}:enable='between(t,{float(x['a']):.4f},{float(x['b']):.4f})'")
        elif x["op"] == "muet":
            f.append(f"volume=0:enable='between(t,{float(x['a']):.4f},{float(x['b']):.4f})'")
        elif x["op"] in ("fondu_entree", "fondu_sortie") and "a" in x:           # fondu d'un passage
            a, b = float(x["a"]), float(x["b"])
            d = max(0.01, b - a)
            k = f"(t-{a:.4f})/{d:.4f}" if x["op"] == "fondu_entree" else f"({b:.4f}-t)/{d:.4f}"
            f.append(f"volume='{k}':eval=frame:enable='between(t,{a:.4f},{b:.4f})'")
    if "courbe" in par and par["courbe"].get("points"):
        f.append(f"volume='{_expr_courbe(par['courbe']['points'])}':eval=frame")
    cs = coupes(retouches)
    if cs:
        garde = "+".join(f"between(t,{a:.4f},{b:.4f})" for a, b in cs)
        f.append(f"aselect='not({garde})',asetpts=N/SR/TB")
    d = max(0.0, duree - sum(b - a for a, b in cs))
    for x in retouches:                                  # fondus du début et de la fin du son entier
        if x["op"] == "fondu_entree" and "a" not in x:
            f.append(f"afade=t=in:st=0:d={min(d, float(x.get('duree', 1))):.3f}")
        elif x["op"] == "fondu_sortie" and "a" not in x:
            fd = min(d, float(x.get("duree", 1)))
            f.append(f"afade=t=out:st={max(0.0, d - fd):.3f}:d={fd:.3f}")
    if "pan" in par:
        p = max(-1.0, min(1.0, float(par["pan"].get("valeur", 0))))
        g, dr = min(1.0, 1 - p), min(1.0, 1 + p)
        f.append(f"pan=stereo|c0={g:.3f}*c0|c1={dr:.3f}*c1")
    hauteur = float(par["hauteur"].get("demi_tons", 0)) if "hauteur" in par else 0.0
    vit = float(par["vitesse"].get("facteur", 1)) if "vitesse" in par else 1.0
    vit = max(0.25, min(4.0, vit))
    if abs(hauteur) >= 0.05:
        r = 2 ** (hauteur / 12.0)
        if rubberband:
            f.append(f"rubberband=pitch={r:.5f}:formant=preserved")
        else:
            f += [f"asetrate=48000*{r:.5f}", "aresample=48000", f"atempo={1 / r:.5f}"]
    if abs(vit - 1.0) >= 0.005:
        k = vit
        while k > 2.0:                                   # atempo : 0,5 à 2 par étage
            f.append("atempo=2.0")
            k /= 2.0
        while k < 0.5:
            f.append("atempo=0.5")
            k /= 0.5
        f.append(f"atempo={k:.5f}")
    return ",".join(f)


# ------------------------------------------------------------------ mesures
def pics(fichier, n=2000, debut=0.0, duree=None):
    """Forme d'onde : n paires (min, max) entre -1 et 1, sur le son mélangé en mono (8 000 échantillons par seconde)."""
    import numpy as np
    from . import moteur
    args = ["-ss", f"{debut:.3f}"] + (["-t", f"{duree:.3f}"] if duree else []) + ["-i", fichier, "-vn", "-ac", "1", "-ar", "8000",
                                                                                  "-f", "s16le", "-"]
    brut = moteur.sortie(args, delai=600)
    x = np.frombuffer(brut, dtype=np.int16).astype(np.float32) / 32768.0
    if x.size == 0:
        return [(0.0, 0.0)] * n
    n = max(1, min(n, x.size))
    morceaux = np.array_split(x, n)
    return [(float(m.min()), float(m.max())) for m in morceaux]


def niveaux(fichier, pas=0.05):
    """Niveau (dBFS, de -60 à 0) toutes les `pas` secondes : le vu-mètre suit le son pendant l'écoute."""
    import numpy as np
    from . import moteur
    brut = moteur.sortie(["-i", fichier, "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"], delai=600)
    x = np.frombuffer(brut, dtype=np.int16).astype(np.float32) / 32768.0
    k = max(1, int(8000 * pas))
    out = []
    for i in range(0, x.size, k):
        m = x[i:i + k]
        rms = float(np.sqrt(np.mean(m * m))) if m.size else 0.0
        out.append(max(-60.0, 20 * math.log10(max(rms, 1e-6))))
    return out


def mesurer_crete(fichier):
    """Crête du fichier en dBFS (volumedetect)."""
    from . import moteur
    import re
    import subprocess
    cmd = [moteur.ffmpeg(), "-hide_banner", "-nostdin", "-i", fichier, "-vn", "-af", "volumedetect", "-f", "null", "-"]
    r = subprocess.run(cmd, capture_output=True, timeout=600, **moteur._sans_console())
    m = re.search(r"max_volume:\s*(-?[\d.]+) dB", r.stderr.decode("utf-8", "replace"))
    return float(m.group(1)) if m else 0.0


def normaliser(retouches, fichier=None, crete=-1.0):
    """Ajoute « Normaliser » : au rendu, la crête du son fini est portée au niveau voulu (mesure en deux passes)."""
    sans = [x for x in retouches if x["op"] != "normaliser"]
    return ajouter(sans, "normaliser", crete=float(crete))


# ------------------------------------------------------------------ rendu, liste gardée à côté
def fichier_liste(rendu):
    return rendu + ".retouches.json"


def lire_liste(fichier):
    """{source, retouches} si ce fichier est un rendu de l'atelier, sinon {source: fichier, retouches: []}."""
    try:
        with open(fichier_liste(fichier), encoding="utf-8") as f:
            d = json.load(f)
        if os.path.exists(d.get("source") or ""):
            return {"source": d["source"], "retouches": list(d.get("retouches") or [])}
    except (OSError, ValueError):
        pass
    return {"source": fichier, "retouches": []}


def rendre(source, retouches, sortie, garder_liste=True, progression=None, arret=lambda: False):
    """Le son retouché, en WAV (ou selon l'extension de `sortie`) ; la liste est gardée à côté. Renvoie `sortie`."""
    from . import moteur
    duree = float(moteur.sonder(source).get("duree") or 0.0)
    tmp = sortie + ".part" + os.path.splitext(sortie)[1]
    norm = next((x for x in retouches if x["op"] == "normaliser"), None)
    codec = ["-c:a", "pcm_s16le"] if sortie.lower().endswith(".wav") else []
    if norm:                                   # 1re passe : le son retouché en 32 bits flottants, mesuré ; 2e passe : le gain
        brut = sortie + ".brut.wav"
        moteur.lancer(["-i", source, "-vn", "-af", filtres(retouches, duree), "-ar", "48000", "-ac", "2", "-c:a", "pcm_f32le", brut],
                      progression=(lambda f: progression(f * 0.8)) if progression else None,
                      duree=duree_apres(retouches, duree) or None, arret=arret)
        gain = float(norm.get("crete", -1.0)) - mesurer_crete(brut)
        moteur.lancer(["-i", brut, "-af", f"volume={gain:.2f}dB", "-ar", "48000", "-ac", "2"] + codec + [tmp])
        os.remove(brut)
    else:
        moteur.lancer(["-i", source, "-vn", "-af", filtres(retouches, duree), "-ar", "48000", "-ac", "2"] + codec + [tmp],
                      progression=progression, duree=duree_apres(retouches, duree) or None, arret=arret)
    os.replace(tmp, sortie)
    if garder_liste:
        with open(fichier_liste(sortie), "w", encoding="utf-8") as f:
            json.dump({"source": os.path.abspath(source), "retouches": retouches, "logiciel": "PhilFactory atelier son 1"},
                      f, ensure_ascii=False, indent=1)
    return sortie


def nom_rendu(source, dossier=None):
    """« <nom> (retouché).wav » à côté de la source (ou dans `dossier`), sans écraser un rendu d'un autre fichier."""
    base = os.path.splitext(os.path.basename(source))[0]
    base = base.replace(" (retouché)", "")
    d = dossier or os.path.dirname(os.path.abspath(source))
    return os.path.join(d, f"{base} (retouché).wav")
