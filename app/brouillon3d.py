"""Brouillon 3D (1.4.88) : une scène en formes simples, rendue par Blender, qui fixe la caméra et les gestes d'un plan ;
le modèle vidéo (Kling, Grok…) la reçoit avec l'image de référence et la « rend réelle ».

Demandes de Philippe (10/12) : méthode Blender puis Seedance vue en vidéo ; « on écrit et Claude améliore » ; Blender
téléchargé par PhilCut, rien à faire à la main ; Kling ou Grok d'abord.

La scène est une description en données (jamais du code) :
{"duree": s, "cadence": 24, "taille": [L, H], "fond": "#hex", "sol": true, "couleur_sol": "#hex",
 "objets": [{"id", "forme": cube|cylindre|sphere|cone|tore|plan|glb, "dims": [x, y, z] (m), "couleur": "#hex",
             "parent": id|null, "fichier": chemin .glb, "cles": [{"t", "pos": [x, y, z], "rot": [x, y, z] (°), "echelle"}]}],
 "camera": {"cles": [{"t", "pos": [x, y, z], "vise": [x, y, z], "focale": mm}]},
 "principal": id de l'objet à suivre (raccords, étiquettes)}
"""
import copy
import json
import math
import os
import re
import shutil
import tempfile

from .langue import _

FORMES = ("cube", "cylindre", "sphere", "cone", "tore", "plan", "glb", "mannequin", "pivot",
          "oeuf",          # 1.4.169 : une personne en œuf de couleur (place et déplacement seulement, guide RFIA)
          # 1.4.110 (Philippe, 13/12 : « le truc fabriqué en Blender faut l'améliorer » : un avion en boîte) : formes profilées
          "fuseau", "aile", "helice", "roue", "capot",
          "eclate")        # 1.4.251 : un objet qui s'éclate, déplié en pièces fines (eclate_recette)
MAX_OBJETS, MAX_CLES, DUREE_MAX = 60, 40, 15.0
MAX_PIECES, MAX_CLES_PIECE = 260, 240        # 1.4.89 : mannequins dépliés (pièces et poses écrites par PhilCut, pas par l'IA)
ID = re.compile(r"^[a-z0-9_]{1,24}$")


class ErreurScene(ValueError):
    pass


def _nombre(v, mini, maxi, defaut):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return defaut
    if math.isnan(x) or math.isinf(x):
        return defaut
    return max(mini, min(maxi, x))


def _vec(v, defaut, borne=500.0):
    if not isinstance(v, (list, tuple)) or len(v) != 3:
        return list(defaut)
    return [_nombre(x, -borne, borne, d) for x, d in zip(v, defaut)]


def _hex(c, defaut):
    return c if isinstance(c, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", c) else defaut


def _slug(t):
    s = re.sub(r"[^a-z0-9_]", "_", str(t or "").lower())[:24].strip("_")
    return s or "objet"


def valider(scene, dossiers_glb=()):
    """La scène nettoyée, bornée et sûre (rien d'inconnu ne passe) ; ErreurScene si elle est inutilisable."""
    if not isinstance(scene, dict):
        raise ErreurScene(_("Scène illisible."))
    duree = _nombre(scene.get("duree"), 1.0, DUREE_MAX, 6.0)
    taille = scene.get("taille") or [1280, 720]
    try:
        L, H = int(taille[0]), int(taille[1])
    except (TypeError, ValueError, IndexError):
        L, H = 1280, 720
    L, H = max(320, min(1920, L)) // 2 * 2, max(320, min(1920, H)) // 2 * 2
    out = {"duree": duree, "cadence": int(_nombre(scene.get("cadence"), 12, 30, 24)), "taille": [L, H],
           "fond": _hex(scene.get("fond"), "#3c3f44"), "sol": bool(scene.get("sol", True)),
           "couleur_sol": _hex(scene.get("couleur_sol"), "#5b5f66"), "objets": [], "camera": {"cles": []}}
    vus = set()
    brut = [o for o in (scene.get("objets") or []) if isinstance(o, dict)]
    ia_ = [o for o in brut if not o.get("partie_de")][:MAX_OBJETS]
    from . import eclate_recette as ER
    for o in (ia_ + [o for o in brut if o.get("partie_de")])[:MAX_PIECES]:
        i = _slug(o.get("id"))
        while i in vus:
            i = (i + "_2")[:24]
        vus.add(i)
        fine = bool(o.get("partie_de")) and "detail" in o and o.get("forme") in ER.FORMES      # une pièce d'éclaté (un œuf, un pantin n'en ont pas)
        forme = o.get("forme") if fine or o.get("forme") in FORMES else "cube"
        ob = {"id": i, "forme": forme, "dims": [_nombre(x, 0.005, 200, 1) for x in _vec(o.get("dims"), [1, 1, 1])],
              "couleur": _hex(o.get("couleur"), "#9a9a9a"), "parent": _slug(o["parent"]) if o.get("parent") else None,
              "cles": []}
        if o.get("partie_de"):
            ob["partie_de"] = _slug(o["partie_de"])
        if fine:
            ob.update(dims=[_nombre(x, 0.002, 200, 1) for x in _vec(o.get("dims"), [1, 1, 1])], couleur2=_hex(o.get("couleur2"), "") or None,
                      matiere=o.get("matiere") if o.get("matiere") in ER.MATIERES else "mat", detail=ER.detail_net(o.get("detail")),
                      **({"photo": o["photo"]} if ER._boite_photo(o.get("photo")) else {}))
        if forme == "eclate" or isinstance(o.get("eclate"), dict):           # la racine d'un éclaté (à déplier, ou déjà dépliée)
            e = (o.get("eclate") or {}).get("eclatement") if isinstance(o.get("eclate"), dict) else o.get("eclatement")
            ob["eclate"] = {"eclatement": [{"t": round(_nombre(c.get("t"), 0, duree, 0), 3), "ecart": round(_nombre(c.get("ecart"), 0, 3, 0), 3)}
                                           for c in sorted([c for c in e or [] if isinstance(c, dict)], key=lambda c: _nombre(c.get("t"), 0, duree, 0))[:20]]}
        if forme in ("oeuf", "mannequin") and o.get("regards"):          # 1.4.235 : où regarde la tête, à chaque instant choisi
            ob["regards"] = _regards(o["regards"], duree)
        if o.get("dessin"):                                 # 1.4.106 : pièce habillée par ce dessin de référence
            ob["dessin"] = _slug(o["dessin"])
        if forme == "oeuf":                                 # 1.4.169 : une personne en œuf (déplié plus bas : corps et nez)
            ob["taille"] = _nombre(o.get("taille"), 0.8, 2.3, 1.75)
            ob["gestes"] = [{"t": _nombre(g.get("t"), 0, duree, 0), "geste": str(g.get("geste"))[:20]}
                            for g in (o.get("gestes") or [])[:30] if isinstance(g, dict)]      # gardés pour revenir au pantin
            if o.get("couleur_bas"):
                ob["couleur_bas"] = _hex(o.get("couleur_bas"), "#3c4452")
            if o.get("fiche"):
                ob["fiche"] = _slug(o["fiche"])
        if isinstance(o.get("oeuf"), dict):                 # racine d'un œuf déjà déplié
            m = o["oeuf"]
            ob["oeuf"] = {"taille": _nombre(m.get("taille"), 0.8, 2.3, 1.75),
                          "gestes": [{"t": _nombre(g.get("t"), 0, duree, 0), "geste": str(g.get("geste"))[:20]}
                                     for g in (m.get("gestes") or [])[:30] if isinstance(g, dict)]}
            if m.get("couleur_bas"):
                ob["oeuf"]["couleur_bas"] = _hex(m.get("couleur_bas"), "#3c4452")
            if m.get("regards"):
                ob["oeuf"]["regards"] = _regards(m["regards"], duree)
            if o.get("fiche"):
                ob["fiche"] = _slug(o["fiche"])
        if forme == "mannequin":                            # une personne : dépliée plus bas en pièces articulées
            ob["taille"] = _nombre(o.get("taille"), 0.8, 2.3, 1.75)
            ob["couleur_bas"] = _hex(o.get("couleur_bas"), "#3c4452")
            ob["gestes"] = [{"t": _nombre(g.get("t"), 0, duree, 0), "geste": g.get("geste")}
                            for g in (o.get("gestes") or [])[:30] if isinstance(g, dict) and isinstance(g.get("geste"), str)]
            if o.get("fiche"):
                ob["fiche"] = _slug(o["fiche"])
        if isinstance(o.get("mannequin"), dict):           # racine d'un mannequin déjà déplié : ce qu'il fait, pour la consigne
            m = o["mannequin"]
            ob["mannequin"] = {"taille": _nombre(m.get("taille"), 0.8, 2.3, 1.75),
                               "gestes": [{"t": _nombre(g.get("t"), 0, duree, 0), "geste": str(g.get("geste"))[:20]}
                                          for g in (m.get("gestes") or [])[:30] if isinstance(g, dict)]}
            if m.get("regards"):
                ob["mannequin"]["regards"] = _regards(m["regards"], duree)
            if o.get("fiche"):
                ob["fiche"] = _slug(o["fiche"])
        if forme == "glb":
            f = str(o.get("fichier") or "")
            reel = os.path.realpath(f) if f else ""
            permis = [os.path.realpath(d) for d in dossiers_glb if d]
            if not (reel.lower().endswith(".glb") and os.path.isfile(reel)
                    and any(reel.startswith(d + os.sep) for d in permis)):
                ob["forme"] = "cube"                        # un fichier inconnu n'est jamais ouvert
            else:
                ob["fichier"] = reel
                # 1.4.121 : un objet déjà en vraies pièces (OmniPart) s'éclate pièce par pièce : 0 = monté, 1 = pièces écartées
                ob["eclatement"] = [{"t": round(_nombre(c.get("t"), 0, duree, 0), 3), "ecart": round(_nombre(c.get("ecart"), 0, 3, 0), 3)}
                                    for c in sorted([c for c in (o.get("eclatement") or []) if isinstance(c, dict)],
                                                    key=lambda c: _nombre(c.get("t"), 0, duree, 0))[:20]]
                if o.get("textures"):
                    ob["textures"] = True
                if o.get("eclatement_axe") == "z":           # 1.4.132 : éclaté en pile (verticale seulement)
                    ob["eclatement_axe"] = "z"
        for c in sorted([c for c in (o.get("cles") or []) if isinstance(c, dict)],
                        key=lambda c: _nombre(c.get("t"), 0, duree, 0))[:MAX_CLES_PIECE if o.get("partie_de") else MAX_CLES]:
            k = {"t": round(_nombre(c.get("t"), 0, duree, 0), 3)}
            if "pos" in c:
                k["pos"] = _vec(c["pos"], [0, 0, 0])
            if "rot" in c:
                k["rot"] = _vec(c["rot"], [0, 0, 0], 3600)
            if "echelle" in c:
                k["echelle"] = _nombre(c["echelle"], 0.01, 50, 1)
            ob["cles"].append(k)
        if not ob["cles"]:
            ob["cles"] = [{"t": 0.0, "pos": [0, 0, 0]}]
        out["objets"].append(ob)
    if not out["objets"]:
        raise ErreurScene(_("La scène n'a aucun objet."))
    from . import mannequin as MQ
    objets, n_mq = [], 0
    for ob in out["objets"]:
        if ob["forme"] == "oeuf":
            pieces = _deplier_oeuf(ob, duree)
            objets += pieces
            vus.update(x["id"] for x in pieces)
        elif ob["forme"] == "eclate":
            ob["forme"] = "pivot" if isinstance(scene.get("recette"), dict) else "cube"
            objets.append(ob)
            if ob["forme"] == "pivot":                       # l'objet de la recette, à la taille voulue (dims : sa largeur)
                k = max(ob["dims"][:2]) / 1.4
                for c in ob["cles"]:
                    c["echelle"] = round(c.get("echelle", 1) * k, 4)
                ob["dims"] = [1, 1, 1]
                ob["cles"][0].setdefault("echelle", round(k, 4))
                if not ob["eclate"]["eclatement"]:
                    ob["eclate"]["eclatement"] = [{"t": round(duree * a, 3), "ecart": b} for a, b in ((0.1, 0), (0.42, 1), (0.62, 1), (0.95, 0))]
                pieces = ER.pieces_animees(scene["recette"], ob["eclate"]["eclatement"], duree, ob["id"])
                objets += pieces
                vus.update(x["id"] for x in pieces)
        elif ob["forme"] != "mannequin":
            objets.append(ob)
        elif n_mq >= MQ.MAX_MANNEQUINS or len(objets) + 27 > MAX_PIECES:
            ob["forme"] = "cylindre"                         # trop de personnes : une simple silhouette
            ob["dims"] = [0.4, 0.4, ob.pop("taille", 1.75)]
            for k in ("gestes", "couleur_bas"):
                ob.pop(k, None)
            objets.append(ob)
        else:
            n_mq += 1
            pieces = MQ.deplier(ob, duree)
            objets += pieces
            vus.update(x["id"] for x in pieces)
    out["objets"] = objets
    for ob in out["objets"]:
        if ob["parent"] not in vus or ob["parent"] == ob["id"]:
            ob["parent"] = None
    parents = {ob["id"]: ob["parent"] for ob in out["objets"]}
    for ob in out["objets"]:                                 # pas de boucle de parents
        vu, p = {ob["id"]}, ob["parent"]
        while p:
            if p in vu:
                ob["parent"] = None
                break
            vu.add(p)
            p = parents.get(p)
    cam = (scene.get("camera") or {}).get("cles") or []
    for c in sorted([c for c in cam if isinstance(c, dict)], key=lambda c: _nombre(c.get("t"), 0, duree, 0))[:MAX_CLES]:
        out["camera"]["cles"].append({"t": round(_nombre(c.get("t"), 0, duree, 0), 3), "pos": _vec(c.get("pos"), [6, -8, 3]),
                                      "vise": _vec(c.get("vise"), [0, 0, 0.5]),
                                      "focale": _nombre(c.get("focale"), 12, 200, 35)})
    if not out["camera"]["cles"]:
        out["camera"]["cles"] = [{"t": 0.0, "pos": [6, -8, 3], "vise": [0, 0, 0.5], "focale": 35}]
    if scene.get("couleurs_exactes"):                        # 1.4.132 : éclaté d'une photo (couleurs telles quelles)
        out["couleurs_exactes"] = True
    if scene.get("rendu_final"):                             # 1.4.188
        out["rendu_final"] = True
    if scene.get("fond_transparent"):                        # 1.4.134 : fond posé ensuite (couleur exacte de la photo)
        out["fond_transparent"] = True
    if scene.get("camera_fixe"):                             # 1.4.190
        out["camera_fixe"] = True
    if scene.get("camera_exacte"):                           # 1.4.199 : le cadre de l'image du plan, jamais recadré
        out["camera_exacte"] = True
    if isinstance(scene.get("recette"), dict):               # 1.4.251 : l'éclaté : ses pièces, la photo, ce qui se pose dessus
        out["recette"] = scene["recette"]
        out.update({k: scene[k] for k in ("photo", "effets", "noms", "coupe", "beau", "finesse", "ouvert") if scene.get(k)})
    if isinstance(scene.get("jonction"), dict):              # 1.4.190 : l'image dont le plan part et où il revient
        out["jonction"] = scene["jonction"]
    p = _slug(scene.get("principal")) if scene.get("principal") else ""
    out["principal"] = p if p in vus else out["objets"][0]["id"]
    return out


def _regards(liste, duree):
    return [{"t": round(_nombre(r.get("t"), 0, duree, 0), 3), "rot": _vec(r.get("rot"), [0, 0, 0], 180)}
            for r in liste[:MAX_CLES_PIECE] if isinstance(r, dict)] if isinstance(liste, list) else []


def _nez_oeuf(h, rot):
    """La place du nez sur la coquille quand la personne regarde là : rot = [baisser, pencher, tourner] en degrés."""
    z = min(0.92, max(0.55, 0.74 - 0.12 * rot[0] / 30))
    r, a = 0.25 * math.sqrt(1 - ((z - 0.5) / 0.5) ** 2), math.radians(rot[2])
    return [round(r * h * math.sin(a), 3), round(-r * h * math.cos(a), 3), round(z * h, 3)]


def _deplier_oeuf(ob, duree=DUREE_MAX):
    """1.4.169 : la personne en œuf : un repère (son id, ses clefs), un corps ovale posé au sol et un nez clair qui dit où
    elle regarde (vers -y à rot 0, comme le pantin)."""
    h, i, r = float(ob.get("taille") or 1.75), ob["id"], ob["id"][:15]
    garde = {"taille": h, "gestes": ob.get("gestes") or []}
    if ob.get("couleur_bas"):
        garde["couleur_bas"] = ob["couleur_bas"]
    racine = {"id": i, "forme": "pivot", "dims": [1, 1, 1], "couleur": ob["couleur"], "parent": ob.get("parent"),
              "cles": ob["cles"], "oeuf": garde}
    if ob.get("fiche"):
        racine["fiche"] = ob["fiche"]
    if ob.get("regards"):
        garde["regards"] = ob["regards"]
    corps = {"id": f"{r}_corps", "forme": "sphere", "dims": [round(0.5 * h, 3), round(0.5 * h, 3), round(h, 3)],
             "couleur": ob["couleur"], "parent": i, "partie_de": i, "cles": [{"t": 0.0, "pos": [0, 0, round(h / 2, 3)]}]}
    nez = {"id": f"{r}_nez", "forme": "sphere", "dims": [round(0.11 * h, 3)] * 3, "couleur": "#f4f4f4", "parent": i,
           "partie_de": i, "cles": [{"t": 0.0, "pos": [0, round(-0.22 * h, 3), round(0.74 * h, 3)]}]}
    if ob.get("regards"):                                   # 1.4.235 : l'œuf n'a pas de tête, c'est son nez qui dit où il regarde
        from .mannequin import cles_tete
        nez["cles"] = [{"t": t, "pos": _nez_oeuf(h, rot)} for t, rot in cles_tete([], ob["regards"], duree)]
    return [racine, corps, nez]


# 1.4.218 (Philippe, 27/12 : « secrétaire et directrice inverties ») : la couleur de chaque personne ne disait à personne qui elle était
COULEURS_PERSONNES = (("#2f6fd0", "blue", _("bleu")), ("#d03a3a", "red", _("rouge")), ("#2f9e4f", "green", _("vert")), ("#e0b020", "yellow", _("jaune")),
                      ("#8a45c8", "purple", _("violet")), ("#e07a20", "orange", _("orange")), ("#20b0b8", "cyan", _("turquoise")),
                      ("#e070b0", "pink", _("rose")))


def nom_couleur(c):
    """(nom anglais, nom affiché) de la couleur de personne la plus proche ; None pour un gris, qui ne désigne personne."""
    import colorsys
    try:
        h, _l, s = colorsys.rgb_to_hls(*(int(c[k:k + 2], 16) / 255 for k in (1, 3, 5)))
    except (TypeError, ValueError, IndexError):
        return None
    if s < 0.18:
        return None

    def loin(x):
        d = abs(colorsys.rgb_to_hls(*(int(x[k:k + 2], 16) / 255 for k in (1, 3, 5)))[0] - h)
        return min(d, 1 - d)
    p = min(COULEURS_PERSONNES, key=lambda x: loin(x[0]))
    return p[1], p[2]


def distinguer(brut):
    """Une couleur bien à elle pour chaque personne d'une scène écrite par l'IA ; celles qui se distinguent déjà ne changent pas."""
    if not isinstance(brut, dict):
        return brut
    qui = [o for o in brut.get("objets") or [] if isinstance(o, dict) and o.get("forme") in ("oeuf", "mannequin")]
    pris, a_changer = set(), []
    for o in qui:
        n = nom_couleur(o.get("couleur"))
        if n is None or n[0] in pris:
            a_changer.append(o)
        else:
            pris.add(n[0])
    libres = [c for c in COULEURS_PERSONNES if c[1] not in pris]
    for o, c in zip(a_changer, libres):
        o["couleur"] = c[0]
    return brut


def couleurs_personnes(scene):
    """[(id, fiche, couleur en anglais, couleur affichée)] des personnes du brouillon."""
    par_id = {o["id"]: o for o in scene.get("objets") or [] if o.get("id")}
    out = []
    for i, _f in personnes(scene):
        n = nom_couleur(par_id[i].get("couleur"))
        out.append((i, par_id[i].get("fiche") or i, n[0] if n else "", n[1] if n else ""))
    return out


def qui_est_qui(scene, legendes):
    """Dit au modèle vidéo quelle silhouette de couleur est quelle personne, et quelle image lui donne son visage et sa tenue."""
    lignes = []
    for i, fiche, en, _aff in couleurs_personnes(scene):
        n = next((k + 1 for k, l in enumerate(legendes) for nom in (fiche, i) if l.startswith((nom + ":", nom + " ("))), None)
        if en and n:
            lignes.append(f"the {en} figure in @Video1 is {fiche.replace('_', ' ')}, the person of @Image{n}")
    if not lignes:
        return ""
    return ("WHO IS WHO: " + "; ".join(lignes) + ". Each person keeps this identity, place and path during the whole shot, with the face, hair and "
            "complete outfit of her or his own image; the figure colour is only a label.\n\n")


def personnes(scene):
    """1.4.169 : [(id, "oeuf" | "mannequin")] des personnes du brouillon, dans l'ordre."""
    return [(o["id"], "oeuf" if isinstance(o.get("oeuf"), dict) or o.get("forme") == "oeuf" else "mannequin")
            for o in scene.get("objets") or []
            if not o.get("partie_de") and (isinstance(o.get("oeuf"), dict) or isinstance(o.get("mannequin"), dict)
                                           or o.get("forme") in ("oeuf", "mannequin"))]


def changer_modelisation(scene, ident, forme):
    """1.4.169 (Philippe, 21/12 : « l'IA propose et je décide ») : la personne passe d'œuf à pantin ou l'inverse, sans IA
    (gratuit) : mêmes place, trajet et couleur ; les gestes du pantin sont gardés pour y revenir."""
    if forme not in ("oeuf", "mannequin"):
        return scene
    plie = replier(scene)
    for o in plie["objets"]:
        if o["id"] == ident and o.get("forme") in ("oeuf", "mannequin") and o["forme"] != forme:
            o["forme"] = forme
            if forme == "mannequin" and not o.get("gestes"):
                o["gestes"] = [{"t": 0, "geste": "debout"}]
    neuve = valider(_avec_recette(plie, scene), [os.path.dirname(o["fichier"]) for o in plie["objets"] if o.get("fichier")])
    for k in ("pieces_glb", "dessins_ref", "fichiers_dessins", "jonction"):
        if scene.get(k):
            neuve[k] = scene[k]
    return neuve


# ------------------------------------------------------------------ l'IA écrit et corrige la scène
CONSIGNE_SCENE = """You build a rough 3D DRAFT ("brouillon") of one video shot in simple shapes, to lock the camera move and the
gestures before a video AI renders it for real. Answer with ONE JSON object only (no code, no comments), written in this order:
"duree", "camera", "principal", then "objets" with the PEOPLE FIRST, the moving subjects next and the set last (at most 25 simple volumes for
the set). Every person of the shot is in the scene, even one who enters later (outside the frame until then):
{"duree": seconds (1 to 15), "cadence": 24, "taille": [W, H], "fond": "#hex", "sol": true|false, "couleur_sol": "#hex",
 "principal": "id of the main object",
 "objets": [{"id": "short_snake_case", "forme": "cube"|"cylindre"|"sphere"|"cone"|"tore"|"plan"|"fuseau"|"aile"|"helice"|"roue"|"capot"{glb},
   "dims": [x, y, z] metres (full size; cylinders and cones stand along z; "fuseau" = streamlined body along x, round nose at
   +x, tapered tail at -x (fuselage, rocket, fish, car body); "aile" = flat airfoil, span along y, leading edge at +x,
   thinner trailing edge, tapered tips (wing, tailplane, fin when rotated, fan blade); "helice" = two crossed blades in the y-z
   plane, axis along x; "roue" = tyre with hub, axle along y; "capot" = rounded dome, flat base at z = 0 (cowling, cockpit
   canopy, shell)), "couleur": "#hex", "parent": "id" or null (a child follows its parent; its
   keys are then relative to the parent), "cles": [{"t": seconds, "pos": [x, y, z], "rot": [x, y, z] degrees, "echelle": 1}]}],
 "camera": {"cles": [{"t": seconds, "pos": [x, y, z], "vise": [x, y, z] (point looked at), "focale": mm (35 normal, 85 tight)}]}}
OBJECT THAT COMES APART: when the message says so, the exploding object is ONE object {"id", "forme": "eclate", "dims": [width, width, width] metres, "cles" (its
path: "pos" = its foot on the ground), "eclatement": [{"t": seconds, "ecart": 0 whole, 1 open}]}; PhilCut builds all its parts itself.
PEOPLE: never build a person from parts; use ONE object {"id": "name", "forme": "mannequin", "taille": height in metres
(1.75), "couleur": "#hex" (top), "couleur_bas": "#hex" (trousers), "fiche": "library id" if the person is one of the LIBRARY
CHARACTERS below, "gestes": [{"t": seconds, "geste": name}], "cles": [{"t", "pos" (feet on the ground), "rot" [0, 0, z]}]}.
A mannequin faces -y at rot [0, 0, 0] (towards a camera placed at negative y); turn it with rot z. Gestures (each held until
the next one; always give one at t = 0):
{gestes}
At most 4 mannequins. For "marche", move the mannequin with its cles at about 1.2 m/s at the same time.
SIMPLE PERSON: a person who only stands, waits, walks, arrives or leaves is {"id", "forme": "oeuf", "taille", "couleur" (one
clear colour per person), "fiche", "cles"}: a plain coloured egg with a small nose on the side it faces (-y at rot 0). It
fixes the place and the path only; the video AI invents the natural gestures. Choose "mannequin" only when a precise gesture
must be read in the draft (wave, salute, sit, point). Any number of eggs. The user may switch each person afterwards.
Rules: metres, z up, ground at z = 0. Build each object from several named parts with the closest shapes (an airplane:
"fuseau" fuselage, "aile" wings and tailplane, an "aile" rotated 90° about x for the fin, "helice" propeller, "roue" wheels,
"capot" canopy; a watch: glass, bezel, screen, case, buttons, battery, back, strap) with distinct flat colours, so each part reads
clearly. Always give "pos" and "rot" in the first key (t = 0) of every object. Keys interpolate smoothly; give a key at each change of motion, at t = 0
and at the end. For an exploded view, move the parts apart along clear axes, hold, then bring them back if asked, SLOWLY: about 1 s
whole, at least 3 s to open, 2 s held open, at least 3 s to close; the camera nearly still meanwhile. For a gesture,
parent the forearm to the upper arm and rotate it. Keep the main subject inside the frame all the time; the camera never goes
through objects unless asked. Size {W}×{H}, {duree} seconds unless the description says otherwise."""


def _dessins(dessins):
    """1.4.106 : les dessins de référence qui seront projetés sur les pièces (l'IA marque les pièces de chaque sujet)."""
    if not dessins:
        return ""
    return ("\nDRAWINGS (the real look of a subject; PhilCut projects each drawing onto the parts marked with it, as seen by the"
            " camera at t = 0): " + "; ".join(f"{_slug(i)}: {en}" for i, en in dessins)
            + '. Give every part of that subject "dessin": "<drawing id>" (never on the ground, the sky or people), and at t = 0'
              " show the subject from the same side as its drawing, whole, before anything moves.")


def _consigne(L, H, duree, glb):
    from . import mannequin as MQ
    return (CONSIGNE_SCENE.replace("{gestes}", MQ.decrire_gestes()).replace("{glb}", '|"glb" (only for the library objects below)' if glb else "")
            .replace("{W}", str(L)).replace("{H}", str(H)).replace("{duree}", f"{duree:g}"))


def _personnages(personnages):
    """1.4.89 : les personnages de la bibliothèque, joués par des mannequins (leur fiche les habille ensuite)."""
    if not personnages:
        return ""
    return ("\n\nLIBRARY CHARACTERS (play each with a mannequin whose \"fiche\" is the id; the video AI will dress it from the "
            "character sheet):\n" + "\n".join(f"- {p['id']}: {p.get('nom', '')} — {p.get('description', '')[:160]}"
                                              for p in personnages))


def _bibliotheque(objets_glb):
    if not objets_glb:
        return ""
    simples = {n: f for n, f in objets_glb.items() if not isinstance(f, dict)}
    pieces = {n: f for n, f in objets_glb.items() if isinstance(f, dict)}
    t = ""
    if simples:
        t += ("\n\nLIBRARY OBJECTS you may place with forme \"glb\" and their \"fichier\" (they are already modelled; dims are "
              "the size to give them):\n" + "\n".join(f"- {n}: fichier \"{f}\"" for n, f in simples.items()))
    if pieces:                                       # 1.4.121 : objets 3D déjà en vraies pièces, faits d'après le dessin
        t += ("\n\nREAL 3D MODELS made from the drawings, ALREADY SPLIT INTO THEIR REAL PARTS. Use each one as ONE object with "
              "forme \"glb\", its \"fichier\", \"dims\" = its size in metres (largest side), and NEVER rebuild that subject "
              "from boxes or simple shapes. Move, turn and scale it with \"cles\" like any object. To break it apart and put it "
              "back together, give it \"eclatement\": [{\"t\": seconds, \"ecart\": 0 to 3}] (0 = assembled, 1 = every part "
              "clearly pulled away from the centre, 2 = wide exploded view); hold each state with two keys at the same ecart; "
              "PhilCut moves every real part outwards itself. Keep it whole in frame while it is exploded:\n"
              + "\n".join(f"- {n}: fichier \"{f['fichier']}\" ({f.get('nb', '?')} parts){' — ' + f['en'][:140] if f.get('en') else ''}"
                           for n, f in pieces.items()))
    return t


def ameliorer(params, texte, langue="fr"):
    """« On écrit, Claude améliore » : la description reprise, plus précise sur la caméra, les durées et les gestes."""
    from . import ia
    consignes = ("Tu améliores la description d'un plan vidéo pour qu'un brouillon 3D puisse être construit : qui ou quoi est "
                 "dans l'image, chaque mouvement avec ses secondes, la caméra (où elle est, ce qu'elle vise, comment elle bouge), "
                 "la durée totale. Garde l'idée et le ton de l'auteur, n'invente pas d'histoire. Réponds par le texte amélioré "
                 f"seulement, en {'français' if langue == 'fr' else langue}.")
    return ia.demander(params, consignes, texte, max_jetons=3000)


def marquer_pieces(scene, pieces):
    """1.4.121 : les objets faits d'un GLB en pièces reprennent l'option « textures » (aspect du dessin) de leur fiche."""
    par_fichier = {os.path.realpath(v["fichier"]): v for v in (pieces or {}).values() if isinstance(v, dict)}
    for ob in scene.get("objets") or []:
        v = par_fichier.get(os.path.realpath(ob.get("fichier") or "")) if ob.get("forme") == "glb" else None
        if v is not None and v.get("textures"):
            ob["textures"] = True
    return scene


def params_3d(params, correction=False):
    """1.4.182 (Philippe, 22/12 : « Opus première scène, Sonnet dernière version après ») : la première scène 3D est écrite par
    Opus ; ses corrections et relectures par le dernier Sonnet (deux fois moins cher), quand Claude est l'IA de texte choisie.
    « Rapide » (Look pro) garde le modèle habituel ; Gemini choisi reste choisi."""
    from . import ia, registre_ia as REG
    ms = ia.moteurs(params or {})
    if not ms or ms[0][0] != "claude" or (params or {}).get("motion_pro_modele") == "rapide":
        return params
    return dict(params, ia_modele_claude=REG.modele("texte_claude_3d" if correction else "texte_claude_fort"))


def _oublies(r, attendus):
    """Les personnes attendues ({id: nom}) que la scène écrite par l'IA ne contient pas."""
    objets = [o for o in (r.get("objets") or []) if isinstance(o, dict)] if isinstance(r, dict) else []
    vus = {_slug(o[k]) for o in objets for k in ("id", "fiche") if o.get(k)}
    return [nom for i, nom in (attendus or {}).items() if _slug(i) not in vus and _slug(nom) not in vus]


def _sans_camera(r):
    return not isinstance(r, dict) or not [c for c in ((r.get("camera") or {}).get("cles") or []) if isinstance(c, dict)]


def _demander_scene(params, consigne, texte, attendus=None, **k):
    """La scène entière, ou une erreur claire. 1.4.216 (Philippe, 27/12 : « le Blender ne met plus les personnages ») : une longue scène était
    coupée à 6 000 jetons ; le début, seul, passait pour bon : des murs, plus personne, et la caméra d'office de PhilCut, immobile."""
    from . import ia
    rappel = ""
    for place in (16000, 32000):
        ia.dernier["coupe"] = False
        r = ia.demander(params, consigne, texte + rappel, json_attendu=True, max_jetons=place, **k)
        coupe, manque = bool(ia.dernier.get("coupe")), _oublies(r, attendus)
        ia.dernier["coupe"] = False
        if not (coupe or _sans_camera(r) or manque):
            return r
        from .journal import ecrire as noter
        noter("Brouillon 3D", f"scène incomplète (coupée : {coupe}, sans caméra : {_sans_camera(r)}, oubliés : {', '.join(manque) or '-'}) : redemandée")
        rappel = ("\n\nYOUR PREVIOUS ANSWER WAS INCOMPLETE" + (f": these people were missing: {', '.join(manque)}" if manque else "")
                  + ". Write the camera first, then every person, then at most 15 volumes for the set, with few keys each.")
    if coupe or _sans_camera(r):
        raise ErreurScene(_("L'IA n'a pas pu écrire le brouillon en entier (sa réponse a été coupée deux fois). Raccourcissez la description du "
                            "plan, ou filmez-le sans brouillon."))
    r["oublies"] = manque                                     # montré dans la fenêtre du brouillon : à vous de juger
    return r


def ecrire(params, description, taille=(1280, 720), duree=6.0, objets_glb=None, dossiers_glb=(), personnages=None,
           dessins=None, images=None):
    """La scène écrite par l'IA de texte d'après la description (vérifiée). dessins : [(id, description anglaise)].
    images (1.4.187) : [(id, chemin)] montrées à l'IA : dans la méthode suivie, l'IA construit le brouillon « de CETTE montre » ;
    PhilCut ne lui montrait pas le Piper, elle inventait un avion à aile basse."""
    L, H = taille
    images = [(i, c) for i, c in images or [] if c and os.path.isfile(c)][:3]
    if images:
        description += ("\n\nREFERENCE PICTURES attached, in order: " + ", ".join(i for i, _c in images) + ". LOOK at them and give the "
                        "volumes of each subject the same silhouette and proportions as its picture: place of the wings (high or low), "
                        "struts, tail, wheels, number of parts, and the same side facing the camera at t = 0. Volumes only, no detail.")
    r = _demander_scene(params_3d(params), _consigne(L, H, duree, bool(objets_glb)) + _bibliotheque(objets_glb) + _personnages(personnages)
                        + _dessins(dessins), description, {p["id"]: p.get("nom", p["id"]) for p in personnages or []},
                        images=[c for _i, c in images] or None)
    neuve = valider(distinguer(r), dossiers_glb)
    if r.get("oublies"):
        neuve["oublies"] = r["oublies"]
    return neuve


def corriger(params, scene, remarque, objets_glb=None, dossiers_glb=(), personnages=None, dessins=None):
    """La scène corrigée d'après une remarque en clair (« la caméra sort par le hublot »). Les dessins projetés restent."""
    L, H = scene["taille"]
    if dessins is None and scene.get("dessins_ref"):
        dessins = [tuple(x) for x in scene["dessins_ref"]]
    if objets_glb is None and scene.get("pieces_glb"):         # 1.4.121 : les objets en vraies pièces restent après correction
        objets_glb = scene["pieces_glb"]
        dossiers_glb = tuple(dossiers_glb or ()) + tuple({os.path.dirname(v["fichier"]) for v in objets_glb.values()
                                                          if isinstance(v, dict)})
    if scene.get("recette") and not personnes(scene):          # 1.4.251 : un éclaté seul : la remarque change ses pièces et son mouvement
        return _corriger_eclate(params, scene, remarque)
    texte = ("CURRENT SCENE:\n" + json.dumps(replier(scene), ensure_ascii=False) + "\n\nCHANGE ASKED BY THE USER (keep everything else):\n"
             + remarque)
    r = _demander_scene(params_3d(params, True), _consigne(L, H, scene["duree"], bool(objets_glb)) + _bibliotheque(objets_glb)
                        + _personnages(personnages), texte + "\n" + _dessins(dessins))
    neuve = valider(_avec_recette(distinguer(r), scene), dossiers_glb)
    if scene.get("pieces_glb"):
        neuve["pieces_glb"] = scene["pieces_glb"]
        marquer_pieces(neuve, scene["pieces_glb"])
    for k in ("dessins_ref", "fichiers_dessins", "jonction"):
        if scene.get(k):
            neuve[k] = scene[k]
    return neuve


def _avec_recette(brut, scene):
    """La scène réécrite par l'IA garde les pièces de l'éclaté, qu'elle ne voit que comme un seul objet."""
    if isinstance(brut, dict) and scene.get("recette"):
        brut.update({k: scene[k] for k in ("recette", "photo", "effets", "noms", "coupe", "ouvert") if scene.get(k)})
    return brut


def _corriger_eclate(params, scene, remarque):
    from . import eclate_recette as ER
    r = ER.corriger(params, scene["recette"], remarque, (params or {}).get("motion_pro_details") or "riche", scene.get("photo"))
    regl = dict(scene["recette"].get("reglages") or {}, **(r.get("reglages") or {}))
    r["reglages"] = regl
    j = scene.get("jonction")
    neuve = ER.scene(r, scene["taille"], regl.get("ecart", 1.0), regl.get("penche"), regl.get("hauteur", r.get("vue", 16.0)), regl.get("duree", scene["duree"]),
                     regl.get("remonter", True), noms=bool(regl.get("noms", scene.get("noms"))), effets=bool(regl.get("effets", scene.get("effets"))),
                     coupe=bool(regl.get("coupe", scene.get("coupe"))), photo=scene.get("photo"), fixe=bool(j), tour=0 if j else 40.0)
    neuve["fond"] = scene["fond"]
    neuve.pop("beau", None)
    if j:
        neuve["jonction"] = j
    return valider(neuve)


def marquer_dessin(scene, dessin):
    """Repli si l'IA n'a marqué aucune pièce : un seul dessin et un seul sujet ; toutes les pièces qui ne sont ni une personne,
    ni un décor (plus de 30 m, ou un plan) le reçoivent."""
    if any(o.get("dessin") for o in scene["objets"]):
        return scene
    for o in scene["objets"]:
        if (o.get("partie_de") or o["forme"] in ("pivot", "mannequin", "plan", "glb") or isinstance(o.get("mannequin"), dict)
                or max(o.get("dims") or [1]) > 30):
            continue
        o["dessin"] = _slug(dessin)
    return scene


def preparer_dessin(chemin, sortie):
    """Le dessin recadré sur le sujet (pixels opaques) et posé sur sa couleur moyenne : projeté, il couvre tout le sujet, et
    les bords transparents ne font pas de trous noirs."""
    from PySide6.QtGui import QImage, QPainter, QColor
    q = QImage(chemin)
    if q.isNull():
        return None
    q = q.convertToFormat(QImage.Format_ARGB32)
    w, h = q.width(), q.height()
    pas = max(1, max(w, h) // 400)
    xs, ys, r, g, b, n = [], [], 0, 0, 0, 0
    for y in range(0, h, pas):
        for x in range(0, w, pas):
            c = q.pixelColor(x, y)
            if c.alpha() > 128:
                xs.append(x)
                ys.append(y)
                r, g, b, n = r + c.red(), g + c.green(), b + c.blue(), n + 1
    if not n:
        return None
    x0, x1, y0, y1 = max(0, min(xs) - pas), min(w, max(xs) + pas), max(0, min(ys) - pas), min(h, max(ys) + pas)
    coupe = q.copy(x0, y0, x1 - x0, y1 - y0)
    fond = QImage(coupe.size(), QImage.Format_RGB32)
    fond.fill(QColor(r // n, g // n, b // n))
    p = QPainter(fond)
    p.drawImage(0, 0, coupe)
    p.end()
    fond.save(sortie)
    return sortie


def replier(scene):
    """La scène telle que l'IA l'écrit : chaque mannequin redevient un seul objet (ses pièces et poses sont refaites par PhilCut)."""
    out = dict(scene)
    objets = []
    for o in scene.get("objets") or []:
        if o.get("partie_de"):
            continue
        if isinstance(o.get("mannequin"), dict):
            o = dict(o, forme="mannequin", taille=o["mannequin"].get("taille", 1.75), gestes=o["mannequin"].get("gestes") or [],
                     **({"regards": o["mannequin"]["regards"]} if o["mannequin"].get("regards") else {}))
            o.pop("mannequin", None)
            o.pop("dims", None)
        elif isinstance(o.get("oeuf"), dict):               # 1.4.169
            o = dict(o, forme="oeuf", taille=o["oeuf"].get("taille", 1.75), gestes=o["oeuf"].get("gestes") or [],
                     **({"regards": o["oeuf"]["regards"]} if o["oeuf"].get("regards") else {}))
            if o["oeuf"].get("couleur_bas"):
                o["couleur_bas"] = o["oeuf"]["couleur_bas"]
            o.pop("oeuf", None)
            o.pop("dims", None)
        elif isinstance(o.get("eclate"), dict):             # 1.4.251 : l'objet éclaté redevient une seule chose ; ses pièces sont refaites
            k = max([c.get("echelle", 1) for c in o.get("cles") or []] or [1])
            o = dict(o, forme="eclate", eclatement=o["eclate"].get("eclatement") or [], dims=[round(1.4 * k, 3)] * 3,
                     cles=[{a: b for a, b in c.items() if a != "echelle"} for c in o.get("cles") or []])
            o.pop("eclate")
        objets.append(o)
    out["objets"] = objets
    return out


# ------------------------------------------------------------------ rythme d'un éclaté
# 1.4.188 (Philippe, 23/12 : « fais-moi un Blender lent, tu le rends trop rapide ») : rien ne fixait le rythme ; en 5 s, les pièces
# partaient et revenaient en 1 à 2 s. Un éclaté : 1 s entier, 3 s pour s'ouvrir, 2 s ouvert, 3 s pour se refermer
# 1.4.190 (Philippe, 23/12 23h46 : « on a ralenti, mais un peu trop ») : 2,2 s pour s'ouvrir et autant pour se refermer
DUREE_ECLATE, OUVERTURE_MINI = 7.0, 2.2
# 1.4.251 : « en plusieurs morceaux qui montent, puis revient à l'état initial » est un éclaté aussi, quel que soit le verbe
ECLATE = re.compile(r"explod|break(?:s|ing)? (?:apart|into)|(?:com|fl|tak|pull|fall|drift|float)\w* apart|disassembl|dismantl|deconstruct|separat\w+ (?:into|parts)|"
                    r"split\w* (?:into|apart)|(?:parts|pieces|layers|components|ingredients) (?:\w+ ){0,3}(?:rise|lift|float|fly|separate|move apart|levitate)|"
                    r"éclat|démont|(?:en|plusieurs|ses) (?:morceaux|pièces)", re.I)


def est_eclate(texte):
    return bool(ECLATE.search(texte or ""))


def _au_temps(scene, f, duree):
    """La même scène, chaque instant t (pièces, gestes, éclatement, caméra) déplacé en f(t)."""
    out = copy.deepcopy(scene)

    def temps(liste):
        for c in liste or []:
            if isinstance(c, dict) and "t" in c:
                c["t"] = round(f(float(c["t"])), 3)
    for o in out.get("objets") or []:
        temps(o.get("cles"))
        temps(o.get("eclatement"))
        temps(o.get("gestes"))
        temps((o.get("eclate") or {}).get("eclatement"))
        for g in ("mannequin", "oeuf"):
            if isinstance(o.get(g), dict):
                temps(o[g].get("gestes"))
                temps(o[g].get("regards"))
    temps((out.get("camera") or {}).get("cles"))
    if out.get("ouvert"):
        out["ouvert"] = round(f(float(out["ouvert"])), 3)
    out["duree"] = round(duree, 3)
    return out


def etirer(scene, duree):
    """La même scène jouée en `duree` secondes : tout est étiré ensemble."""
    duree = max(1.0, min(float(DUREE_MAX), float(duree)))
    k = duree / max(0.1, float(scene.get("duree") or 1.0))
    return _au_temps(scene, lambda t: t * k, duree)


def ouverture(scene):
    """Le temps, en secondes, du passage le plus rapide d'un éclaté (pièces qui partent ou reviennent) ; None sans éclaté."""
    ecarts = [b["t"] - a["t"] for o in scene.get("objets") or [] for a, b in zip(o.get("eclatement") or [], (o.get("eclatement") or [])[1:])
              if abs(b["ecart"] - a["ecart"]) > 0.3]
    return min(ecarts) if ecarts else None


def rythmer(scene, description=""):
    """Un éclaté trop rapide est ralenti (jamais accéléré) : seuls les moments où les pièces bougent s'allongent, pas les pauses."""
    if ouverture(scene) is None:
        return etirer(scene, DUREE_ECLATE) if est_eclate(description) and float(scene["duree"]) < DUREE_ECLATE else scene
    fin = float(scene["duree"])
    bords, vifs = {0.0, fin}, []
    for o in scene.get("objets") or []:
        e = o.get("eclatement") or []
        bords |= {float(c["t"]) for c in e}
        vifs += [(a["t"], b["t"]) for a, b in zip(e, e[1:]) if abs(b["ecart"] - a["ecart"]) > 0.3 and b["t"] - a["t"] < OUVERTURE_MINI]
    if not vifs:
        return scene
    bords = sorted(bords)
    points, total = [(0.0, 0.0)], 0.0
    for a, b in zip(bords, bords[1:]):
        k = max([OUVERTURE_MINI / max(0.05, y - x) for x, y in vifs if x <= a and b <= y] or [1.0])
        total += (b - a) * k
        points.append((b, total))
    serre = min(1.0, DUREE_MAX / max(0.1, total))

    def f(t):
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            if t <= x1:
                return (y0 + (y1 - y0) * (t - x0) / max(1e-6, x1 - x0)) * serre
        return points[-1][1] * serre
    return _au_temps(scene, f, total * serre)


def en_pieces(scene):
    """Un objet en vraies pièces (fait d'après mon image) est dans la scène : le rendu Blender peut servir d'image finale."""
    return bool(scene.get("recette")) or any(o.get("forme") == "glb" and o.get("fichier") for o in scene.get("objets") or [])


def tourner(scene, degres=90):
    """L'objet en pièces tourné sur lui-même (sa face n'est pas toujours la bonne à la sortie d'OmniPart)."""
    out = copy.deepcopy(scene)
    for o in out.get("objets") or []:
        if o.get("forme") == "glb" or o.get("eclate"):
            for c in o.get("cles") or []:
                r = list(c.get("rot") or [0, 0, 0])
                c["rot"] = [r[0], r[1], round(r[2] + degres, 2)]
    return out


# ------------------------------------------------------------------ rendu
def en_gris(scene):
    """1.4.187 (décision de Philippe du 21/12, « gris seulement », et guide RFIA : « décor en gris uni ») : tout en gris neutres,
    sauf les personnes (un œuf ou un pantin garde sa couleur, qui dit qui il est). Une couleur dans le brouillon était recopiée."""
    if scene.get("couleurs_exactes") or any(o.get("dessin") for o in scene.get("objets") or []):
        return scene

    def gris(c, bas=0.42, haut=0.80):
        try:
            v = [int(c[k:k + 2], 16) / 255 for k in (1, 3, 5)]
        except (TypeError, ValueError, IndexError):
            v = [0.6] * 3
        n = round(255 * (bas + (haut - bas) * (0.3 * v[0] + 0.59 * v[1] + 0.11 * v[2])))
        return f"#{n:02x}{n:02x}{n:02x}"
    out = copy.deepcopy(scene)
    for o in out.get("objets") or []:
        if not (o.get("partie_de") or o.get("textures") or isinstance(o.get("oeuf"), dict) or isinstance(o.get("mannequin"), dict)):
            o["couleur"] = gris(o.get("couleur"))
    out["fond"], out["couleur_sol"] = "#d9dbdd", gris(out.get("couleur_sol"), 0.5, 0.66)
    return out


def _encoder(d, scene, sortie):
    from . import jonction as J, moteur
    moteur.lancer(["-y", "-v", "error", "-framerate", str(scene["cadence"]), "-i", os.path.join(d, "img_%04d.png"),
                   "-vf", "scale=out_color_matrix=bt709:out_range=tv", *J.moteur_709(), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", sortie])


def fabriquer(scene, sortie, params=None, progression=None, arret=lambda: False, dessins=None, par_image=None):
    """Le brouillon en MP4 (sans son) ; renvoie {video, positions, premiere, derniere} (images PNG de début et de fin).
    dessins : {id: chemin du dessin} projetés sur les pièces marquées (1.4.106 ; sinon ceux gardés dans la scène)."""
    from . import blender
    from . import jonction as J
    if isinstance(scene.get("jonction"), dict) and os.path.isfile(scene["jonction"].get("decor") or ""):
        scene = J.preparer_scene(scene)
        par_image = par_image or J.poseur(scene["jonction"], scene["taille"])
    brut = scene
    scene = valider(scene, [os.path.dirname(o["fichier"]) for o in scene.get("objets", []) if o.get("fichier")])
    d = tempfile.mkdtemp(prefix="brouillon3d-")
    fichiers = dessins or brut.get("fichiers_dessins") or {}
    if fichiers:                                              # 1.4.106 : les dessins projetés sur les pièces
        for i, ch in list(fichiers.items())[:6]:
            if len(fichiers) == 1:
                marquer_dessin(scene, i)
            ok = preparer_dessin(ch, os.path.join(d, f"dessin_{_slug(i)}.png")) if ch and os.path.isfile(ch) else None
            if ok:
                scene.setdefault("textures", {})[_slug(i)] = ok
        scene["fichiers_dessins"] = dict(fichiers)
        if brut.get("dessins_ref"):
            scene["dessins_ref"] = brut["dessins_ref"]
    if scene.get("beau") and scene.get("photo"):              # 1.4.251 : chaque pièce porte son morceau de la photo
        from . import eclate_recette as ER
        ER.plaquettes(scene, d)
    with open(os.path.join(d, "scene.json"), "w", encoding="utf-8") as f:
        json.dump(scene if fichiers or (params or {}).get("brouillon_couleurs") else en_gris(scene), f)
    blender.rendre(os.path.join(d, "scene.json"), d, params, progression, arret)
    images = sorted(x for x in os.listdir(d) if x.startswith("img_") and x.endswith(".png"))
    if not images:
        raise RuntimeError(_("Blender n'a rendu aucune image."))
    for o in scene["objets"]:
        o.pop("plaque", None)
    if par_image:                                             # 1.4.188 : rendu transparent posé sur le décor, image par image
        for n, x in enumerate(images):
            par_image(os.path.join(d, x), n, len(images))
    avec_effets = bool(scene.get("recette") and scene.get("effets"))
    if not avec_effets:
        _encoder(d, scene, sortie)
    base = os.path.splitext(sortie)[0]
    shutil.copy2(os.path.join(d, images[0]), base + "_premiere.png")
    shutil.copy2(os.path.join(d, images[-1]), base + "_derniere.png")
    with open(os.path.join(d, "positions.json"), encoding="utf-8") as f:
        pos = json.load(f)
    pos = J.deplacer_positions(pos, (getattr(par_image, "memoire", None) or {}).get("m"), scene["taille"])
    if avec_effets:                                           # 1.4.251 : poussière et étincelles, aux places de Blender
        from . import effets_eclate as EE
        EE.poussieres([os.path.join(d, x) for x in images], pos, scene, arret)
        _encoder(d, scene, sortie)
    with open(base + "_positions.json", "w", encoding="utf-8") as f:
        json.dump(pos, f)
    scene.pop("textures", None)                              # fichiers du dossier temporaire, effacé juste après
    with open(base + "_scene.json", "w", encoding="utf-8") as f:
        json.dump(scene, f, ensure_ascii=False)
    shutil.rmtree(d, ignore_errors=True)
    return {"video": sortie, "positions": pos, "premiere": base + "_premiere.png", "derniere": base + "_derniere.png",
            "scene": scene, **({"oublies": brut["oublies"]} if brut.get("oublies") else {})}


CONSIGNE_RELECTURE = """You check a rough 3D DRAFT of one video shot. You receive the description of the shot, the scene (JSON)
and {n} frames of the rendered draft in time order (at {instants} s). LOOK at the frames and compare them with the
description. Check, in this order: the main subject is whole inside the frame in every frame; people and objects stand on
the ground (nothing floats or sinks); nothing passes through anything; each person is where the description says (left,
right, near what, facing what) and enters or leaves the frame when it says; sizes are plausible next to each other (a person
is 1.7 m, a car 4.5 m, a business jet 20 m); the camera move is the one described; the picture is readable (not too far, not
hidden). Small imprecisions are fine: this is a grey draft, never ask for beauty, textures or detail.
Answer with ONE JSON object: {"ok": true|false, "defauts": ["one short sentence in French per real defect seen in the
frames, with its time"], "scene": null if ok, else the FULL corrected scene in the same format, changing only what fixes the
defects}."""


def images_relecture(video, dossier, n=4):
    """n images du brouillon réparties dans le temps (début, milieu…, fin) : [(instant, chemin)]."""
    from . import moteur
    duree = float(moteur.sonder(video).get("duree") or 0)
    out = []
    for k in range(n):
        t = max(0.0, min(duree - 0.08, duree * k / max(1, n - 1)))
        ch = os.path.join(dossier, f"relecture_{k}.jpg")
        moteur.lancer(["-y", "-v", "error", "-ss", f"{t:.3f}", "-i", video, "-frames:v", "1", "-vf", "scale=768:-2", "-q:v", "4", ch])
        if os.path.isfile(ch):
            out.append((round(t, 2), ch))
    return out


def remarque_planche(avis):
    """1.4.171 : la planche d'avis de Philippe : avis = [(instant en s, ok bool, texte)] -> la remarque en clair pour l'IA
    (vide si tout est bon)."""
    lignes = []
    for t, ok, texte in avis:
        if ok and not (texte or "").strip():
            continue
        if not ok or (texte or "").strip():
            lignes.append(f"At {t:g} s: " + ((texte or "").strip() or "not good, fix what is wrong in this frame")
                          + ("" if not ok else " (frame accepted, only this remark)"))
    return "Fix these points seen in the rendered draft, keep everything else:\n" + "\n".join(lignes) if lignes else ""


def cout_relecture(params, passes=3, n=4):
    """Le prix au plus de la relecture par l'IA (le rendu Blender est gratuit)."""
    from . import ia
    return round(passes * ia.estimer_cout(params_3d(params, True), texte_jetons=7000, images=n, sortie_jetons=9000)[2], 2)


def relire(params, scene, video, description, n=4):
    """1.4.169 (Philippe, 21/12 : boucle « regarder et corriger ») : l'IA REGARDE des images du brouillon rendu et dit ce qui
    ne va pas ; renvoie (défauts, scène corrigée ou None si tout va). Elle n'écrit que des données de scène."""
    from . import ia
    d = tempfile.mkdtemp(prefix="brouillon3d-relecture-")
    try:
        vues = images_relecture(video, d, n)
        if not vues:
            raise RuntimeError(_("Le brouillon n'a pas pu être lu pour la relecture."))
        objets_glb = scene.get("pieces_glb") or None
        dossiers = tuple({os.path.dirname(v["fichier"]) for v in (objets_glb or {}).values() if isinstance(v, dict)}
                         | {os.path.dirname(o["fichier"]) for o in scene.get("objets", []) if o.get("fichier")})
        L, H = scene["taille"]
        consigne = (CONSIGNE_RELECTURE.replace("{n}", str(len(vues))).replace("{instants}", ", ".join(f"{t:g}" for t, _c in vues))
                    + "\n\nSCENE FORMAT:\n" + _consigne(L, H, scene["duree"], bool(objets_glb)) + _bibliotheque(objets_glb))
        ia.dernier["coupe"] = False
        r = ia.demander(params_3d(params, True), consigne, "DESCRIPTION:\n" + description + "\n\nSCENE:\n"
                        + json.dumps(replier(scene), ensure_ascii=False), images=[c for _t, c in vues], json_attendu=True,
                        max_jetons=20000)
        if isinstance(r, dict) and isinstance(r.get("scene"), dict) and (ia.dernier.get("coupe") or _sans_camera(r["scene"])):
            r["scene"] = None                                 # correction coupée en route : le brouillon d'avant est gardé
    finally:
        shutil.rmtree(d, ignore_errors=True)
    if not isinstance(r, dict):
        raise RuntimeError(_("L'IA n'a pas su relire le brouillon."))
    defauts = [str(x)[:240] for x in (r.get("defauts") or []) if x][:8]
    if r.get("ok") or not isinstance(r.get("scene"), dict):
        return defauts, None
    neuve = valider(_avec_recette(distinguer(r["scene"]), scene), dossiers)
    if scene.get("pieces_glb"):
        neuve["pieces_glb"] = scene["pieces_glb"]
        marquer_pieces(neuve, scene["pieces_glb"])
    for k in ("dessins_ref", "fichiers_dessins", "jonction"):
        if scene.get(k):
            neuve[k] = scene[k]
    return defauts, neuve


def relire_et_corriger(params, brouillon, description, sortie, passes=3, progression=None, arret=lambda: False):
    """Jusqu'à « passes » tours : relire le brouillon rendu, le corriger, le rendre de nouveau. Renvoie (brouillon, journal) ;
    journal = [(tour, [défauts])]. S'arrête dès que l'IA ne voit plus de défaut."""
    journal, base = [], os.path.splitext(sortie)[0]
    for k in range(1, passes + 1):
        if arret():
            break
        if progression:
            progression((k - 1) / passes, _("Relecture {k} sur {n} : l'IA regarde le brouillon…", k=k, n=passes))
        defauts, neuve = relire(params, brouillon["scene"], brouillon["video"], description)
        journal.append((k, defauts))
        if neuve is None:
            break
        if progression:
            progression((k - 0.6) / passes, _("Relecture {k} sur {n} : Blender refait le brouillon…", k=k, n=passes))
        brouillon = fabriquer(neuve, f"{base}_{k}.mp4", params,
                              (lambda f, txt="", k=k: progression((k - 0.6 + 0.6 * f) / passes, txt)) if progression else None, arret)
    return brouillon, journal


def position(positions, t, objet):
    """[cx, cy, x0, y0, x1, y1] (0 à 1) de l'objet à l'instant t du brouillon, ou None."""
    imgs = positions.get("images") or []
    if not imgs:
        return None
    k = max(0, min(len(imgs) - 1, int(round(t * float(positions.get("cadence") or 24)))))
    return imgs[k].get(objet)


# ------------------------------------------------------------------ consigne du modèle vidéo
CONSIGNE_VIDEO = """You write the prompt for a video AI that receives @Video1 (a layout of the shot in simple volumes) and the
reference images {images}.
@Video1 gives ONLY the camera path, the framing, the timing and the PLACE of each element on screen. The IMAGES give everything
we see: silhouette, proportions, number and position of the parts, colours, markings, materials and drawing style. When the
volumes of @Video1 differ from an image, the image always wins (a high-wing airplane in the image stays a high-wing airplane).
Write ONE English prompt: first the role of each reference, then the shot second by second ("0-2 s: …") saying what the REAL
subject does and what the camera does, then the set (place, ground, sky, light), then the style of the images.
Never describe the volumes themselves: no cylinder, box, sphere, no size in metres, no colour taken from the layout.
Rules for that prompt (1.4.161, Meta's guide and Philippe): every sentence is POSITIVE, it says what we see, never what to avoid
(write "plain unbranded surfaces", "clean picture", "keep the same face, eyes, hair and outfit"); a negation must never drop a
requirement, turn it into what to keep. Call the figures by who they are ("the pilot", "the hostess") and describe them as real
people, or as the drawn characters of the images when the style is a cartoon; the words mannequin, dummy, render, Blender,
placeholder, grey shape and draft stay out of the prompt (they turn people into mannequins). Answer with the prompt only."""

DESSIN = re.compile(r"cartoon|illustrat|drawn|drawing|anime|hand-?paint|flat (?:design|colou?r)|comic|ink (?:line|outline)|dessin|bande dessin", re.I)


def est_dessine(*textes):
    """Le style demandé est un dessin (cartoon, illustration…) et non une prise de vue réelle."""
    return any(DESSIN.search(t or "") for t in textes)


def amorce_guide(legendes, dessine=False, jonction=False):
    """1.4.187 : ce qui est dit d'abord, toujours, quel que soit le texte écrit par l'IA : à quoi sert le brouillon, à quoi servent
    les images (méthode des vidéos Blender et du guide RFIA : « on enlève tout ce que le modèle pourrait copier »)."""
    roles = " ".join(f"@Image{k + 1} is {l}." for k, l in enumerate(legendes))
    style = "the exact drawing style of the images" if dessine else "a finished, photorealistic film look"
    return ("@Video1 is the camera and layout guide only: follow its camera path, framing, timing and the place of each element. "
            + roles + " Every subject is exactly the one of its image: same silhouette, proportions, parts, colours, markings and "
            f"details; its simple volumes in @Video1 are fully replaced by it. Everything on screen is fully finished in {style}, "
            "with rich textures, shading and natural contact shadows."
            # 1.4.190 : l'image de jonction est toujours la première
            + (" The camera is locked on a tripod: the set stays still, exactly the set of @Image1. The first second and the last second of the "
               "shot are exactly @Image1: same framing, same subject at the same place and size, whole and at rest." if jonction else "")
            + "\n\n")


def _pour_la_consigne(scene):
    """La scène lue par l'IA qui écrit la consigne : places, trajets et caméra ; ni formes, ni couleurs, ni tailles des objets
    (elle les décrivait, et le modèle vidéo les filmait)."""
    s = replier(scene)
    objets = []
    for o in s.get("objets") or []:
        if o.get("forme") not in ("oeuf", "mannequin"):
            o = {k: v for k, v in o.items() if k not in ("forme", "dims", "couleur", "fichier", "dessin", "textures")}
        o = {k: v for k, v in o.items() if k != "regards"}      # dit en mots dans la description, pas en 120 lignes de degrés
        objets.append(o)
    return {k: v for k, v in dict(s, objets=objets).items()
            if k not in ("fond", "couleur_sol", "pieces_glb", "fichiers_dessins", "dessins_ref", "recette", "photo")}


def consigne_video(params, scene, description, legendes):
    """La consigne du modèle vidéo, seconde par seconde, d'après la scène du brouillon (que l'IA lit, comme une vidéo)."""
    from . import ia
    roles = ", ".join(f"@Image{i + 1} ({l})" for i, l in enumerate(legendes)) or "(none)"
    texte = ("DESCRIPTION: " + description + "\n\nDRAFT SCENE (what @Video1 shows, positions in metres, times in seconds; "
             "a \"mannequin\" is a grey jointed figure standing for a real person who does the listed gestures; its \"fiche\" "
             "names the reference image that gives that person's face and clothes; an \"oeuf\" is a coloured egg standing for a "
             "real person: it gives only where that person is and where they go, describe natural human gestures for them):\n"
             + json.dumps(_pour_la_consigne(scene), ensure_ascii=False))
    qui = qui_est_qui(scene, legendes)
    r = ia.demander(params, CONSIGNE_VIDEO.replace("{images}", roles), qui + texte, max_jetons=3000).strip()
    if scene.get("recette"):
        from . import eclate_recette as ER
        r += ER.phrase_video(scene["recette"])
    return qui + r                                         # écrit par PhilCut, toujours en tête : l'IA pouvait l'oublier


def exemple_montre():
    """Une montre qui se démonte en couches (l'exemple de la méthode) : sert d'essai, sans IA."""
    pieces = [("verre", "cylindre", [1.9, 1.9, 0.06], "#cfe8ff", 0.42), ("lunette", "tore", [2.2, 2.2, 0.22], "#8d8f93", 0.36),
              ("ecran", "cylindre", [1.8, 1.8, 0.05], "#203040", 0.30), ("boitier", "cylindre", [2.1, 2.1, 0.32], "#a8aaae", 0.16),
              ("carte", "cylindre", [1.7, 1.7, 0.05], "#1f8a3a", 0.08), ("batterie", "cylindre", [1.4, 1.4, 0.12], "#d0d0d0", 0.0),
              ("fond", "cylindre", [2.0, 2.0, 0.08], "#55585e", -0.08)]
    objets = []
    for n, (i, f, d, c, z) in enumerate(pieces):
        ecart = (len(pieces) / 2 - n) * 0.4
        objets.append({"id": i, "forme": f, "dims": d, "couleur": c,
                       "cles": [{"t": 0, "pos": [0, 0, 1 + z]}, {"t": 2, "pos": [0, 0, 1 + z]},
                                {"t": 4.5, "pos": [0, 0, 1 + z + ecart]}, {"t": 6, "pos": [0, 0, 1 + z + ecart]}]})
    objets.append({"id": "bouton", "forme": "cylindre", "dims": [0.18, 0.18, 0.25], "couleur": "#ff7a1a", "parent": "boitier",
                   "cles": [{"t": 0, "pos": [1.12, 0, 0], "rot": [0, 90, 0]}]})
    objets.append({"id": "bracelet", "forme": "cube", "dims": [1.0, 4.4, 0.08], "couleur": "#e9e4d8",
                   "cles": [{"t": 0, "pos": [0, 0, 0.92]}, {"t": 2, "pos": [0, 0, 0.92]}, {"t": 4.5, "pos": [0, 0, 0.92 - 1.9]},
                            {"t": 8, "pos": [0, 0, 0.92 - 1.9]}]})
    cam = [{"t": round(t, 2), "pos": [7 * math.cos(math.radians(-90 + 45 * t / 8)), 7 * math.sin(math.radians(-90 + 45 * t / 8)),
                                       1 + 7 * math.tan(math.radians(25))], "vise": [0, 0, 1.2], "focale": 30}
           for t in (0, 2, 4, 6, 8)]
    return valider({"duree": 8, "cadence": 24, "taille": [1280, 720], "fond": "#4a4d52", "sol": False, "objets": objets,
                    "camera": {"cles": cam}, "principal": "boitier"})


def copie(scene):
    return copy.deepcopy(scene)
