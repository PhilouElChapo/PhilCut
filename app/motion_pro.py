"""Motion design IA « look pro » (1.1.16) : ce que fait l'animation libre, avec la méthode des outils en ligne.

Demande de Philippe (22/11 22h06) : « l'IA regarde le rendu, vrais dessins, modèle pour le code choisi suivant la complexité,
bibliothèques (où les trouver, haute qualité), mélange vidéo IA ».

Etapes, chacune facultative et chiffrée avant de payer :
1. Préproduction (un appel court) : l'IA lit la description et choisit dans la bibliothèque de blocs HyperFrames (le registre
   officiel de HeyGen, Apache 2.0 : 236 composants éprouvés : textes, particules, transitions, compteurs…) ceux qui aident,
   liste les dessins à faire (objets, personnages, décors) et les plans vidéo réalistes (feu, fumée, explosion, eau…),
   et note la complexité, qui choisit le modèle qui écrit le code.
2. Dessins : Gemini dessine chaque objet sur un fond vert uni ; PhilCut retire le vert (PNG transparent).
3. Plans vidéo : un générateur vidéo (votre clef) fabrique chaque effet réaliste sur fond noir ; PhilCut le pose au bon
   instant, en mode « écran » (le noir disparaît).
4. Ecriture : le modèle choisi écrit la composition avec ces blocs, dessins et plans.
5. Relecture : l'IA regarde une image par étape de l'aperçu, et fait corriger ce qui ne se voit pas, quelques tours au plus.
"""
import json
import os
import re
import time
import urllib.request

from .langue import _

REGISTRE = "https://raw.githubusercontent.com/heygen-com/hyperframes/main/registry"
MAX_BLOCS, MAX_IMAGES, MAX_VIDEOS = 3, 4, 2
MAX_SOURCE_BLOC = 14000                      # caractères d'un bloc donnés à l'IA (les plus longs sont coupés)
PRIX_PREPARER = 0.03
PRIX_IMAGE = 0.04
DUREE_VIDEO = 5
# Modèles d'écriture : la complexité notée à la préproduction choisit (Opus 5.5 : 4 $ / 20 $ le million de jetons, Sonnet 5.5 :
# 2 $ / 10 $ ; Gemini Pro et Flash de même)
# 1.4.109 : des rôles du registre des modèles (registre_ia), plus des noms écrits ici : Gemini prend le plus récent ouvert
# à la clef (il restait sur la 2.5), Claude suit le registre et le catalogue en ligne
MODELES = {"claude": {1: "texte_claude", 2: "texte_claude", 3: "texte_claude_fort"},
           "gemini": {1: "texte_gemini", 2: "texte_gemini_fort", 3: "texte_gemini_fort"}}
CHOIX_MODELE = ("auto", "rapide", "meilleur")


def prix_ecrire(m):
    """Coût indicatif d'une écriture selon la famille du modèle (Opus, Sonnet, Gemini Pro, Gemini Flash)."""
    m = (m or "").lower()
    return 0.36 if "opus-5-6" in m else 0.24 if "opus" in m else 0.15 if "pro" in m and "gemini" in m else 0.04 if "gemini" in m else 0.12


def nom_modele(m):
    """« claude-opus-5-5 » → « Claude Opus 5.5 », « gemini-3.1-pro-preview » → « Gemini 3.1 Pro (aperçu) »."""
    if not m:
        return ""
    t = m.lower()
    if t.startswith("claude-"):
        parties = t.split("-")[1:]
        fam = next((p for p in parties if p in ("opus", "sonnet", "haiku")), "")
        nums = [p for p in parties if p.isdigit() and len(p) <= 2]
        return ("Claude " + fam.capitalize() + (" " + ".".join(nums[:2]) if nums else "")).strip()
    if t.startswith("gemini-"):
        v = re.search(r"gemini-(\d+(?:\.\d+)?)", t)
        fam = "Pro" if "pro" in t else "Flash-Lite" if "lite" in t else "Flash" if "flash" in t else ""
        return ("Gemini " + (v.group(1) + " " if v else "") + fam).strip() + (_(" (aperçu)") if "preview" in t else "")
    return m


# ------------------------------------------------------------------ la bibliothèque de blocs
def catalogue():
    """Les composants du registre HyperFrames (catalogue/blocs_hyperframes.json, livré et mis à jour en ligne)."""
    from . import catalogue_ligne as CL
    return [b for b in (CL.charger("blocs_hyperframes.json").get("blocs") or []) if isinstance(b, dict) and b.get("nom")]


def catalogue_texte(blocs=None):
    return "\n".join(f"{b['nom']}: {b.get('description', '')[:120]} [{', '.join((b.get('tags') or [])[:4])}]"
                     for b in (blocs if blocs is not None else catalogue()))


def _dossier_blocs():
    from .config import dossier_donnees
    d = os.path.join(dossier_donnees(), "blocs_hyperframes")
    os.makedirs(d, exist_ok=True)
    return d


def _lire_url(url, delai=40):
    from . import reseau
    with reseau.ouvrir(urllib.request.Request(url, headers={"User-Agent": "PhilCut"}), timeout=delai) as r:
        return r.read().decode("utf-8", "replace")


def source_bloc(nom):
    """Le code d'un composant (gardé sur ce poste après le premier téléchargement)."""
    if not re.fullmatch(r"[a-z0-9-]{2,60}", nom or ""):
        raise ValueError(_("Nom de bloc invalide : {n}", n=nom))
    cache = os.path.join(_dossier_blocs(), nom + ".html")
    if os.path.exists(cache):
        with open(cache, encoding="utf-8") as f:
            return f.read()
    fiche = json.loads(_lire_url(f"{REGISTRE}/components/{nom}/registry-item.json"))
    morceaux = []
    for f in fiche.get("files") or []:
        p = f.get("path") or ""
        if p.endswith((".html", ".css", ".js")) and re.fullmatch(r"[A-Za-z0-9_./-]{1,120}", p) and ".." not in p:
            morceaux.append(_lire_url(f"{REGISTRE}/components/{nom}/{p}"))
    texte = "\n".join(morceaux)
    with open(cache, "w", encoding="utf-8") as f:
        f.write(texte)
    return texte


# ------------------------------------------------------------------ 1.3.1 : effets pixel (pixelfx) et plans (Video ShotCraft)
SHOTCRAFT = "https://raw.githubusercontent.com/Vincentwei1021/video-shotcraft"
MAX_PIXEL, MAX_PLANS = 4, 2


def catalogue_pixel():
    """Les 244 effets pixel art de pixelfx (catalogue/effets_pixel.json) : {id, nom, desc, taille, origine, duree, boucle}."""
    from . import catalogue_ligne as CL
    return [e for e in (CL.charger("effets_pixel.json").get("effets") or []) if isinstance(e, dict) and e.get("id")]


def catalogue_plans():
    """Les plans de Video ShotCraft (catalogue/plans_shotcraft.json) : {nom, famille, resume, usage, duree, carte, demo}."""
    from . import catalogue_ligne as CL
    c = CL.charger("plans_shotcraft.json")
    return [dict(p, commit=c.get("commit", "main")) for p in (c.get("plans") or []) if isinstance(p, dict) and p.get("nom")]


def source_plan(nom, avec_demo=False):
    """La carte du plan (sa recette : intention, mouvement, réglages, pièges) et, pour Remotion, son code de démonstration ;
    gardées sur ce poste après le premier téléchargement."""
    p = next((x for x in catalogue_plans() if x["nom"] == nom), None)
    if not p:
        raise ValueError(_("Plan inconnu : {n}", n=nom))
    morceaux = []
    for chemin in [p["carte"]] + ([p["demo"]] if avec_demo and p.get("demo") else []):
        if not re.fullmatch(r"[A-Za-z0-9_./-]{1,160}", chemin) or ".." in chemin:
            continue
        cache = os.path.join(_dossier_blocs(), "shotcraft_" + re.sub(r"[^A-Za-z0-9_.-]", "_", chemin))
        if os.path.exists(cache):
            with open(cache, encoding="utf-8") as f:
                morceaux.append(f.read())
            continue
        texte = _lire_url(f"{SHOTCRAFT}/{p['commit']}/{chemin}")
        with open(cache, "w", encoding="utf-8") as f:
            f.write(texte)
        morceaux.append(texte)
    return "\n\n".join(morceaux)


def pixel_dispo():
    from .motion_html import pixelfx_dispo
    return pixelfx_dispo()


# ------------------------------------------------------------------ préproduction
CONSIGNE_PREPARER = """You are the art director of a motion design studio. Read the user's description of an animation and prepare
the production. Answer in JSON only:
{"complexite": 1, 2 or 3 (1 = a few texts and shapes; 2 = several scenes or effects; 3 = many objects, choreography, particles,
  physics or illustration),
 "blocs": [names of at most 3 components from the LIBRARY below that would really help (proven, high-quality building blocks:
   text reveals, particles, transitions, counters…); [] if none fits],
 "images": [at most 4 objects, characters or props that must LOOK REAL or detailed (a cannon, an airplane, a gift, a product…),
   drawn once as illustrations: {"id": "short_id", "en": "precise English description of the object alone, its view angle and
   style", "forme": "carre" | "large" | "haut"}; do not list texts, simple shapes or particles. THE SET: when the animation
   takes place somewhere (a runway, a street, a room…) and MY IMAGES give no backdrop, the first entry is that place, empty,
   painted full-frame: {"id": "decor", "decor": true, "forme": "large", "en": "the empty place, ground, sky, light, same drawing
   style as the subjects"}; a set built from code shapes looks 30 years old. A character whose
   gesture is animated by code (a wave, a salute) needs the moving limb as its own image (e.g. "pilot_body" without the right
   arm, and "pilot_arm"), so the code can rotate it at the shoulder. Two different characters NEVER share one drawing: each
   named character, each character of MY LIBRARY and each of MY IMAGES that plays a role gets its own entry (two pilots = two
   different looks; a library character keeps its library id; a user image placed as is is not redrawn); for several animated
   characters, give each its own body and arm ids ("maxime_body", "maxime_arm", "copilot_body", "copilot_arm")],
 "videos": [at most 2 realistic effects that code cannot draw well (fire, smoke, explosion, water, sparks, lightning…), filmed
   on a pure black background: {"id": "short_id", "en": "precise English description, black background, centered", "duree": 3 to 5}],
 "plans3d": [at most 1 GUIDED 3D SHOT, only for a moment code cannot do convincingly: an object that turns in 3D, breaks into
   an exploded view and reassembles, a camera that flies through or around a scene. Allowed: {plans3d}. It is a full-frame shot
   filmed by a video AI that follows a 3D draft. {"id": "short_id", "en": "precise English description of the shot second by
   second: subject, each motion with its seconds, camera path, background, style", "duree": 3 to 12 (an exploded view that closes
   again needs 7: 1 s whole, 2.2 s to open, 1.6 s held, 2.2 s to close), "eclate": true when an object comes apart into its parts, whatever words the user uses
   (explodes, in several pieces that rise, taken apart, its ingredients fly up...): this is ALWAYS a guided 3D shot; say in "en" which way the parts go and whether
   it comes back whole, "refs": [ids of the
   "images" above that define the look of the subject (the airplane drawing…); when the subject is one of MY IMAGES, use the
   id of that image: never draw a second version of it]}. In "en", also describe the SET: the same place, ground, sky, colours and light as
   the rest of the animation (never a plain studio background), so that the shot follows on from the other scenes. Draw everything else (the arrival before, the
   titles after) with code and images; [] if not needed],
 "effets_pixel": [ids of at most 4 PIXEL ART EFFECTS from the PIXEL list below, only if the user asks for pixel art, retro
   game, 8-bit style, or a game-like effect (fire, explosion, magic, weather, pickup, critter, transition) that fits a pixel
   look; [] otherwise],
 "plans": [names of at most 2 SHOTS from the SHOTS list below (tuned motion recipes: camera moves, openings, UI entrances,
   transitions, typography, data…) whose technique would really lift the animation; [] if none fits],
 "pourquoi": "one sentence in {langue}: what you chose and why"}
Images allowed: {images}. Videos allowed: {videos}. Guided 3D shots allowed: {plans3d}.

LIBRARY (name: description [tags]):
{catalogue}

PIXEL (id (name)): {pixel}

SHOTS (name [family]: summary, in Chinese):
{plans}"""


def _slug(t, defaut):
    s = re.sub(r"[^a-z0-9_]", "_", (t or "").lower())[:24].strip("_")
    return s or defaut


def lire_preparation(d, noms_blocs, avec_images=True, avec_videos=True, noms_pixel=(), noms_plans=(), avec_3d=False, mes=()):
    """La préproduction bornée : complexité 1-3, blocs connus, images et vidéos limitées (ids uniques)."""
    d = d if isinstance(d, dict) else {}
    try:
        cx = max(1, min(3, int(d.get("complexite") or 2)))
    except (TypeError, ValueError):
        cx = 2
    blocs = [b for b in (d.get("blocs") or []) if isinstance(b, str) and b in noms_blocs][:MAX_BLOCS]
    images, vus = [], set()
    for k, x in enumerate((d.get("images") or []) if avec_images else []):
        if not isinstance(x, dict) or not str(x.get("en", "")).strip():
            continue
        i = _slug(x.get("id"), f"image{k + 1}")
        if i in vus:
            continue
        vus.add(i)
        images.append({"id": i, "en": str(x["en"]).strip()[:400],
                       "forme": x.get("forme") if x.get("forme") in ("carre", "large", "haut") else "carre",
                       **({"decor": True} if x.get("decor") is True and not any(m.get("decor") for m in list(mes or []) + images) else {})})
    videos = []
    for k, x in enumerate((d.get("videos") or []) if avec_videos else []):
        if not isinstance(x, dict) or not str(x.get("en", "")).strip():
            continue
        i = _slug(x.get("id"), f"video{k + 1}")
        if i in vus:
            continue
        vus.add(i)
        try:
            duree = max(3, min(5, int(round(float(x.get("duree") or 4)))))
        except (TypeError, ValueError):
            duree = 4
        videos.append({"id": i, "en": str(x["en"]).strip()[:400], "duree": duree})
    pixel = list(dict.fromkeys(x for x in (d.get("effets_pixel") or []) if isinstance(x, str) and x in noms_pixel))[:MAX_PIXEL]
    plans = list(dict.fromkeys(x for x in (d.get("plans") or []) if isinstance(x, str) and x in noms_plans))[:MAX_PLANS]
    plans3d = []
    for k, x in enumerate((d.get("plans3d") or []) if avec_3d else []):         # 1.4.88 : un plan guidé par un brouillon 3D
        if not isinstance(x, dict) or not str(x.get("en", "")).strip():
            continue
        i = _slug(x.get("id"), f"plan3d{k + 1}")
        if i in vus:
            continue
        vus.add(i)
        try:
            duree = max(3, min(12, int(round(float(x.get("duree") or 5)))))
        except (TypeError, ValueError):
            duree = 5
        from .brouillon3d import DUREE_ECLATE, est_eclate
        if est_eclate(x["en"]):                         # 1.4.188 : un éclaté se regarde ; prix compté sur cette durée
            duree = max(duree, int(DUREE_ECLATE))
        refs = [_slug(r, "") for r in (x.get("refs") or []) if isinstance(r, str)]
        if not plan3d_complet(x["en"]):                # 1.4.116 : un plan coupé (« Full-fr ») n'est jamais gardé
            continue
        if x.get("eclate") is True and not est_eclate(x["en"]):      # 1.4.251 : dit par l'IA, quels que soient les mots
            x["en"] = "Exploded view: " + str(x["en"])
            duree = max(duree, int(DUREE_ECLATE))
        plans3d.append({"id": i, "en": str(x["en"]).strip()[:900], "duree": duree,
                        "refs": [r for r in refs if r in {im["id"] for im in images} | {m["id"] for m in mes or ()}]})
    return {"complexite": cx, "blocs": blocs, "images": images[:MAX_IMAGES], "videos": videos[:MAX_VIDEOS],
            "pixel": pixel, "plans": plans, "plans3d": plans3d[:1], "pourquoi": str(d.get("pourquoi") or "").strip()[:400]}


# ------------------------------------------------------------------ 1.4.89 : personnages et objets de la bibliothèque
GENRES_BIBLIO = ("personnage", "objet", "musicien")


def _net_nom(t):
    from . import bibliotheque_creations as BC
    return re.sub(r"[^a-z0-9]+", " ", BC._alpha(t or "")).strip()


def fiche_de(e):
    """L'image qui montre cette personne ou cet objet aux IA. 1.4.196 (Philippe, 25/12 : « la tenue de la directrice, ce n'est pas celle de
    la bibliothèque ») : la FICHE (en pied, avec sa tenue) ; la vignette choisie, souvent un simple portrait, passait avant elle."""
    from . import bibliotheque_creations as BC
    return (e.get("fichiers") or {}).get("planche") or BC.apercu(e)


def noms_de(e):
    """Le nom d'une entrée et ses autres noms (« alias »), en clair."""
    return [e.get("nom", "")] + [a for a in (e.get("donnees") or {}).get("alias") or [] if a]


def noms_partiels(entrees, sauf=()):
    """1.4.231 (Philippe, 30/12 : la fiche « Directrice Phimax », appelée « Directrice » dans le texte) : {premier mot: [entrées]} ; 4 lettres au
    moins, et jamais un mot qui est déjà le nom entier d'une fiche ou d'une carte (`sauf`). La même règle que `bibliotheque_citee`."""
    exacts = {_net_nom(n) for e in entrees for n in noms_de(e)} | {_net_nom(n) for n in sauf}
    out = {}
    for e in entrees:
        mots = _net_nom(e.get("nom")).split()
        if len(mots) > 1 and len(mots[0]) >= 4 and mots[0] not in exacts:
            out.setdefault(mots[0], []).append(e)
    return out


def bibliotheque_citee(params, description):
    """Les personnages et objets de ma bibliothèque nommés dans la description (« la directrice » → la fiche « Directrice ») :
    [{id, nom, genre, description, fiche (image de la fiche), gros_plans, tenue, alias, mots}]. Le nom entier, un de ses alias, ou son premier
    mot de 4 lettres et plus (accents et majuscules ignorés). 1.4.196 : le nom le plus long d'abord ; « Pilote Maxime » n'appelle plus
    aussi la fiche « Pilote »."""
    from . import bibliotheque_creations as BC
    texte = " " + _net_nom(description) + " "
    try:
        entrees = BC.lister(params, GENRES_BIBLIO)
    except OSError:
        return []
    from . import harmoniser as H, images_fiche as IF
    exacts = {_net_nom(n) for e in entrees for n in noms_de(e)}
    cles = []
    for rang, e in enumerate(entrees):
        for n in dict.fromkeys(_net_nom(x) for x in noms_de(e)):
            if n:
                cles.append((n, rang, True))
        nom = _net_nom(e.get("nom"))
        premier = nom.split()[0] if nom else ""
        if len(premier) >= 4 and premier != nom and premier not in exacts:
            cles.append((premier, rang, False))
    cites = {}
    for n, rang, _entier in sorted(cles, key=lambda c: (not c[2], -len(c[0]))):
        if f" {n} " in texte:
            cites.setdefault(rang, []).append(n)
            texte = texte.replace(f" {n} ", "  ")
    out, vus = [], set()
    for rang in sorted(cites):
        e = entrees[rang]
        fiche = fiche_de(e)
        if e["genre"] in IF.GENS and (e.get("donnees") or {}).get("mode") == "invente" and not (e.get("fichiers") or {}).get("planche"):
            continue                                       # 1.4.231 : inventé et sans fiche : sa photo ne part pas à sa place
        if not fiche or not os.path.exists(fiche):
            continue
        i = _slug(_net_nom(e["nom"]).replace(" ", "_"), "fiche")
        if i in vus:
            continue
        vus.add(i)
        d, fichiers = e.get("donnees") or {}, e.get("fichiers") or {}
        out.append({"id": i, "nom": e["nom"], "genre": e["genre"], "description": (e.get("description") or "")[:300], "fiche": fiche,
                    "gros_plans": [p for p in IF.gros_plans(e) if os.path.isfile(p)][:3 if H.harmonisees(IF.partants(e)) else 2],
                    "video": H.etat(e) if e["genre"] in H.GENRES else "inutile",
                    "tenue": d.get("tenue") or None, "tenue_image": _tenue_a_envoyer(d), "faite": bool(fichiers.get("planche")), "entree": e.get("id"),
                    "alias": list(d.get("alias") or []), "mots": cites[rang]})
    return out[:10]


def _texte_biblio(biblio):
    if not biblio:
        return ""
    return ("\n\nMY LIBRARY (characters and objects that already exist, with their sheet). When the animation shows one of them, "
            "list it in \"images\" with EXACTLY this id (its drawing is made from its sheet, same face and clothes). A library "
            "name written in the description tells WHO or WHAT appears (e.g. one of the pilots is this character): it is never a "
            "text to show on screen and never a reason to add a scene, unless the description explicitly asks to display it:\n"
            + "\n".join(f"- {b['id']}: {b['nom']} ({b['genre']}) — {b['description'][:160]}" for b in biblio))


AUTRE_PERSONNAGE = re.compile(r"(\d+|bis|b|co_?pilot\w*|copilote\w*|second\w*|other\w*|autre\w*|friend\w*|ami\w*|"
                              r"partner\w*|buddy\w*|twin\w*)$", re.I)


def lier_biblio(prep, biblio):
    """Les dessins qui sont des fiches de la bibliothèque le savent (fiche, nom) ; les plans 3D aussi."""
    par_id = {b["id"]: b for b in biblio or []}
    for img in prep.get("images") or []:
        # 1.4.110 : « maxime_body », « maxime_arm » : les morceaux d'un personnage de la bibliothèque gardent sa fiche
        # 1.4.116 (Philippe, 13/12 : « Pilote Maxime, Pilote Maxime ») : « pilote_maxime_2 », « …_copilot » sont un AUTRE
        # personnage, jamais lié à la fiche
        b = par_id.get(img["id"]) or next((x for i, x in par_id.items() if img["id"].startswith(i + "_")
                                           and not AUTRE_PERSONNAGE.match(img["id"][len(i) + 1:])), None)
        if b:
            img.update(fiche=b["fiche"], nom_biblio=b["nom"], genre_biblio=b["genre"])
    return prep


# ------------------------------------------------------------------ 1.4.93 : mes images (logo, livrée, photo d'un objet)
ROLES_IMAGE = {"telle": "telle quelle", "modele": "modèle à redessiner"}


def nom_image(texte):
    """« Écusson pilotes » → « ecusson_pilotes » : un id lisible par l'IA, accents retirés sans perdre la lettre."""
    import unicodedata
    t = unicodedata.normalize("NFKD", texte or "").encode("ascii", "ignore").decode()
    return _slug(t.replace(" ", "_"), "image")


def mes_images_valides(liste):
    """[{id, chemin, role}] : les images fournies qui existent encore, ids uniques et lisibles par l'IA."""
    out, vus = [], set()
    for m in liste or []:
        ch = m.get("chemin") or ""
        if not os.path.isfile(ch) or m.get("role") not in ROLES_IMAGE:
            continue
        i = nom_image(m.get("id") or os.path.splitext(os.path.basename(ch))[0])
        while i in vus:
            i += "_2"
        vus.add(i)
        out.append({"id": i, "chemin": ch, "role": m["role"], **({"decor": True} if m.get("decor") else {}),
                    **({"fond_garde": True} if m.get("fond_garde") else {}),
                    **({"alias": [str(a)[:40] for a in m["alias"] if a][:4]} if m.get("alias") else {})})
    return out[:8]


def _texte_mes_images(mes):
    if not mes:
        return ""
    lignes = []
    for m in mes:
        if m["role"] == "telle" and m.get("decor"):          # 1.4.179 : image gardée entière, posée comme décor
            lignes.append(f"- {m['id']}: the user's OWN image used as the BACKDROP (set), kept whole with its background, never redrawn: "
                          "list it in \"images\" with this id, show it full-frame behind everything, and never rotate or explode it")
        elif m["role"] == "telle":
            lignes.append(f"- {m['id']}: the user's OWN image (logo, badge, photo), used EXACTLY as it is: list it in \"images\" with "
                          "this id and say what it shows; it is never redrawn")
        else:
            lignes.append(f"- {m['id']}: the user's model image: list it in \"images\" with this id; it is redrawn in the "
                          "animation style from that image (same shape, colours and markings)")
    lignes = [x + (f". In the description it is also called: {', '.join(m['alias'])}" if m.get("alias") else "") for x, m in zip(lignes, mes)]
    return "\n\nMY IMAGES (given by the user; use them where they fit the description):\n" + "\n".join(lignes)


def lier_mes_images(prep, mes):
    """Les dessins qui sont mes images le savent ; une image « telle quelle » oubliée par l'IA est ajoutée quand même."""
    par_id = {m["id"]: m for m in mes or []}
    vus = set()
    for img in prep.get("images") or []:
        m = par_id.get(img["id"])
        if m is None:
            continue
        vus.add(m["id"])
        if m["role"] == "telle":
            img.update(telle=True, chemin_fourni=m["chemin"], **({"decor": True} if m.get("decor") else {}))
        else:
            img.update(fiche=m["chemin"], nom_biblio=m["id"], genre_biblio="objet", modele_fourni=True)
    for m in mes or []:
        if m["id"] not in vus and m["role"] == "telle":
            prep.setdefault("images", []).append({"id": m["id"], "en": f"the user's image {m['id']}", "forme": "carre",
                                                  "telle": True, "chemin_fourni": m["chemin"],
                                                  **({"decor": True} if m.get("decor") else {})})
    # 1.4.184 (Philippe, 22/12 : l'avion éclaté n'était pas son Piper) : un décor n'est jamais le sujet d'un plan 3D ; un plan
    # sans dessin de référence prend mon image quand il n'y a qu'un objet possible (nommé dans le plan, ou seul)
    decors = {m["id"] for m in mes or [] if m.get("decor")}
    objets = [m["id"] for m in mes or [] if not m.get("decor")]
    for x in prep.get("plans3d") or []:
        x["refs"] = [r for r in x.get("refs") or [] if r not in decors]
        if not x["refs"]:
            texte = str(x.get("en", "")).lower()
            nommes = [i for i in objets if any(mot in texte for mot in i.lower().split("_") if len(mot) > 3)]
            x["refs"] = nommes[:1] or (objets if len(objets) == 1 else [])
    return prep


def plan3d_complet(en):
    """Une description de plan 3D utilisable : au moins deux mots et dix lettres ; « Full-fr » ne suffit pas."""
    return len(re.findall(r"[A-Za-zÀ-ÿ]", str(en or ""))) >= 10 and len(str(en).split()) >= 2


def preparer(params, anim, avec_images=True, avec_videos=True, avec_3d=False, biblio=None):
    from . import ia
    from .motion import _langue_ui
    hf = anim.get("moteur_libre", "hyperframes") != "remotion"
    blocs = catalogue() if hf else []
    pixel = catalogue_pixel() if hf and anim.get("avec_pixel", True) and pixel_dispo() else []
    plans = catalogue_plans() if anim.get("avec_plans", True) else []
    consigne = (CONSIGNE_PREPARER.replace("{langue}", _langue_ui()).replace("{catalogue}", catalogue_texte(blocs) or "(none)")
                .replace("{images}", "yes" if avec_images else "no").replace("{videos}", "yes" if avec_videos else "no")
                .replace("{plans3d}", "yes" if avec_3d else "no")
                .replace("{pixel}", ", ".join(f"{e['id']} ({e.get('nom', '')})" for e in pixel) or "(none)")
                .replace("{plans}", "\n".join(f"{p['nom']} [{p['famille']}]: {p.get('resume', '')[:70]}" for p in plans) or "(none)"))
    mes = mes_images_valides(anim.get("mes_images")) if avec_images else []
    texte = anim.get("description", "") + _texte_biblio(biblio if avec_images else None) + _texte_mes_images(mes)
    # 1.4.116 (Philippe, 13/12 20h21 : « c quoi ce full fr ») : 1500 jetons ne suffisaient plus (dessins + plan 3D décrits en
    # anglais) ; la réponse coupée était « réparée » et le plan 3D gardé avec « Full-fr » pour toute description. Plus de
    # place, et si l'IA est encore coupée : une seconde demande avec le double, puis on refuse un plan coupé.
    r = demander_entier(params, consigne, texte, 6000)
    return lier_mes_images(lier_biblio(lire_preparation(r, {b["nom"] for b in blocs}, avec_images, avec_videos,
                                                        {e["id"] for e in pixel}, {p["nom"] for p in plans}, avec_3d, mes), biblio), mes)


def demander_entier(params, consigne, texte, max_jetons, **k):
    """ia.demander (JSON) ; une réponse coupée par la longueur est redemandée une fois avec deux fois plus de place."""
    from . import ia
    ia.dernier["coupe"] = False
    r = ia.demander(params, consigne, texte, json_attendu=True, max_jetons=max_jetons, **k)
    if ia.dernier.get("coupe"):
        ia.dernier["coupe"] = False
        r = ia.demander(params, consigne, texte, json_attendu=True, max_jetons=max_jetons * 2, **k)
        if ia.dernier.get("coupe"):
            raise ia.ErreurIA(_("La réponse de l'IA était trop longue et a été coupée deux fois : raccourcissez la description, "
                                "ou retirez un élément (moins de dessins, pas de plan 3D)."))
    return r


def modele(params, complexite, choix="auto"):
    """Le modèle qui écrit le code (Claude ou Gemini selon le réglage « Assistant »), d'après la complexité ou le choix."""
    from . import ia
    fam = "gemini" if (params.get("ia_moteur") == "gemini" or not ia.nettoyer_clef(params.get("clef_claude", ""))) \
        and ia.nettoyer_clef(params.get("clef_gemini", "")) else "claude"
    niveau = {"rapide": 1, "meilleur": 3}.get(choix, complexite)
    from . import registre_ia as REG
    clef = ia.nettoyer_clef(params.get("clef_gemini", "")) if fam == "gemini" else None
    return fam, REG.modele(MODELES[fam][niveau], params, clef)


def params_modele(params, fam, m):
    """Les réglages pour forcer ce modèle le temps d'un appel."""
    return dict(params, ia_moteur=fam, **({"ia_modele_claude": m} if fam == "claude" else {"ia_modele_gemini": m}))


def prix(prep, modele_id, params=None, tours=2):
    """Coût indicatif en $ : {dessins, videos, ecrire, relecture, total}."""
    from . import generateurs_video as GV
    m = modele_video(params or {})
    deja = prep.get("deja") or {}                          # 1.4.104 : ce qui est repris ne se repaie pas
    pv = sum(GV.prix(m, v["duree"], False) for v in prep.get("videos") or []
             if v.get("id") not in deja.get("videos", {})) if m else 0.0
    ecrire = prix_ecrire(modele_id) + 0.02 * (len(prep.get("blocs") or []) + len(prep.get("plans") or []))
    relecture = tours * (0.03 + prix_ecrire(modele_id) * 0.8)
    g = modele_guide(params or {})
    p3 = sum(GV.prix_guide(g, x["duree"]) + prix_scene(params or {}) for x in prep.get("plans3d") or []) if g else 0.0
    from . import eclate_recette as ER
    par_recette = [x for x in prep.get("plans3d") or [] if ER.par_blender(params, x)]
    p3 += sum(ER.prix_plan(params) - (prix_scene(params or {}) if g else 0) for _x in par_recette)
    if g and avec_pieces(params or {}):                    # 1.4.121 : un objet 3D en pièces par sujet dessiné (OmniPart)
        from . import pieces3d as P3
        objets = {im["id"] for im in prep.get("images") or [] if not im.get("telle") and not _personne(im)}
        miennes = {im["id"] for im in prep.get("images") or [] if im.get("telle") and not im.get("decor")}
        p3 += P3.PRIX * sum(min(2, len([r for k, r in enumerate(x.get("refs") or []) if r in objets or (k == 0 and r in miennes)]))
                            for x in prep.get("plans3d") or [] if x not in par_recette)
    out = {"dessins": PRIX_IMAGE * len([i for i in prep.get("images") or [] if not i.get("telle")
                                        and i.get("id") not in deja.get("images", {})]), "videos": pv, "plans3d": p3, "ecrire": ecrire,
           "relecture": relecture}
    out["total"] = sum(out.values())
    return out


# ------------------------------------------------------------------ 1.4.104 : ce qui est payé n'est jamais perdu
REPRISE_JOURS = 3


def noter_payee(dossier, genre, ident, valeur, description=""):
    """Chaque dessin, effet ou plan 3D fabriqué est noté aussitôt dans <dossier>/ressources.json : fenêtre fermée, PhilCut
    arrêté ou planté, la construction suivante le retrouve (ressources_payees)."""
    import json
    f = os.path.join(dossier, "ressources.json")
    try:
        d = json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {}
    except (OSError, ValueError):
        d = {}
    d.setdefault("description", description)
    d.setdefault(genre, {})[ident] = valeur
    tmp = f + ".part"
    with open(tmp, "w", encoding="utf-8") as g:
        json.dump(d, g, ensure_ascii=False, indent=1)
    os.replace(tmp, f)


def signature_refs(prep, x):
    """L'empreinte de mes images dont dépend un plan 3D : image changée (fond retiré, retouche) = plan à refaire."""
    import hashlib
    par_id = {i["id"]: i for i in prep.get("images") or []}
    h = hashlib.md5()
    for r in x.get("refs") or []:
        ch = (par_id.get(r) or {}).get("chemin_fourni") or (par_id.get(r) or {}).get("fiche") or ""
        h.update(r.encode())
        if ch and os.path.isfile(ch):
            with open(ch, "rb") as f:
                h.update(f.read())
    return h.hexdigest()


def ressources_payees(prep, jours=REPRISE_JOURS):
    """{"images": {id: ressource}, "videos": {id: ressource}} : pour chaque dessin, effet ou plan 3D demandé par `prep`, la
    plus récente fabrication du même nom (fichier encore là, `jours` jours au plus), datée dans « _quand »."""
    import glob, json
    from . import motion as M
    voulu = {"images": {x["id"] for x in prep.get("images") or [] if not x.get("telle")},
             "videos": {x["id"] for x in (prep.get("videos") or []) + (prep.get("plans3d") or [])}}
    out = {"images": {}, "videos": {}}
    miennes = {i["id"] for i in prep.get("images") or [] if i.get("telle") or i.get("modele_fourni")}
    signes = {x["id"]: signature_refs(prep, x) for x in prep.get("plans3d") or [] if miennes & set(x.get("refs") or [])}
    limite = time.time() - jours * 86400
    for rep in sorted(glob.glob(os.path.join(M.dossier(), "ressources", "*")), reverse=True):
        f = os.path.join(rep, "ressources.json")
        if not os.path.isdir(rep) or os.path.getmtime(rep) < limite and not (os.path.exists(f) and os.path.getmtime(f) >= limite):
            continue
        try:
            d = json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {}
        except (OSError, ValueError):
            d = {}
        f = f if os.path.exists(f) else rep
        quand = time.strftime("%d/%m %H:%M", time.localtime(os.path.getmtime(f)))
        _deviner(d, rep, prep)
        for g in out:
            for i, v in (d.get(g) or {}).items():
                if i in voulu[g] and i not in out[g] and os.path.exists(str(v.get("chemin") or "")):
                    if i in signes and v.get("signature") != signes[i]:
                        continue                 # 1.4.184 : filmé d'après une autre image que la mienne : à refaire
                    out[g][i] = dict(v, _quand=quand)
    return out


def _deviner(d, rep, prep):
    """Dossiers d'avant la 1.4.104 (sans ressources.json) : les fichiers img_<id>.png et vid_<id>.mp4 laissés là suffisent."""
    from PySide6.QtGui import QImage
    for x in prep.get("images") or []:
        ch = os.path.join(rep, f"img_{x['id']}.png")
        if x["id"] not in d.get("images", {}) and os.path.exists(ch):
            q = QImage(ch)
            if not q.isNull():
                d.setdefault("images", {})[x["id"]] = {"chemin": ch, "largeur": q.width(), "hauteur": q.height(), "en": x.get("en", ""),
                                                       **{k: x[k] for k in ("fiche", "nom_biblio", "genre_biblio") if k in x}}
    for x in prep.get("videos") or []:
        ch = os.path.join(rep, f"vid_{x['id']}.mp4")
        if x["id"] not in d.get("videos", {}) and os.path.exists(ch):
            d.setdefault("videos", {})[x["id"]] = {"chemin": ch, "duree": float(x.get("duree") or 5), "en": x.get("en", "")}
    for x in prep.get("plans3d") or []:
        ch = os.path.join(rep, f"vid_{x['id']}.mp4")
        if x["id"] not in d.get("videos", {}) and os.path.exists(ch) and os.path.getsize(ch) > 1000:
            b = os.path.join(rep, f"brouillon_{x['id']}.mp4")
            d.setdefault("videos", {})[x["id"]] = {"chemin": ch, "duree": float(x.get("duree") or 5), "role": "plan",
                                                   "brouillon": b if os.path.exists(b) else "", "refs": list(x.get("refs") or []),
                                                   "positions": {}, "principal": None, "consigne": "", "modele": "",
                                                   "en": x.get("en", "")}


# ------------------------------------------------------------------ dessins (Gemini, fond vert retiré)
FORMES = {"carre": "square 1:1", "large": "wide 16:9", "haut": "tall 9:16"}


def consigne_dessin(img, style=""):
    return (f"{img['en']}. {style or 'High-quality detailed illustration, soft studio lighting, crisp edges'}. The object ALONE, "
            f"whole and centered, {FORMES.get(img.get('forme'), 'square 1:1')} framing, on a perfectly uniform pure green "
            "(#00FF00) background, evenly lit, the object alone, plain unbranded surfaces.")


def retirer_vert(source, sortie):
    """Fond vert uni → transparent (avec un adoucissement des bords et le vert des contours retiré). Renvoie la taille."""
    import numpy as np
    from PySide6.QtGui import QImage
    q = QImage(source).convertToFormat(QImage.Format_RGBA8888)
    if q.isNull():
        raise ValueError(_("Image illisible : {f}", f=source))
    w, h = q.width(), q.height()
    a = np.frombuffer(q.constBits(), np.uint8, count=q.bytesPerLine() * h).reshape(h, q.bytesPerLine())[:, :w * 4]
    a = a.reshape(h, w, 4).astype(np.float32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    vert = g - np.maximum(r, b)                          # combien le pixel est « plus vert » que le reste
    alpha = np.clip(1.0 - (vert - 40.0) / 80.0, 0.0, 1.0)
    g2 = np.where(vert > 0, np.minimum(g, np.maximum(r, b) + 10), g)    # liseré vert des contours retiré
    out = np.dstack([r, g2, b, alpha * 255]).clip(0, 255).astype(np.uint8)
    ys, xs = np.nonzero(alpha > 0.05)                    # recadré au plus près de l'objet
    if len(xs):
        m = 4
        x0, x1, y0, y1 = max(0, xs.min() - m), min(w, xs.max() + m + 1), max(0, ys.min() - m), min(h, ys.max() + m + 1)
        out = np.ascontiguousarray(out[y0:y1, x0:x1])
    hh, ww = out.shape[:2]
    QImage(out.data, ww, hh, ww * 4, QImage.Format_RGBA8888).copy().save(sortie, "PNG")
    return ww, hh


def image_de_style(prep):
    """1.4.187 : mon image qui donne le style aux dessins et au décor (le sujet du plan 3D d'abord, sinon la première)."""
    miennes = [i for i in (prep or {}).get("images") or [] if i.get("telle") and os.path.isfile(i.get("chemin_fourni") or "")
               and not i["chemin_fourni"].lower().endswith(".svg")]
    sujets = {r for x in (prep or {}).get("plans3d") or [] for r in x.get("refs") or []}
    return next((i["chemin_fourni"] for i in miennes if i["id"] in sujets), miennes[0]["chemin_fourni"] if miennes else None)


STYLE_COMME = (" The reference picture gives the STYLE only: draw in exactly the same hand, the same line, shading, texture, palette and "
               "light, so that both look taken from one film. Draw only what is described here.")


def dessiner(params, img, dossier, style="", comme=None):
    """Un dessin de la préproduction : PNG transparent dans `dossier`. Renvoie {chemin, largeur, hauteur}."""
    from . import ia
    sortie = os.path.join(dossier, f"img_{img['id']}.png")
    if img.get("telle") and os.path.exists(img.get("chemin_fourni") or ""):   # 1.4.93 : mon image, telle quelle (gratuit)
        from PySide6.QtGui import QImage
        q = QImage(img["chemin_fourni"])
        if q.isNull():
            raise ValueError(_("Image illisible : {c}", c=img["chemin_fourni"]))
        if max(q.width(), q.height()) > 2048:
            from PySide6.QtCore import Qt
            q = q.scaled(2048, 2048, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        q.save(sortie)
        return {"chemin": sortie, "largeur": q.width(), "hauteur": q.height()}
    if img.get("decor"):                     # 1.4.187 : le décor peint, plein cadre ; fini les pistes et les arbres en formes de code
        consigne = (f"{img['en']}. {style or 'High-quality detailed illustration, painted light, depth and atmosphere'}. A complete wide "
                    "film set filling the whole frame, with foreground, middle ground and distance; the place is empty, plain "
                    "unbranded surfaces.")
        octets = (ia.generer_image_refs(params, consigne + STYLE_COMME, [comme], format_="16:9", legendes=["the drawing style to follow"])
                  if comme else ia.generer_image(params, consigne))
        with open(sortie, "wb") as f:
            f.write(octets)
        from PySide6.QtGui import QImage
        q = QImage(sortie)
        if q.isNull():
            raise ValueError(_("Image illisible : {f}", f=sortie))
        return {"chemin": sortie, "largeur": q.width(), "hauteur": q.height()}
    brut = os.path.join(dossier, f"dessin_{img['id']}_brut.png")
    if img.get("fiche") and os.path.exists(img["fiche"]):      # 1.4.89 : dessiné d'après sa fiche de la bibliothèque
        if img.get("modele_fourni"):                            # 1.4.93 : mon image modèle, redessinée au style
            consigne = (consigne_dessin(img, style) + " Redraw EXACTLY the subject of the reference image (same shape, colours, "
                        "markings, logos and text on it), alone, in the style asked.")
            legende = f"model image {img['id']}"
        else:
            consigne = (consigne_dessin(img, style) + " It is EXACTLY the " + ("person" if img.get("genre_biblio") != "objet"
                                                                                else "object")
                        + " of the reference sheet: same face, hair, body and clothes (or same shape and colours), shown once, "
                        "full body, in the style asked.")
            legende = f"sheet of {img.get('nom_biblio', img['id'])}"
        octets = ia.generer_image_refs(params, consigne, [img["fiche"]], legendes=[legende])
    elif comme:
        octets = ia.generer_image_refs(params, consigne_dessin(img, style) + STYLE_COMME, [comme],
                                       legendes=["the drawing style to follow"])
    else:
        octets = ia.generer_image(params, consigne_dessin(img, style))
    with open(brut, "wb") as f:
        f.write(octets)
    w, h = retirer_vert(brut, sortie)
    return {"chemin": sortie, "largeur": w, "hauteur": h}


# ------------------------------------------------------------------ plans vidéo réalistes
def modele_video(params):
    """Le générateur vidéo qui fera les effets : celui choisi dans les réglages, sinon le premier disponible qui part d'un texte."""
    from . import generateurs_video as GV
    voulu = params.get("motion_pro_video")
    dispo = [m for m in GV.disponibles(params) if not m.get("references") and not m.get("image_seule")
             and "360p" not in m.get("id", "")]
    for m in dispo:
        if m.get("id") == voulu:
            return m
    return dispo[0] if dispo else None


def filmer(params, vid, dossier, format_="16:9", progression=None, arret=None):
    """Un effet réaliste sur fond noir (votre clef du générateur). Renvoie {chemin, duree}."""
    from . import generateurs_video as GV
    m = modele_video(params)
    if m is None:
        raise ValueError(_("Aucun générateur vidéo n'est connecté : Fabrique IA › Connecter une IA (fal ou Google)."))
    sortie = os.path.join(dossier, f"vid_{vid['id']}.mp4")
    consigne = (f"{vid['en']}. Pure black background, static camera, the effect alone on the black, clean picture, "
                "high detail, cinematic.")
    GV.generer(params, m["id"], consigne, sortie, vid["duree"], format_, None, progression=progression, arret=arret)
    return {"chemin": sortie, "duree": float(vid["duree"])}


# ------------------------------------------------------------------ 1.4.88 : plan guidé par un brouillon 3D
PRIX_SCENE = 0.25          # la scène écrite par Opus (réflexion comprise), puis la consigne vidéo
PRIX_SCENE_SIMPLE = 0.06   # la même par le modèle habituel (« Rapide », Gemini)


def prix_scene(params):
    """1.4.182 : le prix affiché suit le modèle qui écrit vraiment la scène."""
    from . import brouillon3d as B3
    return PRIX_SCENE if B3.params_3d(params) is not params else PRIX_SCENE_SIMPLE




def modele_guide(params):
    """Le modèle qui suit le brouillon : celui choisi dans les réglages, sinon le plus fidèle dont on a la clef."""
    from . import generateurs_video as GV
    dispo = GV.guides(params)
    voulu = (params or {}).get("motion_pro_guide")
    return next((m for m in dispo if m["id"] == voulu), dispo[0] if dispo else None)


def avec_pieces(params):
    """1.4.121 : le réglage « Pièces 3D par l'IA d'après le dessin » (oui par défaut) et une clef fal.ai."""
    from . import pieces3d as P3
    return bool((params or {}).get("motion_pro_pieces", True)) and P3.disponible(params)


def eclate_par_blender(params, prep):
    """Tous les plans 3D de cette animation sont-ils des éclatés confiés au moteur commun ?"""
    from . import eclate_recette as ER
    plans = prep.get("plans3d") or []
    return bool(plans) and all(ER.par_blender(params, x) for x in plans)


def _personne(v):
    """Un dessin d'après une fiche de personnage de la bibliothèque (pas un objet)."""
    return ("fiche" in v or bool(v.get("genre_biblio"))) and v.get("genre_biblio") != "objet"


def refs_objets(plan, images):
    """Les dessins du plan 3D qui sont des objets (pas des personnes) : ceux qui deviennent des objets 3D en pièces (2 au plus)."""
    out = []
    for k, i in enumerate(plan.get("refs") or []):
        v = (images or {}).get(i) or {}
        # 1.4.184 : mon image posée telle quelle aussi (mon Piper devient l'objet 3D), quand elle est LE sujet du plan (la première) ;
        # un logo ou une tête cités ensuite ne se paient pas en 3D
        if v.get("chemin") and os.path.isfile(v["chemin"]) and not _personne(v) and (not v.get("telle") or k == 0) \
                and not v.get("decor"):
            out.append(i)
    return out[:2]


def scene_plan3d(params, plan, taille, dossier, images=None, habiller=None, pieces=None):
    """La scène du brouillon écrite par l'IA d'après le plan (dessins de référence décrits) ; rien n'est rendu ici.
    habiller : projeter les dessins sur les pièces (réglage « motion_pro_habiller », non par défaut depuis la 1.4.109)."""
    from . import brouillon3d as B3
    L, H = taille
    k = 1280 / max(L, H) if max(L, H) > 1280 else 1.0
    t = (int(L * k) // 2 * 2, int(H * k) // 2 * 2)
    if min(t) < 720:                                        # Kling demande 720 px au moins sur le petit côté
        k2 = 720 / min(t)
        t = (int(t[0] * k2) // 2 * 2, int(t[1] * k2) // 2 * 2)
    desc = plan["en"]
    pieces = {i: g for i, g in (pieces or {}).items() if g and os.path.isfile(g)}      # 1.4.121 : {dessin: GLB en pièces}
    # 1.4.109 (Philippe, 13/12 00h28 : l'avion était une seule boîte, « le mouvement ne donne rien ») : de vraies pièces
    desc += ("\nBuild every moving subject from its real separate parts with recognisable shapes (for a plane: fuselage, two "
             "wings, tailplane, fin, propeller, wheels), never one single box; when it breaks apart, every part moves clearly "
             "away (at least half the subject's size) and turns, then comes back exactly to its place.")
    if images:
        desc += "\nLook of the subject (for colours and parts): " + "; ".join(f"{i}: {v.get('en', '')}"
                                                                            for i, v in images.items() if i in plan.get("refs", []))
    persos = [{"id": i, "nom": v.get("nom_biblio", i), "description": v.get("en", "")} for i, v in (images or {}).items()
              if v.get("fiche") and v.get("genre_biblio") != "objet" and i in plan.get("refs", [])]
    # 1.4.106 (Philippe : « on colle le dessin du Piper sur le pantin de l'avion qui éclate ») : les dessins des sujets (pas les
    # personnes) sont projetés sur leurs pièces dans le brouillon ; le modèle vidéo voit déjà le bon aspect
    ids_persos = {p["id"] for p in persos}
    if habiller is None:
        habiller = bool((params or {}).get("motion_pro_habiller", False))
    # 1.4.109 (Philippe, 13/12 : raté, « alors qu'hier réussi ») : le dessin plaqué faisait du brouillon une boîte décorée, que
    # Kling recopiait ; par défaut le brouillon reste gris (mouvement seulement), l'aspect vient des dessins envoyés à Kling
    dessins = [(i, v.get("en", "")) for i, v in (images or {}).items()
               if i in plan.get("refs", []) and i not in ids_persos and v.get("chemin") and os.path.isfile(v["chemin"])][:3] \
        if habiller else []
    if habiller is None:
        habiller = bool((params or {}).get("motion_pro_habiller", False))
    from . import eclate_recette as ER
    if ER.par_blender(params, plan, pieces):                   # 1.4.251 : un seul moteur d'éclaté, le même que l'Atelier image et la Fabrique
        seul = not persos and "set" not in (images or {})      # « set » : plan d'un film : son lieu, ou la dernière image du plan d'avant

        def autour(recette):
            """Des personnes ou un lieu filmé : l'IA place tout le reste, l'objet y est une seule chose."""
            lieu_ = decor_du_plan(plan, images)
            d = (desc + f"\nTHE EXPLODING OBJECT is \"{recette['titre'] or 'objet'}\": place it with forme \"eclate\" (one object), at its real size."
                 + (f"\nPicture \"{lieu_}\" is THE SET, seen from the camera at t = 0: same viewpoint; people move in its free space." if lieu_ else ""))
            sc_ = B3._demander_scene(B3.params_3d(params), B3._consigne(*t, plan["duree"], False) + B3._personnages(persos), d, {p["id"]: p["nom"] for p in persos},
                                     images=[images[lieu_]["chemin"]] if lieu_ else None)
            if not any(isinstance(o, dict) and o.get("forme") == "eclate" for o in sc_.get("objets") or []):
                sc_.setdefault("objets", []).insert(0, {"id": "objet", "forme": "eclate", "dims": [1, 1, 1], "cles": [{"t": 0, "pos": [0, 0, 0]}]})
            return dict(B3.distinguer(sc_), taille=list(t))
        return B3.rythmer(B3.valider(ER.scene_motion(params, plan, t, dossier, images, avec_scene=None if seul else autour)), plan.get("en", ""))
    objets_glb = {}
    if pieces:
        from . import pieces3d as P3
        for i, g in pieces.items():
            objets_glb[i] = {"fichier": g, "nb": P3.compter(g), "textures": True,       # 1.4.188 : les vraies pièces gardent
                             # toujours les couleurs de mon image (la boîte décorée du 13/12 venait des dessins plaqués sur des cubes)
                             "en": (images or {}).get(i, {}).get("en", "")}
        dessins = [d for d in dessins if d[0] not in pieces]       # déjà l'aspect du dessin : rien à projeter dessus
    lieu = decor_du_plan(plan, images)
    if lieu:                                                   # 1.4.192 : l'IA qui place la caméra voit le lieu
        desc += (f"\nPicture \"{lieu}\" is THE SET, seen from the camera at t = 0: start from the same viewpoint, and put simple grey volumes "
                 "for its main elements (walls, doors, parked aircraft, furniture) at the same places and sizes as in the picture; people move "
                 "in its free space.")
    scene = B3.ecrire(params, desc, t, plan["duree"], objets_glb=objets_glb or None,
                      dossiers_glb=tuple({os.path.dirname(g) for g in pieces.values()}), personnages=persos, dessins=dessins,
                      images=([(lieu, images[lieu]["chemin"])] if lieu else [])
                      + [(i, (images or {})[i].get("chemin")) for i in plan.get("refs", []) if i in (images or {})
                         and i not in ids_persos and i != lieu])
    if objets_glb:
        scene["pieces_glb"] = objets_glb
        B3.marquer_pieces(scene, objets_glb)
    if dessins:
        scene["dessins_ref"] = [list(x) for x in dessins]
        scene["fichiers_dessins"] = {i: images[i]["chemin"] for i, _en in dessins}
    if plan.get("jonction"):
        scene["jonction"] = plan["jonction"]
    return B3.rythmer(scene, plan.get("en", ""))


def brouillon_plan3d(params, plan, scene, dossier, progression=None, arret=lambda: False):
    """Le brouillon rendu (gratuit, sur ce poste)."""
    from . import brouillon3d as B3
    return B3.fabriquer(scene, os.path.join(dossier, f"brouillon_{plan['id']}.mp4"), params, progression, arret)


LEGENDE_LIEU = "the REAL SET of the shot, the place where everything happens: same place, same volumes, same objects, same light"


def decor_du_plan(plan, images):
    """L'image du lieu (mon décor, ou le décor dessiné) pour un plan guidé, sauf quand le raccord invisible la porte déjà."""
    if plan.get("jonction") or plan.get("sans_decor"):
        return None
    return next((i for i, v in (images or {}).items() if v.get("decor") and os.path.isfile(v.get("chemin") or "")), None)


def _tenue_a_envoyer(d):
    """1.4.227 (Philippe, 28/12 22h47 : « pourquoi refaire la fiche, puisqu'on envoie la tenue en théorie ») : l'image de sa tenue part avec sa
    fiche, sauf si la fiche a déjà été dessinée avec elle."""
    from . import tenues as T
    t = d.get("tenue") or {}
    return t["image"] if t.get("image") and os.path.isfile(t["image"]) and d.get("planche_tenue") != T.marque(t) else ""


def references_plan(plan, images, m, brouillon):
    """Les images envoyées avec le brouillon, dans l'ordre (@Image1…), et ce que chacune montre. La consigne à relire (fenêtre du
    brouillon) et l'envoi prennent la même liste (1.4.187 : la consigne relue ne citait jamais mes images)."""
    images = images or {}
    chemins, legendes = [], []
    lieu = decor_du_plan(plan, images)
    for i in plan.get("refs", []):
        v = images.get(i) or {}
        if i == lieu:
            continue
        if v.get("chemin"):
            chemins.append(v["chemin"])
            legendes.append(f"{i}: {v.get('en', '')[:600]}")      # 1.4.218 : à 120 caractères, la tenue était coupée
    for i in plan.get("refs", []):                       # 1.4.89 : la fiche de la bibliothèque aussi, s'il reste de la place
        v = images.get(i) or {}
        if v.get("fiche") and v["fiche"] not in chemins and os.path.exists(v["fiche"]) and len(chemins) < m.get("max_images", 4):
            chemins.append(v["fiche"])
            legendes.append(f"{i} (fiche {v.get('nom_biblio', i)}: face, clothes)")
    chemins, legendes = chemins[: m.get("max_images", 4)], legendes[: m.get("max_images", 4)]
    if m.get("max_images", 0) == 0:
        legendes = []
    j = (brouillon.get("scene") or {}).get("jonction")
    if j and os.path.isfile(j.get("image") or "") and m.get("max_images", 0) > 0:          # 1.4.190
        return ([j["image"]] + chemins)[: m["max_images"]], (["the START AND END FRAME of the shot: the exact set, framing, and place and size of the "
                                                               "subject"] + legendes)[: m["max_images"]]
    if brouillon.get("decor_reel") and os.path.exists(brouillon["decor_reel"]) and m.get("max_images", 0) > 0:
        # 1.4.171 : le décor réel validé par Philippe part en première référence (même lieu, mêmes volumes)
        chemins = [brouillon["decor_reel"]] + chemins[: m.get("max_images", 4) - 1]
        legendes = ["the REAL SET of the shot: same place, same volumes, same light"] + legendes[: m.get("max_images", 4) - 1]
    elif lieu and m.get("max_images", 0) > 0:
        # 1.4.192 (Philippe, 24/12 : « photo décor à corriger ») : depuis la 1.4.184 mon décor n'était plus un sujet, mais il ne partait
        # plus du tout : la personne marchait dans un hangar inventé. Il part en premier, comme LIEU
        chemins = [images[lieu]["chemin"]] + chemins[: m["max_images"] - 1]
        legendes = [images[lieu].get("legende") or LEGENDE_LIEU] + legendes[: m["max_images"] - 1]
    return chemins, legendes


def condenser(params, consigne, maxi, marge=60):
    """1.4.196 (Philippe, 25/12 : « String should have at most 2500 characters ») : une consigne trop longue pour le modèle choisi est
    resserrée par l'IA de texte (toutes les secondes, toutes les images citées), jamais coupée à la fin du plan."""
    if not maxi or len(consigne) <= maxi:
        return consigne
    from . import ia, generateurs_video as GV
    vise = maxi - marge
    cites = set(re.findall(r"@(?:Image|Video)\d+", consigne))
    try:
        r = ia.demander(params, f"Shorten this directing prompt for a video AI to at most {int(vise * 0.85)} characters. Keep: every @Image and @Video "
                        "reference with who or what it is, every time range and what happens in it up to the last second, the camera, the names, "
                        "the light. Drop repetitions and adjectives. Say everything in the positive. Answer with the prompt only.", consigne,
                        max_jetons=1500).strip()
        if len(r) <= vise and len(r) > 200 and cites <= set(re.findall(r"@(?:Image|Video)\d+", r)):
            return r
    except Exception as e:      # noqa: BLE001 : sans IA, on raccourcit ici
        from .journal import ecrire
        ecrire("motion_pro", f"consigne non resserrée par l'IA : {e}")
    # ici : les rôles des images en entier, puis chaque phrase du déroulé raccourcie d'autant, sans en perdre une
    phrases = re.split(r"(?<=[.!?])\s+", " ".join(consigne.split()))
    garde = [p for p in phrases if re.search(r"@(?:Image|Video)\d+", p)]
    reste = [p for p in phrases if p not in garde]
    place = vise - sum(len(p) + 1 for p in garde)
    if place < 300:
        return GV.raccourcir(consigne, vise)
    k = place / max(1, sum(len(p) + 1 for p in reste))
    courtes = {p: (p if k >= 1 else GV.raccourcir(p, max(12, int((len(p) + 1) * k) - 2)).rstrip(".") + ".") for p in reste}
    return " ".join(courtes.get(p, p) for p in phrases)[:vise]


def filmer_plan3d(params, plan, brouillon, images, dossier, format_="16:9", progression=None, arret=None):
    """Le plan final, qui suit le brouillon, avec l'aspect des dessins de référence. Renvoie {chemin, duree, role, …}."""
    from . import brouillon3d as B3, generateurs_video as GV
    if brouillon.get("finition") in ("blender", "embellir"):        # 1.4.188 : l'éclaté de Blender, tel quel ou embelli
        return finir_par_blender(params, plan, brouillon, images, dossier, progression, arret or (lambda: False))
    m = modele_guide(dict(params or {}, motion_pro_guide=brouillon["modele_guide"]) if brouillon.get("modele_guide") else params)
    if m is None:
        raise ValueError(_("Aucun modèle ne sait suivre un brouillon avec vos clefs : connectez fal.ai (Kling, Muse, Seedance)."))
    chemins, legendes = references_plan(plan, images, m, brouillon)
    consigne = brouillon.get("consigne") or B3.consigne_video(params, brouillon["scene"], plan["en"], legendes[: m.get("max_images", 4)])
    dessine = B3.est_dessine(plan.get("en"), *legendes)
    if not brouillon.get("consigne") and not m.get("muse") and not m.get("sans_video"):          # 1.4.187 (la consigne relue par Philippe les contient déjà) : les rôles d'abord, toujours les mêmes, avant le déroulé
        consigne = B3.amorce_guide(legendes, dessine, bool(brouillon["scene"].get("jonction"))) + consigne
    # 1.4.239 : le trajet, tel que le gris le montre, ajouté mot pour mot : l'IA qui écrit la consigne pouvait le résumer ou suivre la phrase du plan
    chemin = "\n\nEXACT PATH AND CAMERA, second by second, it prevails over everything above: " + plan["chemin_en"] if plan.get("chemin_en") and \
        not brouillon.get("consigne") else ""
    consigne = condenser(params, consigne, m["max_consigne"] - len(chemin) if m.get("max_consigne") else None) + chemin
    from .journal import noter_motion
    noter_motion(f"   Plan 3D « {plan['id']} » : {m['id']}, {plan['duree']:g} s, brouillon et {len(chemins)} image(s) "
                 f"({' ; '.join(legendes)})\n   Consigne envoyée : {consigne}")
    sortie = os.path.join(dossier, f"vid_{plan['id']}.mp4")
    depart = None
    if m.get("muse") and brouillon["scene"].get("jonction"):          # 1.4.190 : la première image existe déjà, gratuite
        depart = brouillon["scene"]["jonction"]["image"]
    elif m.get("muse") and os.path.isfile(brouillon.get("depart") or ""):      # 1.4.192 : film : la dernière image du plan d'avant
        depart = brouillon["depart"]
    elif m.get("muse") and (params or {}).get("clef_gemini"):
        # 1.4.162 (conseil du guide Meta) : la mise en place rendue d'abord en image photoréaliste, avec les fiches
        try:
            depart = depart_reel(params, brouillon["video"], chemins, legendes, plan.get("en", ""), dossier, format_, dessine)
        except Exception as e:                       # noqa: BLE001 : sans elle, Muse part du brouillon seul
            from .journal import ecrire
            ecrire("motion_pro", f"première image réelle du plan 3D impossible : {e}")
    GV.generer_guide(params, m["id"], brouillon["video"], chemins, consigne, sortie, plan["duree"], format_, progression,
                     arret or (lambda: False), depart=depart, dessine=dessine,
                     **({"resolution": brouillon["resolution"]} if brouillon.get("resolution") else {}),
                     **({"voix": plan["voix"]} if plan.get("voix") and m.get("muse") else {}))
    sortie, jonction = coudre_jonction(brouillon, sortie)
    sortie = nommer_plan(brouillon, sortie)
    return {"chemin": sortie, **jonction, "duree": float(plan["duree"]), "role": "plan", "brouillon": brouillon["video"],
            "refs": list(plan.get("refs") or []),
            "positions": brouillon["positions"], "principal": brouillon["scene"].get("principal"), "consigne": consigne,
            "modele": m["id"]}


def _clarte(img, alpha):
    """La luminosité d'un sujet (pixels opaques) : le 3e quartile, peu sensible aux hélices noires et aux ombres."""
    import cv2
    import numpy as np
    g = cv2.cvtColor(img[:, :, :3], cv2.COLOR_BGR2GRAY)[alpha > 200]
    return float(np.percentile(g, 75)) if g.size > 50 else 0.0


def poser_sur_decor(decor, taille, fond="#3c3f44", sujet=None, boite=None):
    """La fonction qui pose chaque image transparente de Blender sur le décor peint, avec une ombre douce au sol.
    boite (1.4.190) : [x, y, l, h] en fractions : la première image y est amenée, les suivantes suivent (jonction avec les dessins)."""
    import cv2
    from .jonction import ombrer
    import numpy as np
    L, H = taille
    img = cv2.imread(decor) if decor and os.path.isfile(decor) else None
    if img is not None:
        k = max(L / img.shape[1], H / img.shape[0])
        img = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
        y, x = (img.shape[0] - H) // 2, (img.shape[1] - L) // 2
        base = img[y:y + H, x:x + L].copy()
    else:
        r, g, b = (int(fond[i:i + 2], 16) for i in (1, 3, 5))
        base = np.full((H, L, 3), (b, g, r), np.uint8)
    memoire = {}
    modele = cv2.imread(sujet, cv2.IMREAD_UNCHANGED) if sujet and os.path.isfile(sujet) else None
    vise = _clarte(modele, modele[:, :, 3] if modele.shape[2] == 4 else np.full(modele.shape[:2], 255, np.uint8)) \
        if modele is not None and modele.ndim == 3 else 0.0

    def poser(ch, _n, _total):
        rendu = cv2.imread(ch, cv2.IMREAD_UNCHANGED)
        if rendu is None or rendu.ndim < 3 or rendu.shape[2] < 4:
            return
        if rendu.shape[:2] != (H, L):
            rendu = cv2.resize(rendu, (L, H), interpolation=cv2.INTER_AREA)
        if boite and "m" not in memoire:
            x, y, w, h = cv2.boundingRect((rendu[:, :, 3] > 12).astype(np.uint8))
            if w and h:
                k_ = boite[2] * L / w
                memoire["m"] = [[k_, 0.0, (boite[0] + boite[2] / 2) * L - (x + w / 2) * k_], [0.0, k_, (boite[1] + boite[3]) * H - (y + h) * k_]]
        if memoire.get("m"):
            rendu = cv2.warpAffine(rendu, np.float32(memoire["m"]), (L, H), flags=cv2.INTER_AREA if memoire["m"][0][0] < 1 else cv2.INTER_CUBIC)
        alpha = rendu[:, :, 3]
        x, y, w, h = cv2.boundingRect(alpha)
        out = base
        if w and h:
            sol = memoire.setdefault("sol", y + h)              # le sol : sous l'objet entier, à la première image
            if "lut" not in memoire:                            # l'éclairage de Blender assombrit : même clarté que mon image
                k_ = min(1.9, max(1.0, vise / max(1.0, _clarte(rendu, alpha)))) if vise else 1.0
                memoire["lut"] = np.clip(np.arange(256) * k_, 0, 255).astype(np.uint8)
            rendu = cv2.merge([cv2.LUT(rendu[:, :, c], memoire["lut"]) for c in range(3)] + [alpha])
            out = ombrer(base, x, sol, w)
        a3 = cv2.merge([alpha] * 3)
        fini = cv2.add(cv2.multiply(rendu[:, :, :3], a3, scale=1 / 255), cv2.multiply(out, 255 - a3, scale=1 / 255))
        cv2.imwrite(ch, fini, [cv2.IMWRITE_PNG_COMPRESSION, 1])
    poser.memoire = memoire
    return poser


def rendu_blender(params, plan, brouillon, images, dossier, progression=None, arret=lambda: False):
    """1.4.188 (Philippe, 23/12 : « il faut Blender qui éclate ; celui des premières versions marchait, on posait des images moches ») :
    l'éclaté rendu en qualité par Blender, avec les vraies pièces aux couleurs de mon image, sur le décor peint. Gratuit."""
    from . import brouillon3d as B3
    import copy
    sc = copy.deepcopy(brouillon["scene"])
    decor = next((v["chemin"] for v in (images or {}).values() if v.get("decor") and os.path.isfile(v.get("chemin") or "")), None) \
        or brouillon.get("decor_reel")
    garde = {o["id"] for o in sc["objets"] if o.get("forme") == "glb" or o.get("eclate")}
    if decor:                                        # le décor est peint : les volumes du brouillon (piste, hangar) s'en vont
        sc["objets"] = [o for o in sc["objets"] if o["id"] in garde or o.get("parent") in garde]
    L, H = sc["taille"]
    k = min((1280 if sc.get("recette") else 1920) / max(L, H), 3.0)
    if sc.get("recette"):                            # 1.4.251 : vraies matières (Cycles), et la photo plaquée sur les pièces
        sc.update(beau=True, finesse=24)
    sc["taille"] = [int(L * k) // 2 * 2, int(H * k) // 2 * 2]
    sc.update(sol=False if decor else sc.get("sol", True), couleurs_exactes=True, rendu_final=True, fond_transparent=bool(decor))
    return B3.fabriquer(sc, os.path.join(dossier, f"blender_{plan['id']}_{int(time.time() * 1000) % 10 ** 8}.mp4"), params, progression, arret,
                        par_image=poser_sur_decor(decor, sc["taille"], sujet=next(
                             ((images or {}).get(i, {}).get("chemin") for i in plan.get("refs") or []), None),
                             boite=(sc.get("jonction") or {}).get("boite")) if decor else None)


def coudre_jonction(brouillon, chemin):
    """1.4.190 : (le plan cousu sur l'image de jonction, {"jonction": …}) ; inchangé quand le plan n'en a pas."""
    j = (brouillon.get("scene") or {}).get("jonction")
    if not j or not os.path.isfile(j.get("image") or ""):
        return chemin, {}
    from . import jonction as J
    return J.coudre(chemin, j, os.path.splitext(chemin)[0] + "_joint.mp4"), {"jonction": j}


def nommer_plan(brouillon, chemin):
    """1.4.251 : les noms des pièces posés sur le plan fini, aux places du brouillon ; le plan tel quel si ce n'est pas demandé."""
    sc = brouillon.get("scene") or {}
    if not (sc.get("recette") and sc.get("noms") and (brouillon.get("positions") or {}).get("images")):
        return chemin
    from . import effets_eclate as EE
    try:
        return EE.nommer_video(chemin, sc, brouillon["positions"], sc["recette"], os.path.splitext(chemin)[0] + "_noms.mp4")
    except Exception as e:      # noqa: BLE001 : le plan sans les noms plutôt que rien
        from .journal import ecrire
        ecrire("motion design", f"noms des pièces non posés : {e}")
        return chemin


def finir_par_blender(params, plan, brouillon, images, dossier, progression=None, arret=lambda: False):
    """Le plan rendu par Blender ; « embellir » : repassé ensuite par l'IA vidéo, qui garde ici à raison les formes et le mouvement."""
    from . import brouillon3d as B3, magnifier as M, generateurs_video as GV
    part = 0.6 if brouillon["finition"] == "embellir" else 1.0
    r = rendu_blender(params, plan, brouillon, images, dossier, (lambda f, t="": progression(part * f, t)) if progression else None, arret)
    chemin, modele = r["video"], "blender"
    if brouillon["finition"] == "embellir":
        style = M.consigne("fidele" if B3.est_dessine(plan.get("en")) else "doux3d")
        sortie = os.path.splitext(chemin)[0] + "_embelli.mp4"
        suite = (lambda f, t="": progression(part + (1 - part) * f, t)) if progression else None
        mot = M.moteurs(params)[0]
        (GV.retoucher_muse if mot == "muse" else GV.retoucher_xai)(params, chemin, style, sortie, suite, arret)
        chemin, modele = sortie, mot + "-embellir"
    chemin, jonction = coudre_jonction(brouillon, chemin)
    chemin = nommer_plan(brouillon, chemin)
    return {"chemin": chemin, "duree": float(r["scene"]["duree"]), "role": "plan", "brouillon": brouillon["video"], "refs": list(plan.get("refs") or []),
            **jonction,
            "positions": r["positions"], "principal": r["scene"].get("principal"), "consigne": "", "modele": modele}


def depart_reel(params, video, chemins, legendes, plan_en, dossier, format_="16:9", dessine=False):
    """La première image du brouillon 3D rendue réelle par Gemini (Nano Banana) : même cadrage, mêmes places et poses,
    l'aspect des fiches. Environ 0,04 $."""
    from . import ia, moteur
    cadre = os.path.join(dossier, f"mise_en_place_{int(time.time() * 1000) % 10 ** 9}.png")
    moteur.lancer(["-y", "-v", "error", "-i", video, "-frames:v", "1", cadre])
    consigne = ("Turn the FIRST image, a layout of the shot, into one photorealistic film frame: exactly the same camera "
                "angle, framing, positions, sizes and poses. The people and the objects look exactly like the other reference "
                "images: the same facial features, hair, outfits, designs, colours and markings, real materials and natural "
                "light, real people. " + (plan_en or "").strip())
    if dessine:                                   # 1.4.187 : un cartoon devenait une photo : le style est celui des images
        consigne = ("Turn the FIRST image, a layout of the shot, into one finished film frame in exactly the drawing style of the other "
                    "reference images: the same camera angle, framing and places as the layout; the subjects are exactly those of the "
                    "reference images, same silhouette, proportions, parts, colours and markings. " + (plan_en or "").strip())
    png = ia.generer_image_refs(params, consigne, [cadre] + list(chemins)[:6], format_=format_,
                                legendes=["the layout to follow exactly: camera, positions, sizes and poses"] + list(legendes)[:6])
    sortie = os.path.join(dossier, f"depart_reel_{int(time.time() * 1000) % 10 ** 9}.png")
    with open(sortie, "wb") as f:
        f.write(png)
    return sortie


def _positions_texte(r, L, H):
    """Où est le sujet du plan 3D à l'écran, en pixels de l'animation : à sa première image, puis chaque seconde."""
    from . import brouillon3d as B3
    pos, p = r.get("positions") or {}, r.get("principal")
    if not pos or not p:
        return ""
    lignes = []
    d = float(r.get("duree") or 0)
    for t in [0.0] + [float(s) for s in range(1, int(d) + 1)]:
        b = B3.position(pos, min(t, d), p)
        if b:
            lignes.append(f"  at +{t:g} s: centre ({b[0] * L:.0f}, {b[1] * H:.0f}) px, box {b[2] * L:.0f},{b[3] * H:.0f} to "
                          f"{b[4] * L:.0f},{b[5] * H:.0f}")
    return f"  Main subject \"{p}\" in the shot:\n" + "\n".join(lignes) if lignes else ""


# ------------------------------------------------------------------ ce que l'écriture reçoit
def consigne_ressources(lib, moteur="hyperframes", taille=(1920, 1080)):
    """Le paragraphe ajouté à la consigne d'écriture : blocs (code à adapter), dessins (IMG.id), plans vidéo (===VIDEOS===)."""
    morceaux = []
    res = lib.get("ressources") or {}
    imgs = res.get("images") or {}
    if imgs:
        acces = "A.IMG.<id>" if moteur == "remotion" else "IMG.<id>"
        balise = "<Img src={A.IMG.id} />" if moteur == "remotion" else "$('img', {...}).src = IMG.id (or an <img> in HTML)"
        morceaux.append(
            "ILLUSTRATIONS ALREADY DRAWN FOR YOU (transparent PNG, use them instead of drawing these objects in SVG; give each a "
            f"width in u and keep its proportions; animate them like any element). Access: {acces}, e.g. {balise}.\n" +
            "\n".join(f"- {k}: {v['en']} ({v.get('largeur', '?')}×{v.get('hauteur', '?')} px)"
                      + (" — THE SET: full-frame picture behind everything" if v.get("decor") else "") for k, v in imgs.items()))
        # 1.4.187 (Philippe, 23/12 : « les animations font années 90 ») : ce qui sépare un film d'aujourd'hui d'un vieux dessin animé
        morceaux.append(
            "FINISH (the look of a film made today):\n"
            + ("- The set is the painted picture above, full-frame, covering the frame (object-fit: cover), with a slow camera move "
               "(scale 1.0 to 1.08 and a small pan). Never draw sky, sun, ground, trees or buildings again in SVG or CSS over it.\n"
               if any(v.get("decor") for v in imgs.values()) else
               "- Do not build a place out of flat SVG or CSS shapes (sun, trees, houses, runway stripes): prefer a rich gradient or "
               "textured background with depth and light.\n")
            + "- An object stands IN the set: a soft blurred contact shadow on the ground that follows it, the same light direction, a "
              "size that fits the perspective.\n"
              "- Motion has weight: anticipation, overshoot, follow-through, motion blur on fast moves, slightly different timing for "
              "each element; never a constant linear slide, never everything at once.\n"
              "- A flat picture (a head, an airplane seen from the side) never turns edge-on: at most 25° around its vertical axis, "
              "with a small swing or a nod instead of a full turn, unless the user explicitly asks for a full turn.\n"
              "- Finish with a light colour grade, a subtle vignette and fine grain over the whole frame.")
        noms = [v["nom_biblio"] for v in imgs.values() if v.get("nom_biblio")]
        if noms:                                  # 1.4.108 : « Pilote Maxime » devenait un titre ajouté en fin de film
            morceaux.append("NAMES FROM MY LIBRARY (" + ", ".join(noms) + ") in the description say which character or object "
                            "plays a role; never write these names on screen and never add a scene for them unless the "
                            "description explicitly asks to show the name.")
    vids = {k: v for k, v in (res.get("videos") or {}).items() if v.get("role") != "plan"}
    plans3d = {k: v for k, v in (res.get("videos") or {}).items() if v.get("role") == "plan"}
    if plans3d:
        from . import jonction as J
        L, H = taille
        morceaux.append(
            "FULL-FRAME GUIDED 3D SHOTS ALREADY FILMED (a video AI rendered them from a 3D draft; they fill the whole frame and "
            "lie UNDER your elements). Place each one in the ===VIDEOS=== section with a line \"id start_seconds duration_seconds\" "
            "(no position: full frame). While a shot plays: draw NO opaque full-frame background or scenery (it would hide the "
            "shot); you may draw labels, arrows or titles over it. NEVER put the shot in a frame, card, window or picture, and never "
            "shrink it: it is the scene itself. Make the cut seamless: just before the shot starts, your drawn "
            "version of the subject must be at the same place and size as the subject in the shot's first frame (positions "
            "below); a short white flash or a quick zoom at the cut is welcome.\n" +
            "\n".join(f"- {k}: {v.get('en', '')} ({v['duree']:g} s)\n" + (J.texte(k, v, taille) if v.get("jonction") else _positions_texte(v, L, H))
                      for k, v in plans3d.items()))
    if vids:
        morceaux.append(
            "REALISTIC VIDEO EFFECTS ALREADY FILMED (black background; PhilCut lays them over your animation in screen mode, the "
            "black disappears). Do not draw these effects yourself: place each one with an extra section ===VIDEOS===, one line "
            "per use: \"id start_seconds duration_seconds center_x center_y width\" in pixels of the frame (e.g. \"boom 5.3 1.5 "
            "540 900 900\"). An effect may be used several times.\n" +
            "\n".join(f"- {k}: {v['en']} ({v['duree']:g} s)" for k, v in vids.items()))
    blocs = res.get("blocs") or {}
    if blocs and moteur != "remotion":
        morceaux.append(
            "PROVEN HIGH-QUALITY BUILDING BLOCKS from the HyperFrames registry (Apache-2.0). Reuse their technique, CSS and "
            "timing (adapt them into your single composition: your elements in #scenes, every tween on `tl` at absolute times, "
            "colours from C, sizes in u; drop their demo card, titles and sample texts):\n" +
            "\n\n".join(f"--- {k} ---\n{v[:MAX_SOURCE_BLOC]}" for k, v in blocs.items()))
    pixel = res.get("pixel") or {}
    if pixel and moteur != "remotion":
        morceaux.append(
            "PIXEL ART EFFECTS (pixelfx, MIT), already loaded as the global PFX. Each one is a crisp pixel-art animation drawn by "
            "code at the exact frame: PFX.effect(id, {x, y (frame pixels where the effect's ORIGIN goes — for fires, explosions "
            "and critters on the ground it is the ground point under it), scale (size of one art pixel in frame pixels: 3 to 8; "
            "the effect's size below × scale), start (seconds), duration (loops play until the end unless given; one-shots last "
            "their own duration), flip (true faces left), seed, palette: [hex colours dark to light] to recolour}). Call it once "
            "at build time; no tween needed. It sits above #scenes content (z 2) and can be used several times.\n" +
            "\n".join(f"- {k}: {v.get('desc', '')} Size {v.get('taille')} px, origin {v.get('origine')}, "
                      f"{'loop' if v.get('boucle') else 'one-shot'} {v.get('duree', 1):g} s." for k, v in pixel.items()))
    plans = res.get("plans") or {}
    if plans:
        morceaux.append(
            "PROVEN SHOT RECIPES from Video ShotCraft (Apache-2.0, cards written in Chinese): reuse their intention, timing, "
            "easing values, camera logic and the pitfalls they list, translated into your own code"
            + (" (their demo code imports helpers you do not have: rewrite what you need with the allowed imports only)"
               if moteur == "remotion" else " (their demos are React; rebuild the technique with CSS 3D, SVG and tl)")
            + ". Replace their placeholder product, texts and brand with the user's content:\n" +
            "\n\n".join(f"--- {k} ---\n{v[:MAX_SOURCE_BLOC]}" for k, v in plans.items()))
    return ("\n\n" + "\n\n".join(morceaux)) if morceaux else ""


def lire_videos(texte, connues, D=None, plein_cadre=()):
    """Lignes « id début durée cx cy largeur » → [{id, debut, duree, cx, cy, largeur}] (ids connus seulement)."""
    out = []
    for ligne in (texte or "").splitlines():
        p = ligne.replace(",", " ").split()
        if len(p) < 3 or p[0] not in connues:
            continue
        try:
            v = [float(x) for x in p[1:6]]
        except ValueError:
            continue
        debut, duree = max(0.0, v[0]), max(0.2, v[1])
        if D:
            debut = min(debut, max(0.0, D - 0.2))
            duree = min(duree, D - debut)
        if p[0] in plein_cadre:                    # 1.4.88 : plan 3D guidé : plein cadre, sous l'animation
            out.append({"id": p[0], "debut": round(debut, 3), "duree": round(duree, 3), "role": "plan"})
            continue
        out.append({"id": p[0], "debut": round(debut, 3), "duree": round(duree, 3),
                    "cx": v[2] if len(v) > 2 else None, "cy": v[3] if len(v) > 3 else None,
                    "largeur": v[4] if len(v) > 4 else None})
    return out[:12]
