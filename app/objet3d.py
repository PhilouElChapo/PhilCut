"""1.4.82 : un objet d'une image devient un vrai objet 3D qu'on fait tourner (Philippe, 09/12 : « dans Photoshop on avait un
canapé qu'on positionnait en le tournant n'importe où ; de simple jpg il est devenu un objet 3D », choix C : cloud et local).

- Fabrication de l'objet 3D (fichier GLB) à partir de l'image de l'objet : par l'IA cloud (fal.ai, votre clef, prix affiché
  et demandé) : TRELLIS (le moins cher) ou Hunyuan 3D (plus fin) ; sur ce poste plus tard (TripoSR, après un essai réel).
- Rendu sur ce poste, sans carte 3D : le maillage est dessiné avec ses textures (1.4.181 ; avant, des points colorés, encore
  utilisés pour TripoSR) ; un éclairage doux suit l'angle. Le rendu remplace l'objet dans l'image, avec sa transparence.
- Finition (1.4.181, atelier_image.finir_angle) : ce rendu donne la pose, l'image d'origine donne l'aspect, l'IA cloud refait
  l'objet net (la même méthode que « Rotate Object » de Photoshop : 3D légère pour tourner, puis image nette).
"""
import json
import os
import struct

import numpy as np

from .langue import _
from . import registre_ia as REG

MODELES = {
    "trellis": {"nom": "TRELLIS (fal.ai)", "point": REG.modele("objet3d_trellis"), "image": "image_url", "prix": 0.02,
                "extra": {"texture_size": 2048, "mesh_simplify": 0.95}},        # 1.4.181 : 2048 au lieu de 1024, même prix
    # 1.4.181 (Philippe, 22/12 : « l'image n'est pas conforme, comme si on était en basse définition ») : le plus net
    "trellis2": {"nom": _("TRELLIS 2 (fal.ai, textures 4K, le plus net)"), "point": REG.modele("objet3d_trellis2"),
                 "image": "image_url", "prix": 0.35,
                 "extra": {"resolution": 1536, "texture_size": 4096, "decimation_target": 150000}},
    "hunyuan": {"nom": "Hunyuan 3D rapide (fal.ai, plus fin)", "point": REG.modele("objet3d_hunyuan"),
                "image": "input_image_url", "prix": 0.225, "extra": {}},
}


def prix(modele):
    return MODELES.get(modele, MODELES["trellis"])["prix"]


# ------------------------------------------------------------------ fabrication (cloud)
def _url_glb(r):
    """La première adresse de fichier .glb dans la réponse (les modèles ne la rangent pas tous au même endroit)."""
    if isinstance(r, dict):
        for k in ("model_glb", "model_mesh", "glb", "textured_mesh"):
            v = r.get(k)
            if isinstance(v, dict) and v.get("url"):
                return v["url"]
        for v in r.values():
            u = _url_glb(v)
            if u:
                return u
    elif isinstance(r, list):
        for v in r:
            u = _url_glb(v)
            if u:
                return u
    elif isinstance(r, str) and r.startswith("http") and ".glb" in r.lower():
        return r
    return None


def preparer_image(bgra):
    """L'objet sur fond blanc, recadré, carré (ce que les modèles 3D attendent)."""
    import cv2
    if bgra.shape[2] == 4:
        a = bgra[:, :, 3:4].astype(np.float32) / 255.0
        rgb = (bgra[:, :, :3].astype(np.float32) * a + 255 * (1 - a)).astype(np.uint8)
        ys, xs = np.nonzero(bgra[:, :, 3] > 10)
        if len(ys):
            rgb = rgb[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    else:
        rgb = bgra[:, :, :3]
    h, w = rgb.shape[:2]
    c = int(max(h, w) * 1.1)
    out = np.full((c, c, 3), 255, np.uint8)
    out[(c - h) // 2:(c - h) // 2 + h, (c - w) // 2:(c - w) // 2 + w] = rgb
    return cv2.resize(out, (1024, 1024), interpolation=cv2.INTER_AREA) if c > 1024 else out


def fabriquer_cloud(params, bgra, sortie_glb, modele="trellis", progression=None, arret=lambda: False):
    """L'objet 3D (GLB) fabriqué par fal.ai ; renvoie le chemin du GLB."""
    import base64
    import cv2
    from . import generateurs_video as V
    m = MODELES.get(modele, MODELES["trellis"])
    cle = V.clef(params, "fal")
    if not cle:
        raise RuntimeError(_("Il faut une clef fal.ai : Préférences › IA › Connecter une IA."))
    ok, png = cv2.imencode(".png", preparer_image(bgra))
    corps = {m["image"]: "data:image/png;base64," + base64.b64encode(png.tobytes()).decode()}
    corps.update(m["extra"])
    progression and progression(0.05, _("Envoi de l'objet à {m}…", m=m["nom"]))
    r = V.demande_fal(cle, m["point"], corps, progression, arret, attente=600.0)
    url = _url_glb(r)
    if not url:
        raise RuntimeError(_("Le modèle 3D n'a renvoyé aucun objet : {r}", r=str(r)[:200]))
    V.telecharger(url, sortie_glb)
    progression and progression(1.0, _("Objet 3D reçu."))
    return sortie_glb


# ------------------------------------------------------------------ lecture d'un GLB (glTF binaire)
_TYPES = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
_NB = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def _lire_glb(chemin):
    with open(chemin, "rb") as f:
        o = f.read()
    if o[:4] != b"glTF":
        raise ValueError(_("Ce fichier n'est pas un objet 3D GLB."))
    pos, js, binaire = 12, None, b""
    while pos < len(o):
        n, genre = struct.unpack_from("<I4s", o, pos)
        bloc = o[pos + 8:pos + 8 + n]
        if genre == b"JSON":
            js = json.loads(bloc.decode("utf-8"))
        elif genre.startswith(b"BIN"):
            binaire = bloc
        pos += 8 + n
    return js, binaire


def _accesseur(js, binaire, i):
    a = js["accessors"][i]
    bv = js["bufferViews"][a["bufferView"]]
    t = np.dtype(_TYPES[a["componentType"]])
    nb = _NB[a["type"]]
    debut = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    pas = bv.get("byteStride") or t.itemsize * nb
    if pas == t.itemsize * nb:
        x = np.frombuffer(binaire, t, a["count"] * nb, debut).reshape(a["count"], nb)
    else:
        lignes = np.frombuffer(binaire, np.uint8, a["count"] * pas, debut).reshape(a["count"], pas)
        x = lignes[:, :t.itemsize * nb].copy().view(t).reshape(a["count"], nb)
    x = x.astype(np.float32)
    if a.get("normalized"):
        x /= float(np.iinfo(t).max)
    return x


def _matrice(noeud):
    if "matrix" in noeud:
        return np.array(noeud["matrix"], np.float32).reshape(4, 4).T
    M = np.eye(4, dtype=np.float32)
    if "scale" in noeud:
        M = M @ np.diag(list(noeud["scale"]) + [1]).astype(np.float32)
    if "rotation" in noeud:
        x, y, z, w = noeud["rotation"]
        R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                      [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                      [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]], np.float32)
        Mr = np.eye(4, dtype=np.float32)
        Mr[:3, :3] = R
        M = Mr @ M
    if "translation" in noeud:
        Mt = np.eye(4, dtype=np.float32)
        Mt[:3, 3] = noeud["translation"]
        M = Mt @ M
    return M


def _texture(js, binaire, materiau):
    import cv2
    pbr = (materiau or {}).get("pbrMetallicRoughness", {})
    fac = np.array(pbr.get("baseColorFactor", [1, 1, 1, 1])[:3], np.float32)
    tex = pbr.get("baseColorTexture")
    if tex is None:
        return None, fac
    try:
        t = js["textures"][tex["index"]]
        src = t.get("source")                              # 1.4.181 : TRELLIS 2 range ses textures en WebP (extension glTF)
        for ext in ("EXT_texture_webp", "KHR_texture_basisu"):
            src = src if src is not None else (t.get("extensions") or {}).get(ext, {}).get("source")
        bv = js["bufferViews"][js["images"][src]["bufferView"]]
        o = binaire[bv.get("byteOffset", 0):bv.get("byteOffset", 0) + bv["byteLength"]]
        img = cv2.imdecode(np.frombuffer(o, np.uint8), cv2.IMREAD_COLOR)
        return img, fac
    except (KeyError, IndexError, TypeError):
        return None, fac


class Objet3D:
    """Un objet 3D prêt à être tourné et rendu : un maillage avec ses textures (GLB), ou, sans maillage (TripoSR sur ce poste,
    tête de repère), des points colorés (position, couleur BGR, normale)."""

    def __init__(self, points, couleurs, normales, mailles=None):
        c = (points.max(0) + points.min(0)) / 2
        r = float(np.linalg.norm(points - c, axis=1).max()) or 1.0
        self.p = (points - c) / r                         # centré, dans la sphère unité
        self.c, self.n = couleurs, normales
        self.mailles = [dict(m, P=((m["P"] - c) / r).astype(np.float32)) for m in mailles or []]

    @classmethod
    def depuis_glb(cls, chemin, n_points=0, graine=1):
        """1.4.181 (Philippe, 22/12 : « textures mal plaquées… donc à corriger ») : le maillage et ses textures sont gardés tels
        quels et dessinés triangle par triangle ; avant, l'objet était semé de points colorés, d'où l'aspect flou.
        (n_points, graine : gardés pour les anciens appels, sans effet.)"""
        js, binaire = _lire_glb(chemin)
        mailles = []

        def visiter(i, M):                                # chaque maillage avec la matrice de son nœud (et de ses parents)
            noeud = js["nodes"][i]
            M2 = M @ _matrice(noeud)
            if "mesh" in noeud:
                for prim in js["meshes"][noeud["mesh"]]["primitives"]:
                    if prim.get("mode", 4) != 4:
                        continue
                    att = prim["attributes"]
                    P = _accesseur(js, binaire, att["POSITION"])
                    P = (np.c_[P, np.ones(len(P), np.float32)] @ M2.T)[:, :3].astype(np.float32)
                    idx = (_accesseur(js, binaire, prim["indices"]).astype(np.int64).ravel() if "indices" in prim
                           else np.arange(len(P)))
                    idx = idx[:len(idx) // 3 * 3].reshape(-1, 3)
                    if not len(idx):
                        continue
                    uv = _accesseur(js, binaire, att["TEXCOORD_0"]).astype(np.float32) if "TEXCOORD_0" in att else None
                    vc = _accesseur(js, binaire, att["COLOR_0"])[:, :3].astype(np.float32) if "COLOR_0" in att else None
                    mat = js.get("materials", [{}])[prim["material"]] if "material" in prim and js.get("materials") else {}
                    tex, fac = _texture(js, binaire, mat)
                    if "NORMAL" in att:
                        N = _accesseur(js, binaire, att["NORMAL"]).astype(np.float32) @ np.linalg.pinv(M2[:3, :3])
                    else:
                        N = normales_sommets(P, idx)
                    N = N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-9)
                    mailles.append({"P": P, "idx": idx, "uv": uv, "vc": vc, "tex": tex, "fac": fac, "N": N.astype(np.float32)})
            for e in noeud.get("children", []):
                visiter(e, M2)
        scene = js.get("scenes", [{"nodes": list(range(len(js.get("nodes", []))))}])[js.get("scene", 0)]
        for i in scene.get("nodes", []):
            visiter(i, np.eye(4, dtype=np.float32))
        if not mailles:
            raise ValueError(_("L'objet 3D est vide."))
        P = np.concatenate([m["P"] for m in mailles])
        return cls(P, np.full((len(P), 3), 200, np.uint8), np.concatenate([m["N"] for m in mailles]), mailles)


def normales_sommets(P, idx):
    """Normale de chaque sommet : la moyenne de celles de ses triangles (les plus grands comptent plus). Deux sommets au même
    endroit (couture de la texture) reçoivent la même normale : pas de trait de lumière le long des coutures."""
    a, b, c = P[idx[:, 0]], P[idx[:, 1]], P[idx[:, 2]]
    fn = np.cross(b - a, c - a)
    ech = float(np.ptp(P, axis=0).max()) or 1.0
    cle = np.round((P - P.min(0)) / ech * 1e5).astype(np.int64)
    cle = (cle[:, 0] * 200003 + cle[:, 1]) * 200003 + cle[:, 2]          # un nombre par endroit, sans confusion possible
    _u, groupe = np.unique(cle, return_inverse=True)
    groupe = groupe.ravel()
    g = groupe[idx].ravel()
    N = np.stack([np.bincount(g, np.repeat(fn[:, k], 3), minlength=int(groupe.max()) + 1) for k in range(3)], 1)[groupe]
    # une arête vive (cube, table) : le sommet partagé garde la normale de sa propre face quand elle s'écarte beaucoup
    propre = np.stack([np.bincount(idx.ravel(), np.repeat(fn[:, k], 3), minlength=len(P)) for k in range(3)], 1)
    n1 = N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-9)
    n2 = propre / (np.linalg.norm(propre, axis=1, keepdims=True) + 1e-9)
    return np.where(((n1 * n2).sum(1) < 0.8)[:, None], n2, n1).astype(np.float32)


# ------------------------------------------------------------------ 1.4.108 : la tête de repère (angle d'une personne)
def _bgr(h):
    h = h.lstrip("#")
    return [int(h[4:6], 16), int(h[2:4], 16), int(h[0:2], 16)]


def tete_repere(n=160000, graine=3):
    """1.4.108 (Philippe, 11/12 : la 3D sur une personne déçoit ; « une pseudo boule pour montrer comment on veut orienter, et le
    faire générer par Gemini ») : une tête stylisée (visage, nez, yeux, oreilles, cheveux derrière, cou), qu'on tourne à la
    souris ; son rendu montre à l'IA l'angle voulu. Face vers +z (vers la caméra), haut vers +y."""
    rng = np.random.default_rng(graine)
    pts, cols, nors = [], [], []

    def ellipsoide(c, r, couleur, k, garder=None):
        v = rng.normal(size=(k, 3)).astype(np.float32)
        v /= np.linalg.norm(v, axis=1, keepdims=True)
        p = v * np.array(r, np.float32) + np.array(c, np.float32)
        nn = v / np.array(r, np.float32)
        nn /= np.linalg.norm(nn, axis=1, keepdims=True)
        if garder is not None:
            m = garder(p, v)
            p, nn = p[m], nn[m]
        pts.append(p)
        nors.append(nn)
        cols.append(np.tile(np.array(couleur, np.float32)[None], (len(p), 1)))
        return p

    peau, cheveux = _bgr("#f0c39d"), _bgr("#5a3a24")
    # visage (avant) et cheveux (dessus et arrière) : la même boule, deux couleurs
    ellipsoide((0, 0, 0), (0.72, 0.95, 0.82), peau, n // 2, lambda p, v: ~((p[:, 1] > 0.42) | (p[:, 2] < -0.05)))
    ellipsoide((0, 0.02, -0.02), (0.75, 0.98, 0.85), cheveux, n // 3, lambda p, v: (p[:, 1] > 0.42) | (p[:, 2] < -0.05))
    # nez : un cône vers l'avant
    k = n // 14
    t = rng.random(k).astype(np.float32)
    ang = rng.random(k).astype(np.float32) * 2 * np.pi
    rr = 0.26 * (1 - t) ** 0.9
    p = np.stack([rr * np.cos(ang), -0.06 + rr * np.sin(ang) - 0.1 * t, 0.5 + 0.52 * t], 1)
    nn = np.stack([np.cos(ang), np.sin(ang), np.full(k, 0.4, np.float32)], 1)
    pts.append(p)
    nors.append(nn / np.linalg.norm(nn, axis=1, keepdims=True))
    cols.append(np.tile(np.array(_bgr("#e0a57f"), np.float32)[None], (k, 1)))
    # yeux : blanc, pupille sombre devant
    for sx in (-1, 1):
        ellipsoide((sx * 0.27, 0.2, 0.66), (0.13, 0.09, 0.08), _bgr("#ffffff"), n // 30)
        ellipsoide((sx * 0.27, 0.2, 0.73), (0.055, 0.055, 0.03), _bgr("#1c2a44"), n // 60)
        ellipsoide((sx * 0.27, 0.36, 0.7), (0.15, 0.03, 0.04), cheveux, n // 80)       # sourcils
        ellipsoide((sx * 0.73, 0.05, 0.0), (0.07, 0.2, 0.13), _bgr("#e8b48f"), n // 40)  # oreilles
    ellipsoide((0, -0.46, 0.66), (0.2, 0.05, 0.06), _bgr("#c0504a"), n // 50)           # bouche
    # cou
    k = n // 10
    ang = rng.random(k).astype(np.float32) * 2 * np.pi
    h = rng.random(k).astype(np.float32)
    p = np.stack([0.32 * np.cos(ang), -0.85 - 0.5 * h, -0.05 + 0.32 * np.sin(ang)], 1)
    pts.append(p)
    nors.append(np.stack([np.cos(ang), np.zeros(k, np.float32), np.sin(ang)], 1))
    cols.append(np.tile(np.array(peau, np.float32)[None], (k, 1)))
    return Objet3D(np.concatenate(pts).astype(np.float32), np.clip(np.concatenate(cols), 0, 255).astype(np.uint8),
                   np.concatenate(nors).astype(np.float32))


def orientation_en_mots(lacet, tangage, roulis=0.0):
    """L'angle de la tête dit en anglais pour l'IA, sans ambiguïté gauche / droite : vers où le nez pointe DANS L'IMAGE."""
    R = rotation(lacet, tangage, roulis)
    nez = R @ np.array([0, 0, 1], np.float32)
    lat = float(np.degrees(np.arctan2(abs(nez[0]), nez[2])))
    cote = "the left side of the image" if nez[0] < 0 else "the right side of the image"
    if nez[2] < -0.5:
        vue = "seen from behind (back of the head towards the camera)"
    elif lat < 12:
        vue = "facing the camera"
    elif lat < 60:
        vue = f"turned three-quarters, the nose pointing towards {cote}"
    else:
        vue = f"in profile, the nose pointing towards {cote}"
    haut = float(np.degrees(np.arcsin(np.clip(nez[1], -1, 1))))
    if haut > 12:
        vue += ", looking up"
    elif haut < -12:
        vue += ", looking down"
    return f"{vue} (about {abs(lat):.0f}° sideways, {haut:+.0f}° up/down)"


def rotation(lacet, tangage, roulis):
    """Matrice de rotation : lacet (autour de la verticale), tangage, roulis ; degrés."""
    a, b, c = np.radians([lacet, tangage, roulis])
    Ry = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]], np.float32)
    Rx = np.array([[1, 0, 0], [0, np.cos(b), -np.sin(b)], [0, np.sin(b), np.cos(b)]], np.float32)
    Rz = np.array([[np.cos(c), -np.sin(c), 0], [np.sin(c), np.cos(c), 0], [0, 0, 1]], np.float32)
    return Rz @ Rx @ Ry


def rendre(obj, lacet=0.0, tangage=0.0, roulis=0.0, taille=512, lumiere=0.35, perspective=0.25, fin=True):
    """L'objet vu sous cet angle : image BGRA carrée (taille × taille), fond transparent. lumiere : 0 = couleurs seules."""
    import cv2
    if getattr(obj, "mailles", None):
        return _rendre_mailles(obj, lacet, tangage, roulis, taille, lumiere, perspective, fin)
    R = rotation(lacet, tangage, roulis)
    p = obj.p @ R.T
    n = obj.n @ R.T
    # glTF : y vers le haut, la caméra regarde vers -z ; écran : y vers le bas
    z = p[:, 2]
    f = 1.0 / (1.0 + perspective * (-z)) if perspective else np.ones_like(z)
    marge = 0.92
    x = (p[:, 0] * f * marge * 0.5 + 0.5) * (taille - 1)
    y = (-p[:, 1] * f * marge * 0.5 + 0.5) * (taille - 1)
    col = obj.c.astype(np.float32)
    if lumiere > 0:
        dl = np.array([-0.35, 0.55, 0.75], np.float32)
        dl /= np.linalg.norm(dl)
        lamb = np.abs(n @ dl)                         # faces des deux côtés (normales parfois inversées)
        col = col * ((1 - lumiere) + lumiere * 1.25 * lamb)[:, None]
    ordre = np.argsort(z)                            # du plus loin au plus proche : le proche écrit en dernier
    xi, yi = np.round(x[ordre]).astype(np.int32), np.round(y[ordre]).astype(np.int32)
    c = np.clip(col[ordre], 0, 255).astype(np.uint8)
    img = np.zeros((taille, taille, 4), np.uint8)
    zz = z[ordre]
    xi, yi = np.clip(xi, 0, taille - 1), np.clip(yi, 0, taille - 1)
    # profondeur visible : la surface la plus proche, élargie de quelques pixels (elle cache ce qui est derrière, même entre
    # deux points semés), puis seuls les points de cette surface sont dessinés
    prof = np.full((taille, taille), -9.0, np.float32)
    np.maximum.at(prof, (yi, xi), zz)
    rayon = max(3, int(round(taille / 170)))
    prof = cv2.dilate(prof, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * rayon + 1,) * 2))
    garde = zz >= prof[yi, xi] - 0.04
    xi, yi, zz, c = xi[garde], yi[garde], zz[garde], c[garde]
    for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):   # points de 2 × 2 pixels : pas de trou
        xx, yy = np.clip(xi + dx, 0, taille - 1), np.clip(yi + dy, 0, taille - 1)
        img[yy, xx, :3] = c
        img[yy, xx, 3] = 255
    a = img[:, :, 3]
    trous = cv2.morphologyEx(a, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    if (trous > a).any():                             # petits trous : bouchés par la couleur voisine
        fl = cv2.dilate(img[:, :, :3], np.ones((3, 3), np.uint8))
        img[:, :, :3] = np.where((trous > a)[..., None], fl, img[:, :, :3])
        img[:, :, 3] = trous
    img[:, :, 3] = cv2.GaussianBlur(img[:, :, 3], (3, 3), 0.7)
    return img


def _tramer(X, Y, W, idx, T, lot=3_000_000):
    """Trace des triangles (tampon de profondeur, sans carte 3D) : pour chaque pixel, le triangle le plus proche et la place du
    pixel dedans. X, Y : écran ; W : proximité (1 / distance), linéaire à l'écran. Renvoie (triangle ou -1, b0, b1)."""
    x, y, w = X[idx], Y[idx], W[idx]
    x0 = np.clip(np.ceil(x.min(1) - 0.5), 0, T).astype(np.int64)
    x1 = np.clip(np.floor(x.max(1) - 0.5) + 1, 0, T).astype(np.int64)
    y0 = np.clip(np.ceil(y.min(1) - 0.5), 0, T).astype(np.int64)
    y1 = np.clip(np.floor(y.max(1) - 0.5) + 1, 0, T).astype(np.int64)
    aire = (x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (x[:, 2] - x[:, 0]) * (y[:, 1] - y[:, 0])
    nb = np.maximum(0, x1 - x0) * np.maximum(0, y1 - y0)
    vus = np.nonzero((nb > 0) & (np.abs(aire) > 1e-9))[0]
    prof = np.full(T * T, -np.inf, np.float32)
    tri = np.full(T * T, -1, np.int64)
    B0, B1 = np.zeros(T * T, np.float32), np.zeros(T * T, np.float32)
    cumul = np.cumsum(nb[vus])
    debut = 0
    while debut < len(vus):
        base = cumul[debut - 1] if debut else 0
        fin_ = max(debut + 1, int(np.searchsorted(cumul, base + lot, side="right")))
        t = vus[debut:fin_]
        debut = fin_
        n = nb[t]
        q = np.repeat(t, n)
        rang = np.arange(len(q)) - np.repeat(np.cumsum(n) - n, n)
        lx = (x1 - x0)[q]
        px, py = x0[q] + rang % lx, y0[q] + rang // lx
        fx, fy = px + 0.5, py + 0.5
        inv = 1.0 / aire[q]
        b1 = ((fx - x[q, 0]) * (y[q, 2] - y[q, 0]) - (x[q, 2] - x[q, 0]) * (fy - y[q, 0])) * inv
        b2 = ((x[q, 1] - x[q, 0]) * (fy - y[q, 0]) - (fx - x[q, 0]) * (y[q, 1] - y[q, 0])) * inv
        b0 = 1.0 - b1 - b2
        d = (b0 * w[q, 0] + b1 * w[q, 1] + b2 * w[q, 2]).astype(np.float32)
        ou = py * T + px
        ok = np.nonzero((b0 >= -1e-5) & (b1 >= -1e-5) & (b2 >= -1e-5) & (d > prof[ou]))[0]
        ok = ok[np.argsort(d[ok], kind="stable")]          # le plus proche écrit en dernier
        o = ou[ok]
        prof[o], tri[o], B0[o], B1[o] = d[ok], q[ok], b0[ok], b1[ok]
    return tri, B0, B1


def _texture_reduite(m, taille):
    """La texture à une finesse adaptée à la taille du rendu (sinon une 4K vue en petit scintille) ; gardée en mémoire."""
    import cv2
    t = m["tex"]
    cache = m.setdefault("_mips", {})
    n = 0
    while max(t.shape[:2]) >> (n + 1) >= taille * 1.5:
        n += 1
    if n not in cache:
        cache[n] = t if not n else cv2.resize(t, (max(1, t.shape[1] >> n), max(1, t.shape[0] >> n)), interpolation=cv2.INTER_AREA)
    return cache[n]


def _rendre_mailles(obj, lacet, tangage, roulis, taille, lumiere, perspective, fin):
    """Le maillage dessiné avec ses vraies textures ; fin : deux fois plus grand puis réduit (bords et détails lisses)."""
    import cv2
    ech = 2 if fin and taille <= 1400 else 1
    T = int(taille) * ech
    R = rotation(lacet, tangage, roulis).astype(np.float32)
    Xs, Ys, Ws, Ns, ids, debuts, total = [], [], [], [], [], [], 0
    for m in obj.mailles:
        p = m["P"] @ R.T
        f = 1.0 / (1.0 - perspective * p[:, 2]) if perspective else np.ones(len(p), np.float32)
        Xs.append((p[:, 0] * f * 0.46 + 0.5) * T)
        Ys.append((-p[:, 1] * f * 0.46 + 0.5) * T)
        Ws.append(f if perspective else p[:, 2] + 10.0)
        Ns.append(m["N"] @ R.T)
        ids.append(m["idx"] + total)
        debuts.append(total)
        total += len(p)
    X, Y, W, N, idx = np.concatenate(Xs), np.concatenate(Ys), np.concatenate(Ws), np.concatenate(Ns), np.concatenate(ids)
    tri, B0, B1 = _tramer(X, Y, W, idx, T)
    plein = np.nonzero(tri >= 0)[0]
    img = np.zeros((T * T, 4), np.float32)
    if len(plein):
        t = idx[tri[plein]]
        b = np.stack([B0[plein], B1[plein], 1.0 - B0[plein] - B1[plein]], 1)
        if perspective:                                    # la texture suit la perspective (pas de cassure entre triangles)
            b = b * W[t]
            b /= b.sum(1, keepdims=True)
        col = np.empty((len(plein), 3), np.float32)
        bornes = np.append(np.cumsum([0] + [len(m["idx"]) for m in obj.mailles]), len(idx) + 1)
        for k, m in enumerate(obj.mailles):
            ici = np.nonzero((tri[plein] >= bornes[k]) & (tri[plein] < bornes[k + 1]))[0]
            if not len(ici):
                continue
            tl, bl = t[ici] - debuts[k], b[ici]
            fac = np.asarray(m["fac"], np.float32)[::-1]
            if m["tex"] is not None and m["uv"] is not None:
                tx = _texture_reduite(m, T)
                th, tw = tx.shape[:2]
                u = (m["uv"][tl] * bl[:, :, None]).sum(1)
                mx = ((u[:, 0] % 1.0) * tw - 0.5).astype(np.float32)
                my = ((u[:, 1] % 1.0) * th - 0.5).astype(np.float32)
                # remap veut des cartes de moins de 32 767 de côté : les pixels sont rangés en rectangle
                L = 4096
                H = -(-len(mx) // L)
                cx, cy = np.zeros(H * L, np.float32), np.zeros(H * L, np.float32)
                cx[:len(mx)], cy[:len(my)] = mx, my
                c = cv2.remap(tx, cx.reshape(H, L), cy.reshape(H, L), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                c = c.reshape(-1, 3)[:len(mx)].astype(np.float32) * fac
            elif m["vc"] is not None:
                c = (m["vc"][tl] * bl[:, :, None]).sum(1)[:, ::-1] * 255.0
            else:
                c = np.tile(fac * 200.0, (len(ici), 1))
            col[ici] = c
        if lumiere > 0:
            dl = np.array([-0.35, 0.55, 0.75], np.float32)
            dl /= np.linalg.norm(dl)
            n = (N[t] * b[:, :, None]).sum(1)
            n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
            col *= ((1 - lumiere) + lumiere * 1.25 * np.abs(n @ dl))[:, None]     # normales parfois inversées
        img[plein, :3] = np.clip(col, 0, 255)
        img[plein, 3] = 255.0
    img = img.reshape(T, T, 4)
    if ech > 1:                                            # réduit sans liseré sombre (couleurs pesées par l'opacité)
        img = cv2.resize(img, (int(taille), int(taille)), interpolation=cv2.INTER_AREA)
        img[:, :, :3] /= np.maximum(img[:, :, 3:4] / 255.0, 1e-3)
    return np.clip(img + 0.5, 0, 255).astype(np.uint8)


def recadrer_bgra(img):
    """Le rendu recadré sur l'objet (sans les bords vides)."""
    ys, xs = np.nonzero(img[:, :, 3] > 8)
    if not len(ys):
        return img
    return img[max(0, ys.min() - 2):ys.max() + 3, max(0, xs.min() - 2):xs.max() + 3]


# ------------------------------------------------------------------ sur ce poste : TripoSR (1.4.82, choix C « les deux »)
GENRE_LOCAL = "objet3d"
RAYON_TRIPOSR = 0.87          # la zone de l'objet dans le champ de TripoSR
SEUIL_TRIPOSR = 25.0          # densité de la surface (le seuil du maillage de TripoSR)
_sessions = {}


def modele_local(params=None):
    from . import packs_ia as P
    try:
        return P.modele_actif(GENRE_LOCAL, params)
    except Exception:      # noqa: BLE001
        return None


def manque_local(params=None):
    if modele_local(params):
        return ""
    return _("Il faut le modèle « Objet 3D » (TripoSR, environ 440 Mo) : Préférences › IA locale.")


def _session_locale(role, params=None):
    from . import creatif as CR
    cle = modele_local(params)
    chemin = CR._fichier(cle, role) if cle else ""
    if not chemin:
        raise RuntimeError(manque_local(params))
    if chemin not in _sessions:
        import onnxruntime as ort
        from . import packs_ia as P
        o = ort.SessionOptions()
        o.intra_op_num_threads = P.coeurs(params)
        fournisseurs = [x for x in ("DmlExecutionProvider", "CUDAExecutionProvider") if x in ort.get_available_providers()]
        _sessions[chemin] = ort.InferenceSession(chemin, o, providers=fournisseurs + ["CPUExecutionProvider"])
    return _sessions[chemin]


def image_triposr(bgra):
    """L'objet sur fond gris moyen, recadré pour occuper 85 % d'un carré 512 × 512 : tenseur RGB [1, 3, 512, 512] dans [0, 1]."""
    import cv2
    if bgra.shape[2] == 4:
        a = bgra[:, :, 3:4].astype(np.float32) / 255.0
        rgb = bgra[:, :, :3].astype(np.float32) * a + 127.5 * (1 - a)
        ys, xs = np.nonzero(bgra[:, :, 3] > 10)
        if len(ys):
            rgb = rgb[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    else:
        rgb = bgra[:, :, :3].astype(np.float32)
    h, w = rgb.shape[:2]
    c = max(1, int(round(max(h, w) / 0.85)))
    out = np.full((c, c, 3), 127.5, np.float32)
    out[(c - h) // 2:(c - h) // 2 + h, (c - w) // 2:(c - w) // 2 + w] = rgb
    out = cv2.resize(out, (512, 512), interpolation=cv2.INTER_AREA)
    return np.ascontiguousarray(out[:, :, ::-1].transpose(2, 0, 1)[None] / 255.0, dtype=np.float32)


def _champ(dec, codes, pts, lot=262144):
    """Densité et couleur (RGB 0-1) du champ de TripoSR aux points demandés, par lots (sinon la mémoire déborde)."""
    entrees = dec.get_inputs()
    n_codes = next(i.name for i in entrees if len(i.shape) == 5)
    n_pts = next(i.name for i in entrees if i.name != n_codes)
    sorties = [o.name for o in dec.get_outputs()]
    i_den = next((k for k, s in enumerate(sorties) if "dens" in s.lower()), 0)
    i_col = next((k for k, s in enumerate(sorties) if "col" in s.lower() or "rgb" in s.lower()), 1)
    dens, cols = [], []
    for k in range(0, len(pts), lot):
        r = dec.run(None, {n_codes: codes, n_pts: np.ascontiguousarray(pts[k:k + lot][None], np.float32)})
        dens.append(np.asarray(r[i_den]).reshape(-1))
        cols.append(np.asarray(r[i_col]).reshape(-1, 3))
    return np.concatenate(dens), np.concatenate(cols)


def depuis_champ(dec, codes, res=160, n_points=350000, progression=None, arret=lambda: False, graine=1):
    """L'objet 3D lu dans le champ : les cases de la surface (pleines, avec un voisin vide), semées de quelques points,
    leur couleur et leur normale (le sens où la densité baisse)."""
    lin = np.linspace(-RAYON_TRIPOSR, RAYON_TRIPOSR, res, dtype=np.float32)
    vol = np.empty((res, res, res), np.float32)
    yy, zz = np.meshgrid(lin, lin, indexing="ij")
    tranche = max(1, 262144 // (res * res))
    for i in range(0, res, tranche):
        if arret():
            raise InterruptedError
        xs = lin[i:i + tranche]
        pts = np.stack(np.broadcast_arrays(xs[:, None, None], yy[None], zz[None]), -1).reshape(-1, 3)
        d, _c = _champ(dec, codes, pts)
        vol[i:i + len(xs)] = d.reshape(len(xs), res, res)
        progression and progression(0.15 + 0.6 * (i + len(xs)) / res, _("Forme de l'objet…"))
    plein = vol > SEUIL_TRIPOSR
    if not plein.any():
        raise ValueError(_("L'objet 3D est vide."))
    p = np.pad(plein, 1)
    interieur = p[2:, 1:-1, 1:-1] & p[:-2, 1:-1, 1:-1] & p[1:-1, 2:, 1:-1] & p[1:-1, :-2, 1:-1] & p[1:-1, 1:-1, 2:] & p[1:-1, 1:-1, :-2]
    idx = np.argwhere(plein & ~interieur)
    gx, gy, gz = np.gradient(vol)
    g = np.stack([gx[tuple(idx.T)], gy[tuple(idx.T)], gz[tuple(idx.T)]], 1)
    nor = -g / (np.linalg.norm(g, axis=1, keepdims=True) + 1e-9)
    pas = float(lin[1] - lin[0])
    rng = np.random.default_rng(graine)
    par_case = max(1, -(-n_points // len(idx)))       # assez de points pour un rendu sans trou (comme un GLB)
    base = lin[idx]
    pts = np.repeat(base, par_case, 0) + (rng.random((len(base) * par_case, 3), dtype=np.float32) - 0.5) * pas
    nr = np.repeat(nor, par_case, 0)
    pts -= nr * ((pts - np.repeat(base, par_case, 0)) * nr).sum(1, keepdims=True)    # dans le plan de la surface
    progression and progression(0.8, _("Couleurs de l'objet…"))
    _d, col = _champ(dec, codes, pts)
    # TripoSR n'a pas « y vers le haut » : -90° autour de x, puis tourné vers la caméra (essai réel du 09/12 : de face à 180°
    # de plus que la rotation donnée par QtMeshEditor, pour notre caméra qui regarde vers -z)
    R = rotation(-90.0, 0.0, 0.0) @ np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], np.float32)
    pts, nr = pts @ R.T, nr @ R.T
    bgr = np.clip(col[:, ::-1] * 255, 0, 255).astype(np.uint8)
    return Objet3D(pts.astype(np.float32), bgr, nr.astype(np.float32))


def fabriquer_local(bgra, params=None, res=160, progression=None, arret=lambda: False):
    """L'objet de l'image devient un objet 3D sur ce poste (TripoSR), gratuitement : quelques dizaines de secondes."""
    enc = _session_locale("encodeur", params)
    dec = _session_locale("decodeur", params)
    progression and progression(0.05, _("Lecture de l'objet…"))
    codes = enc.run(None, {enc.get_inputs()[0].name: image_triposr(bgra)})[0]
    return depuis_champ(dec, np.asarray(codes, np.float32), res, progression=progression, arret=arret)
