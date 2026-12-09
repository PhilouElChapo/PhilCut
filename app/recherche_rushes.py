"""1.4.78 : chercher dans ses rushes (Philippe, 09/12 : « DaVinci chercher dans les rushes intéressant », « 3 OUI »).

Deux index par média, faits une fois et gardés dans le projet :
- « dit » : les mots prononcés (transcription Whisper de ce poste, gratuite) : media["mots"] = [[debut, fin, mot]] ;
- « vu » : ce qu'on voit, quelques images décrites par l'IA cloud (coût affiché et demandé avant) :
  media["vu"] = [[t, "description en français", "english description"]].
La recherche ne demande rien à personne : elle compare les mots tapés aux deux index et renvoie les instants trouvés, du plus
pertinent au moins pertinent ; un clic place la tête de lecture dessus (ou pose le passage dans le montage).
"""
import re
import unicodedata

from .langue import _

IMAGES_MAX = 12            # images décrites par média (une toutes les 2 s au moins)
CONSIGNE_VU = (
    "You index raw video footage for a search engine. For each numbered frame, describe in one short sentence what is visible: "
    "people (no names), actions, objects, place, light, text on signs. Give it in French and in English. Reply only with JSON: "
    '{"images": [{"i": 0, "fr": "...", "en": "..."}]}')


def normaliser(texte):
    t = unicodedata.normalize("NFD", str(texte or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def mots_requete(requete):
    vides = {"le", "la", "les", "un", "une", "des", "de", "du", "et", "a", "au", "aux", "en", "the", "an", "of", "and"}
    return [m for m in normaliser(requete).split() if m not in vides] or normaliser(requete).split()


def _correspond(mot, cible):
    """Un mot tapé trouve un mot de l'index : égal, ou début commun (avion / avions, decolle / decollage)."""
    if mot == cible:
        return 1.0
    n = min(len(mot), len(cible))
    if n >= 4 and (cible.startswith(mot[:max(4, len(mot) - 2)]) or mot.startswith(cible[:max(4, len(cible) - 2)])):
        return 0.7
    return 0.0


def instants(duree, n_max=IMAGES_MAX):
    """Instants à décrire : répartis sur le rush, un toutes les 2 s au moins, n_max au plus."""
    d = max(0.1, float(duree or 0))
    n = max(1, min(n_max, int(d // 2) or 1))
    return [round(d * (k + 0.5) / n, 2) for k in range(n)]


def a_decrire(projet):
    return [m for m in projet.medias if m.get("genre") in ("video", "image") and m.get("vu") is None]


def a_transcrire(projet):
    import os
    return [m["id"] for m in projet.medias if m.get("genre") in ("video", "audio") and (m.get("fiche") or {}).get("audio")
            and m.get("mots") is None and os.path.exists(m.get("chemin") or "")]


def decrire_media(params, m, progression=None):
    """media["vu"] rempli par l'IA cloud (une demande par média, ses images ensemble)."""
    from . import ia, moteur
    ts = [0.0] if m.get("genre") == "image" else instants((m.get("fiche") or {}).get("duree"))
    imgs = []
    for t in ts:
        try:
            imgs.append(moteur.image(m["chemin"], t, 384))
        except Exception:      # noqa: BLE001
            imgs.append(None)
    ok = [(t, i) for t, i in zip(ts, imgs) if i]
    if not ok:
        m["vu"] = []
        return m["vu"]
    texte = "\n".join(f"Frame {k}: at {t:.1f} s" for k, (t, _i) in enumerate(ok))
    r = ia.demander(params, CONSIGNE_VU, texte, [i for _t, i in ok], json_attendu=True, max_jetons=2500)
    vu = []
    for e in (r or {}).get("images", []) if isinstance(r, dict) else []:
        try:
            k = int(e.get("i"))
        except (TypeError, ValueError):
            continue
        if 0 <= k < len(ok):
            vu.append([ok[k][0], str(e.get("fr") or "")[:200], str(e.get("en") or "")[:200]])
    m["vu"] = sorted(vu)
    return m["vu"]


def chercher(projet, requete, limite=60):
    """[{media, t, genre: "dit" | "vu" | "nom", extrait, score}] du plus pertinent au moins pertinent."""
    q = mots_requete(requete)
    if not q:
        return []
    out = []
    for m in projet.medias:
        if m.get("genre") not in ("video", "audio", "image"):
            continue
        # le nom du fichier
        nom = normaliser(m.get("nom", "")).split()
        s = sum(max((_correspond(w, x) for x in nom), default=0) for w in q) / len(q)
        if s >= 0.99:
            out.append({"media": m["id"], "t": 0.0, "genre": "nom", "extrait": m.get("nom", ""), "score": 0.6 * s})
        # ce qui est dit : fenêtre glissante de 12 mots
        mots = m.get("mots") or []
        norm = [normaliser(w) for _d, _f, w in mots]
        vus = set()
        for i in range(len(mots)):
            fen = norm[i:i + 12]
            sc = [max((_correspond(w, x) for x in fen), default=0) for w in q]
            if sum(sc) / len(q) < 0.6 or _correspond(q[0], norm[i]) == 0:
                continue
            k = int(mots[i][0] // 4)                      # un résultat toutes les 4 s au plus
            if k in vus:
                continue
            vus.add(k)
            extrait = " ".join(w for _d, _f, w in mots[max(0, i - 3):i + 10])
            out.append({"media": m["id"], "t": float(mots[i][0]), "genre": "dit", "extrait": extrait,
                        "score": sum(sc) / len(q) + (0.1 if all(sc) else 0)})
        # ce qu'on voit
        for e in m.get("vu") or []:
            t, fr = e[0], e[1]
            en = e[2] if len(e) > 2 else ""
            cible = (normaliser(fr) + " " + normaliser(en)).split()
            sc = [max((_correspond(w, x) for x in cible), default=0) for w in q]
            if sum(sc) / len(q) >= 0.5:
                out.append({"media": m["id"], "t": float(t), "genre": "vu", "extrait": fr, "score": sum(sc) / len(q)})
    out.sort(key=lambda r: -r["score"])
    return out[:limite]


def instant_dans_montage(projet, media_id, t):
    """L'instant de la timeline où l'on voit (ou entend) ce moment du rush, ou None s'il n'est pas dans le montage."""
    from .projet import fin_clip
    for c in sorted(projet.clips, key=lambda c: c["debut"]):
        if c.get("media") == media_id and float(c["src_debut"]) - 0.05 <= t <= float(c["src_fin"]) + 0.05:
            v = float(c.get("vitesse", 1.0) or 1.0)
            return min(fin_clip(c), c["debut"] + max(0.0, t - float(c["src_debut"])) / v)
    return None


def libelle_genre(g):
    return {"dit": _("dit"), "vu": _("vu"), "nom": _("nom")}.get(g, g)
