"""1.4.146 — entraîner une voix de la bibliothèque (Seed-VC, chez Modal), puis s'en servir sur ce poste.

Philippe, 15/12 11h47 et 12h41 : « plusieurs voix : ma compagne fait la narration, le chanteur d'Archangel chante ; se baser
sur les fichiers qu'on ajoute dans la bibliothèque : on n'aura jamais 10 minutes, ce sont des extraits ; il faudra les
démêler : trouver la voix ou trouver le chant ».

1. Les extraits de la fiche (tous ses sons) : si la musique est encore là, la voix est d'abord isolée (Demucs, sur ce poste).
2. La voix isolée est coupée aux silences en morceaux de 1,5 à 20 s ; les blancs, les bouts trop courts ou trop faibles
   (reste de musique) sont écartés.
3. Chaque morceau est classé « chant » ou « parole » d'après la hauteur de la voix (notes tenues = chant) : c'est montré
   avant l'envoi, et un seul modèle apprend les deux (celui du chant, qui suit la hauteur, convient aussi à la parole).
4. L'entraînement part chez Modal (prix annoncé avant, carte graphique L4) ; le modèle (≈ 400 Mo) revient dans la fiche.
5. Ensuite, sur ce poste et gratuitement : « Puis rechantée avec », voix off, doublage, sous-titres lus utilisent ce modèle.
"""
import os
import shutil
import tempfile

import numpy as np

from .langue import _

AUDIO = (".wav", ".mp3", ".flac", ".ogg", ".m4a", ".opus", ".aac")
TAUX = 44100
MINI_S, MAXI_S, COUPE_S = 1.5, 20.0, 12.0
FICHIER_MODELE = "modele_entraine"
CONSEIL_TOTAL = 120.0             # en dessous, le timbre s'approche sans être vraiment celui de la personne : c'est dit avant de payer
MINI_TOTAL = 20.0                 # secondes de voix au moins pour que l'entraînement serve à quelque chose


def extraits(e):
    """Les sons d'une fiche voix : [(rôle, chemin, voix déjà isolée ?)]."""
    out = []
    for role, ch in sorted((e.get("fichiers") or {}).items()):
        if role.startswith(FICHIER_MODELE) or not str(ch).lower().endswith(AUDIO) or not os.path.exists(ch):
            continue
        isolee = role == "voix_seule" or role == "parole" or role.startswith("parole_")
        out.append((role, ch, isolee))
    vrais = [x for x in out if not x[0].startswith("extrait")]     # 1.4.202 : « extrait » est une pré-écoute chantée par le moteur,
    return vrais or out                                             # une autre voix : elle ne se mélange pas aux vrais sons


def modele(e):
    """Le modèle entraîné de la fiche (chemin) s'il est là, sinon ""."""
    ch = (e.get("fichiers") or {}).get(FICHIER_MODELE) or ""
    return ch if ch and os.path.exists(ch) else ""


def modele_de_reference(params, chemin):
    """Le modèle entraîné de la fiche qui contient le son `chemin` (voix choisie dans une liste), sinon ""."""
    if not chemin:
        return ""
    from . import bibliotheque_creations as B
    try:
        entrees = B.lister(params, "voix")
    except Exception:      # noqa: BLE001
        return ""
    vise = os.path.abspath(chemin)
    for e in entrees:
        if any(os.path.abspath(c) == vise for c in (e.get("fichiers") or {}).values() if c):
            return modele(e)
    return ""


# ------------------------------------------------------------------ découpe et tri
def morceaux(y, taux=TAUX, seuil_db=None):
    """Les passages où l'on entend la voix : [(début, fin)] en secondes, 1,5 à 20 s (les longs sont recoupés)."""
    trame = int(0.02 * taux)
    n = len(y) // trame
    if n < 10:
        return []
    e = np.sqrt(np.mean(np.square(y[:n * trame].reshape(n, trame), dtype=np.float64), axis=1)) + 1e-9
    db = 20 * np.log10(e)
    haut = float(np.percentile(db, 95))
    seuil = seuil_db if seuil_db is not None else max(-50.0, haut - 30.0)
    actif = db > seuil
    # les petits trous (respiration, consonne) ne coupent pas : 0,35 s
    trou = int(0.35 / 0.02)
    i, out = 0, []
    while i < n:
        if not actif[i]:
            i += 1
            continue
        j, vide = i, 0
        while j < n and vide <= trou:
            vide = 0 if actif[j] else vide + 1
            j += 1
        fin = j - vide
        out.append((i * 0.02, fin * 0.02))
        i = j
    res = []
    for a, b in out:
        a, b = max(0.0, a - 0.08), b + 0.12
        while b - a > MAXI_S:
            res.append((a, a + COUPE_S))
            a += COUPE_S
        if b - a >= MINI_S:
            res.append((a, b))
    return res


def genre(chemin):
    """« chant » ou « parole » d'après la hauteur : le chant tient ses notes (hauteur stable sur plus de 0,2 s)."""
    from . import clip_groupe as CG
    hs = CG.hauteurs(chemin, pas=0.04)
    f = [h if c > 0.5 else 0.0 for _t, h, c, _r in hs]
    voisees = [h for h in f if h > 0]
    if len(voisees) < 5:
        return "parole"
    tenues, run = [], 1
    for a, b in zip(f, f[1:]):
        if a > 0 and b > 0 and abs(12 * np.log2(b / a)) < 0.8:
            run += 1
        else:
            if run > 1:
                tenues.append(run)
            run = 1
    if run > 1:
        tenues.append(run)
    part_voisee = len(voisees) / max(1, len(f))
    tenue = float(np.mean(tenues)) * 0.04 if tenues else 0.0
    return "chant" if (tenue >= 0.2 and part_voisee >= 0.55) or tenue >= 0.32 else "parole"


def preparer(e, params, dossier, separer=None, progression=None, arret=lambda: False):
    """Les morceaux de voix de la fiche, prêts pour l'entraînement : {"extraits": [chemins], "parole": s, "chant": s,
    "ecartes": n, "sources": n}."""
    from . import atelier_son as S
    from . import separation as SEP
    av = progression or (lambda f, t="": None)
    os.makedirs(dossier, exist_ok=True)
    sources = extraits(e)
    if not sources:
        raise ValueError(_("Cette fiche n'a aucun son : ajoutez des extraits (chant ou parole) à la fiche."))
    tmp = tempfile.mkdtemp(prefix="philcut-entrainement-")
    faits, duree, ecartes = [], {"parole": 0.0, "chant": 0.0}, 0
    try:
        for k, (role, ch, isolee) in enumerate(sources):
            if arret():
                raise InterruptedError()
            part = 0.8 / len(sources)
            base = 0.02 + k * part
            voix = ch
            if not isolee:
                av(base, _("Extrait {i}/{n} : la voix est séparée de la musique…", i=k + 1, n=len(sources)))
                pistes = (separer or SEP.separer)(ch, tmp, params=params,
                                                  progression=lambda f, t="": av(base + part * 0.7 * f, t), arret=arret)
                voix = pistes["voix"]
            av(base + part * 0.75, _("Extrait {i}/{n} : découpe aux silences…", i=k + 1, n=len(sources)))
            y = S.lire_tableau(voix, TAUX)
            y = y.mean(axis=1) if y.ndim == 2 else y
            bouts = morceaux(y)
            if not bouts:
                ecartes += 1
            for j, (a, b) in enumerate(bouts):
                bout = y[int(a * TAUX):int(b * TAUX)]
                pic = float(np.max(np.abs(bout))) if bout.size else 0.0
                if pic < 0.02:                      # presque rien : reste de musique ou souffle
                    ecartes += 1
                    continue
                bout = bout / pic * 0.9
                f = os.path.join(dossier, f"x{k:02d}_{j:03d}.wav")
                S.ecrire_wav(np.stack([bout, bout], axis=1), f, TAUX)
                g = genre(f)
                nouveau = os.path.join(dossier, f"{g}_{k:02d}_{j:03d}.wav")
                os.replace(f, nouveau)
                faits.append(nouveau)
                duree[g] += len(bout) / TAUX
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    av(0.85, _("Extraits prêts"))
    return {"extraits": faits, "parole": round(duree["parole"], 1), "chant": round(duree["chant"], 1), "ecartes": ecartes,
            "sources": len(sources)}


def resume(prep):
    return _("{n} morceaux de voix : {c} s de chant, {p} s de parole (sur {s} extrait(s) ; {e} passage(s) écarté(s)).",
             n=len(prep["extraits"]), c=int(prep["chant"]), p=int(prep["parole"]), s=prep["sources"], e=prep["ecartes"])


def conseil(prep):
    """1.4.202 (Philippe, 25/12 : « j'aurais dû en télécharger plusieurs ? ») : trop peu de voix pour être fidèle, sinon ""."""
    total = prep["parole"] + prep["chant"]
    if total >= CONSEIL_TOTAL:
        return ""
    return _("⚠ Seulement {s} s de voix : le timbre sera proche, pas vraiment le sien. Mieux vaut d'abord ajouter 3 à 5 morceaux où "
             "cette personne chante seule (« Ajouter des sons… ») : au moins 2 minutes de voix, 5 à 10 si possible.", s=int(total))


def entrainer(e, params, prep, progression=None, executer=None):
    """L'entraînement chez Modal, puis le modèle rangé dans la fiche. Renvoie la fiche mise à jour."""
    from . import bibliotheque_creations as B, calcul_modal as CM
    total = prep["parole"] + prep["chant"]
    if total < MINI_TOTAL:
        raise ValueError(_("Pas assez de voix ({s} s) : il en faut au moins {m} s. Ajoutez des extraits à la fiche.",
                           s=int(total), m=int(MINI_TOTAL)))
    pas = CM.pas_conseilles(total)
    d = B._dossier_entree(params, "voix", e["id"])
    os.makedirs(d, exist_ok=True)
    sortie = os.path.join(d, FICHIER_MODELE + ".pth")
    (executer or CM.entrainer_voix)(params, prep["extraits"], sortie, pas, progression)
    donnees = dict(e.get("donnees") or {})
    import time
    donnees["entrainee"] = {"date": time.strftime("%Y-%m-%d"), "pas": pas, "chant_s": prep["chant"], "parole_s": prep["parole"]}
    return B.garder(params, "voix", e["nom"], e.get("description", ""), {FICHIER_MODELE: sortie}, donnees, e["id"])


def prix(prep):
    from . import calcul_modal as CM
    return CM.prix_entrainer(CM.pas_conseilles(prep["parole"] + prep["chant"]))
