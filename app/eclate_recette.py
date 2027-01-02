"""1.4.250 : l'éclaté inventé par la phrase (brique commune PhilCut / PhilPic, sans interface).

Philippe, 02/01/2027 : « c'est le prompt qui fait générer Blender, tout est inventé » ; « de là on plaque sur la 3D avec les images, un peu comme
le Piper » ; « le secret de la réussite est le nombre de détails, ça devrait être un paramètre » ; « la dernière image générée sert à l'éclaté image ».

L'IA de texte n'écrit que la liste des pièces (des données, jamais du code) : forme, dimensions, place montée, matière, étage. PhilCut calcule
l'éclatement, la caméra et le rythme : les pièces s'écartent toujours en ordre, sans se traverser, et l'objet reste dans l'image.

{"titre", "fond": "#hex", "pieces": [{"id", "nom", "forme", "dims": [x, y, z], "pos": [x, y, z], "rot": [x, y, z], "etage": nombre (0 en bas),
  "couleur", "couleur2", "matiere", "detail": {…}, "tourne": degrés par seconde, "cercle": {"nombre", "rayon"}}]}
"""
import math

from .langue import _

FORMES = ("galette", "dome", "feuille", "tranche_souple", "filet", "rondelles", "engrenage", "anneau", "plaque", "vis", "aiguille", "spirale", "boite",
          "cylindre", "sphere", "cone", "tore")
MATIERES = ("mat", "metal", "metal_brosse", "plastique", "verre", "peinture", "caoutchouc", "bois", "cuir", "pain", "viande", "vegetal", "fromage",
            "sauce", "rubis")
DETAIL = {"trou": (0, 0.96), "arrondi": (0, 1), "bosses": (0, 1), "grains": (0, 250), "souple": (0, 1), "tours": (1, 14), "nombre": (1, 24),
          "dents": (0, 160), "rayons": (0, 12), "reperes": (0, 60), "secteur": (0.15, 1)}
NIVEAUX = (("simple", _("Simple (une dizaine de pièces)"), 10), ("normal", _("Détaillé (une vingtaine)"), 22), ("riche", _("Très détaillé (une quarantaine)"), 42),
           ("extreme", _("Maximum (plus de soixante-dix)"), 75))
MAX_PIECES = 130


def _hasard(ident, n):
    """Un nombre de -1 à 1, toujours le même pour la même pièce."""
    return ((sum(ord(c) * (k + 7) * 31 for k, c in enumerate(ident)) * (n * 97 + 13)) % 2001) / 1000.0 - 1.0


def valider(r):
    """La recette nettoyée et bornée : rien d'inconnu ne passe. Les pièces « en cercle » (vis, pierres, plots) sont dépliées."""
    from .brouillon3d import ErreurScene, _hex, _nombre, _slug, _vec
    if not isinstance(r, dict) or not isinstance(r.get("pieces"), list):
        raise ErreurScene(_("L'IA n'a pas décrit de pièces."))
    out, vus = [], set()
    for p in r["pieces"]:
        if not isinstance(p, dict) or len(out) >= MAX_PIECES:
            continue
        forme = p.get("forme") if p.get("forme") in FORMES else "boite"
        d = {k: _nombre(v, *DETAIL[k], DETAIL[k][0]) for k, v in (p.get("detail") or {}).items() if k in DETAIL} if isinstance(p.get("detail"), dict) else {}
        q = {"nom": str(p.get("nom") or p.get("id") or "")[:60], "forme": forme, "dims": [_nombre(x, 0.002, 100, 1) for x in _vec(p.get("dims"), [1, 1, 1])],
             "pos": _vec(p.get("pos"), [0, 0, 0], 100), "rot": _vec(p.get("rot"), [0, 0, 0], 360), "etage": _nombre(p.get("etage"), 0, 200, len(out)),
             "couleur": _hex(p.get("couleur"), "#9a9a9a"), "couleur2": _hex(p.get("couleur2"), "") or None,
             "matiere": p.get("matiere") if p.get("matiere") in MATIERES else "mat", "detail": d, "tourne": _nombre(p.get("tourne"), -180, 180, 0)}
        c = p.get("cercle") if isinstance(p.get("cercle"), dict) else None
        n = int(_nombre(c.get("nombre"), 1, 24, 1)) if c else 1
        for k in range(n):
            i = _slug(p.get("id"))[:20] + (f"_{k}" if n > 1 else "")
            while i in vus:
                i = (i[:21] + "_2")[:24] if not i.endswith("_2") else i[:-2] + f"_{len(vus)}"
            vus.add(i)
            x = dict(q, id=i, pos=list(q["pos"]), rot=list(q["rot"]))
            if c:
                a = 2 * math.pi * k / n + math.radians(_nombre(c.get("depart"), -360, 360, 0))
                R = _nombre(c.get("rayon"), 0, 100, 0.5)
                x["pos"] = [q["pos"][0] + R * math.cos(a), q["pos"][1] + R * math.sin(a), q["pos"][2]]
                x["rot"] = [q["rot"][0], q["rot"][1], q["rot"][2] + math.degrees(a)]
            if len(out) < MAX_PIECES:
                out.append(x)
    if len(out) < 2:
        raise ErreurScene(_("L'IA n'a pas décrit de pièces."))
    # tout l'objet ramené à une largeur de 1,4, son pied à 0
    large = max(max(abs(p["pos"][k]) + p["dims"][k] / 2 for p in out) for k in (0, 1)) * 2
    k = 1.4 / max(1e-6, large)
    bas = min(p["pos"][2] - p["dims"][2] / 2 for p in out)
    for p in out:
        p["dims"] = [round(x * k, 4) for x in p["dims"]]
        p["pos"] = [round(p["pos"][0] * k, 4), round(p["pos"][1] * k, 4), round((p["pos"][2] - bas) * k, 4)]
    return {"titre": str(r.get("titre") or "")[:80], "fond": _hex(r.get("fond"), "#000000"), "pieces": out}


def _epaisseur(p):
    """La demi-hauteur d'une pièce, penchée comprise."""
    a = max(abs(math.sin(math.radians(p["rot"][0]))), abs(math.sin(math.radians(p["rot"][1]))))
    return 0.5 * (p["dims"][2] * (1 - a) + max(p["dims"][:2]) * a)


def ecarter(pieces, ecart=1.0):
    """{id: [x, y, z]} de chaque pièce une fois l'objet ouvert : un étage après l'autre, avec de l'air entre eux ; les pièces d'un même étage posées loin
    du centre s'éloignent un peu. Le premier étage ne bouge pas."""
    etages = sorted({p["etage"] for p in pieces})
    boite = {e: (min(p["pos"][2] - _epaisseur(p) for p in pieces if p["etage"] == e), max(p["pos"][2] + _epaisseur(p) for p in pieces if p["etage"] == e))
             for e in etages}
    # beaucoup d'étages : moins d'air entre eux, pour que l'objet ouvert reste lisible dans l'image
    air = 0.24 * ecart * min(1.0, 11.0 / max(1, len(etages))) ** 0.75
    haut, decale = boite[etages[0]][1], {etages[0]: 0.0}
    for e in etages[1:]:
        bas, sommet = boite[e]
        decale[e] = max(haut + air - bas, 0.0)
        haut = sommet + decale[e]
    out = {}
    for p in pieces:
        x, y, z = p["pos"]
        loin = math.hypot(x, y)
        k = 1 + (0.3 * ecart if loin > 0.12 and p["etage"] > etages[0] else 0)
        out[p["id"]] = [round(x * k, 4), round(y * k, 4), round(z + decale[p["etage"]], 4)]
    return out


def _tourner(p, penche, lacet):
    """Le point p de l'objet, penché autour de y puis tourné autour de z."""
    a, b = math.radians(penche), math.radians(lacet)
    x, y, z = p
    x, z = x * math.cos(a) + z * math.sin(a), -x * math.sin(a) + z * math.cos(a)
    return (x * math.cos(b) - y * math.sin(b), x * math.sin(b) + y * math.cos(b), z)


def _cadrer(points, taille, hauteur, focale=60.0, marge=0.90):
    """(vise, distance) : la caméra la plus proche qui voit tous les points (de face, en plongée de « hauteur » degrés)."""
    L, H = taille
    demi_l = 18.0 / focale * marge * (1 if L >= H else L / H)
    demi_h = 18.0 / focale * marge * (H / L if L >= H else 1)
    e = math.radians(hauteur)
    av = (0.0, math.cos(e), -math.sin(e))                   # où regarde la caméra
    ht = (0.0, math.sin(e), math.cos(e))

    def proj(p):
        return p[0], p[1] * ht[1] + p[2] * ht[2], p[1] * av[1] + p[2] * av[2]
    q = [proj(p) for p in points]
    cx, cy = (min(a for a, _b, _c in q) + max(a for a, _b, _c in q)) / 2, (min(b for _a, b, _c in q) + max(b for _a, b, _c in q)) / 2
    d = max(max(abs(a - cx) / demi_l, abs(b - cy) / demi_h) - c for a, b, c in q)
    return [cx, cy * ht[1], cy * ht[2]], max(1.2, d), av


def scene(recette, taille=(1280, 720), ecart=1.0, penche=None, hauteur=18.0, duree=7.0, remonter=True, tour=40.0, essai=False):
    """La scène du rendu (format de brouillon3d) : 0,8 s monté, les étages partent l'un après l'autre du haut vers le bas, l'objet ouvert tient et
    tourne doucement, puis se remonte si l'on veut. « ouvert » : l'instant de l'éclaté complet (l'image)."""
    ps = recette["pieces"]
    if penche is None:                                        # une longue file se couche dans une image large, reste presque debout dans une haute
        penche = -20.0 if taille[1] >= taille[0] else -58.0
    fin = ecarter(ps, ecart)
    etages = sorted({p["etage"] for p in ps})
    rang = {e: k / max(1, len(etages) - 1) for k, e in enumerate(etages)}
    duree = max(3.0, min(15.0, float(duree)))
    t0 = 0.1 * duree
    t1 = (0.42 if remonter else 0.68) * duree                # tout est ouvert
    t2 = 0.62 * duree                                        # on commence à remonter
    t3 = 0.95 * duree
    part = (t1 - t0) * 0.45                                   # le décalage entre la première pièce et la dernière
    ouvert = (t1 + t2) / 2 if remonter else duree
    objets = [{"id": "objet", "forme": "pivot", "dims": [1, 1, 1], "parent": None, "cles": []}]
    for p in ps:
        i, r = p["id"], rang[p["etage"]]
        a, b = t0 + (1 - r) * part, t0 + (1 - r) * part + (t1 - t0 - part)
        vague = 0 if p["etage"] == etages[0] else min(1.0, ecart)
        rep, tv = p["rot"], p["tourne"]
        ouv = [rep[0] + 7 * vague * _hasard(i, 1), rep[1] + 7 * vague * _hasard(i, 2), rep[2] + 22 * vague * _hasard(i, 3)]
        cles = [(0.0, p["pos"], rep), (a, p["pos"], rep), (b, fin[i], ouv)]
        if remonter:
            c, d = t2 + r * part * 0.9, t2 + r * part * 0.9 + (t3 - t2 - part * 0.9)
            cles += [(c, fin[i], ouv), (d, p["pos"], rep), (duree, p["pos"], rep)]
        else:
            cles += [(duree, fin[i], ouv)]
        objets.append({"id": i, "forme": p["forme"], "dims": p["dims"], "couleur": p["couleur"], "couleur2": p["couleur2"], "matiere": p["matiere"],
                       "detail": p["detail"], "parent": "objet",
                       "cles": [{"t": round(t, 3), "pos": q, "rot": [o[0], o[1], round(o[2] + tv * t, 3)]} for t, q, o in cles]})
    lacet = (-tour / 2, tour / 2)
    places = {o["id"]: o["cles"] for o in objets[1:]}

    def doux(a, b, t):
        u = max(0.0, min(1.0, (t - a) / max(1e-6, b - a)))
        return u * u * (3 - 2 * u)

    def ou(i, t):
        """Où est la pièce à l'instant t (mêmes départs et arrivées en douceur que Blender)."""
        c = places[i]
        for a, b in zip(c, c[1:]):
            if t <= b["t"]:
                u = doux(a["t"], b["t"], t)
                return [x + (y - x) * u for x, y in zip(a["pos"], b["pos"])]
        return c[-1]["pos"]
    bouge = [(0.0, 0.0), (t0, 0.0), (t1, penche)] + ([(t2, penche), (t3, 0.0)] if remonter else []) \
        + [(duree, 0.0 if remonter else penche)]

    def coins(t, pen, lac):
        pts = []
        for p in ps:
            x, y, z = ou(p["id"], t)
            rx, ry, rz = max(p["dims"][:2]) / 2, max(p["dims"][:2]) / 2, _epaisseur(p)
            pts += [_tourner((x + sx * rx * .75, y + sy * ry * .75, z + sz * rz), pen, lac) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
        return pts
    def pente(t):
        for a, b in zip(bouge, bouge[1:]):
            if t <= b[0]:
                return a[1] + (b[1] - a[1]) * doux(a[0], b[0], t)
        return bouge[-1][1]
    cam, n = [], 28
    for k in range(n + 1):                                    # la caméra suit l'ouverture : tout reste dans l'image, à chaque instant
        t = duree * k / n
        pen, lac = pente(t), lacet[0] + (lacet[1] - lacet[0]) * k / n
        objets[0]["cles"].append({"t": round(t, 3), "pos": [0, 0, 0], "rot": [0, round(pen, 3), round(lac, 3)]})
        vise, dist, av = _cadrer(coins(t, pen, lac), taille, hauteur, marge=0.66 + 0.24 * min(1.0, abs(pen / (penche or 1))))
        cam.append({"t": round(t, 3), "pos": [round(v - dist * w, 4) for v, w in zip(vise, av)], "vise": [round(v, 4) for v in vise], "focale": 60})
    return {"duree": duree, "cadence": 24, "taille": list(taille), "fond": recette["fond"], "sol": False, "beau": True, "camera_exacte": True,
            "principal": "objet", "objets": objets, "camera": {"cles": cam}, "finesse": 10 if essai else 24, "ouvert": round(ouvert, 3)}


# ------------------------------------------------------------------ l'IA de texte invente et corrige les pièces
CONSIGNE = """You design the EXPLODED VIEW of an object as a list of its real parts. PhilCut builds them in Blender and animates the explosion itself.
Answer with ONE JSON object only (no code, no comment):
{"titre": "short name in the user's language", "fond": "#hex background", "pieces": [PART, ...]}
PART = {"id": "short_snake_case", "nom": "name in the user's language", "forme": FORM, "dims": [x, y, z], "pos": [x, y, z] centre of the part when the
object is WHOLE, "rot": [x, y, z] degrees, "etage": number, "couleur": "#hex", "couleur2": "#hex" (optional), "matiere": MATERIAL, "detail": {...},
"tourne": degrees per second around its axis (gears, wheels; else 0), "cercle": {"nombre": n, "rayon": r, "depart": degrees} (optional: n copies of this
small part around the axis, radius r from "pos"; use it for screws, bolts, slices, jewels, studs)}
Units are free, z is up, the stacking axis is z: the object lies flat with its layers piled along z (a watch lies on its back, dial up; a shoe, a phone, a
camera, an engine are piled along the axis where their layers come apart).
"etage" is the layer, 0 at the bottom, growing upwards. Parts of the same layer leave together; parts with different numbers separate. Give neighbours side by
side the same number, and every part that must be seen alone its own number.
FORMS (each fills its dims):
- "galette": round slab, rounded rim (bun bottom, patty, tomato slice, disc, lens, glass, coin, lid). detail: "arrondi" 0-1 rim, "bosses" 0-1 irregular
  surface (1 = meat), "trou" 0-0.96 hole (share of the diameter)
- "dome": half ball with a flat underside (bun top, cap, bell, helmet). detail: "grains" 0-250 seeds on top, "bosses"; "couleur2" = underside
- "feuille": ruffled leaf (lettuce, petal, torn paper). "tranche_souple": thin square sheet whose corners hang (cheese, cloth, ham). detail: "souple" 0-1
- "filet": line of sauce in loops. detail: "tours". "rondelles": loose soft rings (onion). detail: "nombre"
- "engrenage": toothed wheel with spokes, hub and pinion. detail: "dents" 0-160, "rayons" 0-12
- "anneau": ring with sharp edges (case, bezel, rim, gasket, tyre, dial ring). detail: "trou" 0-0.96, "dents" knurling 0-160, "reperes" 0-60 raised marks
  in "couleur2"
- "plaque": flat metal plate with screws and jewels (main plate, bridge, circuit, rotor). detail: "secteur" 0.15-1 share of the full circle, "nombre" of holes
- "vis": slotted screw standing on z. "aiguille": clock hand, blade, long on x, pivot at 20 % of its length. "spirale": flat spiral spring. detail: "tours"
- "boite": block with soft edges (battery, chip, drawer, brick, body). detail: "arrondi" 0-1
- "cylindre", "sphere", "cone", "tore": plain shapes (pipe, bottle, ball, axle); cylinders stand along z, turn them with "rot"
MATERIALS: {matieres}
RULES
- About {nombre} different entries in "pieces" ("cercle" counts as one). Detail is what makes the result convincing: real inner parts, small parts (screws, springs,
  jewels, seeds, seals), thin parts between the thick ones, varied sizes and colours.
- When WHOLE, the object must look right from outside: parts touch, are centred, in the true order and true proportions; outer shells wrap the inner parts;
  nothing floats and nothing sticks out by mistake. Leave a thin gap above irregular parts (meat, leaves) so the next layer is not pierced.
- True colours, contrasted from one layer to the next. Background "#000000" unless the user says otherwise.
- No brand, no logo, no written text."""

AMELIORER = ("Tu améliores la phrase d'un utilisateur qui veut l'éclaté d'un objet (vue où toutes les pièces s'écartent). Ecris, dans sa langue, une "
             "description courte et concrète de l'objet et de ses pièces, de bas en haut, dans l'ordre de montage : forme, matière, couleur, petites pièces "
             "(vis, ressorts, graines, joints). Environ {n} pièces. Garde ses choix. Réponds par ce texte seul, sans titre ni liste à puces.")
PRIX_AMELIORER = 0.01
PRIX_ECRIRE = {"simple": 0.06, "normal": 0.10, "riche": 0.18, "extreme": 0.30}
PRIX_HABILLER = 0.04


def _nombre_pieces(niveau):
    return next((n for k, _l, n in NIVEAUX if k == niveau), 22)


def _consigne(niveau):
    return CONSIGNE.replace("{matieres}", ", ".join(MATIERES)).replace("{nombre}", str(_nombre_pieces(niveau)))


def ameliorer(params, texte, niveau="normal", photo=None):
    from . import ia
    return ia.demander(params, AMELIORER.replace("{n}", str(_nombre_pieces(niveau))), texte or "L'objet de la photo.", images=[photo] if photo else None,
                       max_jetons=3000)


def _demander(params, consigne, texte, photo=None):
    from . import ia
    from .brouillon3d import ErreurScene
    for place in (16000, 32000):
        ia.dernier["coupe"] = False
        r = ia.demander(params, consigne, texte, images=[photo] if photo else None, json_attendu=True, max_jetons=place)
        coupe, ia.dernier["coupe"] = bool(ia.dernier.get("coupe")), False
        if not coupe:
            return valider(r)
    raise ErreurScene(_("L'IA n'a pas pu écrire toutes les pièces : demandez moins de détails."))


def ecrire(params, texte, niveau="normal", photo=None):
    """Les pièces de l'objet, inventées d'après la phrase, ou retrouvées d'après la photo."""
    from .brouillon3d import params_3d
    dit = (texte or "").strip() or "The object of the photo."
    if photo:
        dit += ("\n\nThe PHOTO of the object is attached. LOOK at it: same object, same visible parts, same order, proportions and colours; invent only the "
                "hidden parts, the way such an object is really made.")
    return _demander(params_3d(params), _consigne(niveau), dit, photo)


def corriger(params, recette, remarque, niveau="normal", photo=None):
    import json
    from .brouillon3d import params_3d
    return _demander(params_3d(params, True), _consigne(niveau), "CURRENT OBJECT:\n" + json.dumps(recette, ensure_ascii=False)
                     + "\n\nCHANGE ASKED BY THE USER (keep every other part exactly as it is):\n" + remarque, photo)


# ------------------------------------------------------------------ rendus (Blender, gratuit)
FORMATS = ((_("Vertical 9:16"), (9, 16)), (_("Carré 1:1"), (1, 1)), (_("Horizontal 16:9"), (16, 9)))


def taille(ratio, cote=1280):
    a, b = ratio
    k = cote / max(a, b)
    return [int(a * k) // 2 * 2, int(b * k) // 2 * 2]


def _rendre(sc, params=None, progression=None, arret=lambda: False):
    """Le dossier temporaire et les images demandées (à effacer par l'appelant)."""
    import json
    import os
    import shutil
    import tempfile
    from . import blender
    d = tempfile.mkdtemp(prefix="eclate-blender-")
    try:
        with open(os.path.join(d, "scene.json"), "w", encoding="utf-8") as f:
            json.dump(sc, f)
        blender.rendre(os.path.join(d, "scene.json"), d, params, progression, arret, delai=6 * 3600)
        images = sorted(os.path.join(d, x) for x in os.listdir(d) if x.startswith("img_") and x.endswith(".png"))
        if not images:
            raise RuntimeError(_("Blender n'a rendu aucune image."))
        return d, images
    except BaseException:
        shutil.rmtree(d, ignore_errors=True)
        raise


def _scene(recette, r, cote, **k):
    return scene(recette, taille(r.get("ratio") or (9, 16), cote), r.get("ecart", 1.0), r.get("penche"), r.get("hauteur", 18.0), r.get("duree", 7.0),
                 r.get("remonter", True), **k)


def images(params, recette, reglages, dossier, belles=False, progression=None, arret=lambda: False):
    """[(nom, chemin)] : l'objet monté et ouvert (aperçu) ; « belles » : six images finies, l'ouverture et l'éclaté sous plusieurs angles."""
    import os
    import shutil
    import time
    marque, cote = int(time.time() * 1000), 1280 if belles else 560
    base = _scene(recette, reglages, cote, essai=not belles)
    ouvert = base["ouvert"]
    if not belles:
        suite = [(base, [(_("Monté"), 0.0), (_("Ouvert"), ouvert)])]
    else:
        suite = [(base, [(_("Monté"), 0.0), (_("Il s'ouvre"), 0.24 * base["duree"] if reglages.get("remonter", True) else 0.36 * base["duree"]),
                         (_("Ouvert"), ouvert)]),
                 (_scene(recette, dict(reglages, ecart=0.45 * reglages.get("ecart", 1.0)), cote), [(_("Ouvert serré"), ouvert)]),
                 (_scene(recette, dict(reglages, hauteur=42.0), cote), [(_("Ouvert, vu d'en haut"), ouvert)]),
                 (_scene(recette, dict(reglages, hauteur=-16.0), cote), [(_("Ouvert, vu d'en bas"), ouvert)])]
    out = []
    for n, (sc, voulus) in enumerate(suite):
        sc = dict(sc, seulement=[1 + round(t * sc["cadence"]) for _nom, t in voulus])
        sc["seulement"] = [min(k, max(2, round(sc["duree"] * sc["cadence"]))) for k in sc["seulement"]]
        d, _fichiers = _rendre(sc, params, None, arret)
        try:
            for (nom, _t), k in zip(voulus, sc["seulement"]):
                ch = os.path.join(dossier, f"eclate_{marque}_{len(out) + 1}.png")
                shutil.copy2(os.path.join(d, f"img_{k:04d}.png"), ch)
                out.append((nom, ch))
        finally:
            shutil.rmtree(d, ignore_errors=True)
        progression and progression((n + 1) / len(suite), _("Image {k} sur {n}", k=len(out), n=sum(len(v) for _s, v in suite)))
    return out


def video(params, recette, reglages, sortie, belle=True, progression=None, arret=lambda: False):
    """La vidéo de l'éclaté (MP4, sans son) et son image ouverte. « belle » : 1280 px, 24 images par seconde ; sinon 640 px, 12 par seconde."""
    import os
    import shutil
    from . import moteur
    sc = _scene(recette, reglages, 1280 if belle else 640, essai=not belle)
    if not belle:
        sc["cadence"] = 12
    d, _im = _rendre(sc, params, progression, arret)
    try:
        moteur.lancer(["-y", "-v", "error", "-framerate", str(sc["cadence"]), "-i", os.path.join(d, "img_%04d.png"), "-c:v", "libx264", "-preset", "medium",
                       "-crf", "16", "-pix_fmt", "yuv420p", "-r", "24", "-movflags", "+faststart", sortie])
        ouverte = os.path.splitext(sortie)[0] + "_ouvert.png"
        shutil.copy2(os.path.join(d, f"img_{min(round(sc['duree'] * sc['cadence']), 1 + round(sc['ouvert'] * sc['cadence'])):04d}.png"), ouverte)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return sortie, ouverte


def nombre_images(reglages, belle=True):
    return round(float(reglages.get("duree", 7.0)) * (24 if belle else 12))


# ------------------------------------------------------------------ l'habillage par l'IA : les formes de Blender, l'aspect du réel
def pieces_dites(recette, maxi=40):
    """Les pièces de haut en bas, pour que l'IA d'image sache ce que chacune est."""
    vus = []
    for p in sorted(recette["pieces"], key=lambda p: -p["etage"]):
        t = f"{p['nom']} ({p['matiere']}, {p['couleur']})"
        if t not in vus:
            vus.append(t)
    return "; ".join(vus[:maxi])


def consigne_image(recette, photo=False):
    return ("The first image is a 3D render of the exploded view of an object" + (f" ({recette['titre']})" if recette.get("titre") else "") + ". Turn it into a "
            "photorealistic studio product photograph: keep EXACTLY the camera, the framing, the background colour, and the position, size, tilt, outline and "
            "order of every separated part, with the same gaps. Give each part its real material, fine surface detail, texture and natural imperfections. "
            + ("The second image is the original photo of the object: each part takes the look of the matching part of this photo. " if photo else "")
            + "The parts from top to bottom are: " + pieces_dites(recette) + ". Exactly the same number of parts, each one whole and separate. Plain surfaces "
            "without any text.")


def habiller_image(params, recette, rendu, sortie, photo=None, moteur="nano3", resolution="1K"):
    """Une image de l'éclaté rendue réelle (environ 0,04 $) : la place des pièces vient de Blender."""
    from . import atelier_image as AI, eclate_3d as E3
    r = E3.realiser(params, AI.lire(rendu), AI.lire(photo) if photo else None, moteur, resolution=resolution, consigne=consigne_image(recette, bool(photo)))
    return AI.ecrire(r, sortie)


def prix_video(duree):
    from . import generateurs_video as GV
    return GV.prix_muse_retouche(duree)


def habiller_video(params, recette, video_grise, habillee, sortie, photo=None, progression=None, arret=lambda: False):
    """La vidéo de Blender refaite en vraie matière par Muse Video 2 : chaque pièce prend l'aspect qu'elle a sur l'image habillée."""
    from . import generateurs_video as GV
    consigne = ("An exploded view: the object opens, its parts separate and float apart, in a photorealistic studio product film. Every part keeps the place, "
                "the size, the tilt and the movement it has in @Video1, and takes the real material, colour and fine detail it has in the reference images. The "
                "parts from top to bottom are: " + pieces_dites(recette) + ". The background keeps the colour it has in @Video1.")
    refs = [("the same object opened, already photorealistic: the real look of every part", habillee)]
    if photo:
        refs.append(("the original photo of the whole object", photo))
    GV.restyler_muse(params, video_grise, consigne, sortie, refs, None, progression, arret)
    try:
        import os
        from . import moteur
        from .credit_ia import noter_depense
        noter_depense("fal", prix_video(float((moteur.sonder(video_grise) or {}).get("duree") or 4)) if os.path.isfile(video_grise) else 0)
    except Exception:      # noqa: BLE001 : le compte est un plus
        pass
    return sortie


# ------------------------------------------------------------------ mes éclatés : reprendre là où l'on en était
def dossier_eclates():
    import os
    from .config import dossier_donnees
    d = os.path.join(dossier_donnees(), "eclates")
    os.makedirs(d, exist_ok=True)
    return d


def garder(projet):
    """Le travail en cours (phrase, réglages, pièces, images, vidéos) dans son fichier ; rien n'est écrasé d'un éclaté à l'autre."""
    import json
    import os
    import time
    if not projet.get("fichier"):
        projet["fichier"] = os.path.join(dossier_eclates(), f"eclate_{int(time.time() * 1000)}.json")
    projet["quand"] = time.time()
    with open(projet["fichier"] + ".part", "w", encoding="utf-8") as f:
        json.dump(projet, f, ensure_ascii=False)
    os.replace(projet["fichier"] + ".part", projet["fichier"])
    return projet


def mes_eclates():
    import json
    import os
    out = []
    for n in os.listdir(dossier_eclates()):
        if n.endswith(".json"):
            try:
                with open(os.path.join(dossier_eclates(), n), encoding="utf-8") as f:
                    p = json.load(f)
                p["fichier"] = os.path.join(dossier_eclates(), n)
                out.append(p)
            except (OSError, ValueError):
                continue
    return sorted(out, key=lambda p: -float(p.get("quand") or 0))
