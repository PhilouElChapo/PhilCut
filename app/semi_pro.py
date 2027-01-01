"""1.4.234 (Philippe, 30/12, option C) : le mode « semi pro » d'un plan. Sans interface.

Trois mises en scène grises par Blender (gratuites) → on corrige le trajet, la caméra ou la phrase → un essai rapide en petite définition → le
rendu final par LE MEME modèle. C'est un outil EN PLUS : tout est gardé à part, dans pl["semi_pro"] ; le plan ne change que si l'on garde une vidéo.

Rien n'est refait ici : le tracé et les images viennent de trace_plan, le plan guidé de motion_pro, l'envoi de generateurs_video."""
import copy
import hashlib
import json
import math
import os
import re
import shutil
import time

from .langue import _

PRIX_IMAGE = 0.04
PETITE = "480p"
# le même modèle fait l'essai et le final ; « guide » : il reçoit la vidéo grise ; sinon il passe par des images imposées
MODELES = (("muse-guide", "muse", _("Muse Video 2, guidé par Blender")), ("seedance-guide", "seedance", _("Seedance 2.5 Flash, guidé par Blender")),
           ("kling-o3-guide", "kling", _("Kling O3, guidé par Blender")), ("grok-15-ref", "grok", _("Grok Imagine 1.5, par images imposées")))


def donnees(pl):
    return pl.setdefault("semi_pro", {"phrase": "", "trace": None, "mise": "", "modele": "", "essais": [], "cles": None})


def phrase(pl):
    return (donnees(pl).get("phrase") or pl.get("action") or "").strip()


# ------------------------------------------------------------------ 1. la mise en scène
def trace_de_base(seq, i, depart, taille, image_cartes=""):
    """(tracé, deviné ?) : celui du semi pro, sinon celui déjà réglé dans l'assistant, sinon un trajet simple deviné d'après la phrase."""
    from . import trace_plan as TP
    pl = seq["plans"][i]
    sujets, _a_placer = TP.sujets_du_plan(seq, i, depart, image_cartes)
    garde = donnees(pl).get("trace") or pl.get("trace")
    if garde:
        return TP.accorder(copy.deepcopy(garde), sujets, taille), False
    t = TP.nouveau(sujets, taille, max(4.0, min(15.0, float(pl.get("duree") or 6))))
    qui = next((s for s in t["sujets"] if s["genre"] != "objet"), None)
    if qui is None:
        return t, False
    texte = phrase(pl)
    TP.partir_de_l_image(t, texte)
    p, bouge, assis = qui["points"][0], TP.complexe(texte, ["a", "b"]), TP.sassoit(texte)
    if bouge or assis:
        obj = next((s["points"][0] for s in t["sujets"] if s["genre"] == "objet"), None)
        x, y = (obj["x"] - 0.7, obj["y"]) if obj else (-0.6 * p["x"] if abs(p["x"]) > 0.4 else 0.9, max(2.6, p["y"] * 0.8))
        qui["points"].append(TP.point(x, y, geste="assis" if assis else ""))
    return t, True


CONSIGNE_LIRE = """Tu prépares la mise en scène d'un plan de film d'après son image de départ. Tu reçois l'image, l'action et les personnes.
Les positions sur l'image sont en fractions : 0,0 en haut à gauche ; 1,1 en bas à droite. Les distances et les tailles sont en mètres réels.
horizon : la hauteur (v) de la ligne d'horizon, là où se rejoignent les lignes du sol.
fond : la distance entre la caméra et le mur du fond de la pièce ; 0 en extérieur. pied_mur : la hauteur (v) où le sol rencontre ce mur, même deviné
derrière un meuble.
meubles : au plus 8, ceux qui gênent le passage ou qui servent à l'action (bureau, fauteuil, meuble bas, table, voiture...). nom en français ; en : le
nom en anglais ; derriere : le nom du meuble de ta liste derrière lequel il se trouve, vu de la caméra, ou "" ; boite [u0, v0, u1, v1] : ses bords visibles ; l, p, h : largeur vue de la caméra, profondeur, hauteur réelles du meuble ENTIER, y compris ce qui
sort de l'image ; dessus : la hauteur (v) du bord avant de son plateau ou de son dessus, 0 s'il ne se voit pas ; au_sol : true si l'on
voit son pied avant toucher le sol.
sujets : pour chaque personne, boite [u0, v0, u1, v1] de la tête aux pieds, assise : true si elle est assise ou appuyée sur un meuble au départ, puis
trajet : ses étapes APRES le départ (au plus 6, vide si elle reste sur place), chacune dite par rapport aux meubles : meuble : le nom exact d'un meuble
de ta liste ; cote : "devant" (entre la caméra et lui), "derriere", "gauche", "droite" (vus de la caméra), "dessus" (elle s'y assoit). Pour contourner un
meuble, donne chaque côté par lequel elle passe : « fait le tour du bureau » = devant, puis le côté opposé à son départ, puis l'arrivée. La dernière étape
est l'endroit exact où elle s'arrête : « près du fauteuil » d'un bureau = à côté de ce fauteuil, donc derrière le bureau. geste, à la dernière étape : "", "assis", "prend", "salut", "parle", "telephone".
Réponds en JSON : {"horizon": 0.45, "fond": 6.5, "pied_mur": 0.7, "meubles": [{"nom": "bureau", "en": "wooden desk", "derriere": "", "boite": [0.3, 0.6, 0.9, 1.0], "l": 2.2, "p": 1.0,
"h": 0.75, "dessus": 0.72, "au_sol": true}], "sujets": [{"nom": "...", "boite": [0.1, 0.2, 0.3, 0.95], "assise": false, "trajet": [{"meuble": "bureau", "cote": "devant"}],
"geste": ""}]}"""


def _nombres(v, n, mini=0.0, maxi=1.0):
    try:
        out = [min(maxi, max(mini, float(x))) for x in v]
    except (TypeError, ValueError):
        return None
    return out if len(out) == n else None


SUITE = 1.3                    # un meuble coupé par le bord de l'image : au moins 30 % de plus que ce qu'on en voit, à vérifier


def _meubles(lus, cam, fond):
    """Les meubles en gris : la distance vient du pied avant s'il est visible, sinon du bord avant du plateau, sinon de la largeur réelle.
    1.4.246 (Philippe, 01/01 : « elle passe à travers la table ») : un meuble coupé par le bord de l'image continue au-delà : pris pour entier, le
    bureau gris faisait 2 m, le vrai 2,70 m, et le trajet contournait le gris en traversant le vrai."""
    out = []
    for m in (lus if isinstance(lus, list) else [])[:8]:
        b, dims = _nombres(m.get("boite") or [], 4) if isinstance(m, dict) else None, None
        if b:
            dims = _nombres([m.get("l"), m.get("p"), m.get("h")], 3, 0.2, 12.0)
        if not b or not dims or b[2] - b[0] < 0.02:
            continue
        u = (b[0] + b[2]) / 2
        avant = dims[0] * cam.f / ((b[2] - b[0]) * cam.L)
        if m.get("au_sol") and 0.98 > b[3] > cam.horizon + 0.05:
            avant = cam.sol(u, b[3])[1]
        else:
            haut = (_nombres([m.get("dessus")], 1) or [0.0])[0]
            if haut > cam.horizon + 0.05 and b[1] - 0.02 <= haut <= b[3] and dims[2] < cam.h - 0.15:
                avant = cam.sol(u, haut, dims[2])[1]
            if b[3] >= 0.98:                                     # son pied est sous l'image : il est plus près que le bas de l'image
                avant = min(avant, cam.sol(u, 1.0)[1])
        avant = max(0.6, min(avant, (fond or 30.0) - 0.2))
        x0, x1 = ((b[k] - 0.5) * cam.L / cam.f * avant for k in (0, 2))
        gauche, droite = b[0] <= 0.015, b[2] >= 0.985
        if gauche or droite:
            dims[0] = min(12.0, max(dims[0], SUITE * (x1 - x0)))
            plus = max(0.0, dims[0] - (x1 - x0))
            x0, x1 = x0 - plus * (0.5 if droite else 1.0) * gauche, x1 + plus * (0.5 if gauche else 1.0) * droite
        x = (x0 + x1) / 2
        out.append({**({"coupe": "deux" if gauche and droite else "gauche" if gauche else "droite"} if gauche or droite else {}), "nom": str(m.get("nom") or _("meuble"))[:30], "en": str(m.get("en") or "")[:60], "x": round(x, 2), "y": round(avant + dims[1] / 2, 2),
                    "dims": [round(d, 2) for d in dims], "_u": x / avant, "_apres": str(m.get("derriere") or "").lower()})
    for _tour in range(3):                                  # le fauteuil derrière le bureau reste derrière, quelle que soit l'estimation
        for m in out:
            o = next((x for x in out if x is not m and x["nom"].lower() == m["_apres"]), None)
            mini = o["y"] + o["dims"][1] / 2 - 0.1 + m["dims"][1] / 2 if o else 0
            if m["y"] < mini:
                m["y"] = round(mini, 2)
                m["x"] = round(m["_u"] * (m["y"] - m["dims"][1] / 2), 2)
    return [{k: v for k, v in m.items() if k[0] != "_"} for m in out]


def _a_cote(m, cote, depuis):
    """La place d'une personne contre un meuble, avec le passage."""
    l, p, _h = m["dims"]
    libre = 0.55
    return {"devant": (m["x"], m["y"] - p / 2 - libre), "derriere": (m["x"], m["y"] + p / 2 + libre), "gauche": (m["x"] - l / 2 - libre, m["y"]),
            "droite": (m["x"] + l / 2 + libre, m["y"]), "dessus": (m["x"], m["y"])}.get(cote, depuis)


def _place_libre(m, cote, depuis, decor):
    """1.4.238 (Philippe, 31/12 : « elle ne revient pas derrière le bureau pour retrouver sa chaise ») : devant un fauteuil rangé sous un bureau, il
    n'y a pas de place : on prend le côté libre le plus proche de ce fauteuil."""
    from . import trace_plan as TP
    libre = lambda c: not any(TP._dans(x, {"x": c[0], "y": c[1]}, 0.12) for x in decor if x is not m)      # noqa: E731
    voulu = _a_cote(m, cote, depuis)
    if cote == "dessus" or libre(voulu):
        return voulu
    autres = [c for c in (_a_cote(m, k, depuis) for k in ("droite", "gauche", "derriere")) if libre(c)]
    return min(autres, key=lambda c: math.hypot(c[0] - depuis[0], c[1] - depuis[1])) if autres else voulu


def contourner(depart, etapes, decor):
    """Les points d'un trajet qui ne traverse aucun meuble : un coin de plus quand la ligne droite passe à travers."""
    from . import trace_plan as TP
    out, ici = [], depart

    def bloque(a, b):
        for m in decor:
            if TP._dans(m, {"x": a[0], "y": a[1]}, 0.05) or TP._dans(m, {"x": b[0], "y": b[1]}, 0.05):
                continue
            if any(TP._dans(m, {"x": a[0] + (b[0] - a[0]) * k / 20, "y": a[1] + (b[1] - a[1]) * k / 20}, 0.15) for k in range(1, 20)):
                return m
        return None
    for but in etapes:
        for _tour in range(3):
            m = bloque(ici, but)
            if not m:
                break
            l, p = m["dims"][0] / 2 + 0.5, m["dims"][1] / 2 + 0.5
            coins = [(m["x"] + a * l, max(0.6, m["y"] + b * p)) for a in (-1, 1) for b in (-1, 1)]
            coins = [c for c in coins if bloque(ici, c) is not m and c != ici] or coins
            ici = min(coins, key=lambda c: (bloque(c, but) is m) * 100 + abs(c[0] - ici[0]) + abs(c[1] - ici[1]) + abs(c[0] - but[0]) + abs(c[1] - but[1]))
            out.append(ici)
        out.append(but)
        ici = but
    return out


def lire_image(params, trace, taille, depart, texte):
    """1.4.236 (Philippe, 30/12 : « on voit le personnage mais pas les objets ») : une lecture de l'image (environ 0,01 $) : l'horizon, les meubles en
    gris, le mur du fond, la vraie place de chacun, et un trajet qui contourne les meubles."""
    from . import ia, trace_plan as TP
    noms = [s["nom"] for s in trace["sujets"] if s["genre"] != "objet"]
    r = ia.demander(params, CONSIGNE_LIRE, f"ACTION : {texte}\nPERSONNES : {', '.join(noms)}", images=[depart], json_attendu=True, max_jetons=2500)
    if not isinstance(r, dict):
        raise ValueError(_("L'IA n'a pas su lire cette image : placez et tracez vous-même, c'est gratuit."))
    t = copy.deepcopy(trace)
    lus = {str(x.get("nom", "")).lower(): x for x in r.get("sujets") or [] if isinstance(x, dict)}
    boites = {n: _nombres(x.get("boite") or [], 4) for n, x in lus.items()}
    h = _nombres([r.get("horizon")], 1, 0.05, 0.7)
    if h:
        t["horizon"] = round(h[0], 3)
        # la caméra est à la hauteur où l'horizon coupe une personne debout
        for n, b in boites.items():
            if b and not lus[n].get("assise") and b[3] < 0.97 and b[3] - b[1] > 0.15 and b[3] > h[0] + 0.05:
                t["hauteur"] = round(min(4.0, max(0.7, 1.72 * (b[3] - h[0]) / (b[3] - b[1]))), 2)
                break
        else:
            t["hauteur"] = 1.5
    cam = TP.camera(t, taille)
    fond = (_nombres([r.get("fond")], 1, 0.0, 40.0) or [0.0])[0]
    pied = _nombres([r.get("pied_mur")], 1, 0.0, 1.0)
    if fond and pied and pied[0] > cam.horizon + 0.05:       # le mur tel qu'on le voit : l'estimation en mètres écrasait les meubles contre lui
        fond = max(fond, min(3 * fond, cam.sol(0.5, pied[0])[1]))
    t["decor"] = _meubles(r.get("meubles"), cam, fond)
    t["fond"] = round(max([fond] + [m["y"] + m["dims"][1] / 2 for m in t["decor"]]), 2) if fond else 0
    par_nom, poses = {m["nom"].lower(): m for m in t["decor"]}, 0
    permis = {g for g, _n in TP.GESTES}
    for s in t["sujets"]:
        lu = lus.get(s["nom"].lower())
        if s["genre"] == "objet" or not lu:
            continue
        b, p0 = boites[s["nom"].lower()], s["points"][0]
        if b and b[3] - b[1] > 0.05:
            x, y = cam.sol_piece((b[0] + b[2]) / 2, max(b[3], cam.horizon + 0.04), 0.0, max(0.0, t["fond"] - 0.4))
            p0 = TP.point(x, y)
        assise = bool(lu.get("assise")) or TP.postures(texte)[0]
        buts = []
        for e in (lu.get("trajet") if isinstance(lu.get("trajet"), list) else [])[:6]:
            m = par_nom.get(str(e.get("meuble", "")).lower()) if isinstance(e, dict) else None
            if m:
                x, y = _place_libre(m, e.get("cote"), buts[-1] if buts else (p0["x"], p0["y"]), t["decor"])
                buts.append((x, max(0.6, min(y, (t["fond"] or 60.0) - 0.3))))
        pts = [TP.point(x, y) for x, y in contourner((p0["x"], p0["y"]), buts, t["decor"])][:TP.MAX_POINTS - 1]
        p0.update(pause=(1.5 if assise else 0.5) if pts else 0.0, geste="assis" if assise else "")
        if pts:
            g = str(lu.get("geste") or "")
            pts[-1]["geste"] = "assis" if TP.postures(texte)[1] else g if g in permis and g != "assis" else ""
        s["points"], poses = [p0] + pts, poses + 1
    if not poses and not t["decor"]:
        raise ValueError(_("L'IA n'a pas su lire cette image : placez et tracez vous-même, c'est gratuit."))
    marche = max((sum(TP._long(m) for m in TP.courbe(s["points"])) / TP.MARCHE + sum(float(p.get("pause") or 0) for p in s["points"]) + 1.0
                  for s in t["sujets"] if s["genre"] != "objet" and len(s["points"]) > 1), default=0)
    if marche:
        t["duree"] = float(min(15.0, max(4.0, math.ceil(marche * 2) / 2)))      # le temps de marcher tranquillement, pas plus : la durée se paie
        t.pop("arrivee", None)                                                  # placée pour l'ancien trajet
        t["camera"] = "cadre"
    return t


def mises(trace, taille=None):
    """Trois façons de filmer le même jeu : [(clef, titre, pourquoi, tracé)]. Seule la caméra change."""
    from .trace_plan import sorties
    qui = [s for s in trace["sujets"] if s["genre"] != "objet"]
    va = next((s for s in qui if len(s["points"]) > 1), None)
    deux = ("accompagne", _("Accompagner"), _("la caméra tourne avec la personne, on reste avec elle"), "suit:" + va["id"]) if va else \
        ("arc", _("Tourner autour"), _("un arc lent, le décor glisse derrière"), "arc")
    trois = ("visage", _("Finir sur le visage"), _("on s'approche, on finit sur l'expression"), "vers_visage") if qui else \
        ("avance", _("S'approcher"), _("on avance lentement vers le sujet"), "avance")
    large = "recule_large"
    if taille and va and sorties(dict(trace, camera=large), taille):
        large = "cadre"                                     # 1.4.236 : elle sortait de l'image : la caméra recule et suit juste assez
    return [(k, titre, pourquoi, dict(copy.deepcopy(trace), camera=cam)) for k, titre, pourquoi, cam in
            (("recul", _("Révéler le lieu"), _("la caméra recule : on découvre la pièce et la personne en entier"), large), deux, trois)]


def dossier(seq, i):
    from . import sequence_ia as Q
    d = os.path.join(Q.dossier(seq), f"semi_pro_{i + 1:02d}")
    os.makedirs(d, exist_ok=True)
    return d


def cote_a_cote(videos, sortie):
    """Les mises en scène sur une seule vidéo, numérotées de gauche à droite."""
    from . import moteur
    from .sequence_ia import _police_titre
    police, entrees, filtres = _police_titre(), [], []
    for k, v in enumerate(videos):
        entrees += ["-i", v]
        n = f",drawtext=fontfile='{police}':text='{k + 1}':x=14:y=10:fontsize=40:fontcolor=white:box=1:boxcolor=black@0.55:boxborderw=8" if police else ""
        filtres.append(f"[{k}:v]fps=24,scale=-2:360,setsar=1{n}[v{k}]")
    filtres.append("".join(f"[v{k}]" for k in range(len(videos))) + f"hstack=inputs={len(videos)}:shortest=1[v]")
    moteur.lancer(["-y", "-v", "error"] + entrees + ["-filter_complex", ";".join(filtres), "-map", "[v]", "-an", "-c:v", "libx264", "-preset",
                                                     "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", sortie])
    return sortie


def rendre(params, seq, i, trace, taille, depart, sous="choisi", progression=None, arret=lambda: False, texte=None):
    """Une mise en scène en gris ; {scene, video, positions, action_en…} prêt pour le modèle vidéo."""
    from . import sequence_ia as Q, trace_plan as TP
    d = os.path.join(dossier(seq, i), sous)
    os.makedirs(d, exist_ok=True)
    b = TP.brouillon(params, trace, taille, d, i, depart, progression, arret, texte or "")
    if texte:
        b.update(tenues_en=TP.tenues_ecrites(seq, i), continuite_en=Q.continuite_en(seq, pl=seq["plans"][i]))
    return b


def rendre_a_voir(params, seq, i, trace, taille, depart, progression=None, arret=lambda: False):
    """1.4.238 (Philippe, 31/12 : « le recalcul n'a pas marché ») : la mise en scène choisie, dans un fichier NEUF à chaque fois : celui d'avant est
    encore ouvert dans l'aperçu. Les anciens sont retirés."""
    d = dossier(seq, i)
    for x in os.listdir(d):
        if x.startswith("vue_"):
            shutil.rmtree(os.path.join(d, x), ignore_errors=True)
    return rendre(params, seq, i, trace, taille, depart, f"vue_{int(time.time() * 1000)}", progression, arret)


def trois_mises(params, seq, i, trace, taille, depart, progression=None, arret=lambda: False):
    """{"mises": [(clef, titre, pourquoi, tracé)], "video": les trois côte à côte}. Gratuit, sur ce poste."""
    av, ms, videos = progression or (lambda f, t="": None), mises(trace, taille), []
    for n, (k, titre, _p, t) in enumerate(ms):
        if arret():
            raise InterruptedError()
        videos.append(rendre(params, seq, i, t, taille, depart, k, lambda f, x="", n=n: av((n + float(f)) / 3.2, x or titre), arret)["video"])
    return {"mises": ms, "video": cote_a_cote(videos, os.path.join(dossier(seq, i), f"mises_{int(time.time() * 1000)}.mp4"))}


# ------------------------------------------------------------------ 2. le modèle
def modeles(params):
    """[(identifiant, famille, nom)] utilisables avec les clefs de ce poste."""
    from . import generateurs_video as GV
    guides = {m["id"] for m in GV.guides(params)}
    ouverts = {m["id"] for m in GV.disponibles(params)}
    return [m for m in MODELES if m[0] in guides or m[0] in ouverts]


def conseille(params, seq, i, trace):
    """(identifiant, raison), par la règle commune de choix_moteur."""
    from . import choix_moteur as CM
    pl = dict(seq["plans"][i], action=phrase(seq["plans"][i]))
    return CM.conseil([m[0] for m in modeles(params)], [CM.intention(pl, trace)])


def _m(ident):
    from . import generateurs_video as GV
    return GV.guide(ident) or GV.modele(ident) or {}


def petite_definition(ident):
    return PETITE if PETITE in (_m(ident).get("prix_petit") or {}) else ""


def _empreinte(trace, texte, depart):
    return hashlib.sha1((json.dumps(trace, sort_keys=True) + texte + str(depart)).encode("utf-8")).hexdigest()[:16]


def prix(params, seq, i, ident, trace, depart, final):
    """Ce que coûtera l'essai ou le final, images imposées comprises (elles ne sont payées qu'une fois)."""
    from . import generateurs_video as GV
    m, d = _m(ident), float(trace["duree"])
    petit = (m.get("prix_petit") or {}).get(PETITE) if not final else None
    if petit:
        m = dict(m, prix_s=petit)
    if ident != "grok-15-ref":
        # l'image de départ existe déjà : pas de première image à rendre réelle
        return round(GV.prix_guide(m, d) - (PRIX_IMAGE if m.get("muse") else 0), 2)
    pl = seq["plans"][i]
    faites = (donnees(pl).get("cles") or {}).get("empreinte") == _empreinte(trace, phrase(pl), depart)
    n = 1 + min(12, sum(len(x) for _l, x in _references_grok(seq, i)))
    return round(GV.prix(m, GV.duree_reelle(m, d), False, n) + (0 if faites or not params.get("clef_gemini") else 2 * PRIX_IMAGE), 2)


# ------------------------------------------------------------------ 3. les images qui partent
CAMERA_DITE = re.compile(r"\b(?:la )?cam[ée]ra (?:recule|avance|suit|tourne|monte|descend|zoome|d[ée]zoome|glisse|pivote|s.approche|s.[ée]loigne)|"
                         r"\btravelling|\bd?[ée]?zoom|\bpanoramique", re.I)
FACE = re.compile(r"face (?:à|a) la cam[ée]ra|regarde la cam[ée]ra|facing the camera", re.I)


def contradictions(trace, texte):
    """1.4.246 (Philippe, 01/01 : « je pense que ce mélange d'ordres ») : ce que la phrase et le tracé disent de contraire, vu avant de payer."""
    from . import trace_plan as TP
    out, texte = [], texte or ""
    va = [s for s in trace["sujets"] if s["genre"] != "objet" and len(s["points"]) > 1]
    for s in va[:1]:
        fin = s["points"][-1]
        if FACE.search(texte) and s.get("regard", "trajet") not in ("camera", "tq_gauche", "tq_droite") and fin.get("voit") != "camera":
            out.append(_("La phrase dit « face à la caméra », mais dans le tracé {n} finit dans un autre sens : réglez « Finit tourné » sur son dernier point.", n=s["nom"]))
        if TP.postures(texte)[1] and fin.get("geste") not in TP.ASSIS:
            out.append(_("La phrase dit de s'asseoir, mais {n} finit debout dans le tracé : mettez « S'assoit » sur son dernier point.", n=s["nom"]))
        d = float(trace["duree"])
        garde = (TP.horaires(s, d), TP.courbe(s["points"]))
        lieux = [TP.ou(s, d * k / 60, d, garde) for k in range(61)]
        cotes = set()
        for m in trace.get("decor") or []:
            for x, y, _z, _c in lieux:
                if abs(y - m["y"]) <= m["dims"][1] / 2 and m["dims"][0] / 2 <= abs(x - m["x"]) <= m["dims"][0] / 2 + 1.5:
                    cotes.add("droite" if x > m["x"] else "gauche")
        dit = {c for c in ("droite", "gauche") if re.search(r"\bpar (?:la |sa )?" + c, texte, re.I)}
        if len(dit) == 1 and cotes and not dit & cotes:
            out.append(_("La phrase dit « par la droite », mais le tracé passe par la gauche.") if "droite" in dit else
                       _("La phrase dit « par la gauche », mais le tracé passe par la droite."))
    if va and CAMERA_DITE.search(texte):
        out.append(_("La phrase parle de la caméra : c'est le réglage « Caméra » du tracé qui part, pas ces mots."))
    return out


def controle(seq, i, depart="", trace=None, taille=None, ident=""):
    """[(bon ?, ce qui part ou ce qui manque)] : à lire avant de payer."""
    from . import images_fiche as IF, sequence_ia as Q
    pl, out = seq["plans"][i], []
    vus = {n.lower() for n in Q.visibles(seq, pl)}
    la = lambda c: bool(c and os.path.isfile(c))              # noqa: E731
    for p in seq.get("personnages") or []:
        if p["nom"].lower() not in vus:
            continue
        gp = Q.gros_plans(p)
        if not la(p.get("planche")):
            out.append((False, _("{n} : pas de fiche, l'IA l'inventera.", n=p["nom"])))
        elif p.get("genre") != "objet" and not gp:
            out.append((False, _("{n} : sa fiche part, mais aucun gros plan ; le visage risque de changer.", n=p["nom"])))
        else:
            out.append((True, _("{n} : fiche et {k} gros plan(s).", n=p["nom"], k=len(gp)) if gp else _("{n} : sa fiche.", n=p["nom"])))
    for n in IF.depart_perime(seq, i):
        out.append((False, _("L'image de départ montre l'ancienne fiche de {n}, et la vidéo gardera ce visage : refaites-la à l'étape « 4. Les images ».", n=n)))
    from . import trace_plan as TP
    lieu = TP.decors(seq, i, depart)
    if donnees(pl).get("sans_lieu"):
        out.append((True, _("Le lieu : l'image de départ seule, comme vous l'avez choisi.")))
    else:
        out.append((True, _("Le lieu : {k} image(s) en plus de l'image de départ.", k=len(lieu))) if lieu else
                   (False, _("Le lieu : seule l'image de départ le montre ; ce qui sort du cadre sera réinventé.")))
    out.append((True, _("Les objets et leur état sont écrits (« Continuité… »).")) if Q.continuite(seq, pl) else
               (False, _("Objets : leur état n'est pas écrit (ordinateur ouvert, lampe allumée…).")))
    if (pl.get("dit") or {}).get("texte") and ident == "muse-guide" and TP.parle(seq, i):
        out.append((True, _("Sa phrase part avec le gris : Muse fait les lèvres sur la voix de « Elle dit… ».")))
    elif (pl.get("dit") or {}).get("texte"):
        out.append((False, _("Ce plan parle, mais une vidéo guidée par le gris sort sans la voix : une fois gardée, « Elle dit… » › « Faire parler » la pose.")))
    if trace and taille:
        out += [(False, x) for x in contradictions(trace, phrase(pl)) + TP.alertes(trace, taille)[:3]]
    return out


# ------------------------------------------------------------------ 4. l'essai et le final
def _copie(seq, i, moteur=""):
    s = copy.deepcopy(seq)
    pl = s["plans"][i]
    pl["action"] = phrase(pl)
    pl["consigne"] = ""
    if moteur:
        s["moteur"] = moteur
        pl.pop("moteur", None)
    if donnees(pl).get("sans_lieu"):
        pl["_sans_lieu"] = True
    return s


def _references_grok(seq, i):
    from . import sequence_ia as Q
    s = _copie(seq, i, "grok-15-ref")
    return Q.references_du_plan(s, s["plans"][i])


def images_imposees(params, seq, i, trace, taille, b, depart, progression=None):
    """Pour Grok, qui ne reçoit pas la vidéo grise avec des images : le milieu et la fin du brouillon, rendus réels par Gemini (0,04 $ chacun).
    Gardés : l'essai et le final passent par les mêmes images. [(image, instant)], ou [] sans clef Gemini."""
    from . import ia, moteur, sequence_ia as Q, trace_plan as TP
    pl = seq["plans"][i]
    sp, e = donnees(pl), _empreinte(trace, phrase(pl), depart)
    garde = sp.get("cles") or {}
    if garde.get("empreinte") == e and all(os.path.isfile(x["image"]) for x in garde["images"]):
        return [(x["image"], x["t"]) for x in garde["images"]]
    if not params.get("clef_gemini"):
        return []
    d, out = float(trace["duree"]), []
    vus = {n.lower() for n in Q.visibles(seq, pl)}
    gens = [p for p in seq["personnages"] if p["nom"].lower() in vus]
    fiches = [(p["nom"] + ": model sheet, exact face, hair and outfit", p["planche"]) for p in gens if p.get("planche") and os.path.isfile(p["planche"])]
    fiches += [(p["nom"] + ", close-up of the face", g) for p in gens for g in Q.gros_plans(p)[:1]]
    fiches += [(TP.LEGENDE_DECOR, c) for c in ([] if sp.get("sans_lieu") else TP.decors(seq, i, depart)[:1])]
    place = ia.max_refs_image(params) - 2
    for n, t in enumerate((d / 2, max(0.0, d - 0.1))):
        progression and progression(0.02 + 0.05 * n, _("Image imposée {n} sur 2, rendue réelle par Gemini…", n=n + 1))
        gris = os.path.join(dossier(seq, i), f"gris_{e}_{n}.png")
        with open(gris, "wb") as f:
            f.write(moteur.image(b["video"], t, 1280))
        refs = [("LAYOUT in grey volumes: exactly this camera position, framing, body positions and poses at this instant", gris),
                ("the first frame of the same shot: same place, same light, same people, same photographic look", depart)] + fiches[:max(0, place)]
        png = ia.generer_image_refs(params, f"One photorealistic film frame, {t:.1f} seconds into the shot. Follow the grey layout for the camera and the "
                                    "poses; every grey volume becomes the real person or the real furniture of the first frame. Action of the shot: "
                                    + (b.get("action_en") or phrase(pl)) + "\n" + (b.get("continuite_en") or ""), [c for _l, c in refs],
                                    format_=seq.get("format", "16:9"), legendes=[x for x, _c in refs])
        ch = os.path.join(dossier(seq, i), f"cle_{e}_{n}.png")
        with open(ch, "wb") as f:
            f.write(png)
        out.append((ch, round(t, 1)))
    sp["cles"] = {"empreinte": e, "images": [{"image": c, "t": t} for c, t in out]}
    return out


VERSION_CONSIGNE = 3          # 1.4.239, 1.4.246 : les consignes d'avant contredisaient le gris : elles ne resservent pas


def comparer(seq, i, essai):
    """1.4.239 : le gris envoyé (1) et la vidéo reçue (2), côte à côte."""
    return cote_a_cote([essai["gris"], essai["fichier"]], os.path.join(dossier(seq, i), f"compare_{int(time.time() * 1000)}.mp4"))


def fabriquer(params, seq, i, ident, trace, taille, depart, final=False, b=None, progression=None, arret=lambda: False):
    """L'essai (petite définition si le modèle l'a) ou le final. seq est complétée (images imposées). Renvoie l'essai :
    {"fichier", "modele", "trace", "phrase", "consigne", "final", "definition", "duree", "quand"}."""
    from . import generateurs_video as GV, motion_pro as MP, sequence_ia as Q, trace_plan as TP
    av = progression or (lambda f, t="": None)
    texte = phrase(seq["plans"][i])
    if b is None:
        av(0.01, _("La mise en scène en gris (gratuit)…"))
        b = rendre(params, seq, i, trace, taille, depart, "choisi", lambda f, t="": av(0.2 * f, t), arret, texte)
    s = _copie(seq, i, ident if ident == "grok-15-ref" else "")
    pl = s["plans"][i]
    definition = "" if final else petite_definition(ident)
    # la consigne de l'essai resservie au final : mêmes mots, même modèle
    avant = next((x for x in reversed(donnees(seq["plans"][i])["essais"]) if x["modele"] == ident and x["trace"] == trace and x["phrase"] == texte
                  and x.get("consigne") and x.get("v") == VERSION_CONSIGNE
                  and bool(x.get("sans_lieu")) == bool(donnees(seq["plans"][i]).get("sans_lieu"))), None)
    dit = None
    sortie = os.path.join(dossier(seq, i), f"{'final' if final else 'essai'}_{int(time.time() * 1000)}.mp4")
    if ident == "grok-15-ref":
        cles = images_imposees(params, seq, i, trace, taille, b, depart, av)
        pl["image"] = depart
        if b.get("jeu"):                                     # 1.4.246 : la phrase ne dit plus le trajet, le tracé seul le dit
            pl["action"] = b["action_en"]
        consigne = avant["consigne"] if avant else Q.consigne_grok(s, pl, params) + "\nEXACT BLOCKING, it prevails:\n" + _lettres(s, TP.en_mots(trace, taille))
        refs = Q.references_pour_grok(s, i, _references_grok(seq, i), True)
        GV.generer(params, ident, consigne, sortie, trace["duree"], seq.get("format", "16:9"), depart, lambda f: av(0.25 + 0.75 * f), arret,
                   references=refs, **({"instants": cles[:1], "image_fin": cles[1][0]} if cles else {}),
                   **({"resolution": definition} if definition else {}))
    else:
        plan, images = TP.preparer(s, i, trace, depart, taille, b.get("action_en", ""), b.get("tenues_en"), b.get("continuite_en", ""))
        dit = TP.faire_dire(plan, s, i, params) if ident == "muse-guide" else None
        b2 = dict(b, modele_guide=ident, **({"resolution": definition} if definition else {}), **({"consigne": avant["consigne"]} if avant else {}))
        r = MP.filmer_plan3d(params, plan, b2, images, dossier(seq, i), seq.get("format", "16:9"), lambda f, t="": av(0.25 + 0.75 * f, t), arret)
        os.replace(r["chemin"], sortie)
        consigne = r.get("consigne", "")
    gris = os.path.splitext(sortie)[0] + "_gris.mp4"          # la preuve de ce qui est parti
    if os.path.isfile(b.get("video") or ""):
        shutil.copy2(b["video"], gris)
    return {**({"dit": dit} if dit else {}), "fichier": sortie, "gris": gris, "v": VERSION_CONSIGNE, "sans_lieu": bool(donnees(seq["plans"][i]).get("sans_lieu")), "modele": ident, "trace": copy.deepcopy(trace), "phrase": texte, "consigne": consigne, "final": bool(final),
            "definition": definition or "720p", "duree": float(trace["duree"]), "quand": time.time(),
            "cles": donnees(seq["plans"][i]).get("cles")}


def _lettres(seq, texte):
    """Les noms deviennent « Character A », comme sur les images envoyées à Grok."""
    for k, p in sorted(enumerate(seq["personnages"]), key=lambda x: -len(x[1]["nom"])):
        texte = re.sub(r"(?i)\b" + re.escape(p["nom"]) + r"\b", f"Character {chr(65 + k)}", texte)
    return texte


def essais(pl):
    """Les vidéos déjà faites, encore là."""
    return [x for x in donnees(pl)["essais"] if os.path.isfile(x["fichier"])]


def retrouver(seq, i, trace):
    """1.4.247 : les vidéos déjà payées, restées dans le dossier du plan mais sorties de la liste (texte du plan changé avant cette version)."""
    from . import moteur
    connus = {os.path.normcase(os.path.abspath(e["fichier"])) for p in seq["plans"] for e in (p.get("semi_pro") or {}).get("essais") or []}
    d, neufs = dossier(seq, i), []
    for n in os.listdir(d):
        m, ch = re.match(r"(essai|final)_(\d{10,})\.mp4$", n), os.path.join(d, n)
        if not m or os.path.normcase(os.path.abspath(ch)) in connus:
            continue
        try:
            duree = float((moteur.sonder(ch) or {}).get("duree") or 0)
        except Exception:                            # noqa: BLE001 : un fichier abîmé ne doit pas empêcher d'ouvrir la fenêtre
            duree = 0.0
        if duree <= 0:
            continue
        gris = ch[:-4] + "_gris.mp4"
        neufs.append({"fichier": ch, "gris": gris if os.path.isfile(gris) else "", "v": 0, "modele": "", "trace": copy.deepcopy(trace), "phrase": phrase(seq["plans"][i]),
                      "consigne": "", "final": m.group(1) == "final", "definition": "", "duree": duree, "quand": int(m.group(2)) / 1000, "retrouve": True})
    if neufs:
        sp = donnees(seq["plans"][i])
        sp["essais"] = sorted(sp["essais"] + neufs, key=lambda e: e.get("quand") or 0)
    return len(neufs)


def change_depuis(pl, trace, ident):
    """Les réglages ont-ils changé depuis le dernier essai ?"""
    e = essais(pl)
    return bool(e) and (e[-1]["trace"] != trace or e[-1]["phrase"] != phrase(pl) or e[-1]["modele"] != ident
                       or bool(e[-1].get("sans_lieu")) != bool(donnees(pl).get("sans_lieu")))
