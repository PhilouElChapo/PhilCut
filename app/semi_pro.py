"""1.4.234 (Philippe, 30/12, option C) : le mode « semi pro » d'un plan. Sans interface.

Trois mises en scène grises par Blender (gratuites) → on corrige le trajet, la caméra ou la phrase → un essai rapide en petite définition → le
rendu final par LE MEME modèle. C'est un outil EN PLUS : tout est gardé à part, dans pl["semi_pro"] ; le plan ne change que si l'on garde une vidéo.

Rien n'est refait ici : le tracé et les images viennent de trace_plan, le plan guidé de motion_pro, l'envoi de generateurs_video."""
import copy
import hashlib
import json
import os
import re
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
    p, texte = qui["points"][0], phrase(pl)
    bouge, assis = TP.complexe(texte, ["a", "b"]), TP.sassoit(texte)
    if bouge or assis:
        obj = next((s["points"][0] for s in t["sujets"] if s["genre"] == "objet"), None)
        x, y = (obj["x"] - 0.7, obj["y"]) if obj else (-0.6 * p["x"] if abs(p["x"]) > 0.4 else 0.9, max(2.6, p["y"] * 0.8))
        qui["points"].append(TP.point(x, y, geste="assis" if assis else ""))
    return t, True


CONSIGNE_PLACER = """Tu places un déplacement sur l'image de départ d'un plan de film. Tu reçois l'image, l'action et les personnes.
Pour chaque personne qui se déplace, donne au plus 4 points de son trajet : u, v = le point du SOL sous ses pieds, en fractions de l'image
(0,0 en haut à gauche ; 1,1 en bas à droite), en contournant les meubles visibles. Le premier point est sa place actuelle sur l'image.
geste, au dernier point, parmi : "", "assis", "prend", "salut", "parle", "telephone", "regarde_gauche", "regarde_droite".
Réponds en JSON : {"sujets": [{"nom": "...", "points": [{"u": 0.2, "v": 0.8, "geste": ""}]}]}"""


def placer_par_ia(params, trace, taille, depart, texte):
    """Une lecture de l'image (environ 0,01 $) : où passer, où s'arrêter. Les points sortent du sol réel de l'image."""
    from . import ia, trace_plan as TP
    noms = [s["nom"] for s in trace["sujets"] if s["genre"] != "objet"]
    r = ia.demander(params, CONSIGNE_PLACER, f"ACTION : {texte}\nPERSONNES : {', '.join(noms)}", images=[depart], json_attendu=True, max_jetons=900)
    t, cam, permis, poses = copy.deepcopy(trace), TP.camera(trace, taille), {g for g, _n in TP.GESTES}, 0
    for s in t["sujets"]:
        lu = next((x for x in (r or {}).get("sujets") or [] if isinstance(x, dict) and str(x.get("nom", "")).lower() == s["nom"].lower()), None) \
            if isinstance(r, dict) else None
        pts = []
        for p in (lu or {}).get("points") or []:
            try:
                u, v = min(1.0, max(0.0, float(p["u"]))), min(1.0, max(cam.horizon + 0.03, float(p["v"])))
            except (KeyError, TypeError, ValueError):
                continue
            x, y = cam.sol(u, v)
            pts.append(TP.point(x, y, geste=p.get("geste") if p.get("geste") in permis else ""))
        if pts and s["genre"] != "objet":
            s["points"], poses = pts[:4], poses + 1
    if not poses:
        raise ValueError(_("L'IA n'a pas su placer le trajet sur cette image : tracez-le vous-même, c'est gratuit."))
    return t


def mises(trace):
    """Trois façons de filmer le même jeu : [(clef, titre, pourquoi, tracé)]. Seule la caméra change."""
    qui = [s for s in trace["sujets"] if s["genre"] != "objet"]
    va = next((s for s in qui if len(s["points"]) > 1), None)
    deux = ("accompagne", _("Accompagner"), _("la caméra tourne avec la personne, on reste avec elle"), "suit:" + va["id"]) if va else \
        ("arc", _("Tourner autour"), _("un arc lent, le décor glisse derrière"), "arc")
    trois = ("visage", _("Finir sur le visage"), _("on s'approche, on finit sur l'expression"), "vers_visage") if qui else \
        ("avance", _("S'approcher"), _("on avance lentement vers le sujet"), "avance")
    return [(k, titre, pourquoi, dict(copy.deepcopy(trace), camera=cam)) for k, titre, pourquoi, cam in
            (("recul", _("Révéler le lieu"), _("la caméra recule : on découvre la pièce et la personne en entier"), "recule_large"), deux, trois)]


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


def trois_mises(params, seq, i, trace, taille, depart, progression=None, arret=lambda: False):
    """{"mises": [(clef, titre, pourquoi, tracé)], "video": les trois côte à côte}. Gratuit, sur ce poste."""
    av, ms, videos = progression or (lambda f, t="": None), mises(trace), []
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


OBJET = re.compile(r"\b(?:ouvr|ferm|pren|pose|tien|attrap|versen?t?|boi[ts]|tap|telephon|decroch|ordinateur|verre|tasse|livre|clef|cle|sac)\w*")


def intention(seq, i, trace):
    """(critère de note, ce qui compte dans ce plan)."""
    from . import trace_plan as TP
    from .surbrillance import plat
    pl = seq["plans"][i]
    texte = plat(phrase(pl))
    if pl.get("dit") or re.search(r"\b(?:sourit|regarde la camera|gros plan|visage|pleure|rit)\b", texte):
        return "visages", _("le visage et le jeu")
    if any(len(s["points"]) > 2 for s in trace["sujets"]) or TP.complexe(phrase(pl), [s["nom"] for s in trace["sujets"]]):
        return "trajet", _("le trajet")
    if OBJET.search(texte):
        return "placement", _("les objets et leur place")
    return "simple", _("un mouvement simple")


def conseille(params, seq, i, trace):
    """(identifiant, raison). Un mouvement simple : Grok, comme dans l'assistant ; sinon la meilleure note pour ce qui compte."""
    from . import choix_moteur as CM
    ms = [m[0] for m in modeles(params)]
    if not ms:
        return "", ""
    critere, quoi = intention(seq, i, trace)
    ident = "grok-15-ref" if critere == "simple" and "grok-15-ref" in ms else CM.meilleur(ms, "visages" if critere == "simple" else critere)
    return ident, _("ce qui compte ici : {q}", q=quoi)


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
def controle(seq, i, depart=""):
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
            out.append((False, _("{n} : fiche seule, sans gros plan ; le visage risque de changer.", n=p["nom"])))
        else:
            out.append((True, _("{n} : fiche et {k} gros plan(s).", n=p["nom"], k=len(gp)) if gp else _("{n} : sa fiche.", n=p["nom"])))
    for n in IF.depart_perime(seq, i):
        out.append((False, _("L'image de départ montre l'ancienne fiche de {n}.", n=n)))
    from . import trace_plan as TP
    lieu = TP.decors(seq, i, depart)
    out.append((True, _("Le lieu : {k} image(s) en plus de l'image de départ.", k=len(lieu))) if lieu else
               (False, _("Le lieu : seule l'image de départ le montre ; ce qui sort du cadre sera réinventé.")))
    out.append((True, _("Les objets et leur état sont écrits (« Continuité… »).")) if Q.continuite(seq, pl) else
               (False, _("Objets : leur état n'est pas écrit (ordinateur ouvert, lampe allumée…).")))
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
    fiches += [(TP.LEGENDE_DECOR, c) for c in TP.decors(seq, i, depart)[:1]]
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
                  and x.get("consigne")), None)
    sortie = os.path.join(dossier(seq, i), f"{'final' if final else 'essai'}_{int(time.time() * 1000)}.mp4")
    if ident == "grok-15-ref":
        cles = images_imposees(params, seq, i, trace, taille, b, depart, av)
        pl["image"] = depart
        consigne = avant["consigne"] if avant else Q.consigne_grok(s, pl, params) + "\nEXACT BLOCKING, it prevails:\n" + _lettres(s, TP.en_mots(trace, taille))
        refs = Q.references_pour_grok(s, i, _references_grok(seq, i), True)
        GV.generer(params, ident, consigne, sortie, trace["duree"], seq.get("format", "16:9"), depart, lambda f: av(0.25 + 0.75 * f), arret,
                   references=refs, **({"instants": cles[:1], "image_fin": cles[1][0]} if cles else {}),
                   **({"resolution": definition} if definition else {}))
    else:
        plan, images = TP.preparer(s, i, trace, depart, taille, b.get("action_en", ""), b.get("tenues_en"), b.get("continuite_en", ""))
        b2 = dict(b, modele_guide=ident, **({"resolution": definition} if definition else {}), **({"consigne": avant["consigne"]} if avant else {}))
        r = MP.filmer_plan3d(params, plan, b2, images, dossier(seq, i), seq.get("format", "16:9"), lambda f, t="": av(0.25 + 0.75 * f, t), arret)
        os.replace(r["chemin"], sortie)
        consigne = r.get("consigne", "")
    return {"fichier": sortie, "modele": ident, "trace": copy.deepcopy(trace), "phrase": texte, "consigne": consigne, "final": bool(final),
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


def change_depuis(pl, trace, ident):
    """Les réglages ont-ils changé depuis le dernier essai ?"""
    e = essais(pl)
    return bool(e) and (e[-1]["trace"] != trace or e[-1]["phrase"] != phrase(pl) or e[-1]["modele"] != ident)
