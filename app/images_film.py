"""1.4.245 (Philippe, 01/01/2027) : « Images du film » : des images faites ou prises pour CETTE vidéo (l'entrée du restaurant, le chemin, la limousine),
rangées d'après le texte, envoyées avec les fiches. Temporaires : elles vivent dans le dossier de la création et partent avec elle au ménage ;
« Garder dans ma bibliothèque » les met à l'abri. Rien de neuf dessous : les références du plan, l'atelier image, les cartes.

seq["images_film"] = [{"id", "nom", "dit", "role", "image", "origine", "en", "plans"}] ; plans : numéros (0…) ou None (tous)."""
import os
import shutil
import time

from .langue import _

ROLES = (("chemin", _("Chemin, passage"), "the way, road or passage seen in this shot"), ("lieu", _("Lieu"), "a place of this shot"),
         ("objet", _("Objet"), "an object of this shot"), ("personne", _("Personne"), "a person of this shot"),
         ("vehicule", _("Véhicule"), "the vehicle of this shot"))
LABELS = {"chemin": "Path", "lieu": "Place", "objet": "Object", "personne": "Person", "vehicule": "Vehicle"}
MONTRE = {"Path": "shows the way or passage", "Place": "shows the place", "Object": "shows the object", "Person": "shows the person",
          "Vehicle": "shows the vehicle"}


def liste(seq):
    return [x for x in (seq or {}).get("images_film") or [] if x.get("image") and os.path.exists(x["image"])]


def ajouter(seq, chemin, nom="", role="lieu", dit="", origine="poste", plans=None):
    """L'image est COPIEE dans le dossier de la création : l'original n'est jamais touché. Renvoie son entrée."""
    from . import sequence_ia as Q
    ident = f"{int(time.time() * 1000)}_{len(seq.get('images_film') or [])}"
    d = os.path.join(Q.dossier(seq), "images_film")
    os.makedirs(d, exist_ok=True)
    f = os.path.join(d, f"{ident}{os.path.splitext(chemin)[1].lower() or '.png'}")
    shutil.copy2(chemin, f)
    nom = nom or os.path.splitext(os.path.basename(chemin))[0]
    e = {"id": ident, "nom": nom[:60], "dit": dit, "role": role, "image": f, "origine": origine, "en": "", "plans": plans}
    seq.setdefault("images_film", []).append(e)
    return e


def retirer(seq, ident):
    seq["images_film"] = [x for x in seq.get("images_film") or [] if x["id"] != ident]


def etiquette(e):
    """Le nom donné au moteur vidéo : « Place: the restaurant entrance at night »."""
    from .sequence_ia import _anglais
    if not e.get("en"):
        e["en"] = _anglais(e.get("dit") or e["nom"], True).strip(" .")[:140]
    return f"{LABELS.get(e.get('role'), 'Object')}: {e['en']}"


def du_plan(seq, pl):
    """Les images du film qui partent avec ce plan."""
    n = next((k for k, x in enumerate(seq.get("plans") or []) if x is pl), None)
    return [e for e in liste(seq) if (e.get("plans") is None or n is None or n in e["plans"]) and
            (e.get("role") != "personne" or e.get("origine") == "ia" or seq.get("accord_images_film"))]      # une vraie personne : avec son accord


def role_en(nom):
    """« shows the place “…” » pour un nom d'image du film ; "" pour un autre nom."""
    tete, _s, reste = str(nom).partition(": ")
    return f"{MONTRE[tete]} “{reste}”, exactly as it must look in the shot" if reste and tete in MONTRE else ""


# ------------------------------------------------------------------ créer par l'IA
MOTEURS = (("gemini", "Gemini", "clef_gemini"), ("grok", "Grok", "clef_xai"))
PRIX = 0.04


def moteurs(params):
    return [(k, n) for k, n, c in MOTEURS if params.get(c)]


USAGES = (("phrase", _("Ma phrase dit quoi en faire")), ("modifier", _("A modifier : le reste ne change pas")),
          ("inspirer", _("Pour s'en inspirer")), ("telles", _("A reprendre telles quelles")))
_CONSIGNES = {
    "phrase": (" The attached pictures are numbered photo 1, photo 2, and so on. Use each one the way the description asks: edit it, combine it with "
               "the others, or take inspiration from it. In an edited photo, everything the description leaves unmentioned stays identical.",
               "photo {n}"),
    "modifier": (" Edit photo 1 as described. Everything the description leaves unmentioned stays identical: framing, people, faces, objects, light, "
                 "colours and drawing style. The other photos bring only what the description takes from them.", "photo {n}"),
    "inspirer": (" Take inspiration from the attached photos for style, colours, light and mood; the new picture is an original composition.",
                 "photo {n}, an inspiration"),
    "telles": (" Use the attached images exactly as they are for what they show: same building, same vehicle, same colours, same materials.",
               "what must look exactly the same in the new picture (photo {n})")}


def dessiner(params, modele, texte, images=(), moteur="gemini", format_="16:9", usage="telles"):
    """Le seul appel à l'IA image d'après une phrase : pour un film comme pour une image seule. Renvoie les octets."""
    from . import ia, sequence_ia as Q
    images = [i for i in images if i and os.path.exists(i)]
    consigne, legende = modele.replace("{t}", Q._anglais(texte, True).rstrip(".")), ""
    if images:
        ajout, legende = _CONSIGNES.get(usage) or _CONSIGNES["telles"]
        consigne += ajout
    return ia.generer_image_refs(params, consigne, images, format_=format_ or None,
                                 legendes=[legende.replace("{n}", str(k + 1)) for k in range(len(images))], moteur=moteur)


def dossier_creees():
    from .config import dossier_donnees
    d = os.path.join(dossier_donnees(), "images_creees")
    os.makedirs(d, exist_ok=True)
    return d


def creees():
    """Les images déjà créées par une phrase, la plus récente d'abord : les reprendre ne coûte rien."""
    d = dossier_creees()
    return sorted((os.path.join(d, n) for n in os.listdir(d) if n.lower().endswith(".png")), key=os.path.getmtime, reverse=True)


def creer_seule(params, q, progression=None):
    """1.4.252 (Philippe, 02/01/2027 : « relier et non rajouter ») : la même création, hors d'un film : Atelier image, motion, éclaté, vidéo libre,
    image de départ. q : la demande de la fenêtre ; « seul » : l'objet sans décor, fond retiré sur ce poste. Renvoie le fichier, gardé."""
    import cv2
    import numpy as np
    from . import fond as F
    av = progression or (lambda _f, _t="": None)
    av(0.1, _("L'IA dessine…"))
    usage = q.get("usage") or "phrase"
    style = "" if q["images"] and usage != "telles" else "Rendered in the style the description asks for, photorealistic by default, real textures. "
    modele = ("{t}. " + style +
              ("One single subject, whole and centred with free space all around it, on a plain uniform light grey background, soft even light."
               if q.get("seul") else "The picture fills the whole frame."))
    octets = dessiner(params, modele, q["texte"], q["images"], q["moteur"], q.get("format"), usage)
    img = cv2.imdecode(np.frombuffer(octets, np.uint8), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise ValueError(_("L'image reçue est illisible."))
    base = "".join(c if c.isalnum() else "_" for c in (q.get("nom") or " ".join(q["texte"].split()[:5])))
    base = "_".join(x for x in base.split("_") if x)[:40] or "image"
    f, n = os.path.join(dossier_creees(), base + ".png"), 2
    while os.path.exists(f):
        f, n = os.path.join(dossier_creees(), f"{base}_{n}.png"), n + 1
    F.enregistrer(img, f)                                # payée : gardée avant toute retouche
    if q.get("seul"):
        av(0.8, _("Fond retiré sur ce poste…"))
        try:
            img = img if img.ndim == 3 else cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
            net = F.recadrer_au_sujet(F.retirer_fond(img)[0])
            if (net[:, :, 3] > 127).mean() > 0.02:
                F.enregistrer(net, f)
        except Exception as e:                           # noqa: BLE001 : l'image entière reste, elle se détoure à la main
            from .journal import ecrire
            ecrire("images", f"fond non retiré : {e}")
    return f


def creer(params, seq, texte, images=(), moteur="gemini", nom="", role="lieu", usage="telles"):
    """Une image d'après une phrase et, si l'on veut, une ou plusieurs images jointes. Renvoie son entrée."""
    import tempfile
    octets = dessiner(params, "One photorealistic film still, natural light, real textures: {t}. Signs and labels stay plain and blank.",
                      texte, images, moteur, seq.get("format", "16:9"), usage)
    f = os.path.join(tempfile.mkdtemp(prefix="philcut-imgfilm-"), "image.png")
    with open(f, "wb") as x:
        x.write(octets)
    e = ajouter(seq, f, nom or " ".join(texte.split()[:6]), role, texte, "ia")
    shutil.rmtree(os.path.dirname(f), ignore_errors=True)
    return e


def remplacer(seq, ident, chemin):
    """L'image corrigée prend la place ; celle d'avant reste (« avant »), pour revenir en arrière."""
    e = next(x for x in seq["images_film"] if x["id"] == ident)
    f = os.path.join(os.path.dirname(e["image"]), f"{ident}_{int(time.time() * 1000)}{os.path.splitext(chemin)[1].lower() or '.png'}")
    shutil.copy2(chemin, f)
    e.setdefault("avant", []).append(e["image"])
    e["image"] = f
    return e


def revenir(seq, ident):
    e = next(x for x in seq["images_film"] if x["id"] == ident)
    if e.get("avant"):
        e["image"] = e["avant"].pop()
    return e


def garder(params, e):
    """Dans la bibliothèque : lieu (lieu, chemin), personnage ou objet."""
    from . import bibliotheque_creations as B
    genre = {"lieu": "lieu", "chemin": "lieu", "personne": "personnage"}.get(e.get("role"), "objet")
    r = B.garder(params, genre, e["nom"], e.get("dit") or "", {"image1": e["image"]})
    e["biblio"] = r["id"]
    return r


# ------------------------------------------------------------------ ranger d'après le texte
CONSIGNE_RANGER = """Tu prépares les images de référence d'une vidéo faite par une IA. Voici l'histoire, les plans numérotés, les cartes (personnes, objets
et lieux déjà connus, avec ou sans image) et les images jointes, dans l'ordre, avec ce que l'utilisateur en dit. REGARDE chaque image.
Rends un objet JSON :
{{"images": [{{"n": 1, "nom": "nom court, le mot de l'histoire si possible", "role": "lieu", "vehicule", "chemin", "objet" ou "personne",
"en": "what it shows, in English, 4 to 15 words, its role in the story first: the restaurant entrance where she walks in at the end",
"plans": [numéros des plans où on la voit], "carte": "nom exact de la carte que cette image montre, ou vide"}}],
"manque": [{{"nom": "…", "role": "…", "phrase": "description de l'image à fabriquer, en {langue}, d'après l'histoire", "pourquoi": "quelques mots"}}]}}
Règles : ce que dit l'utilisateur d'une image fait foi. « carte » seulement pour une personne ou un objet, quand l'image montre bien cette carte.
« manque » : les lieux, véhicules, objets et personnes que l'histoire montre et qui n'ont NI image jointe NI carte avec image ; le plus utile d'abord, 6
au plus ; rien de secondaire (un passant, une rue quelconque)."""


def ranger(params, seq, niveau="claude"):
    """(images rangées, ce qui manque). Les entrées de seq sont complétées ; « carte » : l'image est celle d'une carte (voir l'assistant)."""
    from . import assistant_creation as A
    L = liste(seq)
    cartes = [f"- {p['nom']} ({p.get('genre', 'personne')}, {'avec' if p.get('planche') or p.get('images') or p.get('photo') else 'sans'} image)"
              for p in seq.get("personnages") or []] + \
             [f"- {x['nom']} (lieu, {'avec' if x.get('images') or x.get('planche') or x.get('photo') else 'sans'} image)" for x in seq.get("lieux") or []]
    texte = ("Histoire : " + (seq.get("histoire") or "") + "\n\nPlans :\n" + "\n".join(f"{k + 1}. {p.get('action', '')}" for k, p in enumerate(seq.get("plans") or []))
             + "\n\nCartes :\n" + ("\n".join(cartes) or "aucune") + "\n\nImages jointes :\n" +
             ("\n".join(f"{k + 1}. « {e['nom']} » {e.get('dit') or ''}" for k, e in enumerate(L)) or "aucune"))
    d = A.demander(params, CONSIGNE_RANGER.format(langue=A._langue()), texte, [e["image"] for e in L], niveau)
    d = d if isinstance(d, dict) else {}
    noms = {p["nom"].lower(): p["nom"] for p in seq.get("personnages") or []}
    n_plans = len(seq.get("plans") or [])
    for x in d.get("images") or []:
        try:
            e = L[int(x.get("n")) - 1]
        except (TypeError, ValueError, IndexError, AttributeError):
            continue
        e["nom"] = A._texte(x.get("nom"), 60) or e["nom"]
        e["role"] = x.get("role") if x.get("role") in LABELS else e["role"]
        e["en"] = A._texte(x.get("en"), 140).strip(" .")
        ps = sorted({int(p) - 1 for p in x.get("plans") or [] if str(p).isdigit() and 0 < int(p) <= n_plans})
        e["plans"] = ps or None
        e["carte"] = noms.get(A._texte(x.get("carte"), 60).lower(), "") if e["role"] in ("personne", "objet", "vehicule") else ""
    manque = [{"nom": A._texte(m.get("nom"), 60), "role": m.get("role") if m.get("role") in LABELS else "lieu", "phrase": A._texte(m.get("phrase"), 500),
               "pourquoi": A._texte(m.get("pourquoi"), 120)} for m in d.get("manque") or [] if isinstance(m, dict) and m.get("nom") and m.get("phrase")][:6]
    seq["images_manquent"] = manque
    return L, manque
