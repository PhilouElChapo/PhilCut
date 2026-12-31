"""Catalogue des effets IA locaux (0.6) : prompts préprogrammés, modifiables et enregistrables par l'utilisateur.

Chaque effet : famille (image, video, logo, musique), moteur, phrase (prompt) et réglages. L'utilisateur peut changer la
phrase et la force d'un effet (ses changements sont gardés dans les préférences) ou en créer un à lui. Le catalogue
s'enrichit avec la veille (nouveaux effets publiés dans le catalogue en ligne, catalogue/effets_ia.json).
"""
import copy, json, os

from .langue import _

FAMILLES = {"image": _("Image du film retouchée"), "logo": _("Logo, intro, miniature"), "video": _("Effets tout faits sur le film"),
            "musique": _("Musique")}

# 1.4.208 : les effets sur le film rangés par thème (façon CapCut), chacun avec son aperçu animé (apercu_effets.py)
GROUPES = {"ambiance": _("Ambiance et météo"), "camera": _("Caméra et relief"), "objet": _("Objets transformés"),
           "personne": _("Personnes"), "retouche": _("Retouches"), "style": _("Styles dessinés"), "transition": _("Transitions")}
# effets d'avant la 1.4.208 : (thème, aperçu)
RANGES = {"v_anime": ("style", "dessin"), "g_anime": ("style", "dessin"), "g_3d": ("style", "argile"), "g_argile": ("style", "argile"),
          "g_crayon": ("style", "crayon"), "g_aquarelle": ("style", "aquarelle"), "g_cyberpunk": ("style", "neon"),
          "g_hiver": ("ambiance", "neige"), "g_libre": ("style", ""), "v_tenue": ("personne", "tenue"),
          "g_fond_glace": ("objet", "fonte"), "g_fond_chocolat": ("objet", "fonte"), "g_fond_cire": ("objet", "fonte"),
          "v_flou_fond": ("retouche", "flou_fond"), "v_photo3d": ("camera", "drone"), "v_relief_travelling": ("camera", "tour"),
          "v_relief_monte": ("camera", "drone"), "v_relief_recul": ("camera", "drone"), "v_relief_orbite": ("camera", "tour"),
          "v_relief_vertigo": ("camera", "drone"), "v_agrandir": ("retouche", ""), "v_ralenti": ("retouche", ""),
          "v_transition": ("transition", "fonte_plan"), "v_transition_fonte": ("transition", "fonte_plan"), "v_animer": ("camera", "tour")}
POUR_OBJETS = ("g_fond_glace", "g_fond_chocolat", "g_fond_cire")          # jamais sur une personne

# moteur : image (stable-diffusion.cpp), anime (ONNX ou OpenCV), profondeur, photo3d, upscale, interpolation, video (Wan), musique
EFFETS = [
    {"id": "cartoon_3d", "famille": "image", "moteur": "image", "nom": _("Personnage 3D façon film d'animation"),
     "prompt": "3d animated movie style, pixar style character, soft lighting, vibrant colors, highly detailed", "force": 0.55},
    {"id": "anime", "famille": "image", "moteur": "image", "nom": _("Anime japonais"),
     "prompt": "anime style, studio ghibli, cel shading, beautiful clouds, vivid colors", "force": 0.55},
    {"id": "bd", "famille": "image", "moteur": "image", "nom": _("Bande dessinée"),
     "prompt": "comic book style, bold ink outlines, halftone dots, flat colors", "force": 0.6},
    {"id": "aquarelle", "famille": "image", "moteur": "image", "nom": _("Aquarelle"),
     "prompt": "watercolor painting, soft washes, paper texture, delicate", "force": 0.55},
    {"id": "huile", "famille": "image", "moteur": "image", "nom": _("Peinture à l'huile"),
     "prompt": "oil painting, thick brush strokes, impressionist, rich colors", "force": 0.55},
    {"id": "croquis", "famille": "image", "moteur": "image", "nom": _("Croquis au crayon"),
     "prompt": "pencil sketch, graphite drawing, cross hatching, white paper", "force": 0.6},
    {"id": "cyberpunk", "famille": "image", "moteur": "image", "nom": _("Néon cyberpunk"),
     "prompt": "cyberpunk city style, neon lights, pink and cyan glow, night, cinematic", "force": 0.5},
    {"id": "jouet", "famille": "image", "moteur": "image", "nom": _("Figurine en plastique"),
     "prompt": "toy figurine, plastic action figure, miniature diorama, tilt shift", "force": 0.6},
    {"id": "poster", "famille": "image", "moteur": "image", "nom": _("Affiche vintage de voyage"),
     "prompt": "retro travel poster, flat vector illustration, limited palette, bold shapes", "force": 0.65},
    {"id": "logo_mascotte", "famille": "logo", "moteur": "image", "nom": _("Mascotte cartoon à partir de l'image"),
     "prompt": "cute cartoon mascot, sticker style, thick white outline, simple flat colors, centered, plain background", "force": 0.7,
     "action": "logo"},
    {"id": "logo_embleme", "famille": "logo", "moteur": "image", "nom": _("Emblème rond (sans image)"),
     "prompt": "minimalist round emblem logo, flat vector, two colors, centered, plain white background", "force": 1.0, "action": "logo",
     "sans_source": True},
    {"id": "miniature", "famille": "logo", "moteur": "image", "nom": _("Miniature YouTube éclatante"),
     "prompt": "youtube thumbnail style, dramatic lighting, high contrast, saturated colors, sharp details", "force": 0.35,
     "action": "miniature"},
    {"id": "fond_intro", "famille": "logo", "moteur": "image", "nom": _("Fond d'intro (à partir d'une phrase)"),
     "prompt": "abstract gradient background, soft light, bokeh, modern, clean", "force": 1.0, "sans_source": True, "action": "fond"},
    {"id": "v_anime", "famille": "video", "moteur": "anime", "nom": _("Dessin animé (vidéo)"), "prompt": "", "force": 1.0},
    # 1.4.82 (Philippe, 09/12 : « l'IA en envoyant l'image à Grok et l'effet, on refait comme CapCut ») : la partie en jaune
    # envoyée à Grok avec l'effet, refaite dans ce style (mouvements et visages gardés) ; prix affiché et demandé
    {"id": "g_anime", "famille": "video", "moteur": "grok_video", "nom": _("Grok : anime japonais (partie en jaune)"),
     "prompt": "Turn the whole video into a hand-drawn Japanese anime, cel shading, vivid colors", "force": 1.0},
    {"id": "g_3d", "famille": "video", "moteur": "grok_video", "nom": _("Grok : film d'animation 3D (partie en jaune)"),
     "prompt": "Turn the whole video into a 3D animated movie, soft lighting, stylized characters", "force": 1.0},
    {"id": "g_argile", "famille": "video", "moteur": "grok_video", "nom": _("Grok : pâte à modeler (partie en jaune)"),
     "prompt": "Turn the whole video into claymation, plasticine textures, stop-motion look", "force": 1.0},
    {"id": "g_crayon", "famille": "video", "moteur": "grok_video", "nom": _("Grok : dessin au crayon (partie en jaune)"),
     "prompt": "Turn the whole video into a pencil sketch drawing on white paper, graphite lines", "force": 1.0},
    {"id": "g_aquarelle", "famille": "video", "moteur": "grok_video", "nom": _("Grok : aquarelle (partie en jaune)"),
     "prompt": "Turn the whole video into a watercolor painting, soft washes, paper texture", "force": 1.0},
    {"id": "g_cyberpunk", "famille": "video", "moteur": "grok_video", "nom": _("Grok : néon cyberpunk (partie en jaune)"),
     "prompt": "Turn the whole video into a cyberpunk night scene with neon lights, pink and cyan glow", "force": 1.0},
    {"id": "g_hiver", "famille": "video", "moteur": "grok_video", "nom": _("Grok : sous la neige (partie en jaune)"),
     "prompt": "Make it a snowy winter day: snow falling, snow covering the ground and objects", "force": 1.0},
    {"id": "g_libre", "famille": "video", "moteur": "grok_video", "nom": _("Grok : mon effet, en une phrase (partie en jaune)"),
     "prompt": "", "force": 1.0},
    # 1.4.207 (Philippe, 26/12 : « WearAct dans les modèles tout faits ; melt, pareil, ce sera rigolo ») : la tenue d'une personne
    # (fenêtre à part), l'objet de l'image qui fond (Grok), et la fonte d'un plan dans l'autre (sur ce poste)
    {"id": "v_tenue", "famille": "video", "moteur": "tenue", "nom": _("Changer la tenue d'une personne…"), "prompt": "", "force": 1.0},
    {"id": "g_fond_glace", "famille": "video", "moteur": "grok_image", "nom": _("Grok : fondre comme une glace (à partir de l'image)"),
     "prompt": "The main object is made of ice cream and slowly melts under warm light: glossy drips run down its sides, it sags, softens "
               "and collapses into a smooth creamy puddle in the same colours. Locked camera, same background", "force": 5.0},
    {"id": "g_fond_chocolat", "famille": "video", "moteur": "grok_image", "nom": _("Grok : fondre comme du chocolat (à partir de l'image)"),
     "prompt": "The main object turns into glossy milk chocolate, then slowly melts: thick shiny chocolate flows down, the shape sags and "
               "collapses into a smooth chocolate puddle. Locked camera, same background", "force": 5.0},
    {"id": "g_fond_cire", "famille": "video", "moteur": "grok_image", "nom": _("Grok : fondre comme une bougie (à partir de l'image)"),
     "prompt": "The main object is made of candle wax in its own colours and slowly melts: translucent wax drips run down and set in "
               "layers, the shape leans and softens into a pool of wax. Locked camera, same background", "force": 5.0},
    {"id": "v_flou_fond", "famille": "video", "moteur": "profondeur", "nom": _("Flou d'arrière-plan (effet portrait)"), "prompt": "", "force": 12},
    {"id": "v_photo3d", "famille": "video", "moteur": "photo3d", "nom": _("Photo 3D à partir de l'image (3 s)"), "prompt": "", "force": 0.06},
    # 1.4.78 : relief 2,5D d'un geste (la profondeur fait bouger le proche plus que le lointain)
    {"id": "v_relief_travelling", "famille": "video", "moteur": "photo3d", "mouvement": "glisse", "nom": _("Relief 2,5D : travelling latéral (3 s)"), "prompt": "", "force": 0.06},
    {"id": "v_relief_monte", "famille": "video", "moteur": "photo3d", "mouvement": "monte", "nom": _("Relief 2,5D : la caméra monte (3 s)"), "prompt": "", "force": 0.06},
    {"id": "v_relief_recul", "famille": "video", "moteur": "photo3d", "mouvement": "recul", "nom": _("Relief 2,5D : la caméra recule (3 s)"), "prompt": "", "force": 0.06},
    {"id": "v_relief_orbite", "famille": "video", "moteur": "photo3d", "mouvement": "orbite", "nom": _("Relief 2,5D : petite orbite (3 s)"), "prompt": "", "force": 0.06},
    {"id": "v_relief_vertigo", "famille": "video", "moteur": "photo3d", "mouvement": "vertigo", "nom": _("Relief 2,5D : effet vertigo (3 s)"), "prompt": "", "force": 0.06},
    {"id": "v_agrandir", "famille": "video", "moteur": "upscale", "nom": _("Agrandir ×2 (netteté IA)"), "prompt": "", "force": 2},
    {"id": "v_ralenti", "famille": "video", "moteur": "interpolation", "nom": _("Ralenti fluide ×4"), "prompt": "", "force": 4},
    {"id": "v_transition", "famille": "video", "moteur": "transition3d", "nom": _("Transition 3D entre deux plans (raccord le plus proche)"),
     "prompt": "", "force": 1.2},
    {"id": "v_transition_fonte", "famille": "video", "moteur": "fonte", "nom": _("Transition fonte : un plan coule et découvre l'autre"),
     "prompt": "", "force": 1.6},
    {"id": "v_animer", "famille": "video", "moteur": "video", "nom": _("Animer l'image (Wan, expérimental)"), "retire": True,
     "prompt": "slow cinematic camera push in, gentle natural motion", "force": 2.5},
]
for _k, _n, _c in __import__("app.creatif", fromlist=["STYLES_MUSIQUE"]).STYLES_MUSIQUE:
    EFFETS.append({"id": "m_" + _k, "famille": "musique", "moteur": "musique", "nom": _n, "prompt": _c, "force": 1.0})


# 1.4.116 (Philippe, 13/12 20h21 : « dans le cadre ce n'est pas écrit dans ma langue ») : la phrase de chaque effet livré, dans
# la langue de PhilCut ; l'anglais d'origine (réglé à la main pour le moteur) part tel quel tant que la phrase n'est pas changée.
def phrases():
    """Evaluées à l'appel : la langue choisie au démarrage est déjà en place."""
    return {
        "3d animated movie style, pixar style character, soft lighting, vibrant colors, highly detailed":
            _("personnage façon film d'animation 3D, lumière douce, couleurs vives, très détaillé"),
        "anime style, studio ghibli, cel shading, beautiful clouds, vivid colors":
            _("style anime japonais, aplats de couleurs, beaux nuages, couleurs vives"),
        "comic book style, bold ink outlines, halftone dots, flat colors": _("style bande dessinée, contours épais à l'encre, trame de points, aplats de couleurs"),
        "watercolor painting, soft washes, paper texture, delicate": _("peinture à l'aquarelle, lavis doux, grain du papier, délicat"),
        "oil painting, thick brush strokes, impressionist, rich colors": _("peinture à l'huile, coups de pinceau épais, impressionniste, couleurs riches"),
        "pencil sketch, graphite drawing, cross hatching, white paper": _("croquis au crayon, mine de plomb, hachures croisées, papier blanc"),
        "cyberpunk city style, neon lights, pink and cyan glow, night, cinematic":
            _("ville cyberpunk, néons, lueurs rose et cyan, nuit, cinématographique"),
        "toy figurine, plastic action figure, miniature diorama, tilt shift":
            _("figurine jouet, personnage articulé en plastique, diorama miniature, effet maquette"),
        "retro travel poster, flat vector illustration, limited palette, bold shapes":
            _("affiche de voyage rétro, illustration vectorielle en aplats, peu de couleurs, formes franches"),
        "cute cartoon mascot, sticker style, thick white outline, simple flat colors, centered, plain background":
            _("mascotte cartoon mignonne, style autocollant, épais contour blanc, aplats simples, centrée, fond uni"),
        "minimalist round emblem logo, flat vector, two colors, centered, plain white background":
            _("emblème rond minimaliste, vectoriel en aplats, deux couleurs, centré, fond blanc uni"),
        "youtube thumbnail style, dramatic lighting, high contrast, saturated colors, sharp details":
            _("miniature YouTube, éclairage spectaculaire, fort contraste, couleurs saturées, détails nets"),
        "abstract gradient background, soft light, bokeh, modern, clean": _("fond abstrait en dégradé, lumière douce, flou lumineux, moderne, épuré"),
        "Turn the whole video into a hand-drawn Japanese anime, cel shading, vivid colors":
            _("Transforme toute la vidéo en anime japonais dessiné à la main, aplats de couleurs, couleurs vives"),
        "Turn the whole video into a 3D animated movie, soft lighting, stylized characters":
            _("Transforme toute la vidéo en film d'animation 3D, lumière douce, personnages stylisés"),
        "Turn the whole video into claymation, plasticine textures, stop-motion look":
            _("Transforme toute la vidéo en pâte à modeler, matières de plasticine, aspect image par image"),
        "Turn the whole video into a pencil sketch drawing on white paper, graphite lines":
            _("Transforme toute la vidéo en croquis au crayon sur papier blanc, traits de mine de plomb"),
        "Turn the whole video into a watercolor painting, soft washes, paper texture":
            _("Transforme toute la vidéo en aquarelle, lavis doux, grain du papier"),
        "Turn the whole video into a cyberpunk night scene with neon lights, pink and cyan glow":
            _("Transforme toute la vidéo en nuit cyberpunk avec néons, lueurs rose et cyan"),
        "Make it a snowy winter day: snow falling, snow covering the ground and objects":
            _("Fais-en un jour d'hiver enneigé : neige qui tombe, neige sur le sol et les objets"),
        "The main object is made of ice cream and slowly melts under warm light: glossy drips run down its sides, it sags, softens "
        "and collapses into a smooth creamy puddle in the same colours. Locked camera, same background":
            _("L'objet principal est en crème glacée et fond lentement sous une lumière chaude : des coulures brillantes, il s'affaisse, "
              "ramollit et finit en flaque crémeuse de la même couleur. Caméra fixe, même décor"),
        "The main object turns into glossy milk chocolate, then slowly melts: thick shiny chocolate flows down, the shape sags and "
        "collapses into a smooth chocolate puddle. Locked camera, same background":
            _("L'objet principal devient du chocolat au lait brillant, puis fond lentement : le chocolat épais coule, la forme "
              "s'affaisse et finit en flaque lisse. Caméra fixe, même décor"),
        "The main object is made of candle wax in its own colours and slowly melts: translucent wax drips run down and set in "
        "layers, the shape leans and softens into a pool of wax. Locked camera, same background":
            _("L'objet principal est en cire de bougie de sa couleur et fond lentement : des gouttes translucides coulent et figent en "
              "couches, la forme penche et finit en flaque de cire. Caméra fixe, même décor"),
        "slow cinematic camera push in, gentle natural motion": _("lente avancée de caméra cinématographique, mouvements doux et naturels"),
        "travel sketchbook illustration, loose ink lines, watercolor washes, paper texture, hand drawn":
            _("illustration de carnet de voyage, traits d'encre libres, lavis d'aquarelle, grain du papier, dessiné à la main"),
        "16-bit pixel art, retro video game scene, limited palette, crisp pixels":
            _("pixel art 16 bits, scène de jeu vidéo rétro, peu de couleurs, pixels nets"),
        "made of plastic toy bricks, brick built diorama, studio lighting, playful":
            _("fait de briques de jouet en plastique, diorama en briques, éclairage studio, ludique"),
        "layered paper cut art, papercraft, soft shadows, pastel colors, handmade":
            _("papier découpé en couches, maquette en papier, ombres douces, couleurs pastel, fait main"),
        "same scene covered in fresh snow, winter, soft falling snow, cold light":
            _("même scène sous la neige fraîche, hiver, flocons qui tombent doucement, lumière froide"),
        "same scene at golden hour sunset, dramatic orange and pink sky, warm rim light":
            _("même scène au coucher du soleil, ciel orange et rose spectaculaire, contre-jour chaud"),
        "same scene at night under a starry sky, milky way, moonlight, long exposure":
            _("même scène la nuit sous un ciel étoilé, Voie lactée, clair de lune, pose longue"),
        "futuristic version, sleek architecture, flying vehicles, clean sci-fi, cinematic":
            _("version futuriste, architecture épurée, véhicules volants, science-fiction propre, cinématographique"),
        "die-cut sticker, thick white border, flat colors, cute, centered, plain background":
            _("autocollant découpé, épais bord blanc, aplats de couleurs, mignon, centré, fond uni"),
        "vintage club badge logo, embroidered patch style, two colors, centered, plain background":
            _("logo badge de club rétro, style écusson brodé, deux couleurs, centré, fond uni"),
        "sunny surf rock, twangy reverb guitar, upbeat drums, summer road trip":
            _("surf rock ensoleillé, guitare à réverbération qui claque, batterie entraînante, virée d'été"),
        "suspenseful documentary underscore, pulsing low strings, ticking percussion, tension":
            _("musique de fond de documentaire à suspense, cordes graves pulsées, percussions comme une horloge, tension"),
        "8-bit chiptune, cheerful retro game music, square wave melody, fast arpeggios":
            _("chiptune 8 bits, musique joyeuse de jeu rétro, mélodie en ondes carrées, arpèges rapides"),
        "festive brass band, trumpets and tuba, joyful march, celebration":
            _("fanfare festive, trompettes et tuba, marche joyeuse, fête"),
    }


def phrase(e):
    """La phrase montrée : dans la langue de PhilCut quand l'effet est tel que livré, sinon ce que l'utilisateur a écrit."""
    from .catalogue_ligne import localise
    p = e.get("prompt", "")
    if e.get("modifie") and not e.get("prompt_livre"):
        return p
    return localise(e.get("phrase")) if isinstance(e.get("phrase"), dict) else (phrases().get(p) or p)


def tous(params=None):
    """Effets du catalogue, avec les changements de l'utilisateur et ses effets à lui (params « effets_ia_perso »)."""
    perso = (params or {}).get("effets_ia_perso") or {}
    out = []
    vus = set()
    for e in EFFETS + _en_ligne():
        if e["id"] in vus:
            continue
        vus.add(e["id"])
        x = copy.deepcopy(e)
        x.update({k: v for k, v in (perso.get(e["id"]) or {}).items() if k in ("prompt", "force", "nom")})
        x["modifie"] = e["id"] in perso
        x["prompt_livre"] = x.get("prompt") == e.get("prompt")          # la phrase d'origine, gardée telle quelle
        x["phrase_montree"] = phrase(x)
        if x["famille"] == "video":
            g, a = RANGES.get(x["id"], ("style", ""))
            x.setdefault("groupe", g)
            x.setdefault("apercu", a)
            if x["id"] in POUR_OBJETS:
                x["objet"] = True
        out.append(x)
    for k, v in perso.items():
        if k not in vus and v.get("famille"):
            x = dict(v, id=k, perso=True)
            out.append(x)
    return out


def enregistrer(params, effet, prompt, force, nom=None, nouveau=False):
    """Garde la phrase et la force (ou crée « mon effet »)."""
    perso = dict(params.get("effets_ia_perso") or {})
    if nouveau:
        i = 1
        while f"perso_{i}" in perso:
            i += 1
        cle = f"perso_{i}"
        perso[cle] = {"famille": effet["famille"], "moteur": effet["moteur"], "nom": nom or _("Mon effet {n}", n=i), "prompt": prompt,
                      "force": force, "action": effet.get("action"), "sans_source": effet.get("sans_source", False)}
    else:
        cle = effet["id"]
        perso[cle] = dict(perso.get(cle) or {}, prompt=prompt, force=force, **({"nom": nom} if nom else {}))
        if effet.get("perso"):
            perso[cle].update(famille=effet["famille"], moteur=effet["moteur"])
    params["effets_ia_perso"] = perso
    try:
        params.enregistrer()
    except AttributeError:
        pass
    return cle


def retablir(params, effet_id):
    perso = dict(params.get("effets_ia_perso") or {})
    perso.pop(effet_id, None)
    params["effets_ia_perso"] = perso


def vrais_exemples():
    """Des vrais résultats sont-ils livrés avec cette version (catalogue/apercus) ?"""
    from .catalogue_ligne import _livre
    d = _livre("apercus")
    return os.path.isdir(d) and any(n.endswith(".jpg") for n in os.listdir(d))


def nom_court(e):
    """Le nom sur la vignette : sans le moteur ni « (partie en jaune) », dits à côté."""
    import re
    n = e["nom"]
    if e["moteur"].startswith("grok"):
        n = re.sub(r"\s*\([^()]*\)$", "", re.sub(r"^Grok\s*:\s*", "", n))
    return n[:1].upper() + n[1:]


def prix(e, params=None, duree=None):
    """Le prix estimé en $ (0 : gratuit) ; duree : secondes du passage pour les effets qui refont la vidéo."""
    from . import generateurs_video as V
    if e["moteur"] == "grok_image":
        return V.prix(V.modele("grok-15", params), int(e.get("force") or 5), images=1)
    if e["moteur"] == "grok_video":
        return V.prix_retouche(duree or 5)
    if e["moteur"] == "tenue":
        from . import tenue_video as TV
        return min(TV.prix(k, duree or 5) for k in TV.MOTEURS)
    return 0.0


def _en_ligne():
    """Effets ajoutés par la veille : catalogue/effets_ia.json (copie à jour venue de GitHub, sinon celui livré)."""
    from .catalogue_ligne import charger, localise
    out = []
    for e in charger("effets_ia.json").get("effets", []) + charger("effets_tout_faits.json").get("effets", []):
        if isinstance(e, dict) and e.get("id") and e.get("famille") in FAMILLES and e.get("moteur"):
            out.append(dict(e, nom=localise(e.get("nom")) or e["id"], en_ligne=True))
    return out


def disponible(effet, params=None):
    """(True, "") si l'effet peut tourner sur ce poste, sinon (False, ce qu'il manque)."""
    from . import packs_ia as P
    m = effet["moteur"]
    if m in ("anime", "photo3d", "profondeur", "transition3d", "fonte"):
        return True, ""                                   # repli OpenCV / estimation sans modèle
    if m == "tenue":                                      # 1.4.207 : l'un des deux moteurs suffit
        from . import tenue_video as TV
        manques = [TV.manque(params or {}, k) for k in TV.MOTEURS]
        return (True, "") if not all(manques) else (False, _("Il faut un jeton Modal ou une clef fal.ai : Préférences › IA › Connecter une IA."))
    if m in ("grok_video", "grok_image"):                                 # 1.4.82 : par le cloud, la clef xAI suffit
        from . import generateurs_video as V
        return (True, "") if V.clef(params or {}, "xai") else (False, _("Il faut une clef xAI (Grok) : Préférences › IA › Connecter une IA."))
    genre = {"image": "image", "video": "video", "musique": "musique", "upscale": "upscale", "interpolation": "interpolation"}[m]
    if P.modele_actif(genre, params):
        return True, ""
    return False, _("Il faut le modèle « {g} » : Edition › Préférences › IA locale.", g=P.GENRES.get(genre, genre))
