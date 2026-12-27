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
import re
import shutil
import tempfile

import numpy as np

from .langue import _

AUDIO = (".wav", ".mp3", ".flac", ".ogg", ".m4a", ".opus", ".aac",
         ".mp4", ".mkv", ".webm", ".mov")          # 1.4.213 : une vidéo choisie était rangée dans la fiche sans jamais apparaître
TAUX = 44100
MINI_S, MAXI_S, COUPE_S = 1.5, 20.0, 12.0
FICHIER_MODELE = "modele_entraine"
CONSEIL_TOTAL = 120.0             # en dessous, le timbre s'approche sans être vraiment celui de la personne : c'est dit avant de payer
MINI_TOTAL = 20.0                 # secondes de voix au moins pour que l'entraînement serve à quelque chose


def extraits(e):
    """Les sons d'une fiche voix : [(rôle, chemin, voix déjà isolée ?)]."""
    out = []
    auto = bool((e.get("donnees") or {}).get("timbre_auto"))
    for role, ch in sorted((e.get("fichiers") or {}).items()):
        if role == "voix_seule" and auto:                           # 1.4.203 : tiré des autres sons, il n'est pas un son de plus
            continue
        if role.startswith(FICHIER_MODELE) or not str(ch).lower().endswith(AUDIO) or not os.path.exists(ch):
            continue
        isolee = role == "voix_seule" or role == "parole" or role.startswith("parole_")
        out.append((role, ch, isolee))
    vrais = [x for x in out if not x[0].startswith("extrait")]     # 1.4.202 : « extrait » est une pré-écoute chantée par le moteur,
    return vrais or out                                             # une autre voix : elle ne se mélange pas aux vrais sons


def vrais_sons(e):
    """Les sons de la personne, sans les pré-écoutes chantées par le moteur."""
    return [x for x in extraits(e) if not x[0].startswith("extrait")]


def marque(ch):
    """Reconnaît un son qui a servi à l'entraînement (nom et taille : un passage recoupé est un autre son)."""
    try:
        return f"{os.path.basename(ch)}:{os.path.getsize(ch)}"
    except OSError:
        return ""


def voix_seule_gardee(e, ch):
    """Où est (ou sera) la voix isolée d'un son de la fiche, pour l'écouter sans la recalculer."""
    from .config import dossier_donnees
    try:
        i = os.stat(ch)
    except OSError:
        return ""
    base = os.path.splitext(os.path.basename(ch))[0]
    return os.path.join(dossier_donnees(), "voix_isolees", str(e.get("id") or "fiche"), f"{base}_{i.st_size}_{int(i.st_mtime)}.flac")


def isoler_son(e, params, ch, progression=None, arret=lambda: False, separer=None):
    """La voix d'un son de la fiche, sans la musique : calculée une fois sur ce poste, puis réutilisée (écoute, entraînement)."""
    garde = voix_seule_gardee(e, ch)
    if garde and os.path.exists(garde):
        return garde
    from . import moteur, separation as SEP
    tmp = tempfile.mkdtemp(prefix="philcut-voix-seule-")
    try:
        voix = (separer or SEP.separer)(ch, tmp, params=params, progression=progression, arret=arret)["voix"]
        if arret():
            raise InterruptedError()
        os.makedirs(os.path.dirname(garde), exist_ok=True)
        partiel = garde[:-5] + ".part.flac"
        moteur.lancer(["-y", "-v", "error", "-i", voix, partiel])
        os.replace(partiel, garde)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return garde


_DUREES = {}


def duree_voix(e, sons=None, calculer=True):
    """(secondes de voix réelle, silences et musique ôtés ; nombre de sons pas encore isolés). None si calculer=False et qu'il faut lire."""
    from . import atelier_son as S
    total, reste = 0.0, 0
    for _role, ch, isolee in (vrais_sons(e) if sons is None else sons):
        voix = ch if isolee else voix_seule_gardee(e, ch)
        if not voix or not os.path.exists(voix):
            reste += 1
            continue
        i = os.stat(voix)
        cle = (voix, i.st_size, int(i.st_mtime))
        if cle not in _DUREES:
            if not calculer:
                return None
            y = S.lire_tableau(voix, TAUX)
            _DUREES[cle] = float(sum(b - a for a, b in morceaux(y.mean(axis=1) if y.ndim == 2 else y)))
        total += _DUREES[cle]
    return total, reste


REFERENCE_S = 25.0                # secondes de voix données au moteur comme timbre de référence


def reference_depuis(y, bouts, taux=TAUX):
    """25 s de voix bout à bout, prises dans les passages les plus présents : jamais l'introduction muette d'un morceau."""
    notes = sorted(bouts, key=lambda b: -float(np.sqrt(np.mean(np.square(y[int(b[0] * taux):int(b[1] * taux)], dtype=np.float64)) + 1e-12)))
    pris, total = [], 0.0
    for a, b in notes:
        if total >= REFERENCE_S:
            break
        pris.append((a, min(b, a + REFERENCE_S - total)))
        total += pris[-1][1] - a
    return np.concatenate([y[int(a * taux):int(b * taux)] for a, b in sorted(pris)]) if pris else y[:0]


def echantillon(voix, sortie):
    """Écrit dans `sortie` le meilleur timbre de référence d'une voix déjà isolée ; False si l'on n'y trouve pas de voix."""
    from . import atelier_son as S
    y = S.lire_tableau(voix, TAUX)
    y = y.mean(axis=1) if y.ndim == 2 else y
    r = reference_depuis(y, morceaux(y))
    if len(r) < 3 * TAUX:
        return False
    S.ecrire_wav(np.stack([r, r], axis=1), sortie, TAUX)
    return True


def bout_a_bout(fichiers, sortie):
    from . import atelier_son as S
    S.ecrire_wav(np.concatenate([S.lire_tableau(f, TAUX) for f in fichiers]), sortie, TAUX)
    return sortie


def garder_reference(e, params, voix):
    """Range la voix de référence tirée des sons de la fiche (ce que faisait à la main « Garder son timbre »)."""
    from . import bibliotheque_creations as B, musique_ia as MI
    MI.declarer(voix, voix_accord=True)
    return B.garder(params, "voix", e["nom"], e.get("description", ""), {"voix_seule": voix}, {"timbre_auto": True, "reel": True}, e["id"])


def assurer_reference(e, params, progression=None, arret=lambda: False, isoler=None):
    """La fiche avec sa voix de référence isolée (faite une fois, sur ce poste, si elle manque)."""
    fi = e.get("fichiers") or {}
    if fi.get("voix_seule") or any(k == "parole" or k.startswith("parole_") for k in fi):
        return e
    sons = vrais_sons(e)
    if not sons or not (e.get("donnees") or {}).get("accord"):
        return e
    d = tempfile.mkdtemp(prefix="philcut-reference-")
    voix = sons[0][1] if sons[0][2] else isoler_son(e, params, sons[0][1], progression, arret, isoler)
    sortie = os.path.join(d, "voix_seule.wav")
    return garder_reference(e, params, sortie) if not arret() and echantillon(voix, sortie) else e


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
    m = re.match(r"variante_(.+)_[0-9a-f]{10}\.wav$", os.path.basename(chemin))     # 1.4.213 : une variante réglée garde le modèle appris de sa voix
    if m:
        return next((modele(e) for e in entrees if str(e["id"]) == m.group(1)), "")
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
                voix = isoler_son(e, params, ch, lambda f, t="": av(base + part * 0.7 * f, t), arret, separer)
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
    timbre = ""
    chants = [f for f in faits if os.path.basename(f).startswith("chant_")]
    if faits:                                       # 1.4.203 : la voix de référence sort des mêmes sons, sans rien demander
        ys = [S.lire_tableau(f, TAUX) for f in (chants or faits)[:60]]
        ys = [y.mean(axis=1) if y.ndim == 2 else y for y in ys]
        bornes = np.cumsum([0] + [len(y) for y in ys]) / TAUX
        y = np.concatenate(ys)
        r = reference_depuis(y, list(zip(bornes[:-1], bornes[1:])))
        os.makedirs(os.path.join(dossier, "reference"), exist_ok=True)
        timbre = os.path.join(dossier, "reference", "voix_seule.wav")
        S.ecrire_wav(np.stack([r, r], axis=1), timbre, TAUX)
    av(0.85, _("Extraits prêts"))
    return {"timbre": timbre, "sons": [marque(ch) for _r, ch, _i in sources], "extraits": faits, "parole": round(duree["parole"], 1), "chant": round(duree["chant"], 1), "ecartes": ecartes,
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
             "cette personne chante seule (« + Ajouter des sons… ») : au moins 2 minutes de voix, 5 à 10 si possible.", s=int(total))


def entrainer(e, params, prep, progression=None, executer=None):
    """L'entraînement chez Modal, puis le modèle rangé dans la fiche. Renvoie la fiche mise à jour."""
    from . import bibliotheque_creations as B, calcul_modal as CM
    total = prep["parole"] + prep["chant"]
    if total < MINI_TOTAL:
        raise ValueError(_("Pas assez de voix ({s} s) : il en faut au moins {m} s. Ajoutez des extraits à la fiche.",
                           s=int(total), m=int(MINI_TOTAL)))
    pas = CM.pas_conseilles(total)
    attente = {"pas": pas, "chant_s": prep["chant"], "parole_s": prep["parole"], "sons": prep.get("sons") or [], "timbre": prep.get("timbre") or ""}

    def noter(nom):                                       # 1.4.215 : la fiche retient ce qui l'attend chez Modal
        B.garder(params, "voix", e["nom"], e.get("description", ""), None, {"attend_modal": dict(attente, nom=nom)}, e["id"])
    sortie = _sortie_modele(e, params)
    if executer:
        executer(params, prep["extraits"], sortie, pas, progression)
    else:
        CM.entrainer_voix(params, prep["extraits"], sortie, pas, progression, noter)
    return _ranger_modele(e, params, sortie, attente)


def attend_modal(e):
    """Ce que la fiche sait d'un modèle appris mais pas encore revenu de Modal, sinon {}."""
    a = (e.get("donnees") or {}).get("attend_modal") or {}
    return a if a.get("nom") else {}


def recuperer(e, params, progression=None, arret=lambda: False, executer=None):
    """Le modèle déjà appris, resté chez Modal, ramené dans la fiche sans rien repayer."""
    from . import calcul_modal as CM
    a, sortie = attend_modal(e), _sortie_modele(e, params)
    if not (os.path.exists(sortie) and CM._sain(sortie)):      # 1.4.220 : arrivé la fois d'avant, mais pas rangé : Modal n'a plus rien à rendre
        (executer or CM.recuperer_voix)(params, a["nom"], sortie, progression, arret)
    return _ranger_modele(e, params, sortie, a)


def _sortie_modele(e, params):
    """Où le modèle arrive : hors de la bibliothèque. 1.4.220 (Philippe, 27/12 : « Pop Suzanne toujours pas appris ») : il arrivait dans le
    dossier synchronisé ; la synchronisation ouvrait aussitôt ses 400 Mo pour les envoyer, et Windows refusait alors de le ranger."""
    from .config import dossier_donnees
    d = os.path.join(dossier_donnees(), "voix_modal")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, re.sub(r"[^\w-]+", "_", str(e["id"])) + ".pth")


def _poser(params, e, sortie):
    """Le modèle arrivé entre dans le dossier de la fiche, même si l'ancien est en train d'être lu ailleurs."""
    from . import bibliotheque_creations as B
    d = B._dossier_entree(params, "voix", e["id"])
    os.makedirs(d, exist_ok=True)
    cible = os.path.join(d, FICHIER_MODELE + ".pth")
    try:
        os.replace(sortie, cible)
    except OSError:                                       # Windows : l'ancien est ouvert ; ou bibliothèque sur un autre disque
        shutil.copyfile(sortie, cible)
        os.remove(sortie)
    return cible


def adopter(e, params):
    """La fiche dont le modèle est dans son dossier sans être inscrit (il était arrivé, le rangement avait échoué) : inscrite, sans rien
    refaire ni repayer. Sinon la fiche telle quelle."""
    import time
    import zipfile
    from . import bibliotheque_creations as B
    ch = os.path.join(e.get("dossier") or "", FICHIER_MODELE + ".pth")
    if e.get("genre") != "voix" or modele(e) or not os.path.exists(ch) or not zipfile.is_zipfile(ch):      # coupé : pas de fin d'archive
        return e
    a = attend_modal(e)
    d = {"attend_modal": {"nom": ""}, "entrainee": dict({k: a[k] for k in ("pas", "chant_s", "parole_s", "sons") if k in a},
                                                      date=time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(ch))))}
    return B.garder(params, "voix", e["nom"], e.get("description", ""), {FICHIER_MODELE: ch}, d, e["id"])


def _ranger_modele(e, params, sortie, a):
    """Le modèle arrivé et le timbre tiré des mêmes sons, dans la fiche."""
    import time
    from . import bibliotheque_creations as B
    donnees = {"attend_modal": {"nom": ""}}
    donnees["entrainee"] = {"date": time.strftime("%Y-%m-%d"), "pas": a["pas"], "chant_s": a["chant_s"], "parole_s": a["parole_s"],
                            "sons": a.get("sons") or []}
    e = B.garder(params, "voix", e["nom"], e.get("description", ""), {FICHIER_MODELE: _poser(params, e, sortie)}, donnees, e["id"])
    if a.get("timbre") and os.path.exists(a["timbre"]) and (
            (e.get("donnees") or {}).get("timbre_auto") or not (e.get("fichiers") or {}).get("voix_seule")):
        try:                                              # 1.4.220 : après le modèle, et sans pouvoir le faire perdre
            e = garder_reference(e, params, a["timbre"])
        except Exception as err:      # noqa: BLE001
            from .journal import ecrire
            ecrire("voix", f"timbre de « {e['nom']} » non rangé : {err}")
    return e


def prix(prep):
    from . import calcul_modal as CM
    return CM.prix_entrainer(CM.pas_conseilles(prep["parole"] + prep["chant"]))
