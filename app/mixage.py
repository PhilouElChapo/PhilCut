"""Table de mixage (1.4.63, Philippe, 08/12) : une tranche par piste (volume, gauche / droite, vu-mètre, muet, solo,
effets de son de toute la piste) et une tranche générale (volume, limiteur, norme YouTube).

Les réglages vivent dans projet.d["mixage"] : {piste: {volume_db, pan, egaliseur[5], compresseur{seuil, ratio},
debruiter}, "general": {volume_db, limiteur, norme_youtube}}. Les effets de piste reprennent les filtres de l'Atelier son
(brique commune avec PhilMusic) : ils s'appliquent à chaque son de la piste, à l'export comme à l'aperçu rendu."""
import math

from . import atelier_son as S

DEFAUT_PISTE = {"volume_db": 0.0, "pan": 0.0, "egaliseur": [0, 0, 0, 0, 0], "compresseur": None, "debruiter": 0}
DEFAUT_GENERAL = {"volume_db": 0.0, "limiteur": False, "norme_youtube": False}
LUFS_YOUTUBE = -14.0


def reglages(projet, piste):
    d = dict(DEFAUT_PISTE)
    d.update(((projet.d.get("mixage") or {}).get(piste) or {}))
    return d


def general(projet):
    d = dict(DEFAUT_GENERAL)
    d.update(((projet.d.get("mixage") or {}).get("general") or {}))
    return d


def regler(projet, piste, **v):
    projet.d.setdefault("mixage", {}).setdefault(piste, {}).update(v)


def piste_du_son(c):
    """La tranche d'un son : les sons des plans vidéo vont sur la tranche de leur piste vidéo."""
    return c["piste"]


def filtres_piste(projet, piste):
    """« ,filtre,filtre » à ajouter à la chaîne de chaque son de la piste (rien si la piste n'est pas réglée)."""
    r = reglages(projet, piste)
    ret = []
    if int(r.get("debruiter") or 0) > 0:
        ret = S.ajouter(ret, "debruiter", force=int(r["debruiter"]))
    if any(abs(float(g)) >= 0.1 for g in r.get("egaliseur") or []):
        ret = S.ajouter(ret, "egaliseur", gains=list(r["egaliseur"]))
    if r.get("compresseur"):
        ret = S.ajouter(ret, "compresseur", seuil=float(r["compresseur"].get("seuil", -20)), ratio=float(r["compresseur"].get("ratio", 3)))
    if abs(float(r.get("pan") or 0)) >= 0.01:
        ret = S.ajouter(ret, "pan", valeur=float(r["pan"]))
    f = [S.filtres(ret, 0.0, rubberband=False)] if ret else []
    if abs(float(r.get("volume_db") or 0)) >= 0.05:
        f.append(f"volume={float(r['volume_db']):.2f}dB")
    return "".join("," + x for x in f)


def filtres_general(projet):
    """Filtres de la sortie : volume général, limiteur ; (norme, lufs) si la norme YouTube est demandée."""
    g = general(projet)
    f = []
    if abs(float(g.get("volume_db") or 0)) >= 0.05:
        f.append(f"volume={float(g['volume_db']):.2f}dB")
    if g.get("limiteur"):
        f.append("alimiter=limit=0.95:level=disabled")
    return f, bool(g.get("norme_youtube"))


# ------------------------------------------------------------------ vu-mètres
_NIVEAUX = {}


def niveaux_media(chemin):
    """Niveau du fichier toutes les 0,05 s (dB), gardé en mémoire."""
    if chemin not in _NIVEAUX:
        try:
            _NIVEAUX[chemin] = S.niveaux(chemin)
        except Exception:      # noqa: BLE001 : fichier sans son
            _NIVEAUX[chemin] = []
    return _NIVEAUX[chemin]


def niveau_piste(projet, piste, t):
    """Niveau (dB, -60 à 0) d'une piste à l'instant t du montage, réglages de la tranche compris."""
    from .projet import fin_clip
    if projet.piste_muette(piste):
        return -60.0
    r = reglages(projet, piste)
    best = -60.0
    for c in projet.clips_piste(piste):
        if not (c["debut"] <= t < fin_clip(c)) or c.get("muet"):
            continue
        m = projet.media(c["media"]) or {}
        if m.get("genre") == "image":
            continue
        niv = _NIVEAUX.get(m.get("chemin"))
        if not niv:
            continue
        ts = c["src_debut"] + (t - c["debut"]) * float(c.get("vitesse", 1.0))
        k = int(ts / 0.05)
        if 0 <= k < len(niv):
            v = niv[k] + 20 * math.log10(max(1e-4, float(c.get("volume", 1.0)))) + float(r.get("volume_db") or 0)
            best = max(best, v)
    return max(-60.0, min(0.0, best))


def niveau_general(niveaux, volume_db=0.0):
    p = sum(10 ** (n / 10) for n in niveaux if n > -59.5)
    return max(-60.0, min(0.0, (10 * math.log10(p) if p > 0 else -60.0) + volume_db))
