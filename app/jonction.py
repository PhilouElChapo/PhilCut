"""La jonction entre les dessins et l'éclaté en 3D (1.4.190).

Philippe, 23/12 23h46 : « ce qui est dommage c'est la cassure de l'éclaté, qui ne reprend pas où en était l'avion : le Blender a
fabriqué un autre plan ». Cause : le plan 3D était filmé AVANT que l'animation soit écrite, dans un autre décor (nuages et piste en
volumes), avec une caméra qui tourne ; il ne pouvait ni partir de l'image du film, ni y revenir.

Une seule image est décidée d'abord : mon objet posé sur le décor peint. Les dessins finissent exactement dessus, l'éclaté en part et y
revient (caméra fixe, même décor), et ses premières et dernières images sont cousues sur elle. Tout est gratuit, sauf la place de
l'objet demandée à l'IA de texte (environ 0,01 $)."""
import copy
import os
import re

try:
    import cv2
    import numpy as np
except ImportError:      # pragma: no cover
    cv2 = np = None

PLACE = {"cx": 0.5, "sol": 0.80, "largeur": 0.40}
COUTURE = 0.35                 # s : fondu entre l'image de jonction et le plan, au début et à la fin
_DECOR = {"nuage", "cloud", "piste", "runway", "sol", "ground", "grass", "herbe", "ciel", "sky", "hangar", "tarmac", "route", "road", "arbre",
          "tree", "ligne", "line", "marquage", "marking", "horizon", "champ", "field", "decor", "set", "terrain", "stripe", "bande", "floor",
          "colline", "hill", "tour", "tower", "fence", "cloture", "table", "mur", "wall", "background", "fond"}

CONSIGNE_PLACE = """Image 1 is the painted set of a film, full frame. Image 2 is the subject, cut out. Say where the subject stands at rest
in the set, seen from exactly the side shown in its picture: standing on the ground (or on the surface made for it), at a size that fits
the perspective, near the middle, with free room all around because its parts will fly apart and come back.
Answer in JSON only: {"cx": horizontal centre of the subject, "sol": height of the points where it touches the ground, "largeur": its
width}, all three as fractions of the frame from 0 to 1 (0, 0 is the top left corner)."""

DEROULE = ("\nJOINED SHOT (this replaces any camera move and any set described above): the camera is locked on a tripod for the whole shot and "
           "the set is the painted set picture, still. The shot begins on the subject whole, at rest, seen from the side of its picture; its "
           "parts move apart, float, then come back; it ends on exactly the same picture as it began, whole and at rest.")


def _sujet(plan, images):
    from . import motion_pro as MP
    return next(iter(MP.refs_objets(plan, images)), None)


def _decor(images):
    return next((i for i, v in (images or {}).items() if v.get("decor") and os.path.isfile(v.get("chemin") or "")), None)


def possible(params, plan, images):
    """Un éclaté d'un de mes objets détourés, dans un décor peint (réglage « Raccord invisible », oui par défaut)."""
    from . import brouillon3d as B3
    if cv2 is None or not (params or {}).get("motion_pro_raccord", True) or not B3.est_eclate(plan.get("en")):
        return False
    s, d = _sujet(plan, images), _decor(images)
    if not s or not d:
        return False
    img = cv2.imread(images[s]["chemin"], cv2.IMREAD_UNCHANGED)
    return img is not None and img.ndim == 3 and img.shape[2] == 4 and int(img[:, :, 3].min()) < 12


def cadre(img):
    """(x, y, l, h) de ce qui n'est pas transparent."""
    return cv2.boundingRect((img[:, :, 3] > 12).astype(np.uint8))


def fond(decor, taille):
    """Le décor plein cadre, centré, comme « object-fit: cover »."""
    L, H = taille
    img = cv2.imread(decor)
    k = max(L / img.shape[1], H / img.shape[0])
    img = cv2.resize(img, (max(L, round(img.shape[1] * k)), max(H, round(img.shape[0] * k))),
                     interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
    y, x = (img.shape[0] - H) // 2, (img.shape[1] - L) // 2
    return img[y:y + H, x:x + L].copy()


def ombrer(base, x, y_sol, w):
    """Une ombre douce au sol, sous l'objet."""
    H, L = base.shape[:2]
    ombre = np.zeros((H // 4, L // 4), np.uint8)
    cv2.ellipse(ombre, (int((x + w / 2) / 4), int(min(H - 2, y_sol - 0.01 * H) / 4)), (max(2, int(w * 0.11)), max(2, int(w * 0.01))),
                0, 0, 360, 110, -1, cv2.LINE_AA)
    ombre = cv2.resize(cv2.GaussianBlur(ombre, (0, 0), max(1.5, 0.004 * w)), (L, H), interpolation=cv2.INTER_LINEAR)
    return cv2.multiply(base, cv2.merge([255 - ombre] * 3), scale=1 / 255)


def fondre(base, dessus):
    a3 = cv2.merge([dessus[:, :, 3]] * 3)
    return cv2.add(cv2.multiply(dessus[:, :, :3], a3, scale=1 / 255), cv2.multiply(base, 255 - a3, scale=1 / 255))


def place(params, decor, sujet, description=""):
    """Où l'objet se pose dans le décor : l'IA regarde les deux images ; sans réponse, au milieu, sur le bas de l'image."""
    p = dict(PLACE)
    try:
        from . import ia
        r = ia.demander(params, CONSIGNE_PLACE, "SHOT: " + (description or "")[:600], images=[decor, sujet], json_attendu=True, max_jetons=300)
        p = {k: float(r[k]) for k in p}
    except InterruptedError:
        raise
    except Exception as e:      # noqa: BLE001 : la place par défaut convient à la plupart des décors
        from .journal import ecrire
        ecrire("motion design", f"place de l'objet dans le décor : valeur par défaut ({e})")
    bornes = {"cx": (0.35, 0.65), "sol": (0.60, 0.90), "largeur": (0.30, 0.44)}
    return {k: round(max(a, min(b, p[k])), 4) for k, (a, b) in bornes.items()}


def creer(params, plan, images, taille, dossier):
    """L'image de jonction : {image, decor, sujet, id_sujet, boite [x, y, l, h] en fractions}."""
    s, d = _sujet(plan, images), _decor(images)
    decor, chemin = images[d]["chemin"], images[s]["chemin"]
    p = place(params, decor, chemin, plan.get("en", ""))
    L, H = taille
    src = cv2.imread(chemin, cv2.IMREAD_UNCHANGED)
    x, y, w, h = cadre(src)
    k = min(p["largeur"] * L / w, 0.5 * H / h)
    l, ht = int(round(w * k)), int(round(h * k))
    X, Y = int(round(p["cx"] * L - l / 2)), int(round(p["sol"] * H - ht))
    base = ombrer(fond(decor, taille), X, Y + ht, l)
    calque = np.zeros((H, L, 4), np.uint8)
    calque[Y:Y + ht, X:X + l] = cv2.resize(src[y:y + h, x:x + w], (l, ht), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
    sortie = os.path.join(dossier, f"jonction_{plan['id']}.png")
    cv2.imwrite(sortie, fondre(base, calque))
    return {"image": sortie, "decor": decor, "sujet": chemin, "id_sujet": s, "id_decor": d, "boite": [X / L, Y / H, l / L, ht / H],
            "source": [x, y, w, h, src.shape[1], src.shape[0]]}


# ------------------------------------------------------------------ le brouillon et le rendu Blender
def _est_decor(o):
    mots = [re.sub(r"\d+$", "", m) for m in re.split(r"[_\W]+", str(o.get("id", "")).lower())]
    return o.get("forme") == "plan" or max(o.get("dims") or [0]) > 40 or any(m in _DECOR for m in mots)


def preparer_scene(scene):
    """Dans la scène il ne reste que l'objet et ses pièces, devant une caméra fixe : le décor est la peinture."""
    sc = copy.deepcopy(scene)
    j = sc.get("jonction")
    vrais = {o["id"] for o in sc["objets"] if o.get("forme") == "glb"}
    par_id = {o["id"]: o for o in sc["objets"]}

    def garde(o):
        if o.get("eclate") or (o.get("partie_de") and sc.get("recette")):          # 1.4.251 : les pièces de l'éclaté (un « fond_boite » n'est pas un décor)
            return True
        if sc.get("recette") and not o.get("eclate"):
            return False
        vu = set()
        while o is not None and o["id"] not in vu:
            if o["id"] in vrais:
                return True
            vu.add(o["id"])
            if o["id"] != sc.get("principal") and _est_decor(o) and o["id"] not in vrais:
                return False
            o = par_id.get(o.get("parent"))
        return not vrais
    objets = [o for o in sc["objets"] if garde(o)]
    sc["objets"] = objets or sc["objets"]
    c = dict(sc["camera"]["cles"][0], t=0)
    sc["camera"]["cles"] = [c, dict(copy.deepcopy(c), t=sc["duree"])]
    sc.update(sol=False, fond_transparent=True, camera_fixe=True, jonction=j)
    return sc


def poseur(j, taille, eclaircir=False):
    """Pose chaque image transparente de Blender sur le décor : l'objet entier (1re image) tombe exactement à la place de la jonction, les
    pièces suivent la même transformation."""
    from . import motion_pro as MP
    return MP.poser_sur_decor(j["decor"], taille, sujet=j["sujet"] if eclaircir else None, boite=j["boite"])


def deplacer_positions(pos, m, taille):
    """Les places des objets à l'écran (0 à 1), après la même transformation que l'image."""
    if m is None:
        return pos
    L, H = taille
    k, dx, dy = m[0][0], m[0][2] / L, m[1][2] / H
    for im in pos.get("images") or []:
        for nom, b in im.items():
            if b:
                im[nom] = [round(v * k + (dx if n % 2 == 0 else dy), 4) for n, v in enumerate(b)]
    return pos


def moteur_709():
    """Les couleurs d'une vidéo HD, dites dans le fichier : sans cela, l'image de jonction et le plan n'ont pas la même teinte."""
    return ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]


def coudre(video, j, sortie, duree=COUTURE):
    """Le plan commence et finit sur l'image de jonction (deux fondus courts) ; même durée, sans son."""
    from . import moteur
    f = moteur.sonder(video)
    v = f.get("video") or {}
    L, H, D = int(v.get("largeur") or 1920), int(v.get("hauteur") or 1080), float(f.get("duree") or 0)
    if D < 3 * duree:
        return video
    cadence = float(v.get("cadence") or 0) or 24.0
    img = f"scale={L}:{H}:out_color_matrix=bt709:out_range=tv,setsar=1,fps={cadence:g},format=yuv420p,settb=AVTB,setpts=PTS-STARTPTS"
    pose = ["-loop", "1", "-t", f"{duree + 1 / cadence:.4f}", "-i", j["image"]]
    moteur.lancer(["-y", "-v", "error", "-i", video, *pose, *pose, "-filter_complex",
                   f"[0:v]fps={cadence:g},setsar=1,format=yuv420p,settb=AVTB,setpts=PTS-STARTPTS[v];[1:v]{img}[a];[2:v]{img}[b];"
                   f"[a][v]xfade=transition=fade:duration={duree}:offset=0[x];[x][b]xfade=transition=fade:duration={duree}:offset={D - duree:.4f}[r]",
                   "-map", "[r]", "-an", "-t", f"{D:.4f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", *moteur_709(), "-movflags", "+faststart", sortie])
    return sortie


# ------------------------------------------------------------------ l'animation écrite par l'IA
def place_dessin(j, taille):
    """(gauche, haut, largeur, hauteur) en pixels du dessin ENTIER (marges transparentes comprises) pour tomber sur la jonction."""
    L, H = taille
    x, y, w, _h, W, Ht = j["source"]
    k = j["boite"][2] * L / w
    return round(j["boite"][0] * L - x * k, 1), round(j["boite"][1] * H - y * k, 1), round(W * k, 1), round(Ht * k, 1)


def texte(ident, v, taille):
    j, (g, h, l, ht) = v["jonction"], place_dessin(v["jonction"], taille)
    x, y, w, hb = j["boite"]
    return (f"  INVISIBLE JUNCTION (mandatory, to the pixel; it replaces the advice about a flash or a zoom at the cut). \"{ident}\" was filmed so "
            f"that its first and its last picture are THIS frame, which your drawings must show during the 0.3 s before the shot starts and "
            f"from the instant it ends:\n"
            f"  - the set IMG.{j['id_decor']} full frame, object-fit: cover, centred, scale 1, no offset, no camera move, no shake (a slow camera move "
            f"elsewhere must be back at scale 1 with no offset by then);\n"
            f"  - the subject IMG.{j['id_sujet']} at rest: left {g:g} px, top {h:g} px, width {l:g} px, height {ht:g} px, rotation 0, scale 1, no "
            f"filter (its visible part covers x {x * taille[0]:.0f}-{(x + w) * taille[0]:.0f}, y {y * taille[1]:.0f}-{(y + hb) * taille[1]:.0f});\n"
            f"  - under it only a soft dark ellipse, blurred, centred at x {(x + w / 2) * taille[0]:.0f}, y {(y + hb - 0.01) * taille[1]:.0f}, about "
            f"{0.88 * w * taille[0]:.0f} px wide and {0.08 * w * taille[0]:.0f} px high; nothing else on screen (dust, sparks and people are gone or "
            f"come later).\n"
            f"  So whatever brings the subject here (a landing, an entrance) ENDS at exactly this place, and what follows the shot STARTS from it. "
            f"Colour grade, vignette and grain are overlays that stay the same before, during and after the shot.")


def remarque(coupures, anim):
    """Ce que l'IA doit corriger quand le passage se voit encore dans l'aperçu ; "" si tout va ou sans jonction."""
    lib = anim.get("libre") or {}
    vids = (lib.get("ressources") or {}).get("videos") or {}
    taille = tuple(anim.get("taille") or (1920, 1080))
    lignes = [f"at {c['t']:g} s ({'start' if c['sens'] == 'entree' else 'end'} of \"{c['id']}\")" for c in coupures if (vids.get(c["id"]) or {}).get("jonction")]
    if not lignes:
        return ""
    ids = {c["id"] for c in coupures if (vids.get(c["id"]) or {}).get("jonction")}
    return ("The cut is VISIBLE " + ", ".join(lignes) + ": your drawings are not on the junction frame at that instant. Fix only this, keep the rest:\n"
            + "\n".join(texte(i, vids[i], taille) for i in ids))
