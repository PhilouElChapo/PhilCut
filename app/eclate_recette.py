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
          "cylindre", "sphere", "cone", "tore",
          # 1.4.251 : quatre formes universelles, puis les pièces toutes prêtes (Philippe, 02/01/2027)
          "profil", "contour", "tube", "coque",
          "ressort", "roulement", "boulon", "ecrou", "piston", "bielle", "cylindre_moteur", "chaine", "courroie", "aile_profilee", "helice_pales", "roue_pneu",
          "circuit", "puce", "ecran", "objectif", "semelle", "tissu", "flacon", "gelule", "bacon", "oeuf_plat", "champignon", "gouttes")
SIMPLES = ("cylindre", "sphere", "cone", "tore")
MATIERES = ("mat", "metal", "metal_brosse", "plastique", "verre", "peinture", "caoutchouc", "bois", "cuir", "pain", "viande", "vegetal", "fromage",
            "sauce", "rubis", "tissu", "carbone", "ceramique", "liquide", "lumineux")
DETAIL = {"trou": (0, 0.96), "arrondi": (0, 1), "bosses": (0, 1), "grains": (0, 250), "souple": (0, 1), "tours": (1, 14), "nombre": (1, 40),
          "dents": (0, 160), "rayons": (0, 12), "reperes": (0, 60), "secteur": (0.15, 1), "lisse": (0, 1), "creux": (0, 1), "plat": (0, 1), "carre": (0, 1),
          "epaisseur": (0.005, 0.5), "effile": (0, 0.9), "diedre": (-1, 1), "bouchon": (0, 1)}
LISTES = {"points": (2, 40), "trous": (3, 16), "sections": (3, 24)}          # nombres par point au moins, points au plus
SENS = ("pile", "autour")
NIVEAUX = (("simple", _("Simple (une dizaine de pièces)"), 10), ("normal", _("Détaillé (une vingtaine)"), 22), ("riche", _("Très détaillé (une quarantaine)"), 42),
           ("extreme", _("Maximum (plus de soixante-dix)"), 75))
MAX_PIECES = 130


def _hasard(ident, n):
    """Un nombre de -1 à 1, toujours le même pour la même pièce."""
    return ((sum(ord(c) * (k + 7) * 31 for k, c in enumerate(ident)) * (n * 97 + 13)) % 2001) / 1000.0 - 1.0


def detail_net(d):
    """Les réglages d'une forme, bornés ; les listes de points nettoyées."""
    from .brouillon3d import _nombre
    if not isinstance(d, dict):
        return {}
    out = {k: _nombre(v, *DETAIL[k], DETAIL[k][0]) for k, v in d.items() if k in DETAIL and not isinstance(v, (list, dict))}
    for k, (mini, maxi) in LISTES.items():
        if isinstance(d.get(k), list):
            pts = [[_nombre(x, -1000, 1000, 0) for x in p[:4]] for p in d[k][:maxi] if isinstance(p, (list, tuple)) and len(p) >= mini]
            if k == "trous":
                pts = [p[:3] for p in pts if p[2] > 0]
            if len(pts) >= (1 if k == "trous" else 2):
                out[k] = pts
    return out


def _boite_photo(b):
    """[x0, y0, x1, y1] de la pièce dans la photo (0 à 1), ou None si elle ne s'y voit pas."""
    from .brouillon3d import _nombre
    if not isinstance(b, (list, tuple)) or len(b) != 4:
        return None
    x0, y0, x1, y1 = (_nombre(x, 0, 1, 0) for x in b)
    return [round(x, 4) for x in (x0, y0, x1, y1)] if x1 - x0 > 0.01 and y1 - y0 > 0.005 else None


def reglages_nets(r):
    """Ce que l'IA propose pour le mouvement et la vue, borné ; seulement ce qu'elle a dit."""
    from .brouillon3d import _nombre
    if not isinstance(r, dict):
        return {}
    out = {k: _nombre(r[k], a, b, d) for k, a, b, d in (("ecart", 0.3, 2.0, 1.0), ("penche", -85, 85, 0), ("hauteur", -40, 70, 18), ("duree", 3, 15, 7)) if k in r}
    out.update({k: bool(r[k]) for k in ("remonter", "effets", "noms", "coupe") if k in r})
    return out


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
        d = detail_net(p.get("detail"))
        q = {"nom": str(p.get("nom") or p.get("id") or "")[:60], "forme": forme, "dims": [_nombre(x, 0.002, 100, 1) for x in _vec(p.get("dims"), [1, 1, 1])],
             "pos": _vec(p.get("pos"), [0, 0, 0], 100), "rot": _vec(p.get("rot"), [0, 0, 0], 360), "etage": _nombre(p.get("etage"), 0, 200, len(out)),
             "couleur": _hex(p.get("couleur"), "#9a9a9a"), "couleur2": _hex(p.get("couleur2"), "") or None,
             "matiere": p.get("matiere") if p.get("matiere") in MATIERES else "mat", "detail": d, "tourne": _nombre(p.get("tourne"), -180, 180, 0),
             "photo": _boite_photo(p.get("photo"))}
        s = _vec(p.get("sens"), [0, 0, 0], 1) if p.get("sens") is not None else None
        if s and math.hypot(*s) > 0.05:
            q["sens"] = [round(x / math.hypot(*s), 4) for x in s]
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
                x["photo"] = None
            if len(out) < MAX_PIECES:
                out.append(x)
    if len(out) < 2:
        raise ErreurScene(_("L'IA n'a pas décrit de pièces."))
    # tout l'objet ramené à une largeur de 1,4, son pied à 0
    large = max(max(abs(p["pos"][k]) + _demi(p, k) for p in out) for k in (0, 1)) * 2
    k = 1.4 / max(1e-6, large)
    bas = min(p["pos"][2] - _demi(p, 2) for p in out)
    for p in out:
        p["dims"] = [round(x * k, 4) for x in p["dims"]]
        p["pos"] = [round(p["pos"][0] * k, 4), round(p["pos"][1] * k, 4), round((p["pos"][2] - bas) * k, 4)]
    return {"titre": str(r.get("titre") or "")[:80], "fond": _hex(r.get("fond"), "#000000"), "mode": r.get("mode") if r.get("mode") in SENS else "pile",
            "pieces": out, **({"vue": _nombre(r.get("vue"), -30, 80, 15)} if r.get("vue") is not None else {}), **({"reglages": reglages_nets(r.get("reglages"))} if r.get("reglages") else {})}


def _epaisseur(p):
    """La demi-hauteur d'une pièce, penchée comprise."""
    a = max(abs(math.sin(math.radians(p["rot"][0]))), abs(math.sin(math.radians(p["rot"][1]))))
    return 0.5 * (p["dims"][2] * (1 - a) + max(p["dims"][:2]) * a)


def _demi(p, k):
    """La demi-taille de la pièce sur l'axe k (0 x, 1 y, 2 z), tournée comprise."""
    rx, ry, rz = (math.radians(a) for a in p["rot"])
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    lignes = ((cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx), (sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx), (-sy, cy * sx, cy * cx))
    return 0.5 * sum(abs(a) * d for a, d in zip(lignes[k], p["dims"]))


def ecarter(pieces, ecart=1.0, mode="pile"):
    """{id: [x, y, z]} de chaque pièce une fois l'objet ouvert. « pile » : vers le haut, étage après étage. « autour » : chacune dans son sens."""
    return _autour(pieces, ecart) if mode == "autour" else _pile(pieces, ecart)


def _autour(pieces, ecart):
    """1.4.251 (l'avion : les ailes de côté, l'hélice devant, les roues dessous) : chaque pièce part dans son sens (« sens », sinon depuis le centre) ; celles qui
    partent du même côté passent l'une après l'autre, la plus loin devant. L'étage 0 (le corps) reste en place."""
    bas = min(p["etage"] for p in pieces)
    corps = [p for p in pieces if p["etage"] == bas]
    centre = [sum(p["pos"][k] for p in corps) / len(corps) for k in range(3)]
    cotes, out = {}, {p["id"]: list(p["pos"]) for p in corps}
    for p in pieces:
        if p["etage"] == bas:
            continue
        s = p.get("sens")
        if not s:
            s = [a - b for a, b in zip(p["pos"], centre)]
            n = math.hypot(*s)
            s = [x / n for x in s] if n > 0.04 else [0.0, 0.0, 1.0]
        k = max(range(3), key=lambda k: abs(s[k]))
        cotes.setdefault((k, s[k] > 0), []).append((p, s))
    for (k, plus), liste in cotes.items():
        g = 1 if plus else -1
        fin = max((g * p["pos"][k] + _demi(p, k) for p in corps), default=0.0)
        rangs = sorted({p["etage"] for p, _s in liste})
        air = 0.2 * ecart * min(1.0, 6.0 / len(rangs)) ** 0.6
        for e in rangs:
            ici = [(p, s) for p, s in liste if p["etage"] == e]
            dedans = min(g * p["pos"][k] - _demi(p, k) for p, _s in ici)
            d = max(0.0, fin * min(1.0, ecart) + air - dedans) if dedans < fin + air else air
            for p, s in ici:
                out[p["id"]] = [round(a + b * d / max(0.35, abs(s[k])), 4) for a, b in zip(p["pos"], s)]
            fin = max(fin, max(g * out[p["id"]][k] + _demi(p, k) for p, _s in ici))
    return out


def _pile(pieces, ecart=1.0):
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


def _cadrer(points, taille, hauteur, focale=60.0, marge=0.90, large=None):
    """(vise, distance) : la caméra la plus proche qui voit tous les points (de face, en plongée de « hauteur » degrés)."""
    L, H = taille
    demi_l = 18.0 / focale * (large or marge) * (1 if L >= H else L / H)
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


def _doux(a, b, t):
    u = max(0.0, min(1.0, (t - a) / max(1e-6, b - a)))
    return u * u * (3 - 2 * u)


def pieces_animees(recette, eclatement, duree, racine="objet"):
    """Les pièces de la recette, accrochées à « racine », avec leurs clefs : à chaque changement d'écart elles partent l'une après l'autre (les hautes ou les
    lointaines d'abord) et reviennent dans l'ordre inverse. eclatement : [{"t", "ecart"}], 0 monté, 1 ouvert."""
    ps, mode = recette["pieces"], recette.get("mode", "pile")
    etages = sorted({p["etage"] for p in ps})
    rang = {e: k / max(1, len(etages) - 1) for k, e in enumerate(etages)}
    e = sorted(({"t": float(c["t"]), "ecart": float(c["ecart"])} for c in eclatement or []), key=lambda c: c["t"])
    if not e or e[0]["t"] > 0:
        e.insert(0, {"t": 0.0, "ecart": e[0]["ecart"] if e else 0.0})
    if e[-1]["t"] < duree:
        e.append({"t": duree, "ecart": e[-1]["ecart"]})
    places = {round(c["ecart"], 3): ecarter(ps, c["ecart"], mode) if c["ecart"] > 0.01 else {p["id"]: p["pos"] for p in ps} for c in e}
    objets = []
    for p in ps:
        i, r, rep, tv = p["id"], rang[p["etage"]], p["rot"], p["tourne"]

        def etat(x):
            v = 0 if p["etage"] == etages[0] else min(1.0, x)                 # libres, les pièces se penchent et tournent un peu
            return places[round(x, 3)][i], [rep[0] + 7 * v * _hasard(i, 1), rep[1] + 7 * v * _hasard(i, 2), rep[2] + (22 if mode == "pile" else 8) * v * _hasard(i, 3)]
        cles = [(0.0, *etat(e[0]["ecart"]))]
        for a, b in zip(e, e[1:]):
            if abs(a["ecart"] - b["ecart"]) > 0.01:
                part = 0.45 * (b["t"] - a["t"])
                d = a["t"] + part * ((1 - r) if b["ecart"] > a["ecart"] else r)
                cles += [(d, *etat(a["ecart"])), (d + (b["t"] - a["t"]) - part, *etat(b["ecart"]))]
        cles.append((duree, *etat(e[-1]["ecart"])))
        objets.append({"id": i, "forme": p["forme"], "dims": p["dims"], "couleur": p["couleur"], "couleur2": p["couleur2"], "matiere": p["matiere"],
                       "detail": p["detail"], "parent": racine, "partie_de": racine, **({"photo": p["photo"]} if p.get("photo") else {}),
                       "cles": [{"t": round(t, 3), "pos": list(q), "rot": [o[0], o[1], round(o[2] + tv * t, 3)]} for t, q, o in cles]})
    return objets


def _coins(p, pos):
    """Les huit coins de la boîte d'une pièce (dans l'objet), posée en pos."""
    d = [_demi(p, k) * (0.85 if k < 2 and p["forme"] not in ("boite", "ecran", "circuit") else 1) for k in range(3)]
    return [(pos[0] + a * d[0], pos[1] + b * d[1], pos[2] + c * d[2]) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]


def _vu(points, hauteur):
    """(largeur, hauteur) à l'écran de ces points, vus de loin sous « hauteur » degrés."""
    e = math.radians(hauteur)
    xs, ys = [p[0] for p in points], [p[1] * math.sin(e) + p[2] * math.cos(e) for p in points]
    return max(xs) - min(xs), max(ys) - min(ys)


def accorder(recette, rapport, hauteur):
    """L'objet monté prend les proportions de la photo (hauteur / largeur), vu sous le même angle : ses hauteurs sont étirées ou tassées."""
    import copy
    r = copy.deepcopy(recette)

    def essai(k):
        q = copy.deepcopy(recette["pieces"])
        for p in q:
            p["pos"][2] *= k
            if max(abs(p["rot"][0]), abs(p["rot"][1])) < 20:
                p["dims"][2] *= k
        l, h = _vu([c for p in q for c in _coins(p, p["pos"])], hauteur)
        return h / max(1e-6, l), q
    a, b = 0.55, 1.9
    for _k in range(18):
        m = (a + b) / 2
        a, b = (m, b) if essai(m)[0] < rapport else (a, m)
    r["pieces"] = essai((a + b) / 2)[1]
    for p in r["pieces"]:
        p["pos"], p["dims"] = [round(x, 4) for x in p["pos"]], [round(x, 4) for x in p["dims"]]
    return r


def scene(recette, taille=(1280, 720), ecart=1.0, penche=None, hauteur=18.0, duree=7.0, remonter=True, tour=40.0, essai=False, noms=False, coupe=False,
          effets=False, photo=None, fixe=False):
    """La scène du rendu (format de brouillon3d) : monté, les étages partent l'un après l'autre, l'objet ouvert tient et tourne doucement, puis se
    remonte si l'on veut. « ouvert » : l'instant de l'éclaté complet (l'image). fixe : caméra posée (objet dans un décor). photo : l'objet détouré, plaqué."""
    mode = recette.get("mode", "pile")
    if penche is None:                                        # une longue file se couche dans une image large, reste presque debout dans une haute
        penche = 0.0 if mode == "autour" or fixe else -20.0 if taille[1] >= taille[0] else -58.0
    ps = recette["pieces"]
    duree = max(3.0, min(15.0, float(duree)))
    t0, t1, t2, t3 = 0.1 * duree, (0.42 if remonter else 0.68) * duree, 0.62 * duree, 0.95 * duree
    ouvert = (t1 + t2) / 2 if remonter else duree
    e = [(0.0, 0.0), (t0, 0.0), (t1, ecart)] + ([(t2, ecart), (t3, 0.0), (duree, 0.0)] if remonter else [(duree, ecart)])
    e = [{"t": round(t, 3), "ecart": round(x, 3)} for t, x in e]
    racine = {"id": "objet", "forme": "pivot", "dims": [1, 1, 1], "parent": None, "cles": [], "eclate": {"eclatement": e}}
    objets = [racine] + pieces_animees(recette, e, duree)
    places = {o["id"]: o["cles"] for o in objets[1:]}

    def ou(i, t):
        """Où est la pièce à l'instant t (mêmes départs et arrivées en douceur que Blender)."""
        c = places[i]
        for a, b in zip(c, c[1:]):
            if t <= b["t"]:
                u = _doux(a["t"], b["t"], t)
                return [x + (y - x) * u for x, y in zip(a["pos"], b["pos"])]
        return c[-1]["pos"]

    def pente(t):
        for a, b in zip(e, e[1:]):
            if t <= b["t"]:
                x, y = (c["ecart"] / max(1e-6, ecart) for c in (a, b))
                return x + (y - x) * _doux(a["t"], b["t"], t)
        return e[-1]["ecart"] / max(1e-6, ecart)
    large = (0.60 if taille[0] <= taille[1] else 0.72) if noms else 0.90      # la place des noms de chaque côté
    cam, n = [], 28
    for k in range(n + 1):                                    # la caméra suit l'ouverture : tout reste dans l'image, à chaque instant
        t = duree * k / n
        q = pente(t)
        # un va-et-vient : la dernière image est la première (raccord avec la photo, et boucle sans couture) ; sinon, un lent tour
        lac = 0.0 if fixe else (tour / 2 * math.sin(2 * math.pi * k / n) if remonter else tour / 2 * math.sin(math.pi / 2 * k / n))
        racine["cles"].append({"t": round(t, 3), "pos": [0, 0, 0], "rot": [0, round(penche * q, 3), round(lac, 3)]})
        pts = [_tourner(c, penche * q, lac) for p in ps for c in _coins(p, ou(p["id"], t))]
        vise, dist, av = _cadrer(pts, taille, hauteur, marge=0.66 + 0.24 * q, large=min(large, 0.66 + 0.24 * q) if noms else None)
        cam.append({"t": round(t, 3), "pos": [round(v - dist * w, 4) for v, w in zip(vise, av)], "vise": [round(v, 4) for v in vise], "focale": 60})
    if fixe:
        cam = [cam[0], dict(cam[0], t=duree)]
    return {"duree": duree, "cadence": 24, "taille": list(taille), "fond": recette["fond"], "sol": False, "beau": True, "camera_exacte": not fixe,
            "principal": "objet", "objets": objets, "camera": {"cles": cam}, "finesse": 10 if essai else 24, "ouvert": round(ouvert, 3), "recette": recette,
            **({"coupe": True} if coupe else {}), **({"noms": True} if noms else {}), **({"effets": True} if effets else {}), **({"photo": photo} if photo else {})}


def plaquettes(sc, d):
    """Le morceau de photo de chaque pièce (PNG avec transparence) : seuls les pixels de l'objet, et de sa couleur, sont gardés ; le reste prend la matière."""
    import os
    photo = sc.get("photo")
    if not photo or sc.get("coupe") or not os.path.isfile(photo):          # en coupe, c'est l'intérieur que l'on voit
        return 0
    import cv2
    import numpy as np
    img = cv2.imdecode(np.fromfile(photo, np.uint8), cv2.IMREAD_UNCHANGED)
    if img is None or img.ndim < 3:
        return 0
    if img.shape[2] == 3:
        img = cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)
    H, L = img.shape[:2]
    n = 0
    for o in sc["objets"]:
        b = o.get("photo")
        if not b:
            continue
        x0, y0, x1, y1 = (int(round(v * m)) for v, m in zip(b, (L, H, L, H)))
        bout = img[y0:y1, x0:x1].copy()
        if min(bout.shape[:2]) < 6:
            continue
        c = o.get("couleur") or "#9a9a9a"
        teinte = cv2.cvtColor(np.uint8([[[int(c[5:7], 16), int(c[3:5], 16), int(c[1:3], 16)]]]), cv2.COLOR_BGR2LAB)[0, 0].astype(np.float32)
        lab = cv2.cvtColor(bout[:, :, :3], cv2.COLOR_BGR2LAB).astype(np.float32)
        plein = bout[:, :, 3] > 128
        if plein.sum() < 30:
            continue
        loin = np.sqrt(((lab - teinte) * np.float32([0.35, 1, 1])) ** 2).sum(axis=2)
        pres = plein & (loin <= np.percentile(loin[plein], 45))
        teinte = np.median(lab[pres], axis=0) if pres.sum() > 20 else teinte      # la vraie couleur de la pièce, lue sur la photo
        loin = np.sqrt((((lab - teinte) * np.float32([0.35, 1, 1])) ** 2).sum(axis=2))
        # sa dispersion propre dit jusqu'où va « sa couleur » : un steak varie plus qu'un fromage ; les liserés et les miettes des voisines s'en vont
        seuil = float(np.clip(1.5 * np.percentile(loin[pres], 90) if pres.sum() > 20 else 30, 20, 46))
        a = ((loin < seuil) & plein).astype(np.uint8) * 255
        m = max(3, int(min(bout.shape[:2]) * 0.03) | 1)
        rond = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (m, m))
        a = cv2.morphologyEx(cv2.medianBlur(a, 5), cv2.MORPH_OPEN, rond)          # sans boucher les trous : ce sont les pièces voisines
        nb, zones, stats, _c = cv2.connectedComponentsWithStats(a)
        for z in range(1, nb):
            if stats[z, cv2.CC_STAT_AREA] < 0.06 * max(1, stats[1:, cv2.CC_STAT_AREA].max()):
                a[zones == z] = 0
        a = cv2.erode(a, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)), iterations=max(1, m // 5))
        bout[:, :, 3] = cv2.GaussianBlur(a, (0, 0), max(0.8, min(bout.shape[:2]) * 0.014))
        ch = os.path.join(d, f"photo_{o['id']}.png")
        cv2.imencode(".png", bout)[1].tofile(ch)
        o["plaque"] = ch
        n += 1
    return n


# ------------------------------------------------------------------ l'IA de texte invente et corrige les pièces
CONSIGNE = """You design the EXPLODED VIEW of an object as a list of its real parts. PhilCut builds them in Blender and animates the explosion itself.
Answer with ONE JSON object only (no code, no comment):
{"titre": "short name in the user's language", "fond": "#hex background", "mode": "pile"|"autour", "reglages": {...} (optional), "pieces": [PART, ...]}
"mode": "pile" = the layers lift off upwards one after the other (burger, sandwich, cake, watch, phone, keyboard, shoe, camera lens, pill, book); "autour" = the parts
leave in all directions around a body that stays in place (airplane, car, bicycle, robot, drone, engine, chair, headphones). Follow the user when they say a direction.
"reglages": only what the user asked about the movement: {"ecart": 0.3-2 distance between parts, "penche": -85..85 lean of the line of parts, "hauteur": camera
height in degrees (-40 from below, 70 from above), "duree": seconds, "remonter": true if it comes back whole, "effets": true for dust and sparks, "noms": true to
show the names of the parts, "coupe": true for a cutaway view}
PART = {"id": "short_snake_case", "nom": "name in the user's language", "forme": FORM, "dims": [x, y, z], "pos": [x, y, z] centre of the part when the
object is WHOLE, "rot": [x, y, z] degrees, "etage": number, "sens": [x, y, z] (mode "autour" only: the direction this part leaves, e.g. [0, 1, 0]),
"couleur": "#hex", "couleur2": "#hex" (optional), "matiere": MATERIAL, "detail": {...}, "tourne": degrees per second around its axis (gears, wheels; else 0),
"cercle": {"nombre": n, "rayon": r, "depart": degrees} (optional: n copies of this small part around the vertical axis, radius r from "pos"; screws, bolts, slices,
jewels, studs)}
Units are free, z is up; the camera stands at negative y and looks along +y: x is to the right of the picture.
Mode "pile": the stacking axis is z, the object lies flat with its layers piled along z (a watch lies on its back, dial up). "etage" is the layer, 0 at the bottom,
growing upwards: the same number = leaves together, side by side; every part that must be seen alone has its own number.
Mode "autour": the object stands as in real life, seen from its best side. "etage" 0 = the body that stays (fuselage, frame, chassis, block); then along each
direction a higher number goes further (the spinner further than the propeller, the propeller further than the cowling). Left and right parts have opposite "sens".
FORMS (each fills its dims):
Universal, to build anything:
- "profil": turned around z from its half outline, detail: {"points": [[radius, height], ...] from top to bottom, "lisse": 1 for a soft curve, "creux": 1 if hollow}
  (bottle, glass, vase, bowl, nozzle, knob)
- "contour": flat cut-out silhouette in x-y with a thickness, detail: {"points": [[x, y], ...], "trous": [[x, y, radius], ...], "lisse": 1} (bracket, panel, sole,
  logo plate, leaf, blade, letter-free badge)
- "tube": rod, cable, pipe, lace, handlebar along a path, detail: {"points": [[x, y, z], ...], "epaisseur": 0.005-0.5 of its length, "plat": 1 for a ribbon}
- "coque": smooth body along x from its sections, detail: {"sections": [[x, width, height, vertical shift], ...], "carre": 0-1 boxy} (fuselage, car body, shoe upper,
  fish, boat hull, helmet, mouse)
Ready-made:
- "galette": round slab, rounded rim (bun bottom, patty, tomato slice, disc, lens, glass, coin, lid). detail: "arrondi" 0-1 rim, "bosses" 0-1 irregular
  surface (1 = meat), "trou" 0-0.96 hole (share of the diameter)
- "dome": half ball with a flat underside (bun top, cap, bell). detail: "grains" 0-250 seeds on top, "bosses"; "couleur2" = underside
- "feuille": ruffled leaf (lettuce, petal). "tranche_souple": thin square sheet whose corners hang (cheese, ham). detail: "souple" 0-1
- "filet": line of sauce in loops. detail: "tours". "rondelles": loose soft rings (onion). detail: "nombre"
- "bacon": wavy strip long on x ("couleur2" = fat). "oeuf_plat": fried egg ("couleur2" = yolk). "champignon": mushroom slice. "gouttes": drops, bubbles or splashes
  spread in its box, detail "nombre"
- "engrenage": toothed wheel with spokes, hub and pinion. detail: "dents" 0-160, "rayons" 0-12
- "anneau": ring with sharp edges (case, bezel, rim, gasket, dial ring). detail: "trou" 0-0.96, "dents" knurling 0-160, "reperes" 0-60 raised marks in "couleur2"
- "plaque": flat metal plate with screws and jewels (main plate, bridge, rotor). detail: "secteur" 0.15-1 share of the full circle, "nombre" of holes
- "vis": slotted screw, "boulon": hexagon bolt, both standing on z, head up. "ecrou": hexagon nut. "ressort": coil spring along z, detail "tours", "epaisseur"
- "roulement": ball bearing flat in x-y. "piston": along z, crown up. "bielle": connecting rod long on x. "cylindre_moteur": finned engine cylinder along z
- "chaine", "courroie": closed loop in x-y, long on x. "aiguille": clock hand, blade, long on x, pivot at 20 % of its length. "spirale": flat spiral spring, "tours"
- "aile_profilee": wing, chord on x with its front at +x, span on y, detail "effile" 0-0.9 (also tailplane; fin with "rot" [90, 0, 0])
- "helice_pales": propeller or fan in the y-z plane, axis x, spinner towards +x ("couleur2"), detail "nombre" of blades. "roue_pneu": tyre and rim ("couleur2"), axle on y
- "circuit": printed board with chips, flat in x-y, detail "nombre" of components. "puce": chip with legs. "ecran": screen, frame + lit panel ("couleur2"), flat in x-y
- "objectif": camera lens barrel looking at +z. "semelle": shoe sole, toe at +x, detail "nombre" of treads. "tissu": piece of cloth or leather, detail "bosses" folds
- "flacon": bottle with cap ("couleur2"). "gelule": two-colour capsule standing on z
- "boite": block with soft edges (battery, drawer, brick, body). detail: "arrondi" 0-1. "cylindre", "sphere", "cone", "tore": plain shapes; cylinders stand along z
MATERIALS: {matieres}
RULES
- About {nombre} different entries in "pieces" ("cercle" counts as one). Detail is what makes the result convincing: real inner parts, small parts (screws, springs,
  jewels, seeds, seals, cables), thin parts between the thick ones, varied sizes and colours.
- When WHOLE, the object must look right from outside: parts touch, are centred, in the true order and true proportions; outer shells wrap the inner parts;
  nothing floats and nothing sticks out by mistake. Leave a thin gap above irregular parts (meat, leaves) so the next layer is not pierced.
- True colours, contrasted from one part to the next. Background "#000000" unless the user says otherwise.
- No brand, no logo, no written text."""

PHOTO = """

The PHOTO of the object is attached (cut out, filling the picture). It is THIS object that must come apart: LOOK at it. Same visible parts, same order, same
proportions, same colours, same side facing the camera; invent only the hidden parts, the way such an object is really made. Also give:
- "vue": camera height in degrees from which the photo was taken (0 = at its level, 90 = straight from above), at the top level of the JSON;
- for every part visible in the photo, "photo": [x0, y0, x1, y1], the box of what is VISIBLE of it in the picture, as fractions from 0 to 1, (0, 0) at the top left.
  Be precise: PhilCut puts that piece of the photo on the part. Leave "photo" out for hidden parts."""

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
    """Les pièces de l'objet, inventées d'après la phrase, ou retrouvées d'après la photo (l'objet détouré)."""
    from .brouillon3d import params_3d
    dit = ((texte or "").strip() or "The object of the photo.") + (PHOTO if photo else "")
    return sur_la_photo(_demander(params_3d(params), _consigne(niveau), dit, pour_ia(photo)), photo)


def corriger(params, recette, remarque, niveau="normal", photo=None):
    import json
    from .brouillon3d import params_3d
    r = _demander(params_3d(params, True), _consigne(niveau), "CURRENT OBJECT:\n" + json.dumps(recette, ensure_ascii=False)
                  + "\n\nCHANGE ASKED BY THE USER (keep every other part exactly as it is" + (", with its \"photo\" box and \"vue\"" if photo else "") + "):\n" + remarque,
                  pour_ia(photo))
    if "vue" not in r and "vue" in recette:
        r["vue"] = recette["vue"]
    return sur_la_photo(r, photo)


def pour_ia(photo):
    """L'objet détouré posé sur un gris uni : ses bords transparents deviendraient noirs."""
    if not photo:
        return None
    import os
    import tempfile
    try:
        import cv2
        import numpy as np
        img = cv2.imdecode(np.fromfile(photo, np.uint8), cv2.IMREAD_UNCHANGED)
        if img is None or img.ndim < 3 or img.shape[2] < 4:
            return photo
        a = img[:, :, 3:4].astype(np.float32) / 255
        ch = os.path.join(tempfile.mkdtemp(prefix="eclate-ia-"), "objet.png")
        cv2.imencode(".png", (img[:, :, :3] * a + 170 * (1 - a)).astype(np.uint8))[1].tofile(ch)
        return ch
    except Exception:      # noqa: BLE001 : la photo telle quelle
        return photo


def sur_la_photo(r, photo):
    """Les proportions et l'angle de vue de la photo."""
    if not photo:
        return r
    try:
        import cv2
        import numpy as np
        img = cv2.imdecode(np.fromfile(photo, np.uint8), cv2.IMREAD_UNCHANGED)
        _x, _y, w, h = cv2.boundingRect((img[:, :, 3] > 12).astype(np.uint8)) if img.ndim == 3 and img.shape[2] == 4 else (0, 0, img.shape[1], img.shape[0])
        r["vue"] = max(0.0, min(60.0, float(r.get("vue", 12))))
        return accorder(r, h / max(1, w), r["vue"])
    except Exception:      # noqa: BLE001 : sans mesure, les proportions données par l'IA
        return r


def detourer(photo, dossier):
    """L'objet de la photo sur fond transparent, recadré (gratuit, sur ce poste) ; la photo entière si rien n'est trouvé."""
    from . import atelier_image as AI, eclate_3d as E3
    try:
        import os
        import time
        ch = E3.sujet_pour_pieces(AI.lire(photo), None, dossier)
        neuf = os.path.join(dossier, f"objet_{int(time.time() * 1000)}.png")
        os.replace(ch, neuf)
        return neuf
    except Exception as e:      # noqa: BLE001
        from .journal import ecrire as noter
        noter("éclaté", f"détourage impossible, photo entière : {e}")
        return photo


# ------------------------------------------------------------------ rendus (Blender, gratuit)
FORMATS = ((_("Vertical 9:16"), (9, 16)), (_("Carré 1:1"), (1, 1)), (_("Horizontal 16:9"), (16, 9)))


def taille(ratio, cote=1280):
    a, b = ratio
    k = cote / max(a, b)
    return [int(a * k) // 2 * 2, int(b * k) // 2 * 2]


def _rendre(sc, params=None, progression=None, arret=lambda: False):
    """(dossier temporaire à effacer par l'appelant, images demandées, positions)."""
    import json
    import os
    import shutil
    import tempfile
    from . import blender
    d = tempfile.mkdtemp(prefix="eclate-blender-")
    try:
        plaquettes(sc, d)
        with open(os.path.join(d, "scene.json"), "w", encoding="utf-8") as f:
            json.dump(sc, f)
        blender.rendre(os.path.join(d, "scene.json"), d, params, progression, arret, delai=6 * 3600)
        images = sorted(os.path.join(d, x) for x in os.listdir(d) if x.startswith("img_") and x.endswith(".png"))
        if not images:
            raise RuntimeError(_("Blender n'a rendu aucune image."))
        with open(os.path.join(d, "positions.json"), encoding="utf-8") as f:
            return d, images, json.load(f)
    except BaseException:
        shutil.rmtree(d, ignore_errors=True)
        raise


def _scene(recette, r, cote, **k):
    k.setdefault("noms", bool(r.get("noms")))
    k.setdefault("coupe", bool(r.get("coupe")))
    return scene(recette, taille(r.get("ratio") or (9, 16), cote), r.get("ecart", 1.0), r.get("penche"), r.get("hauteur", 18.0), r.get("duree", 7.0),
                 r.get("remonter", True), photo=r.get("photo"), **k)


def poser_photo(image, photo, fond):
    """L'objet de la photo, tel quel, exactement à la place de l'objet monté de cette image (BGR)."""
    import cv2
    import numpy as np
    src = cv2.imdecode(np.fromfile(photo, np.uint8), cv2.IMREAD_UNCHANGED)
    if src is None or src.ndim < 3:
        return None
    if src.shape[2] == 3:
        src = cv2.cvtColor(src, cv2.COLOR_BGR2BGRA)
    c = np.float32([int(fond[k:k + 2], 16) for k in (5, 3, 1)])
    img = image[:, :, :3]
    H, L = img.shape[:2]
    coin = img[2, 2].astype(np.float32)                         # le fond tel qu'il est rendu
    x, y, w, h = cv2.boundingRect((np.abs(img.astype(np.float32) - coin).max(axis=2) > 9).astype(np.uint8))
    a, b, l, t = cv2.boundingRect((src[:, :, 3] > 12).astype(np.uint8))
    if not (w and l):
        return None
    src = src[b:b + t, a:a + l]
    k = min(w / l, 1.15 * h / t)
    l2, h2 = max(2, round(l * k)), max(2, round(t * k))
    src = cv2.resize(src, (l2, h2), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
    X, Y = int(round(x + w / 2 - l2 / 2)), int(round(y + h - h2))
    out = np.full((H, L, 3), coin if np.abs(coin - c).max() < 40 else c, np.float32)
    x0, y0, x1, y1 = max(0, X), max(0, Y), min(L, X + l2), min(H, Y + h2)
    bout = src[y0 - Y:y1 - Y, x0 - X:x1 - X].astype(np.float32)
    al = bout[:, :, 3:4] / 255
    out[y0:y1, x0:x1] = bout[:, :, :3] * al + out[y0:y1, x0:x1] * (1 - al)
    return out.astype(np.uint8)


def raccorder(fichiers, photo, fond, cadence, retour=True, duree=0.45):
    """1.4.251 (Philippe : « la photo, c'est du tel quel ») : la vidéo commence sur l'objet de la photo, et y revient s'il se remonte ; deux fondus courts."""
    import cv2
    import numpy as np
    n = max(2, round(duree * cadence))
    for liste in ([fichiers[:n]] + ([fichiers[::-1][:n]] if retour else [])):
        vraie = poser_photo(cv2.imread(liste[0]), photo, fond)
        if vraie is None:
            return
        for k, ch in enumerate(liste):
            f = 1 - _doux(0.25, 1, k / n)
            img = cv2.imread(ch).astype(np.float32)
            cv2.imwrite(ch, (vraie * f + img * (1 - f)).astype(np.uint8), [cv2.IMWRITE_PNG_COMPRESSION, 1])


def images(params, recette, reglages, dossier, belles=False, progression=None, arret=lambda: False):
    """[(nom, chemin, positions)] : l'objet monté et ouvert (aperçu) ; « belles » : huit images finies, dont la coupe et l'éclaté avec ses noms."""
    import os
    import shutil
    import time
    import cv2
    from . import effets_eclate as EE
    marque, cote = int(time.time() * 1000), 1280 if belles else 560
    base = _scene(recette, reglages, cote, essai=not belles)
    ouvert = base["ouvert"]
    if not belles:
        suite = [(base, [(_("Monté"), 0.0), (_("Ouvert"), ouvert)])]
    else:
        coupe = _scene(recette, dict(reglages, noms=False, coupe=True, hauteur=max(16.0, reglages.get("hauteur", 18.0))), cote)
        for c in coupe["objets"][0]["cles"]:
            c["rot"] = [0, 0, -24]
        suite = [(base, [(_("Monté"), 0.0), (_("Il s'ouvre"), 0.24 * base["duree"] if reglages.get("remonter", True) else 0.36 * base["duree"]),
                         (_("Ouvert"), ouvert)]),
                 (_scene(recette, dict(reglages, ecart=0.45 * reglages.get("ecart", 1.0)), cote), [(_("Ouvert serré"), ouvert)]),
                 (_scene(recette, dict(reglages, hauteur=42.0), cote), [(_("Ouvert, vu d'en haut"), ouvert)]),
                 (_scene(recette, dict(reglages, hauteur=-16.0), cote), [(_("Ouvert, vu d'en bas"), ouvert)]),
                 (coupe, [(_("Vue en coupe"), 0.0)]),
                 (_scene(recette, dict(reglages, noms=True), cote), [(_("Ouvert, avec les noms"), ouvert)])]
    out = []
    for n, (sc, voulus) in enumerate(suite):
        sc = dict(sc, seulement=[1 + round(t * sc["cadence"]) for _nom, t in voulus])
        sc["seulement"] = [min(k, max(2, round(sc["duree"] * sc["cadence"]))) for k in sc["seulement"]]
        d, _fichiers, pos = _rendre(sc, params, None, arret)
        try:
            for rang, ((nom, t), k) in enumerate(zip(voulus, sc["seulement"])):
                ch = os.path.join(dossier, f"eclate_{marque}_{len(out) + 1}.png")
                shutil.copy2(os.path.join(d, f"img_{k:04d}.png"), ch)
                p = pos["images"][rang]
                if sc.get("photo") and t == 0 and not sc.get("coupe"):           # l'objet monté : la photo elle-même
                    vraie = poser_photo(cv2.imread(ch), sc["photo"], sc["fond"])
                    if vraie is not None:
                        cv2.imwrite(ch, vraie)
                if n == 5 or (not belles and reglages.get("noms") and t):
                    EE.nommer_image(ch, p, recette, ch)
                out.append((nom, ch, p))
        finally:
            shutil.rmtree(d, ignore_errors=True)
        progression and progression((n + 1) / len(suite), _("Image {k} sur {n}", k=len(out), n=sum(len(v) for _s, v in suite)))
    return out


def video(params, recette, reglages, sortie, belle=True, progression=None, arret=lambda: False):
    """La vidéo de l'éclaté (MP4, sans son). Renvoie {"fichier", "nu" (sans les noms, pour l'IA), "ouverte" (image), "donnees" (places et rythme)}."""
    import json
    import os
    import shutil
    from . import effets_eclate as EE, moteur
    sc = _scene(recette, reglages, 1280 if belle else 640, essai=not belle, effets=bool(reglages.get("effets")))
    if not belle:
        sc["cadence"] = 12
    base = os.path.splitext(sortie)[0]
    av = progression or (lambda f, t="": None)
    d, fichiers, pos = _rendre(sc, params, lambda f, t="": av(0.9 * f, t), arret)
    try:
        ouverte = base + "_ouvert.png"
        shutil.copy2(os.path.join(d, f"img_{min(len(fichiers), 1 + round(sc['ouvert'] * sc['cadence'])):04d}.png"), ouverte)
        if sc.get("photo") and not sc.get("coupe"):
            raccorder(fichiers, sc["photo"], sc["fond"], sc["cadence"], bool(reglages.get("remonter", True)))
        if sc.get("effets"):
            EE.poussieres(fichiers, pos, sc, arret)
        moteur.lancer(["-y", "-v", "error", "-framerate", str(sc["cadence"]), "-i", os.path.join(d, "img_%04d.png"), "-c:v", "libx264", "-preset", "medium",
                       "-crf", "16", "-pix_fmt", "yuv420p", "-r", "24", "-movflags", "+faststart", sortie])
    finally:
        shutil.rmtree(d, ignore_errors=True)
    donnees = base + "_places.json"
    with open(donnees, "w", encoding="utf-8") as f:
        json.dump({"positions": pos, "scene": {"duree": sc["duree"], "objets": [sc["objets"][0]]}}, f)
    r = {"fichier": sortie, "nu": sortie, "ouverte": ouverte, "donnees": donnees}
    if reglages.get("noms"):
        r["fichier"] = nommer(sortie, donnees, recette, base + "_noms.mp4", lambda f, t="": av(0.9 + 0.1 * f, t), arret)
    return r


def nommer(video_, donnees, recette, sortie, progression=None, arret=lambda: False):
    """Les noms des pièces sur une vidéo d'éclaté, d'après les places notées par Blender."""
    import json
    from . import effets_eclate as EE
    with open(donnees, encoding="utf-8") as f:
        x = json.load(f)
    return EE.nommer_video(video_, x["scene"], x["positions"], recette, sortie, progression, arret)


def nombre_images(reglages, belle=True):
    return round(float(reglages.get("duree", 7.0)) * (24 if belle else 12))


# ------------------------------------------------------------------ 1.4.251 : le même moteur dans le motion (plans 3D) — relier, pas rajouter
def par_blender(params, plan, pieces=None):
    """Ce plan est-il un éclaté confié à ce moteur ? Oui d'office ; « Comme le Piper du 23/12 » (OmniPart ou volumes simples) reste au choix."""
    from .brouillon3d import est_eclate
    return est_eclate((plan or {}).get("en")) and not pieces and (params or {}).get("motion_pro_eclate", "blender") == "blender"


def prix_plan(params):
    return PRIX_ECRIRE.get((params or {}).get("motion_pro_details") or "riche", 0.18)


def scene_motion(params, plan, taille_, dossier, images_=None, personnages=None, avec_scene=None):
    """La scène d'un plan du motion où un objet s'éclate : les pièces viennent de la recette ; l'image du sujet est son modèle exact. personnages ou décor
    filmé : l'IA place le reste de la scène (avec_scene), l'objet y est une seule chose, « eclate ». Renvoie une scène pour brouillon3d.fabriquer."""
    import os
    from . import jonction as J, motion_pro as MP
    sujet = next(iter(MP.refs_objets(plan, images_ or {})), None)
    v = (images_ or {}).get(sujet) or {}
    photo = v.get("chemin") if v.get("chemin") and os.path.isfile(v["chemin"]) else None
    if photo and not _transparente(photo):
        photo = detourer(photo, dossier)
    if not plan.get("recette"):                              # refaire le brouillon ne repaie pas les pièces
        texte = str(plan["en"]).replace(J.DEROULE, "") + (f"\nThe object is \"{sujet}\": {v.get('en', '')}" if sujet else "")
        plan["recette"] = ecrire(params, texte, (params or {}).get("motion_pro_details") or "riche", photo)
    r, regl = plan["recette"], dict(plan["recette"].get("reglages") or {})
    joint = bool(plan.get("jonction"))
    plus = {"noms": bool((params or {}).get("motion_pro_noms") or regl.get("noms")), "effets": bool((params or {}).get("motion_pro_poussiere") or regl.get("effets"))}
    if avec_scene is not None:
        sc = avec_scene(r)
        sc.update(recette=r, **({"photo": photo} if photo else {}), **{k: True for k, x in plus.items() if x})
        return sc
    sc = scene(r, taille_, regl.get("ecart", 1.0), regl.get("penche"), regl.get("hauteur", r.get("vue", 16.0)), float(plan.get("duree") or 7), regl.get("remonter", True),
               noms=plus["noms"], effets=plus["effets"], coupe=bool(regl.get("coupe")), photo=photo, fixe=joint, tour=0 if joint else 40.0)
    if joint:
        sc["jonction"] = plan["jonction"]
    if r["fond"] == "#000000" and not joint and "black" not in str(plan["en"]).lower():
        sc["fond"] = "#20242b"
    sc.pop("beau", None)                                      # le brouillon reste rapide ; les vraies matières au rendu final
    return sc


def preparer_sujet(params, plan, images_, taille_, dossier):
    """Pour que l'éclaté parte de l'image du film et y revienne : l'objet est détouré (gratuit) s'il ne l'est pas, et un fond de studio est posé si l'animation
    n'a pas de décor. Modifie images_ ; rien pour un plan avec des personnes."""
    import os
    from . import motion_pro as MP
    if not (params or {}).get("motion_pro_raccord", True) or not par_blender(params, plan) or any(MP._personne((images_ or {}).get(i) or {}) for i in plan.get("refs") or []):
        return
    sujet = next(iter(MP.refs_objets(plan, images_)), None)
    if not sujet:
        return
    v = images_[sujet]
    if not _transparente(v["chemin"]):
        neuf = detourer(v["chemin"], dossier)
        if not _transparente(neuf):
            return
        images_[sujet] = dict(v, chemin=neuf)
    if not any(x.get("decor") for x in images_.values()):
        import cv2
        import numpy as np
        L, H = taille_
        yy, xx = np.mgrid[0:H, 0:L]
        d = np.clip(np.hypot((xx - L / 2) / L, (yy - 0.45 * H) / H) / 0.75, 0, 1)[:, :, None]
        fond = np.float32([58, 50, 44]) * (1 - d) + np.float32([20, 16, 14]) * d
        ch = os.path.join(dossier, "fond_studio.png")
        cv2.imencode(".png", (fond + np.random.default_rng(1).uniform(-0.5, 0.5, fond.shape)).astype(np.uint8))[1].tofile(ch)
        images_["studio"] = {"chemin": ch, "decor": True, "telle": True, "en": "the plain dark studio backdrop of the whole animation"}


def _transparente(photo):
    try:
        import cv2
        import numpy as np
        img = cv2.imdecode(np.fromfile(photo, np.uint8), cv2.IMREAD_UNCHANGED)
        return img is not None and img.ndim == 3 and img.shape[2] == 4 and int(img[:, :, 3].min()) < 12
    except Exception:      # noqa: BLE001
        return False


def phrase_video(recette):
    """Dit au modèle vidéo ce que sont les pièces : il voit des volumes, il doit filmer la vraie matière."""
    return ("\n\nTHE EXPLODED OBJECT: every part seen in @Video1 is a real part of the subject; each one keeps its place, size, tilt and movement of @Video1, separate "
            "and whole, in its real material with fine detail. From top to bottom: " + pieces_dites(recette, 24) + ". When the parts come back together the "
            "subject is exactly the one of its reference image.")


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
