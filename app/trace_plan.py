"""1.4.199 : le tracé des déplacements d'un plan (sans interface). On trace sur l'image du plan et vu de dessus ; PhilCut en fait la scène
grise de Blender, sans IA : le trait EST le trajet, la phrase ne dit plus que le reste.

Demande de Philippe (25/12) : « pourrait-on envisager de faire des tracés pour indiquer à Blender que faire, car après la description on
pourrait être déçu » ; choix 3 : les deux vues ensemble. C'est le storyboard et le plan au sol du cinéma, ajoutés quand un plan est complexe ;
le parcours habituel de l'assistant ne change pas.

Repères : mètres ; la caméra est au-dessus de (0, 0) et regarde vers +y ; x à droite ; z vers le haut. Une image donne le sol par sa ligne
d'horizon et la hauteur de la caméra, devinées d'après la taille des personnes encadrées ; les deux se corrigent.
trace = {"duree", "horizon", "hauteur", "focale", "camera", "sujets": [{"id", "nom", "genre", "couleur", "taille", "dims", "regard", "forme",
         "points": [{"x", "y", "z", "t" (fixé, sinon None), "pause", "geste", "expression"}]}]} ; le premier point est la place de départ.
"""
import math
import re
import unicodedata

from .langue import _

CAPTEUR = 36.0                                  # mm : celui de Blender, sur le grand côté de l'image
FOCALE = 35.0
MARCHE, COURSE = 1.2, 2.4                       # m/s : pas naturel ; au-delà de COURSE, la personne court
LOIN = 60.0
MAX_POINTS = 10
CAMERAS = (("fixe", _("Fixe")), ("avance", _("Avance lentement")), ("recule", _("Recule lentement")), ("recule_large", _("Recule jusqu'au plan large")), ("gauche", _("Glisse à gauche")),
           ("droite", _("Glisse à droite")), ("monte", _("Monte")), ("arc", _("Tourne autour")), ("vers_visage", _("Finit près du visage")),
           ("libre", _("Arrivée placée à la main")), ("cadre", _("Garder tout le monde dans le cadre")))
CAMERAS_EN = {"fixe": "locked-off camera, it does not move", "avance": "slow push in", "recule": "slow pull back",
              "recule_large": "steady pull back that ends on a WIDE SHOT of the whole room; what enters the frame is the room of the reference pictures",
              "gauche": "slow tracking to the left", "droite": "slow tracking to the right", "monte": "slow crane up",
              "arc": "slow smooth arc around the main subject, which stays centred while the background slides behind",
              "vers_visage": "one continuous graceful move towards the main person that ends on a MEDIUM CLOSE-UP, the face clearly visible",
              "cadre": "it pulls back smoothly, and turns a little if needed, so that the people stay entirely inside the frame during the whole shot"}
# 1.4.235 (Philippe, 30/12) : ce que chacun regarde, de ce point du trajet jusqu'au suivant ; "" = comme avant, la machine décide
VOIT = (("", _("Automatique")), ("camera", _("La caméra")), ("haut", _("En haut")), ("bas", _("En bas")), ("devant", _("Droit devant")))
FORMES = (("", _("Automatique")), ("oeuf", _("Œuf : l'IA invente la démarche")), ("mannequin", _("Pantin : gestes précis")))
TETE_MAX = 80.0                                 # degrés : au-delà, c'est le corps qui doit tourner
VISEES = ("arc", "vers_visage")                 # 1.4.234 : ces mouvements visent quelqu'un
GESTES = (("", _("Aucun")), ("salut", _("Salue de la main")), ("salut_militaire", _("Salut militaire")), ("tend_main", _("Tend la main")),
          ("prend", _("Prend quelque chose")), ("montre", _("Montre du doigt")), ("presente", _("Présente")), ("parle", _("Parle")),
          ("telephone", _("Téléphone")), ("regarde_gauche", _("Regarde à gauche")), ("regarde_droite", _("Regarde à droite")),
          ("bras_croises", _("Croise les bras")), ("mains_hanches", _("Mains sur les hanches")), ("assis", _("S'assoit")),
          ("assis_jambe", _("S'assoit, une jambe étirée")),
          ("incline", _("S'incline")), ("applaudit", _("Applaudit")), ("leve_bras", _("Lève un bras")), ("bras_leves", _("Lève les bras")),
          ("etire_jambe", _("Etire une jambe")), ("enfile_gant", _("Enfile un gant")))
ASSIS = ("assis", "assis_jambe")
EXPRESSIONS = (("", _("Aucune"), ""), ("sourit", _("Sourit"), "smiles naturally"), ("rit", _("Rit"), "laughs"),
               ("serieux", _("Sérieux"), "serious, focused face"), ("etonne", _("Etonné"), "looks surprised"),
               ("inquiet", _("Inquiet"), "looks worried"), ("emu", _("Emu"), "looks moved, touched"))
REGARDS = (("trajet", _("Dans le sens du trajet")), ("camera", _("Vers la caméra")), ("tq_gauche", _("Trois quarts, vers la gauche")),
           ("tq_droite", _("Trois quarts, vers la droite")), ("dos", _("Dos à la caméra")), ("gauche", _("Vers la gauche")), ("droite", _("Vers la droite")))
TOURNE_EN = {"camera": "body facing the camera", "tq_gauche": "body in three-quarter view, turned slightly towards the left of the frame",
             "tq_droite": "body in three-quarter view, turned slightly towards the right of the frame", "dos": "back to the camera",
             "gauche": "in profile, facing the left of the frame", "droite": "in profile, facing the right of the frame"}
TROP_LOIN = 12.0                                # m : au-delà, dans une pièce, le trait est passé trop près de l'horizon


def ident(nom):
    t = "".join(c for c in unicodedata.normalize("NFD", (nom or "").lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_")[:24] or "sujet"


ASSOIT = re.compile(r"s.assoi|s.assied|s.asseoi|prend(?:re)? place|\bassise?s?\b|\bsits?\b|\bsitting\b", re.I)
SIEGE = [0.5, 0.5, 0.46]                        # m : le siège gris sous qui s'assoit


SE_LEVE = re.compile(r"\bse (?:re)?l[eèé]ve(?:nt)?\b|\bse met(?:tent)? debout\b|\b(?:stands?|gets?|rises?) up\b", re.I)
DEJA_ASSIS = re.compile(r"\bd[eé]j[aà] assise?s?\b|\balready (?:seated|sitting)\b", re.I)


def postures(action):
    """1.4.236 (Philippe, 30/12 : « assise… se lève » : elle marchait dès la première image) : (assise au départ ?, s'assoit à la fin ?)."""
    t = action or ""
    leve, deja = SE_LEVE.search(t), DEJA_ASSIS.search(t)
    if leve:
        return True, bool(ASSOIT.search(t[leve.end():]))
    if deja:
        return True, bool(ASSOIT.search(t[deja.end():]))
    return False, bool(ASSOIT.search(t))


def sassoit(action):
    """La phrase du plan fait-elle asseoir quelqu'un ?"""
    return postures(action)[1]


def partir_de_l_image(trace, action):
    """Un trajet neuf commence comme l'image : assis si la phrase le dit, et un court instant avant de bouger."""
    qui = next((s for s in trace["sujets"] if s["genre"] != "objet"), None)
    if qui and not qui["points"][0].get("pause"):
        assis = postures(action)[0]
        qui["points"][0].update(pause=1.5 if assis else 0.5, **({"geste": "assis"} if assis else {}))
    return trace


class Camera:
    """La caméra qui voit le sol comme l'image : passe d'un point de l'image (fractions) au sol, et retour."""

    def __init__(self, taille, horizon=0.42, hauteur=1.6, focale=FOCALE):
        self.L, self.H = float(taille[0]), float(taille[1])
        self.horizon, self.h, self.focale = horizon, hauteur, focale
        self.f = focale / CAPTEUR * max(self.L, self.H)
        a = math.atan((0.5 - horizon) * self.H / self.f)          # l'horizon au-dessus du centre : elle regarde un peu vers le bas
        self.c, self.s = math.cos(a), math.sin(a)

    def sol_piece(self, u, v, z=0.0, fond=0.0):
        """1.4.236 : le même, sans traverser le mur du fond : derrière un bureau, le sol visible sur l'image est déjà très loin."""
        x, y = self.sol(u, v, z)
        return (x * fond / y, float(fond)) if fond and y > fond else (x, y)

    def sol(self, u, v, z=0.0):
        """Le point (x, y) à la hauteur z sous ce point de l'image ; au-dessus de l'horizon, aussi loin que possible."""
        X, D = (u - 0.5) * self.L / self.f, (v - 0.5) * self.H / self.f
        dy, dz = self.c - D * self.s, -self.s - D * self.c
        k = (z - self.h) / dz if abs(dz) > 1e-6 else -1
        if k <= 0 or k * dy > LOIN:
            k = LOIN / max(0.05, dy)
        return X * k, dy * k

    def ecran(self, x, y, z=0.0):
        """(u, v, profondeur) ; profondeur négative : derrière la caméra."""
        dz = z - self.h
        p = y * self.c - dz * self.s
        if p <= 0.05:
            return 0.5, 2.0, p
        return 0.5 + x / p * self.f / self.L, 0.5 + (-y * self.s - dz * self.c) / p * self.f / self.H, p

    def vers_arrivee(self, duree, arrivee, cible):
        """1.4.235 : du cadre de l'image à la caméra d'arrivée placée à la main. arrivee : {"x", "y", "h", "focale"} ; cible : (x, y, z) ou None
        (elle garde sa direction)."""
        pos, avant = (0.0, 0.0, self.h), (0.0, self.c, -self.s)
        vise = tuple(p + 10 * a for p, a in zip(pos, avant))
        fin = (float(arrivee.get("x", 0.0)), float(arrivee.get("y", 1.0)), float(arrivee.get("h") or self.h))
        bout, zoom = cible or tuple(p + 10 * a for p, a in zip(fin, avant)), float(arrivee.get("focale") or self.focale)
        out = []
        for k in range(25):
            f = k / 24
            s = f * f * (3 - 2 * f)
            out.append({"t": round(f * duree, 3), "pos": [round(a + (b - a) * s, 4) for a, b in zip(pos, fin)],
                        "vise": [round(a + (b - a) * s, 4) for a, b in zip(vise, bout)], "focale": round(self.focale + (zoom - self.focale) * s, 2)})
        return out

    def cles(self, mouvement, duree, suivi=None, cible=None, debut=0.0):
        """Les clefs de la caméra : elle part toujours du cadre exact de l'image ; suivi : [(t, x, y)] de la personne à suivre ;
        cible : (x, y, z) de ce que visent « arc » et « vers_visage » à la fin du plan."""
        def cle(t, pos, vise):
            return {"t": round(t, 3), "pos": [round(a, 4) for a in pos], "vise": [round(a, 4) for a in vise], "focale": self.focale}
        pos, avant = (0.0, 0.0, self.h), (0.0, self.c, -self.s)
        vise = tuple(p + 10 * a for p, a in zip(pos, avant))
        if suivi:
            t0, x0, y0 = suivi[0]
            d = max(1.0, math.hypot(x0, y0))
            return [cle(t, pos, (vise[0] + (x - x0) * 10 / d, vise[1], vise[2])) for t, x, _y in suivi]
        if cible and mouvement in VISEES:
            return self._vers(mouvement, duree, pos, vise, cible, cle, debut if mouvement == "vers_visage" else 0.0)
        pas = {"avance": (0, 0.16 * duree, 0), "recule": (0, -0.16 * duree, 0),
               "recule_large": (0, -min(4.0, 0.5 * duree), 0), "gauche": (-0.2 * duree, 0, 0),
               "droite": (0.2 * duree, 0, 0), "monte": (0, 0, 0.18 * duree)}.get(mouvement, (0, 0, 0))
        fin = tuple(a + b for a, b in zip(pos, pas))
        bout = vise if mouvement == "monte" else tuple(a + b for a, b in zip(vise, pas))
        return [cle(0, pos, vise)] + ([cle(duree, fin, bout)] if any(pas) else [])


    def garder(self, duree, gens, pas=24, recul_max=4.5, marge=0.4):
        """1.4.236 (Philippe, 30/12 : « elle disparaît, la caméra aurait dû dézoomer ») : la caméra part du cadre de l'image et recule juste ce
        qu'il faut ; s'il en faut plus, elle tourne. gens : [fonction t -> (x, y, z, taille)]."""
        dt = duree / pas
        T_ = [k * dt for k in range(pas + 1)]

        def dedans(t, r):
            for g in gens:
                x, y, z, haut = g(t)
                u, _v, p = self.ecran(x, y + r, z)
                tete = self.ecran(x, y + r, z + haut)[1]
                if p <= 0.3 or abs(u - 0.5) > marge or tete < 0.02:
                    return False
            return True
        besoin = [next((r / 10 for r in range(int(recul_max * 10) + 1) if dedans(t, r / 10)), recul_max) for t in T_]

        def suivre(voulu, vitesse, monter):
            """Une courbe qui atteint chaque valeur à temps, sans aller plus vite que `vitesse`, et part de 0."""
            env = list(voulu)
            for k in range(pas - 1, -1, -1):                          # elle s'y prend à l'avance
                env[k] = max(env[k], env[k + 1] - vitesse * dt) if monter else env[k]
            out = [0.0]
            for k in range(1, pas + 1):
                out.append(max(out[-1] - vitesse * dt, min(out[-1] + vitesse * dt, env[k])))
                if monter:
                    out[-1] = max(out[-1], out[-2])                    # elle ne revient pas : pas de va-et-vient
            return [out[0]] + [(a + 2 * b + c) / 4 for a, b, c in zip(out, out[1:], out[2:])] + [out[-1]]
        recul = suivre(besoin, 0.9, True)
        angles = []
        for t, r in zip(T_, recul):
            voulu = 0.0
            bords = [math.atan2(g(t)[0], max(0.3, g(t)[1] + r)) for g in gens]
            demi = math.atan(marge * self.L / self.f)
            if bords and max(bords) > demi:
                voulu = max(bords) - demi
            if bords and min(bords) < -demi:
                voulu = min(bords) + demi if not voulu else (max(bords) + min(bords)) / 2
            angles.append(voulu)
        angles = suivre(angles, math.radians(35), False)
        return [{"t": round(t, 3), "pos": [0.0, round(-r, 4), round(self.h, 4)], "focale": self.focale,
                 "vise": [round(10 * self.c * math.sin(a), 4), round(-r + 10 * self.c * math.cos(a), 4), round(self.h - 10 * self.s, 4)]}
                for t, r, a in zip(T_, recul, angles)]

    def _vers(self, mouvement, duree, pos, vise, cible, cle, debut=0.0):
        """1.4.234 : un arc autour de la cible, ou une approche qui finit à 1,6 m de son visage ; départ et arrivée en douceur."""
        x, y, z = cible
        d0 = max(0.5, math.hypot(x, y))
        a0 = math.atan2(-x, -y)                                  # d'où la caméra regarde la cible, au départ
        out, n = [], 24 if debut else 8
        for k in range(n + 1):
            f = k / n
            s = max(0.0, (f - debut) / (1 - debut))               # debut : elle attend que la personne soit presque arrivée
            s = s * s * (3 - 2 * s)
            if mouvement == "arc":
                a, d, h = a0 + math.radians(28) * s * (1 if x <= 0 else -1), d0, pos[2]
            else:
                a, d, h = a0, d0 + (max(1.6, min(d0, 1.6)) - d0) * s, pos[2] + (z - pos[2]) * s
            ici = (x + math.sin(a) * d, y + math.cos(a) * d, h)
            out.append(cle(f * duree, ici, tuple(v + (c - v) * s for v, c in zip(vise, cible))))
        return out


def deviner_camera(boites, taille=1.72):
    """(horizon, hauteur de la caméra) d'après les personnes debout encadrées en entier : leur hauteur dans l'image dit leur distance."""
    pieds = [(b[3], b[3] - b[1]) for b in boites if b and b[3] < 0.97 and b[3] - b[1] > 0.08]
    if len(pieds) >= 2:
        k = [taille / h for _y, h in pieds]                       # hauteur + k·horizon = k·pieds, pour chacune
        n, sk, skk = len(k), sum(k), sum(a * a for a in k)
        b1, b2 = sum(a * y for a, (y, _h) in zip(k, pieds)), sum(a * a * y for a, (y, _h) in zip(k, pieds))
        det = n * skk - sk * sk
        if det > 0.05 * skk:
            hc, yh = (b1 * skk - b2 * sk) / det, (n * b2 - sk * b1) / det
            if 0.05 <= yh <= 0.7 and 0.6 <= hc <= 6:
                return round(yh, 3), round(hc, 2)
    if pieds:
        yh = sum(y - h * 1.6 / taille for y, h in pieds) / len(pieds)
        return round(min(0.65, max(0.05, yh)), 3), 1.6
    return 0.42, 1.6


def camera(trace, taille):
    return Camera(taille, trace.get("horizon", 0.42), trace.get("hauteur", 1.6), trace.get("focale", FOCALE))


def point(x, y, z=0.0, **k):
    return dict({"x": round(x, 3), "y": round(max(0.4, y), 3), "z": round(z, 2), "t": None, "pause": 0.0, "geste": "", "expression": ""}, **k)


def nouveau(sujets, taille, duree=6.0):
    """Le tracé de départ : chacun à sa place d'après son cadre. sujets : [{"nom", "genre", "couleur", "boite"}] ; sans cadre, la personne
    attend au bord gauche ou droit, hors de l'image (elle entre)."""
    debout = [s["boite"] for s in sujets if s.get("genre") != "objet" and s.get("boite")]
    horizon, hauteur = deviner_camera(debout)
    t = {"duree": float(duree), "horizon": horizon, "hauteur": hauteur, "focale": FOCALE, "camera": "fixe", "sujets": []}
    cam = camera(t, taille)
    vus, dehors = set(), 0
    for s in sujets:
        i = ident(s["nom"])
        while i in vus:
            i = i[:21] + f"_{len(vus)}"
        vus.add(i)
        b, objet = s.get("boite"), s.get("genre") == "objet"
        dims = [0.8, 0.6, 0.8]
        if b:
            u, larg = (b[0] + b[2]) / 2, max(0.02, b[2] - b[0])
            if b[3] >= 0.97 and not objet:                        # coupée par le bas : la largeur des épaules dit la distance
                y = max(0.8, 0.5 * cam.f / (larg * cam.L))
                x = (u - 0.5) * cam.L / cam.f * y
            else:
                x, y = cam.sol(u, max(b[3], cam.horizon + 0.02))
            if objet:
                p = cam.ecran(x, y)[2]
                l = min(30.0, larg * cam.L / cam.f * p)
                dims = [round(l, 2), round(min(4.0, l * 0.5), 2), round(min(12.0, (b[3] - b[1]) * cam.H / cam.f * p), 2)]
        else:
            cote = -1 if dehors % 2 == 0 else 1
            dehors += 1
            y = 5.0 + 0.8 * (dehors // 2)
            x = cote * (0.5 * cam.L / cam.f * y + 0.8)
        t["sujets"].append({"id": i, "nom": s["nom"], "genre": "objet" if objet else "personne", "couleur": s.get("couleur") or "#3b82f6",
                            "taille": 1.72, "dims": dims, "regard": "camera" if not objet else "trajet", "forme": "", "points": [point(x, y)]})
    return t


def accorder(trace, sujets, taille):
    """Un tracé gardé reçoit les personnes ajoutées depuis et perd celles retirées ; les trajets restent."""
    neuf = nouveau(sujets, taille, trace.get("duree", 6.0))
    anciens = {s["nom"].lower(): s for s in trace.get("sujets") or []}
    out = dict(trace, sujets=[dict(anciens[s["nom"].lower()], couleur=s["couleur"]) if s["nom"].lower() in anciens else s for s in neuf["sujets"]])
    return out


# ------------------------------------------------------------------ le trait et le temps
def simplifier(pts, ecart):
    """Le trait à la main levée ramené à ses quelques points utiles (Douglas-Peucker)."""
    if len(pts) < 3:
        return list(pts)
    (x0, y0), (x1, y1) = pts[0], pts[-1]
    n = math.hypot(x1 - x0, y1 - y0)
    d = [abs((x1 - x0) * (y0 - y) - (x0 - x) * (y1 - y0)) / n if n > 1e-9 else math.hypot(x - x0, y - y0) for x, y in pts[1:-1]]
    k = max(range(len(d)), key=d.__getitem__)
    if d[k] <= ecart:
        return [pts[0], pts[-1]]
    return simplifier(pts[:k + 2], ecart)[:-1] + simplifier(pts[k + 1:], ecart)


def trait(pts, ecart):
    """Au plus MAX_POINTS points, départ et arrivée compris."""
    out = simplifier(pts, ecart)
    while len(out) > MAX_POINTS:
        ecart *= 1.4
        out = simplifier(pts, ecart)
    return out


def pente(a, b):
    """La part du morceau où l'on monte (à la fin) ou descend (au début) : on marche au sol jusqu'au pied de l'escalier."""
    dz, plat = abs(b[2] - a[2]), math.hypot(b[0] - a[0], b[1] - a[1])
    return 1.0 if dz < 0.01 or plat < 0.01 else min(1.0, max(0.1, dz * 1.6 / plat))


def courbe(points, pas=12):
    """Le chemin lissé qui passe par tous les points : [[(x, y, z)…] par morceau]."""
    P = [(p["x"], p["y"], p.get("z", 0.0)) for p in points]
    out = []
    for i in range(len(P) - 1):
        a, b, c, d = P[max(0, i - 1)], P[i], P[i + 1], P[min(len(P) - 1, i + 2)]
        bout, r, dz = [], pente(b, c), c[2] - b[2]
        for k in range(pas + 1):
            t = k / pas
            m = min(1.0, max(0.0, (t - (1 - r)) / r if dz > 0 else t / r))
            q = tuple(0.5 * (2 * b[j] + (c[j] - a[j]) * t + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * t * t
                             + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * t ** 3) for j in (0, 1))
            bout.append(q + (b[2] + dz * m,))
        out.append(bout)
    return out


def _long(m):
    return sum(math.dist(a, b) for a, b in zip(m, m[1:]))


def horaires(sujet, duree):
    """[(arrivée, départ)] à chaque point : un pas naturel, plus vite s'il le faut pour tenir dans le plan ; une heure fixée est tenue."""
    pts = sujet["points"]
    longueurs = [_long(m) for m in courbe(pts)]
    allure = MARCHE if sujet["genre"] != "objet" else 2.0
    if not any(p.get("t") is not None for p in pts[1:]):
        fini = 1.6 if pts[-1].get("geste") in ASSIS else 0.3                 # s'asseoir se voit : le temps de le faire
        reste = duree - sum(float(p.get("pause") or 0) for p in pts) - (fini if len(pts) > 1 else 0)
        allure = max(allure, sum(longueurs) / max(0.3, reste))
    out, t = [], 0.0
    for i, p in enumerate(pts):
        if i:
            t += longueurs[i - 1] / allure
            if p.get("t") is not None:
                t = max(out[-1][1] + 0.1, float(p["t"]))
        t = min(t, float(duree))
        dep = min(float(duree), t + float(p.get("pause") or 0))
        out.append((round(t, 3), round(dep, 3)))
        t = dep                          # 1.4.235 : la pause ne comptait pas ; on arrivait avant d'être parti, en courant sur place
    # des points sans heure avant une heure fixée : répartis selon la distance
    i = 1
    while i < len(pts):
        j = i
        while j < len(pts) and pts[j].get("t") is None:
            j += 1
        if j < len(pts) and j > i:
            d0, total = out[i - 1][1], sum(longueurs[i - 1:j]) or 1.0
            pauses = sum(float(p.get("pause") or 0) for p in pts[i:j])
            libre, t = max(0.1, float(pts[j]["t"]) - d0 - pauses), d0
            for k in range(i, j):
                t += libre * longueurs[k - 1] / total
                dep = t + float(pts[k].get("pause") or 0)
                out[k] = (round(t, 3), round(dep, 3))
                t = dep
        i = j + 1
    return out


def ou(sujet, t, duree, _garde=None):
    """(x, y, z, cap en degrés ou None à l'arrêt) à l'instant t."""
    h, morceaux = _garde or (horaires(sujet, duree), courbe(sujet["points"]))
    for i, m in enumerate(morceaux):
        t0, t1 = h[i][1], h[i + 1][0]
        if t <= t0:
            return m[0] + (None,)
        if t < t1:
            vise, fait = _long(m) * (t - t0) / max(1e-6, t1 - t0), 0.0
            for a, b in zip(m, m[1:]):
                d = math.dist(a, b)
                if fait + d >= vise and d > 1e-9:
                    k = (vise - fait) / d
                    cap = math.degrees(math.atan2(b[0] - a[0], -(b[1] - a[1])))      # à 0°, le pantin regarde vers -y (la caméra)
                    return tuple(p + (q - p) * k for p, q in zip(a, b)) + (cap,)
                fait += d
    p = sujet["points"][-1] if morceaux else sujet["points"][0]
    return p["x"], p["y"], p.get("z", 0.0), None


def _tourne(cap, avant):
    """Le même cap, sans tour complet."""
    while cap - avant > 180:
        cap -= 360
    while cap - avant < -180:
        cap += 360
    return cap


def cles(sujet, duree):
    """Les clefs de la scène grise : place, cap et regard final."""
    garde = (horaires(sujet, duree), courbe(sujet["points"]))
    fin = garde[0][-1][0]
    fixe = {"camera": None, "dos": 180.0, "gauche": -90.0, "droite": 90.0}
    p0, pn = sujet["points"][0], sujet["points"][-1]

    def vers(regard, p, defaut):
        if regard in ("camera", "tq_gauche", "tq_droite"):
            return math.degrees(math.atan2(-p["x"], p["y"])) + {"tq_gauche": -45.0, "tq_droite": 45.0}.get(regard, 0.0)
        return fixe.get(regard, defaut) if regard in fixe else defaut
    if len(sujet["points"]) < 2:
        cap = vers(sujet.get("regard"), p0, 0.0)
        return [{"t": 0.0, "pos": [p0["x"], p0["y"], p0["z"]], "rot": [0, 0, round(cap, 1)]}]
    instants = sorted({round(k * max(0.25, duree / 26), 3) for k in range(27) if k * max(0.25, duree / 26) <= duree} | {a for x in garde[0] for a in x} | {float(duree)})
    out, cap = [], None
    premier = next((ou(sujet, t / 40 * duree, duree, garde)[3] for t in range(41) if ou(sujet, t / 40 * duree, duree, garde)[3] is not None), 0.0)
    cap = premier
    for t in instants:
        x, y, z, c = ou(sujet, t, duree, garde)
        ici = sujet["points"][max(k for k in range(len(garde[0])) if k == 0 or garde[0][k][0] <= t + 1e-6)]
        if ici.get("tourne") and ici is not pn and sujet["genre"] != "objet":          # 1.4.236 : son corps tourné, de ce point au suivant
            cap = _tourne(vers(ici["tourne"], {"x": x, "y": max(0.3, y)}, cap), cap)
        elif c is not None:
            cap = _tourne(c, cap)
        elif t >= fin + 0.2 and sujet["genre"] != "objet":
            cap = _tourne(vers(sujet.get("regard"), pn, cap), cap)
        out.append({"t": t, "pos": [round(x, 3), round(y, 3), round(z, 3)], "rot": [0, 0, round(cap, 1)]})
    return out[:40]


# ------------------------------------------------------------------ 1.4.235 : où chacun regarde, et la caméra d'arrivée
def _entre(cles_, t, champ):
    """La valeur d'une suite de clefs à l'instant t."""
    a = next((c for c in reversed(cles_) if c["t"] <= t), cles_[0])
    b = next((c for c in cles_ if c["t"] > t), a)
    k = (t - a["t"]) / (b["t"] - a["t"]) if b["t"] > a["t"] else 0.0
    if not isinstance(a[champ], (list, tuple)):
        return a[champ] + (b[champ] - a[champ]) * k
    return [p + (q - p) * k for p, q in zip(a[champ], b[champ])]


def yeux(sujet, fini=False):
    """La hauteur du visage (ou du milieu d'un objet) au-dessus de ses pieds."""
    if sujet["genre"] == "objet":
        return sujet["dims"][2] / 2
    return sujet["taille"] * (0.68 if fini and sujet["points"][-1].get("geste") in ASSIS else 0.92)


def _choix(p):
    return bool(p.get("voit") or any(p.get("tete") or ()))


def regards(trace, sujet, cles_camera):
    """[{"t", "rot": [baisser, pencher, tourner]}] de la tête, là où l'on a choisi ; [] si tout est resté automatique."""
    from .mannequin import PAS_TETE
    d = float(trace["duree"])
    if sujet["genre"] == "objet" or not any(_choix(p) for p in sujet["points"]):
        return []
    h, corps = horaires(sujet, d), cles(sujet, d)
    garde = (h, courbe(sujet["points"]))
    autres = {s["id"]: (s, (horaires(s, d), courbe(s["points"]))) for s in trace["sujets"]}
    out = []
    for n in range(int(round(d / PAS_TETE)) + 1):
        t = min(d, n * PAS_TETE)
        i = max(k for k in range(len(h)) if k == 0 or h[k][0] <= t + 1e-6)
        p = sujet["points"][i]
        if not _choix(p):
            continue
        v, plus = p.get("voit") or "", list(p.get("tete") or (0, 0, 0))
        x, y, z, _c = ou(sujet, t, d, garde)
        ici = (x, y, z + yeux(sujet, t >= h[-1][0]))
        cible = None
        if v == "camera":
            cible = _entre(cles_camera, t, "pos")
        elif v.startswith("s:") and v[2:] in autres and v[2:] != sujet["id"]:
            s, g = autres[v[2:]]
            a = ou(s, t, d, g)
            cible = (a[0], a[1], a[2] + yeux(s, t >= g[0][-1][0]))
        tourne, baisse = 0.0, {"haut": -30.0, "bas": 32.0}.get(v, 0.0)
        if cible:
            dx, dy = cible[0] - ici[0], cible[1] - ici[1]
            tourne = _tourne(math.degrees(math.atan2(dx, -dy)) - _entre(corps, t, "rot")[2], 0.0)
            baisse = math.degrees(math.atan2(ici[2] - cible[2], max(0.2, math.hypot(dx, dy))))
        out.append({"t": round(t, 3), "rot": [round(max(-50.0, min(50.0, baisse - plus[1])), 1), round(max(-40.0, min(40.0, plus[2])), 1),
                                              round(max(-TETE_MAX, min(TETE_MAX, tourne + plus[0])), 1)], "loin": abs(tourne) > TETE_MAX + 25})
    return out


def principal(trace):
    return next((s for s in trace["sujets"] if s["genre"] != "objet"), None) or (trace["sujets"] or [None])[0]


def visee(trace):
    """(x, y, z) de ce que la caméra regarde à l'arrivée : la personne choisie, sinon la première ; None si elle garde sa direction."""
    v = (trace.get("arrivee") or {}).get("vise") or "" if trace.get("camera") == "libre" else ""
    if v == "devant":
        return None
    s = next((x for x in trace["sujets"] if x["id"] == v), None) or principal(trace)
    if s is None:
        return None
    x, y, z, _c = ou(s, float(trace["duree"]), float(trace["duree"]))
    return x, y, z + yeux(s, True)


def arrivee_proposee(trace):
    """La caméra d'arrivée avant qu'on la tire : à mi-chemin de la personne principale."""
    v = visee(trace) or (0.0, 5.0, 1.5)
    return {"x": round(v[0] * 0.5, 2), "y": round(max(0.3, v[1] * 0.5), 2), "h": None, "focale": None, "vise": ""}


def camera_en(trace, cam):
    """Le trajet de la caméra d'arrivée, en mots."""
    a = dict(arrivee_proposee(trace), **(trace.get("arrivee") or {}))
    dits = [f"{abs(v):.1f} m {plus if v > 0 else moins}" for v, plus, moins in
            ((a["y"], "forward", "backward"), (a["x"], "to the right", "to the left"), ((a.get("h") or cam.h) - cam.h, "up", "down")) if abs(v) >= 0.15]
    s = next((x for x in trace["sujets"] if x["id"] == a.get("vise")), None) or principal(trace)
    zoom = (a.get("focale") or cam.focale) / cam.focale
    return ("one continuous smooth move" + (", " + ", ".join(dits) if dits else ", on the spot") +
            (", slowly zooming in" if zoom > 1.08 else ", slowly zooming out" if zoom < 0.92 else "") +
            (f", turning to keep {s['nom']} in the picture all along and ending framed on {s['nom']}" if s and a.get("vise") != "devant" else ", keeping its direction"))


def gestes(sujet, duree):
    """Ce que fait le pantin : il marche (court, monte) entre les points, et fait son geste à chaque arrêt."""
    h, m = horaires(sujet, duree), courbe(sujet["points"])
    out = []
    for i, p in enumerate(sujet["points"]):
        g = p.get("geste") or "debout"
        dernier = i == len(sujet["points"]) - 1
        if i == 0 and (dernier or h[0][1] > 0) or i and (dernier or h[i][1] > h[i][0]):
            out.append({"t": h[i][0], "geste": g})
        if not dernier:
            v = _long(m[i]) / max(0.05, h[i + 1][0] - h[i][1])
            suit, plat = sujet["points"][i + 1], "court" if v > COURSE else "marche"
            dz = suit.get("z", 0) - p.get("z", 0)
            t0, t1 = h[i][1], h[i + 1][0]
            r = pente((p["x"], p["y"], p.get("z", 0)), (suit["x"], suit["y"], suit.get("z", 0)))
            if abs(dz) <= 0.15:
                out.append({"t": t0, "geste": plat})
            elif dz > 0:
                out += ([{"t": t0, "geste": plat}] if r < 1 else []) + [{"t": round(t1 - (t1 - t0) * r, 3), "geste": "monte"}]
            else:
                out += [{"t": t0, "geste": "monte"}] + ([{"t": round(t0 + (t1 - t0) * r, 3), "geste": plat}] if r < 1 else [])
    return out


def _dans(m, p, marge=0.0):
    """Ce point touche-t-il ce meuble, vu de dessus ?"""
    return abs(p["x"] - m["x"]) <= m["dims"][0] / 2 + marge and abs(p["y"] - m["y"]) <= m["dims"][1] / 2 + marge


def ecart(m, x, y):
    """La distance (m) de ce point du sol au bord de ce meuble ; 0 dessus."""
    return math.hypot(max(0.0, abs(x - m["x"]) - m["dims"][0] / 2), max(0.0, abs(y - m["y"]) - m["dims"][1] / 2))


def coupes(trace, taille):
    """1.4.246 : les meubles près desquels on passe et que l'image de départ coupe : leur longueur est une estimation, à vérifier. Un tracé d'avant
    ne le disait pas : un meuble qui s'arrête pile au bord de l'image était pris pour entier."""
    d, cam, out = float(trace["duree"]), camera(trace, taille), []
    lieux, departs = [], []
    for s in trace["sujets"]:
        if s["genre"] != "objet" and len(s["points"]) > 1:
            departs.append(s["points"][0])
            garde = (horaires(s, d), courbe(s["points"]))
            lieux += [ou(s, d * k / 50, d, garde)[:2] for k in range(51)]
    for m in trace.get("decor") or []:
        if m.get("regle") or not lieux or any(_dans(m, p, 0.3) for p in departs) or min(ecart(m, x, y) for x, y in lieux) > 1.3:
            continue
        avant = max(0.3, m["y"] - m["dims"][1] / 2)
        bords = [0.5 + (m["x"] + k * m["dims"][0] / 2) / avant * cam.f / cam.L for k in (-1, 1)]
        if m.get("coupe") or abs(bords[0]) < 0.05 or abs(bords[1] - 1) < 0.05:
            out.append(m)
    return out


def _gens(trace):
    """Qui la caméra « garder dans le cadre » doit montrer : ceux qui bougent, sinon tout le monde. [t -> (x, y, z, taille)]"""
    d, S = float(trace["duree"]), [s for s in trace["sujets"] if s["genre"] != "objet"]
    S = [s for s in S if len(s["points"]) > 1] or S
    out = []
    for s in S:
        garde = (horaires(s, d), courbe(s["points"]))
        out.append(lambda t, s=s, garde=garde: ou(s, t, d, garde)[:3] + (s["taille"],))
    return out


def _a_l_ecran(cam, cles_cam, t, x, y):
    """(u, distance) d'un point du sol vu par la caméra telle qu'elle est à l'instant t ; u : 0 à gauche de l'image, 1 à droite."""
    p, v = _entre(cles_cam, t, "pos"), _entre(cles_cam, t, "vise")
    a = math.atan2(v[0] - p[0], v[1] - p[1])
    dx, dy = x - p[0], y - p[1]
    loin, cote = dx * math.sin(a) + dy * math.cos(a), dx * math.cos(a) - dy * math.sin(a)
    return 0.5 + cote / max(0.05, loin) * cam.f * _entre(cles_cam, t, "focale") / cam.focale / cam.L, loin


def sorties(trace, taille):
    """1.4.236 : [(nom, instant)] de ceux que la caméra ne voit plus en cours de plan (la caméra réelle, quel que soit son mouvement)."""
    d, cam, out = float(trace["duree"]), camera(trace, taille), []
    k = scene_camera(trace, taille)
    for s in trace["sujets"]:
        if s["genre"] == "objet" or len(s["points"]) < 2:
            continue
        garde, dedans = (horaires(s, d), courbe(s["points"])), False
        for n in range(int(d * 4) + 1):
            t = n / 4
            x, y, _z, _c = ou(s, t, d, garde)
            u, loin = _a_l_ecran(cam, k, t, x, y)
            vu = loin > 0.3 and 0 <= u <= 1
            if dedans and not vu:
                out.append((s["nom"], t))
                break
            dedans = dedans or vu
    return out


def seulement_marche(s):
    """1.4.247 (Philippe, 01/01 : « œuf par défaut si que mouvement, sinon pantin ») : elle se déplace, à plat, sans aucun geste."""
    P = s["points"]
    return len(P) > 1 and not any(p.get("geste") or p.get("tete") for p in P) and max(p.get("z", 0) for p in P) - min(p.get("z", 0) for p in P) <= 0.15


def scene(trace, taille):
    """La scène de brouillon3d : aucun mot d'IA, seulement le tracé."""
    d = float(trace["duree"])
    cam = camera(trace, taille)
    objets, pantins, a_regarder = [], 0, []
    for s in trace["sujets"]:
        o = {"id": s["id"], "couleur": s["couleur"], "cles": cles(s, d)}
        if s["genre"] == "objet":
            o.update(forme="cube", dims=s["dims"])
            for c in o["cles"]:
                c["pos"][2] = round(c["pos"][2] + s["dims"][2] / 2, 3)
                if len(s["points"]) < 2:
                    c["rot"] = [0, 0, 0]
        else:
            forme = s.get("forme") or ("mannequin" if pantins < 4 and not seulement_marche(s) else "oeuf")
            pantins += forme == "mannequin"
            o.update(forme=forme, taille=s["taille"], gestes=gestes(s, d), fiche=s["id"])
            if any(_choix(p) for p in s["points"]):
                a_regarder.append((o, s))
            for n, siege in enumerate(p for p in s["points"] if p.get("geste") in ASSIS):      # 1.4.229 (« qu'il sache s'asseoir sur un meuble »)
                if any(_dans(m, siege, 0.6) for m in trace.get("decor") or []):
                    continue                               # il y a déjà un vrai meuble en gris à cet endroit
                objets.append({"id": f"siege_{n or ''}{s['id']}"[:30], "couleur": "#8a8f98", "forme": "cube", "dims": SIEGE,
                               "cles": [{"t": 0.0, "pos": [siege["x"], siege["y"], round(siege.get("z", 0.0) + SIEGE[2] / 2, 3)], "rot": [0, 0, 0]}]})
        objets.append(o)
    for n, m in enumerate(trace.get("decor") or []):        # 1.4.236 : les meubles de l'image, en gris
        objets.append({"id": f"meuble_{n}_{ident(m['nom'])}"[:30], "couleur": "#a3a7ad", "forme": "cube", "dims": m["dims"],
                       "cles": [{"t": 0.0, "pos": [m["x"], m["y"], round(m.get("z", 0.0) + m["dims"][2] / 2, 3)], "rot": [0, 0, 0]}]})
    suivi = None
    if str(trace.get("camera") or "").startswith("suit:"):
        s = next((x for x in trace["sujets"] if x["id"] == trace["camera"][5:]), None)
        if s and len(s["points"]) > 1:
            suivi = [(c["t"], c["pos"][0], c["pos"][1]) for c in cles(s, d)]
    L, H = taille
    q = 1280 / max(L, H)
    cible, debut = None, 0.0
    if trace.get("camera") in VISEES:
        cible, s = visee(trace), principal(trace)
        if s and sum(_long(m) for m in courbe(s["points"])) > 3.0:      # 1.4.236 : un long trajet : elle ne s'approche qu'à la fin
            debut = min(0.75, 0.75 * horaires(s, d)[-1][0] / d)
    cles_cam = cam.vers_arrivee(d, dict(arrivee_proposee(trace), **(trace.get("arrivee") or {})), visee(trace)) if trace.get("camera") == "libre" else \
        cam.garder(d, _gens(trace)) if trace.get("camera") == "cadre" else cam.cles(trace.get("camera"), d, suivi, cible, debut)
    tient = trace.get("camera") in VISEES or (trace.get("camera") == "libre" and (trace.get("arrivee") or {}).get("vise") != "devant")
    if tient and len(cles_cam) > 2:      # 1.4.236 : le visé reste dans l'image pendant qu'il marche ; 1.4.238 : aussi vers l'arrivée placée à la main
        vise = next((x for x in trace["sujets"] if trace.get("camera") == "libre" and x["id"] == (trace.get("arrivee") or {}).get("vise")), None)
        g = next(iter(_gens(dict(trace, sujets=[vise]) if vise else trace)), None)
        for k in cles_cam[1:] if g else []:
            demi = math.atan(0.4 * cam.L / (cam.f * k["focale"] / cam.focale))
            x, y = g(k["t"])[:2]
            p, v = k["pos"], k["vise"]
            a, loin = math.atan2(v[0] - p[0], v[1] - p[1]), math.hypot(v[0] - p[0], v[1] - p[1])
            ecart = _tourne(math.degrees(math.atan2(x - p[0], y - p[1]) - a), 0.0)
            if abs(ecart) > math.degrees(demi) and loin > 0.1:
                a += math.radians(ecart) - math.copysign(demi, ecart)
                k["vise"] = [round(p[0] + loin * math.sin(a), 4), round(p[1] + loin * math.cos(a), 4), v[2]]
    for o, s in a_regarder:
        o["regards"] = [{"t": r["t"], "rot": r["rot"]} for r in regards(trace, s, cles_cam)]
    return {"duree": d, "cadence": 24, "taille": [int(L * q), int(H * q)], "sol": True, "camera_exacte": True, "objets": objets,
            "camera": {"cles": cles_cam}, "principal": next((o["id"] for o in objets if not o["id"].startswith(("siege_", "meuble_"))), "")}


def scene_camera(trace, taille):
    """Les clefs de la caméra seules (pour dessiner et vérifier les regards)."""
    return scene(dict(trace, sujets=[dict(s, points=[{k: v for k, v in p.items() if k not in ("voit", "tete")} for p in s["points"]])
                                     for s in trace["sujets"]]), taille)["camera"]["cles"]


# ------------------------------------------------------------------ ce que l'on vérifie, et ce que l'on dit
def alertes(trace, taille):
    """Ce qui ferait rater le plan, vu avant de payer : trop vite, on se rentre dedans, on traverse un objet, on sort de l'image."""
    d, out = float(trace["duree"]), []
    garde = {s["id"]: (horaires(s, d), courbe(s["points"])) for s in trace["sujets"]}
    cam = camera(trace, taille)
    for s in trace["sujets"]:
        h, m = garde[s["id"]]
        if s["genre"] != "objet":
            v = max([_long(b) / max(0.05, h[i + 1][0] - h[i][1]) for i, b in enumerate(m)] or [0])
            if v > COURSE:
                out.append(_("{n} court ({v} km/h) : raccourcissez le trait ou allongez le plan.", n=s["nom"], v=round(v * 3.6)))
            if s.get("forme") == "oeuf" and any(p.get("geste") for p in s["points"]):
                out.append(_("{n} est un œuf : il ne fait pas de geste et ne s'assoit pas dans le gris (c'est dit en mots à l'IA). Pour un geste "
                             "précis, choisissez le pantin.", n=s["nom"]))
            if any(r["loin"] for r in regards(trace, s, scene_camera(trace, taille))):
                out.append(_("{n} : trop de côté pour la tête seule ; tournez aussi le corps (« Finit tourné »).", n=s["nom"]))
        if h[-1][1] >= d and any(p.get("t") is not None and p["t"] > d for p in s["points"]):
            out.append(_("{n} : une heure est après la fin du plan.", n=s["nom"]))
    if trace.get("camera") == "libre":
        a = dict(arrivee_proposee(trace), **(trace.get("arrivee") or {}))
        for s in trace["sujets"]:
            x, y, _z, _c = ou(s, d, d, garde[s["id"]])
            pres = math.hypot(x - a["x"], y - a["y"]) - (max(s["dims"][:2]) / 2 if s["genre"] == "objet" else 0.25)
            if pres < 0.5:
                out.append(_("La caméra arrive sur {n} : éloignez-la un peu.", n=s["nom"]))
    n = int(d * 5)
    lieux = {s["id"]: [ou(s, k / 5, d, garde[s["id"]]) for k in range(n + 1)] for s in trace["sujets"]}
    S = trace["sujets"]
    for a in range(len(S)):
        for b in range(a + 1, len(S)):
            if len(S[a]["points"]) < 2 and len(S[b]["points"]) < 2:
                continue                                          # deux immobiles : c'est l'image, pas un défaut
            for k in range(n + 1):
                p, q = lieux[S[a]["id"]][k], lieux[S[b]["id"]][k]
                if abs(p[2] - q[2]) > 1.0:
                    continue
                obj = S[b] if S[b]["genre"] == "objet" else S[a] if S[a]["genre"] == "objet" else None
                if obj is None:
                    touche = math.hypot(p[0] - q[0], p[1] - q[1]) < 0.45
                else:
                    touche = max(abs(p[0] - q[0]) - obj["dims"][0] / 2, abs(p[1] - q[1]) - obj["dims"][1] / 2) < 0.1
                    touche = touche and max(p[2], q[2]) < 0.15       # il monte dessus (escalier) : voulu
                if touche:
                    out.append(_("{a} et {b} se touchent à {t} s.", a=S[a]["nom"], b=S[b]["nom"], t=f"{k / 5:.1f}".replace(".", ",")))
                    break
    for s in S:                                                 # 1.4.236 : les meubles lus sur l'image, et la profondeur de la pièce
        if s["genre"] == "objet":
            continue
        if len(s["points"]) > 1 and max(p[1] for p in lieux[s["id"]]) > max(TROP_LOIN, 1.6 * s["points"][0]["y"]) and not trace.get("fond"):
            out.append(_("{n} s'en va à {d} m : trop loin pour une pièce. Rapprochez ce point sur la vue de dessus.", n=s["nom"],
                         d=round(max(p[1] for p in lieux[s["id"]]))))
        m = next((m for p in lieux[s["id"]] for m in trace.get("decor") or [] if len(s["points"]) > 1 and p[2] < 0.15
                  and _dans(m, {"x": p[0], "y": p[1]}, -0.12) and not _dans(m, s["points"][0], 0.3) and not _dans(m, s["points"][-1], 0.3)), None)
        if m:
            out.append(_("{n} traverse : {m}. Faites le tour sur la vue de dessus.", n=s["nom"], m=m["nom"]))
    for m in coupes(trace, taille):
        out.append(_("{m} : coupé par le bord de l'image, sa longueur est estimée. Si le trait jaune ne suit pas la photo, tirez ses carrés blancs sur la vue de dessus.",
                     m=m["nom"].capitalize()))
    if trace.get("camera", "fixe") not in ("fixe", "cadre"):
        out += [_("{n} sort du cadre à {t} s : caméra « Garder tout le monde dans le cadre » ?", n=n, t=f"{t:.1f}".replace(".", ","))
                for n, t in sorties(trace, taille)]
    if trace.get("camera", "fixe") == "fixe":
        for s in S:
            if s["genre"] == "objet" or len(s["points"]) < 2:
                continue
            x, y, z, _c = lieux[s["id"]][-1]
            u, _v, p = cam.ecran(x, y, z + 1)
            if p <= 0.05 or not 0 <= u <= 1:
                out.append(_("{n} finit hors de l'image (voulu ?).", n=s["nom"]))
    return out


def _ou_en(cam, cles_cam, t, x, y):
    """1.4.239 (Philippe, 31/12 : « la vidéo n'a pas respecté le nouveau chemin ») : la place à l'écran À CET INSTANT. Elle était comptée depuis la
    caméra de départ : le texte disait « hors de l'image » là où le gris la montrait."""
    u, loin = _a_l_ecran(cam, cles_cam, t, x, y)
    if loin <= 0.05 or not -0.02 <= u <= 1.02:
        return "off screen " + ("left" if u < 0.5 else "right")
    return ("left" if u < 0.36 else "right" if u > 0.64 else "centre") + " of the picture" + (
        ", foreground" if loin < 3.5 else ", background" if loin > 9 else "")


def _pres_en(trace, x, y, depart):
    """À côté de quels meubles, vus de la caméra de départ : « behind the wooden desk ». Deux au plus, le plus grand d'abord."""
    out = []
    for m in trace.get("decor") or []:
        l, p = m["dims"][0] / 2, m["dims"][1] / 2
        dx, dy = x - m["x"], y - m["y"]
        loin = math.hypot(max(0.0, abs(dx) - l), max(0.0, abs(dy) - p))
        if loin > 1.4 or _dans(m, depart, 0.3):
            continue
        face, bout = "behind" if dy > 0 else "in front of", "right" if dx > 0 else "left"
        cote = f"{face} " if abs(dx) < l else f"the {'back' if dy > 0 else 'front'} {bout} corner of " if abs(dy) > p else f"the {bout} end of "
        out.append((-l * p, cote, "the " + (m.get("en") or m["nom"]).split(" with ")[0]))
    out.sort()
    return (out[0][1] + out[0][2] + (", next to " + out[1][2] if len(out) > 1 else "")) if out else ""


def _sens_en(cam, cles_cam, t, a, b):
    """Comment on la voit marcher de a vers b à l'instant t : de dos, de face ou de profil."""
    p = _entre(cles_cam, t, "pos")
    va, vu = math.atan2(b["x"] - a["x"], b["y"] - a["y"]), math.atan2((a["x"] + b["x"]) / 2 - p[0], (a["y"] + b["y"]) / 2 - p[1])
    e = _tourne(math.degrees(va - vu), 0.0)
    return "away from the camera, seen from behind" if abs(e) < 50 else "towards the camera, seen from the front" if abs(e) > 130 else \
        "across the picture from left to right" if e > 0 else "across the picture from right to left"


def _voit_en(p, trace):
    """Où regarde la personne à partir de ce point, en anglais ; "" si automatique."""
    v, t = p.get("voit") or "", list(p.get("tete") or (0, 0, 0))
    nom = next((s["nom"] for s in trace["sujets"] if v == "s:" + s["id"]), "")
    dits = [{"camera": "looks straight at the camera", "haut": "looks up", "bas": "looks down", "devant": "looks straight ahead"}.get(v, f"looks at {nom}" if nom else "")]
    dits += [f"head {mot}" for x, mot in ((t[0], "turned a little more to " + ("the left" if t[0] > 0 else "the right")),
                                          (t[1], "raised" if t[1] > 0 else "lowered"), (t[2], "tilted to one side")) if abs(x) >= 8]
    return ", ".join(x for x in dits if x)


def en_mots(trace, taille, court=False):
    """Le tracé en anglais pour l'IA vidéo : qui va où et quand, les gestes et les expressions (le pantin n'a pas de visage). court : seulement les
    trajets et la caméra, sans un mot du brouillon (ajouté tel quel à la fin de la consigne)."""
    from .mannequin import GESTES as MG
    d, cam, out = float(trace["duree"]), camera(trace, taille), []
    cc = scene_camera(trace, taille)
    exp = {k: en for k, _l, en in EXPRESSIONS}
    MG = dict(MG, assis="sits down on the seat of the set that stands there (the small grey cube of the draft is that real chair, armchair or sofa) and "
                        "stays seated, back upright, feet on the floor")
    MG["assis_jambe"] = MG["assis"].replace("feet on the floor", "one leg stretched straight out in front")
    for s in trace["sujets"]:
        h, P = horaires(s, d), s["points"]
        assis = P[0].get("geste") in ASSIS and len(P) > 1 and s["genre"] != "objet"
        t = [f"{s['nom']} starts {_ou_en(cam, cc, 0.0, P[0]['x'], P[0]['y'])}" + (", in exactly the seated or leaning pose of the first frame" if assis else "")]
        for i, p in enumerate(P):
            if i:
                haut = p.get("z", 0) - P[i - 1].get("z", 0)
                pres = _pres_en(trace, p["x"], p["y"], P[0]) if s["genre"] != "objet" else ""
                sens = " " + _sens_en(cam, cc, (h[i - 1][1] + h[i][0]) / 2, P[i - 1], p) + "," if s["genre"] != "objet" and abs(haut) <= 0.15 and \
                    math.hypot(p["x"] - P[i - 1]["x"], p["y"] - P[i - 1]["y"]) > 0.5 else ""
                t.append(f"{'moves' if s['genre'] == 'objet' else 'climbs' if haut > 0.15 else 'goes down' if haut < -0.15 else 'walks'}{sens} to {pres + ', ' if pres else ''}"
                         f"the {_ou_en(cam, cc, h[i][0], p['x'], p['y'])}, arriving at {h[i][0]:.1f} seconds".replace("the off screen", "off screen"))
            geste = "" if assis and not i else "" if p.get("voit") and str(p.get("geste")).startswith("regarde_") else p.get("geste") or ""      # « Regarde » décide
            faits = [x for x in (MG.get(geste, ""), exp.get(p.get("expression") or "", ""), _voit_en(p, trace),
                                  TOURNE_EN.get(p.get("tourne") if i < len(P) - 1 else s.get("regard") if len(P) > 1 else "", "")) if x]
            if faits and s["genre"] != "objet" and not court:
                t.append(f"there: {' ; '.join(faits)}")
            if court and i and i == len(P) - 1 and s["genre"] != "objet" and TOURNE_EN.get(s.get("regard") or ""):
                t.append("then stops and ends with the " + TOURNE_EN[s["regard"]] if TOURNE_EN[s["regard"]].startswith("b") else "then stops and ends " + TOURNE_EN[s["regard"]])
            if p.get("pause") and i < len(P) - 1:
                t.append(f"holds that pose, then calmly rises to standing until {h[i][1]:.1f} seconds, and only then starts walking" if assis and not i
                         else f"waits until {h[i][1]:.1f} seconds")
        if len(P) < 2:
            t.append("stays in place")
        out.append(", ".join(t) + ".")
    if trace.get("decor") and not court:
        out.append("The plain grey boxes of the draft are the real furniture already visible in the first frame (" + ", ".join(
            m.get("en") or m["nom"] for m in trace["decor"]) + "): they stay where they are with their real look, and people walk around them.")
    if trace.get("decor") and any(len(s["points"]) > 1 and s["genre"] != "objet" for s in trace["sujets"]):
        out.append("Every piece of furniture stays solid, whole and in its place; the feet stay on the free floor, with a clear gap between the body and the "
                   "furniture all along the walk.")
    c = str(trace.get("camera") or "fixe")
    suivi = next((s["nom"] for s in trace["sujets"] if c == "suit:" + s["id"]), "")
    out.append("Camera: " + (camera_en(trace, cam) if c == "libre" else f"it pans to follow {suivi}" if suivi else CAMERAS_EN.get(c, CAMERAS_EN["fixe"])) + ".")
    return "\n".join(out)


BOUGE = re.compile(r"\b(?:march|avanc|recul|entr(?:e|ent|er)\b|sort(?:ent|ir)?\b|mont(?:e|ent|er)\b|descend|cour(?:t|ent|ir)\b|travers|rejoi|"
                   r"approch|s.eloign|contourn|crois(?:e|ent)\b|pass(?:e|ent)\b|se dirig|arriv|quitt|suit\b|suivent|roul|demarr|fait le tour|"
                   r"walk|run(?:s|ning)?\b|enter|leav|climb|cross|approach|goes?\b|moves?\b)")


def complexe(action, noms):
    """Un plan où le déplacement risque de rater : plusieurs déplacements, ou quelqu'un qui bouge parmi d'autres. "" sinon, ou la raison."""
    t = "".join(c for c in unicodedata.normalize("NFD", (action or "").lower()) if unicodedata.category(c) != "Mn").replace("’", "'")
    n = len(BOUGE.findall(t))
    if n >= 2:
        return _("plusieurs déplacements")
    if n and len(noms) >= 2:
        return _("un déplacement parmi {n} personnes ou objets", n=len(noms))
    return ""


# ------------------------------------------------------------------ un plan de l'assistant vidéo
COULEURS = ("#3b82f6", "#e5484d", "#2fa36b", "#c98a00", "#a855f7", "#0ea5e9", "#f97316", "#64748b")        # celles des cartes et des cadres


_vus = {}


def gens_sur_l_image(chemin):
    """1.4.236 (Philippe, 30/12 : « au milieu de l'image et non à sa vraie place ») : les cadres [x0, y0, x1, y1] des personnes, la plus grande
    d'abord, trouvés sur ce poste (rien n'est envoyé) : la silhouette, sinon le visage prolongé jusqu'aux pieds."""
    import os
    if not chemin or not os.path.isfile(chemin):
        return []
    cle = (chemin, os.path.getmtime(chemin))
    if cle not in _vus:
        out = []
        try:
            import cv2
            import numpy as np
            from . import suivi
            r = suivi.detecter(cv2.imdecode(np.fromfile(chemin, np.uint8), cv2.IMREAD_COLOR))
            corps = [[b[0], b[1], b[0] + b[2], b[1] + b[3]] for b in r if b[4] == "personne"]
            for b in r:
                if b[4] != "visage" or b[3] < 0.05:
                    continue
                u, haut = b[0] + b[2] / 2, max(0.0, b[1] - 0.25 * b[3])
                c = next((c for c in corps if c[0] <= u <= c[2] and c[1] - 0.15 <= b[1] + b[3] / 2 <= (c[1] + c[3]) / 2), None)
                bas = c[3] if c else b[1] + 6.0 * b[3]
                l = min(0.17 * (min(bas, 1.2) - haut), 0.2)
                out.append([max(0.0, u - l), haut, min(1.0, u + l), min(1.0, bas)])
        except Exception:      # noqa: BLE001 : sans détecteur, on place à la main, comme avant
            out = []
        _vus[cle] = sorted(out, key=lambda b: b[1] - b[3])
    return [[round(float(x), 4) for x in b] for b in _vus[cle]]


def sujets_du_plan(seq, i, depart, image_cartes=""):
    """(sujets à tracer, True si leur place est à dire). Les cadres de l'étape 2 valent pour l'image où ils ont été tracés ; plus loin,
    chacun est posé dans l'image, à placer ; ceux qui reviennent attendent au bord (ils entrent)."""
    import os
    from . import pas_a_pas as PAP, sequence_ia as Q
    from .surbrillance import reperer
    pl = seq["plans"][i]
    vus = {n.lower() for n in Q.visibles(seq, pl)}
    P = seq.get("personnages") or []
    nommes = {P[r]["nom"].lower() for _a, _b, r in reperer(pl.get("action") or "", [[p["nom"]] for p in P])}
    entrent = {n.lower() for n in PAP.revenants(seq, i)}
    meme = bool(image_cartes and depart and (image_cartes == depart or i == 0) and os.path.exists(image_cartes))
    choisis = [(k, p) for k, p in enumerate(P) if p["nom"].lower() in vus | nommes][:8]
    out, a_placer = [], [p for _k, p in choisis if p["nom"].lower() not in entrent and not (meme and p.get("boite"))]
    gens = [p for p in a_placer if p.get("genre") != "objet"]
    trouves = gens_sur_l_image(depart) if gens else []       # 1.4.236 : vus sur l'image, gratuitement ; seulement si on sait qui est qui
    trouves = trouves[:1] if len(gens) == 1 and len([p for _k, p in choisis if p.get("genre") != "objet"]) == 1 else []
    if trouves:
        a_placer = [p for p in a_placer if p not in gens] + gens
        a_dire = [p for p in a_placer if p not in gens]
    else:
        a_dire = a_placer
    for k, p in choisis:
        b = p.get("boite") if meme else None
        if not b and p in a_placer and trouves:
            b = trouves.pop(0)
        elif not b and p in a_placer:
            u = (a_placer.index(p) + 1) / (len(a_placer) + 1)
            b = [u - 0.06, 0.35, u + 0.06, 0.85]
        out.append({"nom": p["nom"], "genre": "objet" if p.get("genre") == "objet" else "personne", "couleur": COULEURS[k % len(COULEURS)],
                    "boite": b})
    return out, bool(a_dire)


def decors(seq, i, depart):
    """Les images qui montrent le lieu de ce plan : ses photos ou sa planche, puis le début des plans d'avant dans le même lieu."""
    import os
    from . import sequence_ia as Q
    pl = seq["plans"][i]
    if pl.get("_sans_lieu"):                               # 1.4.246 : décoché dans « Semi pro » pour cet essai
        return []
    li = Q.lieu_du_plan(seq, pl) or {}
    out = [li.get("planche")] + list(li.get("images") or [])
    for av in seq["plans"][:i]:
        if (Q.lieu_du_plan(seq, av) or {}).get("nom") == li.get("nom"):
            out.append(av.get("image"))
    return [c for c in dict.fromkeys(out) if c and c != depart and os.path.isfile(c)][:3]


# 1.4.246 (Philippe, 01/01 : « après la 6e seconde, saut de plan ») : « seen from another side » pouvait se lire comme une vue à montrer
LEGENDE_DECOR = ("THE ROOM of the shot, a reference for its look only: the same furniture, walls, windows, view and objects stay exactly these, wherever "
                 "the camera shows them; the viewpoint and the framing are always those of the shot itself")
UNE_PRISE = ("One continuous take from the first second to the last: the same camera keeps rolling in the same room, with the same light, and moves "
             "smoothly from each position to the next.")
CONSIGNE_JEU = """Tu reçois la phrase d'un plan de film. Le trajet et la caméra sont déjà réglés ailleurs, précisément.
Réécris la phrase en anglais en ne gardant que : qui est là, le lieu, l'humeur, l'allure (calme, pressée), le jeu, les expressions, les gestes des mains,
les paroles et les objets utilisés. Laisse de côté les déplacements, les côtés (gauche, droite, devant, derrière), l'ordre de passage, l'endroit et le sens où la personne
s'arrête, et la caméra. Une ou deux phrases courtes, affirmatives. Réponds par ce texte seul."""


def jeu_en(params, action, trace):
    """(texte en anglais, le trajet en est-il retiré ?). 1.4.246 (Philippe, 01/01 : « ce mélange d'ordres ») : quand un trajet est tracé, la phrase ne
    dit plus que le jeu. Sans clef ou sans réponse : la phrase entière, traduite comme avant."""
    import os
    from . import ia, sequence_ia as Q
    if any(len(s["points"]) > 1 for s in trace["sujets"]) and not (os.environ.get("PHILCUT_SANS_RESEAU") and not os.environ.get("PHILCUT_TRADUIRE_IA")) \
            and ia.moteurs(params or {}):
        try:
            t = (ia.demander(params, CONSIGNE_JEU, action, max_jetons=400) or "").strip().strip('"')
            if t:
                return t, True
        except Exception as e:                       # noqa: BLE001 : la phrase entière part, comme avant
            from .journal import ecrire
            ecrire("trace_plan", f"phrase du plan gardée entière : {e}")
    return Q._anglais(action, True), False


def tenues_ecrites(seq, i):
    """{nom: sa tenue en anglais} pour ce plan : vêtements, matières, couleurs. Peut traduire : à lancer hors de l'interface."""
    from . import sequence_ia as Q
    out = {}
    for p in seq.get("personnages") or []:
        t = p.get("tenue") or {}
        en = t.get("en") or (Q._anglais(t["description"], True) if t.get("description") else "")
        if en:
            out[p["nom"].lower()] = " ".join(en.split())
    return out


def preparer(seq, i, trace, depart, taille, action_en="", tenues_en=None, continuite_en=""):
    """(plan guidé, images envoyées) : l'image de départ comme lieu et première image, les fiches de chacun, le tracé en mots."""
    import os
    from . import images_fiche, sequence_ia as Q
    la = lambda c: bool(c and os.path.isfile(c))
    pl = seq["plans"][i]
    images = {"set": {"chemin": depart, "decor": True, "en": "the set of the shot",
                      "legende": "the EXACT FIRST FRAME of the shot: same place, same people at the same places, same light"}}
    par_nom = {p["nom"].lower(): p for p in seq.get("personnages") or []}
    from .film_motion import TENUE_EXACTE
    if tenues_en is None:
        tenues_en = {n: (p.get("tenue") or {}).get("en") or "" for n, p in par_nom.items()}
    for s in trace["sujets"]:
        p = par_nom.get(s["nom"].lower()) or {}
        fiches = [c for c in [p.get("planche")] + ([] if images_fiche.mode(p) == "invente" and p.get("genre") != "objet" else [p.get("decoupe"), p.get("photo")]) +
                  images_fiche.photos(p) if la(c) and c != depart]
        if fiches:
            # 1.4.229 (Philippe, 29/12 : « cuir ou lin, comment le moteur vidéo le sait ? ») : sa tenue, matières comprises, est écrite
            habit = tenues_en.get(p.get("nom", "").lower(), "")
            images[s["id"]] = {"chemin": fiches[0], "telle": True,
                               "en": f"{s['nom']}: " + "; ".join(x for x in ("wearing " + habit if habit else "", (p.get("description") or "")[:90]) if x)}
            image_tenue = (p.get("tenue") or {}).get("image") or ""
            if la(image_tenue) and p.get("planche_tenue") != (p.get("tenue") or {}).get("id"):      # la fiche montre encore l'ancienne tenue
                images[f"{s['id']}_tenue"] = {"chemin": image_tenue, "telle": True, "en": f"{TENUE_EXACTE} {s['nom']}"}
            for n, g in enumerate([c for c in Q.gros_plans(p) if la(c)][:2]):
                images[f"{s['id']}_gp{n + 1}"] = {"chemin": g, "telle": True, "en": f"{s['nom']}, close-up"}
    for n, c in enumerate(decors(seq, i, depart)):        # 1.4.228 (Philippe, 28/12 : « le bureau a changé, j'aurais pu imposer le bureau »)
        images[f"decor{n + 1}"] = {"chemin": c, "telle": True, "en": LEGENDE_DECOR}
    from . import images_film as IF                          # 1.4.245 : les images du film partent aussi avec un plan tracé
    for n, e in enumerate(x for x in IF.du_plan(seq, pl) if not x.get("carte")):
        images[f"film{n + 1}"] = {"chemin": e["image"], "telle": True, "en": IF.etiquette(e)}
    bouge = any(len(s["points"]) > 1 for s in trace["sujets"])
    en = ("WHO, MOOD AND ACTING (the routes, sides, places and the camera are given only by the exact blocking below): " if bouge else "") + \
        (action_en or pl.get("action") or "").strip() + "\n\nEXACT BLOCKING (what the draft shows, it prevails over the sentence above):\n" + en_mots(trace, taille) + \
        "\nThe set picture is the exact frame at 0 seconds: the shot starts from it, then the people and the camera move along the path above.\n" + UNE_PRISE
    if continuite_en:                                      # 1.4.231 : la feuille « Continuité… » ne partait jamais avec un plan tracé
        en += "\n" + continuite_en
    return {"id": f"plan{i + 1:02d}", "en": en, "chemin_en": en_mots(trace, taille, True) + "\n" + UNE_PRISE, "duree": float(trace["duree"]), "refs": [k for k in images if k != "set"]}, images


def parle(seq, i):
    """Le plan i a une phrase, sur un visage dont les lèvres peuvent être faites (inventé, le sien, ou d'accord)."""
    from . import pas_a_pas as PAP
    dit = seq["plans"][i].get("dit") or {}
    return bool(dit.get("texte")) and PAP.visage_permis(seq, dit.get("qui"))


def faire_dire(plan, seq, i, params):
    """1.4.249 : le plan tracé dit la phrase de « Elle dit… » : notre son part avec le gris, et les mots disent quand. Renvoie ce qui est dit (à garder
    sur le plan), ou None. Une phrase incomplète ou trop longue arrête tout AVANT de payer."""
    from . import sequence_ia as Q
    dit = seq["plans"][i].get("dit") or {}
    if not parle(seq, i):
        return None
    seq["plans"][i]["duree"] = plan["duree"]
    wav = Q.phrase_a_mimer(seq, i, params)
    plan["voix"] = [(dit["qui"], wav, "mimer")]
    plan["chemin_en"] = (plan.get("chemin_en") or "") + "\n" + Q.parole_en(dit, dit["qui"], plan["duree"])
    return dict(dit, parole_wav=wav)


def brouillon(params, trace, taille, dossier, i, depart, progression=None, arret=lambda: False, action=""):
    """Le tracé rendu en gris par Blender (gratuit, aucune IA) ; Blender est pris sur blender.org la première fois."""
    import os
    from . import blender, brouillon3d as B3
    av = progression or (lambda f, t="": None)
    if not blender.trouver(params):
        blender.installer(lambda f, t="": av(0.5 * f, t), arret)
    b = B3.fabriquer(scene(trace, taille), os.path.join(dossier, f"trace_{i + 1:02d}.mp4"), params, lambda f, t="": av(0.5 + 0.5 * f, t), arret)
    if action:
        b["action_en"], b["jeu"] = jeu_en(params, action, trace)      # en anglais, et sans le trajet quand il est tracé
    b["depart"], b["modele_guide"] = depart, "muse-guide"          # le modèle qui a tenu les visages du tarmac
    return b
