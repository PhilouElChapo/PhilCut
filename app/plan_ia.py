"""1.4.78 : retouches d'un plan image par image, calculées sur ce poste (Philippe, 09/12 : « Masque d'objet qui suit pour
les effets », « Mise au point après coup », « Retouche peau c oui finalement »).

- Effet sur un objet qui bouge : l'objet désigné d'un clic est suivi sur tout le passage (SAM 2.1, moteur Labo, comme pour
  « Effacer un objet ») ; l'effet est posé dedans (flouter une plaque, éclaircir une personne) ou autour (tout en noir et blanc
  sauf elle, fond flou).
- Mise au point après coup : la carte de profondeur de chaque image (Depth Anything V2, modèle « Profondeur ») ; ce qui est à
  la distance du point cliqué reste net, le reste se floute d'autant plus qu'il en est loin, comme un objectif ouvert. Deux
  clics à deux moments : la netteté passe de l'un à l'autre (bascule de point, « rack focus »).
Le résultat est une nouvelle vidéo (son d'origine gardé) qui remplace le passage ; Edition › Annuler pour revenir.
"""
import os

import numpy as np

from .langue import _

EFFETS_OBJET = (("valeur", _("Mettre en valeur (lumière sur lui, fond atténué)")), ("flou", _("Flouter")), ("pixeliser", _("Pixeliser (anonymiser)")), ("noir_blanc", _("Noir et blanc")),
                ("eclaircir", _("Eclaircir")), ("assombrir", _("Assombrir")), ("saturer", _("Couleurs plus vives")),
                ("chaud", _("Tons chauds")), ("froid", _("Tons froids")), ("cacher", _("Cacher (noir)")))
OU = (("dedans", _("Sur l'objet")), ("dehors", _("Autour de l'objet (le reste de l'image)")))


def _effet(img, effet, force):
    """L'image entière avec l'effet ; force 0..1."""
    import cv2
    f = max(0.05, min(1.0, float(force)))
    h, w = img.shape[:2]
    if effet == "flou":
        s = 2 + 28 * f * max(h, w) / 1920
        return cv2.GaussianBlur(img, (0, 0), s)
    if effet == "pixeliser":
        n = max(4, int((10 + 50 * f) * max(h, w) / 1920))
        petit = cv2.resize(img, (max(1, w // n), max(1, h // n)), interpolation=cv2.INTER_AREA)
        return cv2.resize(petit, (w, h), interpolation=cv2.INTER_NEAREST)
    if effet == "noir_blanc":
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        nb = cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)
        return cv2.addWeighted(nb, f, img, 1 - f, 0)
    if effet in ("eclaircir", "assombrir"):
        k = 1 + (0.6 * f if effet == "eclaircir" else -0.6 * f)
        x = img.astype(np.float32) / 255.0
        x = np.power(x, 1 / k) if effet == "eclaircir" else x * k
        return np.clip(x * 255, 0, 255).astype(np.uint8)
    if effet == "saturer":
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV).astype(np.float32)
        hsv[..., 1] = np.clip(hsv[..., 1] * (1 + 0.9 * f), 0, 255)
        return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)
    if effet in ("chaud", "froid"):
        x = img.astype(np.float32)
        d = 28 * f if effet == "chaud" else -28 * f
        x[..., 2] += d
        x[..., 0] -= d
        return np.clip(x, 0, 255).astype(np.uint8)
    if effet == "cacher":
        return (img * (1 - f)).astype(np.uint8)
    return img


def appliquer_objet(img, masque, effet, ou="dedans", force=0.7, douceur=0.5):
    """L'effet dans le masque (ou autour) ; bord adouci. masque : niveaux de gris (blanc = l'objet)."""
    import cv2
    h, w = img.shape[:2]
    if masque is None:
        m = np.zeros((h, w), np.float32)
    else:
        m = cv2.resize(masque, (w, h), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255.0
        if effet in ("flou", "pixeliser", "cacher") and ou == "dedans":      # un peu de marge : rien ne dépasse
            m = cv2.dilate(m, np.ones((5, 5), np.uint8), iterations=max(1, int(max(h, w) / 640)))
        s = float(douceur) * 6 * max(h, w) / 1920
        if s > 0.3:
            m = cv2.GaussianBlur(m, (0, 0), s)
    if effet == "valeur":                    # 1.4.82 : le personnage mis en valeur (lui éclairé, le reste atténué)
        f = max(0.05, min(1.0, float(force)))
        lui = _effet(_effet(img, "eclaircir", 0.45 * f), "saturer", 0.25 * f)
        lui = cv2.addWeighted(lui, 1 + 0.4 * f, cv2.GaussianBlur(lui, (0, 0), 2), -0.4 * f, 0)
        fond = _effet(_effet(img, "assombrir", 0.5 * f), "noir_blanc", 0.35 * f)
        fond = cv2.GaussianBlur(fond, (0, 0), 0.5 + 2.5 * f * max(h, w) / 1920)
        m = m[..., None]
        return (lui.astype(np.float32) * m + fond.astype(np.float32) * (1 - m)).astype(np.uint8)
    if ou == "dehors":
        m = 1 - m
    fx = _effet(img, effet, force)
    m = m[..., None]
    return (fx.astype(np.float32) * m + img.astype(np.float32) * (1 - m)).astype(np.uint8)


def traiter_objet(images, masques, sortie, effet, ou, force, douceur, progression=None, arret=lambda: False):
    """Chaque image du passage avec l'effet ; images JPEG dans sortie (mêmes noms)."""
    import cv2
    from . import effacer_video as EV
    os.makedirs(sortie, exist_ok=True)
    noms = sorted(x for x in os.listdir(images) if x.endswith(".jpg"))
    for i, nom in enumerate(noms):
        if arret():
            raise InterruptedError()
        img = cv2.imread(os.path.join(images, nom))
        out = appliquer_objet(img, EV.masque(masques, nom), effet, ou, force, douceur)
        cv2.imwrite(os.path.join(sortie, nom), out, [cv2.IMWRITE_JPEG_QUALITY, 95])
        progression and progression(0.95 * (i + 1) / len(noms), _("Effet sur l'objet : image {i} / {n}", i=i + 1, n=len(noms)))
    return len(noms)


# ------------------------------------------------------------------ mise au point après coup
def modele_profondeur(params=None):
    """Clef du modèle de profondeur installé, ou None."""
    from .atelier_image import modele_labo
    return modele_labo("profondeur", params)


def manque_profondeur(params=None):
    if modele_profondeur(params):
        return ""
    return _("Il faut le modèle « Profondeur » (Depth Anything V2, environ 100 Mo) : Préférences › IA locale.")


def profondeur_au_point(prof, x, y):
    """Profondeur (0..1, 1 = proche) autour du point normalisé (x, y) : médiane d'une petite zone."""
    h, w = prof.shape[:2]
    cx, cy = int(x * (w - 1)), int(y * (h - 1))
    r = max(2, int(min(h, w) * 0.015))
    z = prof[max(0, cy - r):cy + r + 1, max(0, cx - r):cx + r + 1]
    return float(np.median(z)) if z.size else 0.5


def flou_profondeur(img, prof, cible, force=0.6, couches=6):
    """Mise au point : net à la profondeur cible, de plus en plus flou en s'en éloignant (flou par couches, fondues)."""
    import cv2
    h, w = img.shape[:2]
    if prof.shape[:2] != (h, w):
        prof = cv2.resize(prof, (w, h), interpolation=cv2.INTER_LINEAR)
    ecart = np.clip(np.abs(prof - float(cible)) / 0.45, 0, 1)            # 0 = au point, 1 = très loin
    ecart = cv2.GaussianBlur(ecart.astype(np.float32), (0, 0), 2)
    s_max = (3 + 22 * max(0.05, min(1.0, float(force)))) * max(h, w) / 1920
    niveaux = [img.astype(np.float32)] + [cv2.GaussianBlur(img, (0, 0), s_max * k / couches).astype(np.float32)
                                          for k in range(1, couches + 1)]
    pos = ecart * couches
    out = np.zeros_like(niveaux[0])
    for k in range(couches + 1):
        poids = np.clip(1 - np.abs(pos - k), 0, 1)[..., None]
        out += niveaux[k] * poids
    return np.clip(out, 0, 255).astype(np.uint8)


def cibles(points, n, prof_de):
    """Profondeur visée pour chaque image : points = [(i, x, y)] (un ou plusieurs instants) ; entre deux points, la netteté
    glisse doucement de l'un à l'autre. prof_de(i) donne la carte de l'image i."""
    pts = sorted(points)
    if not pts:
        return [0.5] * n
    v = [(i, profondeur_au_point(prof_de(i), x, y)) for i, x, y in pts]
    out = []
    for k in range(n):
        if k <= v[0][0]:
            out.append(v[0][1])
        elif k >= v[-1][0]:
            out.append(v[-1][1])
        else:
            j = next(j for j in range(len(v) - 1) if v[j][0] <= k <= v[j + 1][0])
            (a, pa), (b, pb) = v[j], v[j + 1]
            t = (k - a) / max(1, b - a)
            t = t * t * (3 - 2 * t)
            out.append(pa + (pb - pa) * t)
    return out


def traiter_mise_au_point(images, sortie, points, force=0.6, params=None, progression=None, arret=lambda: False):
    """Toutes les images du passage, nettes là où on a cliqué. Les cartes de profondeur sont lissées dans le temps (pas de
    scintillement)."""
    import cv2
    from . import creatif as CR
    os.makedirs(sortie, exist_ok=True)
    noms = sorted(x for x in os.listdir(images) if x.endswith(".jpg"))
    n = len(noms)
    cartes = {}

    def carte(i):
        if i not in cartes:
            img = cv2.imread(os.path.join(images, noms[i]))
            cartes[i] = CR.profondeur(img, params=params)
        return cartes[i]
    vis = cibles(points, n, carte)
    lisse = None
    for i, nom in enumerate(noms):
        if arret():
            raise InterruptedError()
        img = cv2.imread(os.path.join(images, nom))
        p = carte(i)
        lisse = p if lisse is None or lisse.shape != p.shape else 0.6 * p + 0.4 * lisse
        cartes.pop(i, None)
        cv2.imwrite(os.path.join(sortie, nom), flou_profondeur(img, lisse, vis[i], force), [cv2.IMWRITE_JPEG_QUALITY, 95])
        progression and progression(0.95 * (i + 1) / n, _("Mise au point : image {i} / {n}", i=i + 1, n=n))
    return n


def remonter(dossier, ips, video, debut, fin, sortie):
    from . import effacer_video as EV
    return EV.remonter(dossier, ips, video, debut, fin, sortie)
