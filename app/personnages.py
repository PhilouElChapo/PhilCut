"""1.4.82 : améliorer les personnages (Philippe, 09/12 19h23 : « Les 4 sont à faire » ; 2 et 3 « seulement sur des parties
courtes, des images de départ ou de fin de rush »).

1. Visages plus nets : chaque visage est repéré (YuNet), redressé sur un gabarit, refait net par GFPGAN 1.4, puis recollé
   avec un bord fondu ; la force mélange avec l'original (un visage trop « refait » perd un peu de ressemblance).
2. Retouche beauté : 68 repères du visage (2DFAN4) ; yeux plus lumineux, dents plus blanches, visage un peu affiné, lèvres et
   joues légèrement colorées. Sur une image ou un passage court (les repères sont lissés d'une image à l'autre).
3. Silhouette : la personne (détourage) est un peu affinée autour de son axe ; les jambes s'allongent en étirant le bas du
   corps (le sol en dessous se tasse d'autant). Sur une image ou un passage court.
4. Le personnage mis en valeur : voir plan_ia (effet « Mettre en valeur » sur l'objet suivi).
Tout est calculé sur ce poste, gratuitement. Modèles : « Visages » (YuNet MIT, 2DFAN4 BSD, GFPGAN Apache 2.0), environ 440 Mo.
"""
import os

import numpy as np

from .langue import _

GENRE = "visages"
# gabarit FFHQ des 5 points (œil gauche, œil droit, nez, coin gauche, coin droit de la bouche) pour une image 512 × 512
GABARIT_512 = np.array([[192.98138, 239.94708], [318.90277, 240.1936], [256.63416, 314.01935],
                        [201.26117, 371.41043], [313.08905, 371.15118]], np.float32)
_sessions = {}


# ------------------------------------------------------------------ modèles
def modele(params=None):
    from . import packs_ia as P
    try:
        return P.modele_actif(GENRE, params)
    except Exception:      # noqa: BLE001
        return None


def manque(params=None):
    if modele(params):
        return ""
    return _("Il faut le modèle « Visages » (environ 440 Mo) : Préférences › IA locale.")


def _fichier(role, params=None):
    from . import creatif as CR
    cle = modele(params)
    return CR._fichier(cle, role) if cle else ""


def _session(role, params=None):
    chemin = _fichier(role, params)
    if not chemin:
        raise RuntimeError(manque(params))
    if chemin not in _sessions:
        import onnxruntime as ort
        from . import packs_ia as P
        o = ort.SessionOptions()
        o.intra_op_num_threads = P.coeurs(params)
        fournisseurs = [x for x in ("DmlExecutionProvider", "CUDAExecutionProvider") if x in ort.get_available_providers()]
        _sessions[chemin] = ort.InferenceSession(chemin, o, providers=fournisseurs + ["CPUExecutionProvider"])
    return _sessions[chemin]


# ------------------------------------------------------------------ repérage
def visages(img, params=None, seuil=0.75):
    """[(boîte x, y, w, h), 5 points (gauche → droite de l'image : œil, œil, nez, bouche, bouche), score]."""
    import cv2
    chemin = _fichier("detection", params)
    if not chemin:
        raise RuntimeError(manque(params))
    h, w = img.shape[:2]
    det = cv2.FaceDetectorYN.create(chemin, "", (w, h), seuil, 0.3, 5000)
    det.setInputSize((w, h))
    _ok, res = det.detect(img)
    out = []
    for r in res if res is not None else []:
        k = r[4:14].reshape(5, 2)
        yeux = sorted([k[0], k[1]], key=lambda p: p[0])
        bouche = sorted([k[3], k[4]], key=lambda p: p[0])
        out.append(((float(r[0]), float(r[1]), float(r[2]), float(r[3])), np.array([yeux[0], yeux[1], k[2], bouche[0], bouche[1]],
                                                                                   np.float32), float(r[14])))
    return sorted(out, key=lambda v: -v[0][2] * v[0][3])


def reperes(img, boite, params=None):
    """68 repères (x, y) du visage dans la boîte (2DFAN4)."""
    import cv2
    x, y, w, h = boite
    echelle = 195.0 / max(w, h)
    tx, ty = (256 - (2 * x + w) * echelle) * 0.5, (256 - (2 * y + h) * echelle) * 0.5
    M = np.array([[echelle, 0, tx], [0, echelle, ty]], np.float32)
    crop = cv2.warpAffine(img, M, (256, 256), borderMode=cv2.BORDER_REPLICATE)
    lab = cv2.cvtColor(crop, cv2.COLOR_RGB2Lab)
    if lab[:, :, 0].mean() < 30:                      # visage très sombre : contraste local
        lab[:, :, 0] = cv2.createCLAHE(clipLimit=2).apply(lab[:, :, 0])
    crop = cv2.cvtColor(lab, cv2.COLOR_Lab2RGB)
    s = _session("reperes", params)
    entree = (crop.astype(np.float32) / 255.0).transpose(2, 0, 1)[None]
    sortie = s.run(None, {s.get_inputs()[0].name: entree})[0]
    pts = sortie[0, :, :2] / 64.0 * 256.0
    inv = cv2.invertAffineTransform(M)
    return cv2.transform(pts.reshape(1, -1, 2).astype(np.float32), inv)[0]


# ------------------------------------------------------------------ 1. visages plus nets
def _restaurer_512(visage_bgr, params=None):
    import cv2
    s = _session("restauration", params)
    x = cv2.cvtColor(visage_bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    x = ((x - 0.5) / 0.5).transpose(2, 0, 1)[None]
    y = s.run(None, {s.get_inputs()[0].name: x})[0][0].transpose(1, 2, 0)
    y = np.clip((y + 1) / 2, 0, 1)
    return cv2.cvtColor((y * 255).round().astype(np.uint8), cv2.COLOR_RGB2BGR)


def masque_recollage(taille=512):
    """Masque doux du visage redressé (bords fondus), pour le recoller sans couture."""
    import cv2
    m = np.zeros((taille, taille), np.float32)
    k = taille / 512
    cv2.ellipse(m, (int(256 * k), int(290 * k)), (int(190 * k), int(235 * k)), 0, 0, 360, 1.0, -1)
    return cv2.GaussianBlur(m, (0, 0), 18 * k)


def visages_nets(img, force=0.8, params=None, faces=None):
    """L'image avec chaque visage refait net (GFPGAN), mélangé à l'original selon la force (0..1)."""
    import cv2
    out = img.copy()
    faces = visages(img, params) if faces is None else faces
    h, w = img.shape[:2]
    mk = masque_recollage()
    for _b, pts, _s in faces:
        M, _inl = cv2.estimateAffinePartial2D(pts, GABARIT_512, method=cv2.LMEDS)
        if M is None:
            continue
        aligne = cv2.warpAffine(img, M, (512, 512), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        net = _restaurer_512(aligne, params)
        inv = cv2.invertAffineTransform(M)
        net_img = cv2.warpAffine(net, inv, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        a = cv2.warpAffine(mk, inv, (w, h), flags=cv2.INTER_LINEAR)[..., None] * max(0.0, min(1.0, float(force)))
        out = (net_img.astype(np.float32) * a + out.astype(np.float32) * (1 - a)).astype(np.uint8)
    return out


# ------------------------------------------------------------------ 2. retouche beauté
REGLAGES_BEAUTE = (("yeux", _("Yeux plus lumineux")), ("dents", _("Dents plus blanches")), ("affiner", _("Visage un peu affiné")),
                   ("maquillage", _("Maquillage léger (lèvres, joues)")))


def _poly(shape, pts, flou=0.0):
    import cv2
    m = np.zeros(shape[:2], np.float32)
    cv2.fillPoly(m, [np.round(pts).astype(np.int32)], 1.0)
    return cv2.GaussianBlur(m, (0, 0), flou) if flou > 0 else m


def _deformer(img, depart, arrivee, rayon):
    """Déplacements locaux : chaque point de départ glisse vers son arrivée, l'image autour suit (décroissance gaussienne)."""
    import cv2
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx, dy = np.zeros((h, w), np.float32), np.zeros((h, w), np.float32)
    for (x0, y0), (x1, y1) in zip(depart, arrivee):
        g = np.exp(-((xx - x1) ** 2 + (yy - y1) ** 2) / (2 * rayon * rayon))
        dx += (x0 - x1) * g
        dy += (y0 - y1) * g
    return cv2.remap(img, xx + dx, yy + dy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def beaute(img, pts68, reglages):
    """La retouche beauté d'un visage dont on a les 68 repères. reglages : {yeux, dents, affiner, maquillage} 0..1."""
    import cv2
    out = img.copy()
    p = np.asarray(pts68, np.float32)
    largeur = float(np.linalg.norm(p[16] - p[0])) or 1.0
    r = {k: max(0.0, min(1.0, float(reglages.get(k, 0)))) for k, _l in REGLAGES_BEAUTE}
    if r["affiner"] > 0:                                      # joues et mâchoire vers l'axe du nez (menton gardé)
        centre = p[30]
        idx = list(range(2, 7)) + list(range(10, 15))
        dep = [p[i] for i in idx]
        arr = [p[i] + (centre - p[i]) * np.array([0.10 * r["affiner"], 0.02 * r["affiner"]]) for i in idx]
        out = _deformer(out, dep, arr, largeur * 0.12)
    f = out.astype(np.float32)
    if r["yeux"] > 0:
        m = sum(_poly(out.shape, p[a:b], largeur * 0.012) for a, b in ((36, 42), (42, 48)))
        m = np.clip(cv2.GaussianBlur(cv2.dilate(m, np.ones((3, 3), np.uint8)), (0, 0), largeur * 0.01), 0, 1)[..., None]
        clair = 255.0 * np.power(f / 255.0, 1 / (1 + 0.35 * r["yeux"]))              # plus lumineux…
        clair = np.clip((clair - 128) * (1 + 0.15 * r["yeux"]) + 128, 0, 255)        # …et un peu plus contrasté
        net = cv2.addWeighted(clair, 1 + 0.6 * r["yeux"], cv2.GaussianBlur(clair, (0, 0), 1.5), -0.6 * r["yeux"], 0)
        f = net * m + f * (1 - m)
    if r["dents"] > 0:
        m = _poly(out.shape, p[60:68], largeur * 0.01)
        hsv = cv2.cvtColor(np.clip(f, 0, 255).astype(np.uint8), cv2.COLOR_BGR2HSV).astype(np.float32)
        clairs = (hsv[..., 2] > 90).astype(np.float32)                 # les dents, pas l'intérieur sombre de la bouche
        hsv[..., 1] *= 1 - 0.6 * r["dents"]
        hsv[..., 2] = np.clip(hsv[..., 2] * (1 + 0.15 * r["dents"]), 0, 255)
        blanc = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)
        a = (m * clairs)[..., None]
        f = blanc * a + f * (1 - a)
    if r["maquillage"] > 0:
        levres = np.clip(_poly(out.shape, p[48:60], largeur * 0.01) - _poly(out.shape, p[60:68]), 0, 1)
        teinte = np.array([95, 70, 200], np.float32)                   # rose (BGR)
        a = (levres * 0.30 * r["maquillage"])[..., None]
        f = f * (1 - a) + (f * 0.5 + teinte * 0.5) * a
        joues = np.zeros(out.shape[:2], np.float32)
        for i, j in ((2, 31), (14, 35)):
            c = (p[i] * 0.45 + p[j] * 0.55)
            cv2.circle(joues, (int(c[0]), int(c[1])), max(2, int(largeur * 0.09)), 1.0, -1)
        joues = cv2.GaussianBlur(joues, (0, 0), largeur * 0.06)
        a = (joues * 0.16 * r["maquillage"])[..., None]
        f = f * (1 - a) + np.array([120, 110, 235], np.float32) * a
    return np.clip(f, 0, 255).astype(np.uint8)


def beaute_image(img, reglages, params=None, faces=None, lisseur=None):
    """Tous les visages de l'image retouchés. lisseur(i, pts) lisse les repères d'une image à l'autre (vidéo)."""
    out = img
    for i, (boite, _p5, _s) in enumerate(visages(img, params) if faces is None else faces):
        pts = reperes(img, boite, params)
        if lisseur:
            pts = lisseur(i, pts)
        out = beaute(out, pts, reglages)
    return out


class Lisseur:
    """Repères d'une image à l'autre lissés (pas de tremblement)."""

    def __init__(self, a=0.55):
        self.a, self.mem = a, {}

    def __call__(self, i, pts):
        ancien = self.mem.get(i)
        if ancien is not None and ancien.shape == pts.shape and np.abs(ancien - pts).mean() < 25:
            pts = self.a * pts + (1 - self.a) * ancien
        self.mem[i] = pts
        return pts


# ------------------------------------------------------------------ 3. silhouette
def masque_personne(img):
    from . import segmentation
    return segmentation.masque_image(img)


def silhouette(img, masque, affiner=0.0, jambes=0.0):
    """La personne affinée autour de son axe (0..1 → jusqu'à 12 %), jambes allongées (0..1 → jusqu'à 10 % de leur
    longueur). masque : 0..255 de la personne."""
    import cv2
    h, w = img.shape[:2]
    m = (cv2.resize(masque, (w, h)) > 127).astype(np.uint8)
    if m.sum() < 50:
        return img
    ys, xs = np.nonzero(m)
    haut, bas = int(ys.min()), int(ys.max())
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    mx, my = xx.copy(), yy.copy()
    if affiner > 0:
        k = 1 - 0.12 * max(0.0, min(1.0, affiner))
        g = np.full(h, np.nan, np.float32)
        d = np.full(h, np.nan, np.float32)
        for y in range(haut, bas + 1):
            x = np.nonzero(m[y])[0]
            if len(x):
                g[y], d[y] = x.min(), x.max()
        lignes = np.arange(h)
        ok = ~np.isnan(g)
        g = np.interp(lignes, lignes[ok], g[ok])
        d = np.interp(lignes, lignes[ok], d[ok])
        noyau = np.exp(-0.5 * (np.arange(-45, 46) / 15.0) ** 2)
        noyau /= noyau.sum()
        g = np.convolve(np.pad(g, 45, mode="edge"), noyau, "valid")
        d = np.convolve(np.pad(d, 45, mode="edge"), noyau, "valid")
        c, demi = (g + d) / 2, np.maximum(4, (d - g) / 2)
        e = (xx - c[:, None]) / demi[:, None]                     # -1..1 sur la personne
        # dedans : rapproché de l'axe ; au-delà du bord, l'effet s'éteint sur une demi-largeur
        poids = np.clip(1.6 - np.abs(e) * 0.6, 0, 1)
        poids[(yy < haut - 10) | (yy > bas + 10)] = 0
        poids = cv2.GaussianBlur(poids, (0, 0), 6)
        mx = c[:, None] + (xx - c[:, None]) * (1 / k * poids + (1 - poids))
    if jambes > 0:
        hanches = haut + 0.52 * (bas - haut)
        pieds = float(bas)
        etire = 0.10 * max(0.0, min(1.0, jambes)) * (pieds - hanches)
        reste = h - 1 - pieds
        etire = min(etire, max(0.0, reste * 0.8))                  # le sol sous les pieds absorbe l'allongement
        if etire > 1:
            y_src = yy.copy()
            zone = (yy > hanches) & (yy <= pieds + etire)
            y_src[zone] = hanches + (yy[zone] - hanches) * (pieds - hanches) / (pieds - hanches + etire)
            sol = yy > pieds + etire
            y_src[sol] = pieds + (yy[sol] - pieds - etire) * reste / max(1.0, reste - etire)
            my = y_src
    return cv2.remap(img, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


# ------------------------------------------------------------------ passages (image par image)
def traiter(images, sortie, mode, reglages, params=None, progression=None, arret=lambda: False):
    """Toutes les images d'un passage : mode « nets », « beaute » ou « silhouette »."""
    import cv2
    os.makedirs(sortie, exist_ok=True)
    noms = sorted(x for x in os.listdir(images) if x.lower().endswith((".jpg", ".png")))
    lisseur = Lisseur()
    for i, nom in enumerate(noms):
        if arret():
            raise InterruptedError()
        img = cv2.imread(os.path.join(images, nom))
        if mode == "nets":
            out = visages_nets(img, reglages.get("force", 0.8), params)
        elif mode == "beaute":
            out = beaute_image(img, reglages, params, lisseur=lisseur)
        else:
            out = silhouette(img, masque_personne(img), reglages.get("affiner", 0), reglages.get("jambes", 0))
        cv2.imwrite(os.path.join(sortie, nom), out, [cv2.IMWRITE_JPEG_QUALITY, 95])
        progression and progression(0.95 * (i + 1) / len(noms), _("Image {i} / {n}", i=i + 1, n=len(noms)))
    return len(noms)
