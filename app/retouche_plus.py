"""1.4.143 — retouches de la liste du 15/12 (brique commune PhilCut / PhilPic, sans interface).

Philippe, 15/12 00h00 : « séparation de fréquences, déplacer un objet avec remplissage, maquillage, sélection par couche,
poignées de courbe sur la plume, zone protégée pendant la fluidité, filigrane, exports en plusieurs tailles, suites
d'actions enregistrées : tu le fais pour demain ».
- Peau : séparation de fréquences. Les couleurs et les ombres (basses fréquences) sont lissées, le grain et les pores
  (hautes fréquences) sont gardés : la peau reste vraie.
- Maquillage : une teinte posée sur une zone (lèvres, paupières, joues) en gardant la lumière et le grain (espace Lab).
- Sélection par couche : une couche de couleur (rouge, vert, bleu, luminosité, saturation) devient un masque.
- Plume : courbes de Bézier, des poignées sur les points (sinon courbe douce automatique).
- Filigrane : un texte ou un logo, dans un coin, au centre ou en mosaïque, transparent.
- Exports : une image en plusieurs tailles d'un coup (réseaux, web, icônes).
- Suites d'actions : des étapes enregistrées (réglages, peau, filigrane, taille, rotation) rejouées sur une image ou un lot.
Images BGRA uint8 ; masques uint8 0 à 255.
"""
import json
import os

import numpy as np

from .langue import _


# ------------------------------------------------------------------ peau : séparation de fréquences
def lisser_peau(img, masque=None, force=0.6, grain=1.0, rayon=None):
    """La peau lissée par séparation de fréquences : base = flou de l'image, détail = image - base. La base est lissée en
    gardant les bords (filtre bilatéral), le détail est remis (grain 1 = tel quel, 0 = enlevé). Hors du masque : rien."""
    import cv2
    H, L = img.shape[:2]
    r = int(rayon or max(2, round(min(H, L) / 250)))
    bgr = img[:, :, :3].astype(np.float32)
    k = 2 * r + 1
    base = cv2.GaussianBlur(bgr, (k, k), 0)
    detail = bgr - base
    d = max(3, 2 * r + 1)
    lisse = cv2.bilateralFilter(base, d * 2 + 1, 18 + 40 * float(force), d * 2)
    lisse = cv2.GaussianBlur(lisse, (0, 0), r * float(force))
    base2 = base + (lisse - base) * max(0.0, min(1.0, float(force)))
    out = base2 + detail * max(0.0, min(1.5, float(grain)))
    out = np.clip(out, 0, 255)
    if masque is not None and (masque > 0).any():
        a = cv2.GaussianBlur(masque.astype(np.float32) / 255.0, (0, 0), max(1.0, r))[..., None]
        out = out * a + bgr * (1 - a)
    res = img.copy()
    res[:, :, :3] = out.astype(np.uint8)
    return res


# ------------------------------------------------------------------ maquillage : teinte qui garde la lumière
TEINTES = (("rouge_levres", _("Rouge à lèvres"), (40, 30, 190)), ("rose", _("Rose"), (150, 110, 230)),
           ("corail", _("Corail"), (80, 110, 240)), ("prune", _("Prune"), (90, 40, 120)),
           ("fard_brun", _("Fard brun (paupières)"), (60, 90, 140)), ("fard_bleu", _("Fard bleu (paupières)"), (170, 110, 60)),
           ("blush", _("Blush (joues)"), (130, 120, 225)))


def teinter(img, masque, couleur_bgr, force=0.5, adoucir=None):
    """La zone prend la teinte `couleur_bgr` (a, b de Lab) en gardant sa lumière et son grain ; `force` de 0 à 1."""
    import cv2
    if masque is None or not (masque > 0).any():
        raise ValueError(_("Peignez d'abord la zone à maquiller (lèvres, paupières, joues)."))
    H, L = img.shape[:2]
    lab = cv2.cvtColor(np.ascontiguousarray(img[:, :, :3]), cv2.COLOR_BGR2LAB).astype(np.float32)
    cible = cv2.cvtColor(np.uint8([[couleur_bgr]]), cv2.COLOR_BGR2LAB).astype(np.float32)[0, 0]
    r = adoucir if adoucir is not None else max(1.5, min(H, L) / 400)
    a = cv2.GaussianBlur(masque.astype(np.float32) / 255.0, (0, 0), r)[..., None] * max(0.0, min(1.0, float(force)))
    nouv = lab.copy()
    nouv[..., 1:] = lab[..., 1:] * (1 - a) + cible[1:] * a
    # la luminosité suit un peu la teinte (un rouge foncé assombrit), sans perdre le relief
    nouv[..., :1] = lab[..., :1] + (cible[0] - float(lab[..., 0][masque > 127].mean() if (masque > 127).any() else cible[0])) \
        * a * 0.35
    out = cv2.cvtColor(np.clip(nouv, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)
    res = img.copy()
    dedans = a[..., 0] > 0.004                   # hors de la zone : pixels d'origine exacts (pas d'aller-retour Lab)
    res[dedans, :3] = out[dedans]
    return res


# ------------------------------------------------------------------ sélection par couche
COUCHES = (("rouge", _("Rouge")), ("vert", _("Vert")), ("bleu", _("Bleu")), ("luminosite", _("Luminosité")),
           ("saturation", _("Saturation")))


def couche(img, canal):
    """La couche demandée, (H, L) uint8."""
    import cv2
    bgr = np.ascontiguousarray(img[:, :, :3])
    if canal == "rouge":
        return bgr[:, :, 2].copy()
    if canal == "vert":
        return bgr[:, :, 1].copy()
    if canal == "bleu":
        return bgr[:, :, 0].copy()
    if canal == "luminosite":
        return cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    if canal == "saturation":
        return cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)[:, :, 1].copy()
    raise ValueError(canal)


def par_couche(img, canal, bas=128, haut=255, douceur=12, inverser=False):
    """Masque tiré d'une couche : 255 entre `bas` et `haut`, bord progressif sur `douceur` niveaux (comme une couche
    alpha de Photoshop chargée en sélection)."""
    c = couche(img, canal).astype(np.float32)
    s = max(1.0, float(douceur))
    m = np.clip((c - bas) / s + 1, 0, 1) * np.clip((haut - c) / s + 1, 0, 1)
    m = (m * 255).astype(np.uint8)
    return 255 - m if inverser else m


# ------------------------------------------------------------------ plume : Bézier avec poignées
def courbe_bezier(points, poignees=None, douce=True, fermee=True, pas=16):
    """Tracé de la plume. `poignees` : {indice: (x, y)} poignée de sortie d'un point (celle d'entrée est symétrique).
    Sans poignée : tangente automatique (Catmull-Rom) si `douce`, sinon droite."""
    p = np.asarray(points, np.float64)
    n = len(p)
    if n < 2:
        return p
    poignees = poignees or {}

    def sortie(i):
        if i in poignees:
            return np.asarray(poignees[i], np.float64)
        if not douce:
            return p[i]
        a, b = (p[(i - 1) % n], p[(i + 1) % n]) if fermee else (p[max(0, i - 1)], p[min(n - 1, i + 1)])
        return p[i] + (b - a) / 6.0

    def entree(i):
        if i in poignees:
            return 2 * p[i] - np.asarray(poignees[i], np.float64)
        if not douce:
            return p[i]
        a, b = (p[(i - 1) % n], p[(i + 1) % n]) if fermee else (p[max(0, i - 1)], p[min(n - 1, i + 1)])
        return p[i] - (b - a) / 6.0

    out = []
    for i in range(n if fermee else n - 1):
        j = (i + 1) % n
        p0, c1, c2, p3 = p[i], sortie(i), entree(j), p[j]
        for t in np.linspace(0, 1, pas, endpoint=False):
            u = 1 - t
            out.append(u ** 3 * p0 + 3 * u * u * t * c1 + 3 * u * t * t * c2 + t ** 3 * p3)
    if not fermee:
        out.append(p[-1])
    return np.asarray(out)


def masque_bezier(taille, points, poignees=None, douce=True):
    import cv2
    L, H = taille
    m = np.zeros((H, L), np.uint8)
    if len(points) < 3:
        return m
    c = np.round(courbe_bezier(points, poignees, douce, True) * 8).astype(np.int32)
    cv2.fillPoly(m, [c.reshape(-1, 1, 2)], 255, lineType=cv2.LINE_AA, shift=3)
    return m


# ------------------------------------------------------------------ filigrane
POSITIONS = (("bas_droite", _("En bas à droite")), ("bas_gauche", _("En bas à gauche")), ("haut_droite", _("En haut à droite")),
             ("haut_gauche", _("En haut à gauche")), ("centre", _("Au centre")), ("mosaique", _("En mosaïque (toute l'image)")))


def _coller(fond, obj, x, y, opacite):
    H, L = fond.shape[:2]
    h, w = obj.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(L, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    o = obj[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float32)
    a = o[:, :, 3:4] / 255.0 * opacite
    zone = fond[y0:y1, x0:x1, :3].astype(np.float32)
    fond[y0:y1, x0:x1, :3] = (o[:, :, :3] * a + zone * (1 - a)).astype(np.uint8)


def filigrane(img, marque, position="bas_droite", opacite=0.35, taille=0.2, marge=0.03, angle=-30):
    """`marque` (BGRA : un texte rendu ou un logo) posée en filigrane. `taille` : largeur de la marque / largeur de l'image."""
    import cv2
    H, L = img.shape[:2]
    out = img.copy()
    if marque.shape[2] == 3:
        marque = np.dstack([marque, np.full(marque.shape[:2], 255, np.uint8)])
    w = max(8, int(L * float(taille)))
    h = max(4, int(marque.shape[0] * w / marque.shape[1]))
    m = cv2.resize(marque, (w, h), interpolation=cv2.INTER_AREA if w < marque.shape[1] else cv2.INTER_CUBIC)
    op = max(0.02, min(1.0, float(opacite)))
    if position == "mosaique":
        c = (w / 2, h / 2)
        R = cv2.getRotationMatrix2D(c, angle, 1.0)
        cs, sn = abs(R[0, 0]), abs(R[0, 1])
        nw, nh = int(h * sn + w * cs), int(h * cs + w * sn)
        R[0, 2] += nw / 2 - c[0]
        R[1, 2] += nh / 2 - c[1]
        m = cv2.warpAffine(m, R, (nw, nh), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
        px, py = int(nw * 1.4), int(nh * 1.6)
        for j, y in enumerate(range(-nh // 2, H, py)):
            for x in range(-nw // 2 + (px // 2 if j % 2 else 0), L, px):
                _coller(out, m, x, y, op)
        return out
    mg = int(min(H, L) * marge)
    x = {"bas_droite": L - w - mg, "haut_droite": L - w - mg, "bas_gauche": mg, "haut_gauche": mg}.get(position, (L - w) // 2)
    y = {"bas_droite": H - h - mg, "bas_gauche": H - h - mg, "haut_droite": mg, "haut_gauche": mg}.get(position, (H - h) // 2)
    _coller(out, m, x, y, op)
    return out


def marque_texte(texte, couleur="#ffffff", police=""):
    """Le texte du filigrane, rendu avec un contour sombre pour se lire sur tout fond."""
    from .reglages_image import texte_image
    return texte_image(texte, police, 96, couleur, "#000000")


# ------------------------------------------------------------------ exports en plusieurs tailles
TAILLES = (("hd", _("Grande (1920 px de large)"), 1920, None), ("web", _("Web (1200 px)"), 1200, None),
           ("mail", _("Mail (800 px)"), 800, None), ("vignette", _("Vignette (400 px)"), 400, None),
           ("insta", _("Instagram carré (1080 × 1080)"), 1080, 1080), ("story", _("Story vertical (1080 × 1920)"), 1080, 1920),
           ("facebook", _("Couverture Facebook (1640 × 624)"), 1640, 624), ("youtube", _("Miniature YouTube (1280 × 720)"), 1280, 720),
           ("icone", _("Icônes (16 à 256 px, fichier .ico)"), 256, 256))


def _au_format(img, L, H):
    """L'image recadrée au centre puis mise à L × H (formats imposés des réseaux)."""
    from . import reglages_image as RI
    h, w = img.shape[:2]
    boite = RI.boite_format((w, h), L / H)
    return RI.redimensionner(RI.recadrer(img, boite), largeur=L, hauteur=H)


def exporter_tailles(img, dossier, nom, cles, ext=".jpg", fond_icone=True):
    """Une copie par taille choisie dans `dossier` ; jamais plus grande que l'original pour les largeurs libres. Renvoie
    la liste des fichiers écrits."""
    from . import reglages_image as RI
    os.makedirs(dossier, exist_ok=True)
    faits = []
    for k, _lib, L, H in TAILLES:
        if k not in cles:
            continue
        if k == "icone":
            import cv2
            from PIL import Image
            c = _au_format(img, 256, 256)
            pil = Image.fromarray(cv2.cvtColor(c, cv2.COLOR_BGRA2RGBA))
            f = os.path.join(dossier, f"{nom}_icone.ico")
            pil.save(f, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
            faits.append(f)
            continue
        if H is None:
            c = img if img.shape[1] <= L else RI.redimensionner(img, largeur=L)
        else:
            c = _au_format(img, L, H)
        f = os.path.join(dossier, f"{nom}_{k}_{c.shape[1]}x{c.shape[0]}{ext}")
        faits.append(RI.enregistrer(c, f))
    return faits


# ------------------------------------------------------------------ suites d'actions
ETAPES = {"reglages": _("Réglages"), "peau": _("Peau lissée"), "filigrane": _("Filigrane"), "taille": _("Taille"),
          "tourner": _("Rotation"), "retourner": _("Retournement")}


def fichier_actions():
    from .config import dossier_donnees
    return os.path.join(dossier_donnees(), "actions_image.json")


def actions(chemin=None):
    """{nom: [étapes]} ; une étape : {"quoi": ..., ...}."""
    try:
        with open(chemin or fichier_actions(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def garder_action(nom, etapes, chemin=None):
    d = actions(chemin)
    d[nom] = list(etapes)
    ch = chemin or fichier_actions()
    os.makedirs(os.path.dirname(ch) or ".", exist_ok=True)
    with open(ch, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    return ch


def oublier_action(nom, chemin=None):
    d = actions(chemin)
    d.pop(nom, None)
    with open(chemin or fichier_actions(), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)


def resume(etapes):
    """« Réglages → Peau lissée → Taille 1200 px »."""
    out = []
    for e in etapes:
        t = ETAPES.get(e.get("quoi"), e.get("quoi", "?"))
        if e.get("quoi") == "taille":
            t += f" {e.get('largeur')} px"
        if e.get("quoi") == "tourner":
            t += f" {90 * int(e.get('quarts', 1))}°"
        out.append(t)
    return " → ".join(out)


def jouer(img, etapes):
    """Les étapes rejouées dans l'ordre sur `img` ; renvoie la nouvelle image."""
    from . import reglages_image as RI
    from .atelier_image import lire
    for e in etapes:
        q = e.get("quoi")
        if q == "reglages":
            img = RI.appliquer(img, e.get("r") or {})
        elif q == "peau":
            img = lisser_peau(img, None, e.get("force", 0.6), e.get("grain", 1.0))
        elif q == "filigrane":
            if e.get("logo") and os.path.exists(e["logo"]):
                m = lire(e["logo"])
            else:
                m = marque_texte(e.get("texte") or "©", e.get("couleur") or "#ffffff")
            img = filigrane(img, m, e.get("position", "bas_droite"), e.get("opacite", 0.35), e.get("taille", 0.2))
        elif q == "taille":
            if img.shape[1] > int(e.get("largeur") or 0) > 0:
                img = RI.redimensionner(img, largeur=int(e["largeur"]))
        elif q == "tourner":
            img = RI.tourner(img, int(e.get("quarts", 1)))
        elif q == "retourner":
            img = RI.retourner_haut_bas(img)
    return img


def jouer_lots(fichiers, dossier, etapes, ext=".jpg", progression=None, arret=lambda: False):
    """La suite sur une série d'images ; copies dans `dossier` (originaux jamais écrasés). Renvoie (faits, [(fichier, erreur)])."""
    from . import reglages_image as RI
    from .atelier_image import lire
    os.makedirs(dossier, exist_ok=True)
    faits, rates = [], []
    for i, f in enumerate(fichiers):
        if arret():
            break
        try:
            img = jouer(lire(f), etapes)
            base = os.path.splitext(os.path.basename(f))[0]
            sortie, k = os.path.join(dossier, base + ext), 1
            while os.path.exists(sortie):
                k += 1
                sortie = os.path.join(dossier, f"{base} ({k}){ext}")
            faits.append(RI.enregistrer(img, sortie))
        except Exception as e:        # noqa: BLE001 — une image illisible n'arrête pas la série
            rates.append((f, str(e)))
        if progression:
            progression((i + 1) / max(1, len(fichiers)))
    return faits, rates
