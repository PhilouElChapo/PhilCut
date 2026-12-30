"""1.4.210 (Philippe, 26/12 : « ce que l'on obtient, je dois le voir, le valider ou l'améliorer, et on envoie ça dans WearAct ; penser aux
chaussures, homme et femme ») : une tenue composée dans des listes.

Une composition ne contient que des identifiants des listes ci-dessous : {"pour": "f"|"h", "pieces": [{"piece", "coupe", "longueur",
"matiere", "couleur", "couleur2", "motif", "details": [...]}]}. Une phrase ou une photo peut remplir ces listes (lire) : une IA y répond
par des identifiants, tout le reste est écarté. C'est le dessin fait d'après les listes qui part chez WearAct, dont le modèle n'a pas de
filtre ; jamais la phrase ni la photo. valide() le vérifie, par l'empreinte du dessin."""
import hashlib
import os
import tempfile

from .langue import _

MAX_PIECES = 16                      # 1.4.227 : une par rubrique, bijoux et collants compris, et un peu de marge
MAX_DETAILS = 4
SANS_MOTIF = ("bijou", "lunettes")
PERSO = "perso"                      # une pièce à soi (photo, phrase), ou un modèle du catalogue que les listes ne savent pas dire
POUR = (("f", _("Femme"), "women's"), ("h", _("Homme"), "men's"))

# identifiant : (nom, anglais, famille, pour qui)
PIECES = {
    "pantalon": (_("Pantalon"), "trousers", "bas", "m"), "jean": (_("Jean"), "jeans", "bas", "m"),
    "jogging": (_("Pantalon de jogging"), "jogging trousers", "bas", "m"), "bermuda": (_("Bermuda"), "bermuda shorts", "bas", "m"),
    "jupe": (_("Jupe"), "skirt", "jupe", "f"), "robe": (_("Robe"), "dress", "robe", "f"),
    "combinaison": (_("Combinaison pantalon"), "full-length jumpsuit", "robe", "m"),
    "chemise": (_("Chemise"), "shirt", "haut", "m"), "chemisier": (_("Chemisier"), "blouse", "haut", "f"),
    "tshirt": (_("Tee-shirt"), "t-shirt", "haut", "m"), "polo": (_("Polo"), "polo shirt", "haut", "m"),
    "pull": (_("Pull"), "sweater", "haut", "m"), "cardigan": (_("Cardigan"), "cardigan", "haut", "m"),
    "sweat": (_("Sweat"), "sweatshirt", "haut", "m"), "gilet": (_("Gilet de costume"), "waistcoat worn over a shirt", "haut", "m"),
    "veste": (_("Veste"), "jacket", "veste", "m"), "blazer": (_("Blazer"), "tailored blazer", "veste", "m"),
    "blouson": (_("Blouson"), "short zipped jacket", "veste", "m"), "manteau": (_("Manteau"), "coat", "veste", "m"),
    "trench": (_("Trench"), "trench coat", "veste", "m"), "doudoune": (_("Doudoune"), "quilted puffer jacket", "veste", "m"),
    "parka": (_("Parka"), "parka", "veste", "m"),
    "baskets": (_("Baskets"), "sneakers", "chaussures", "m"), "mocassins": (_("Mocassins"), "loafers", "chaussures", "m"),
    "derbies": (_("Derbies"), "derby shoes", "chaussures", "m"), "richelieus": (_("Richelieus"), "oxford shoes", "chaussures", "m"),
    "bottines": (_("Bottines"), "ankle boots", "chaussures", "m"), "bottes": (_("Bottes"), "knee-high boots", "chaussures", "m"),
    "santiags": (_("Santiags"), "cowboy boots", "chaussures", "m"), "sandales": (_("Sandales"), "sandals", "chaussures", "m"),
    "escarpins": (_("Escarpins"), "pumps", "chaussures", "f"), "ballerines": (_("Ballerines"), "ballet flats", "chaussures", "f"),
    "chapeau": (_("Chapeau"), "felt hat", "accessoire", "m"), "casquette": (_("Casquette"), "cap", "accessoire", "m"),
    "bonnet": (_("Bonnet"), "knitted beanie", "accessoire", "m"), "echarpe": (_("Echarpe"), "scarf", "accessoire", "m"),
    "cravate": (_("Cravate"), "necktie", "accessoire", "m"), "gants": (_("Gants"), "pair of gloves", "accessoire", "m"), "ceinture": (_("Ceinture"), "belt", "accessoire", "m"),
    "collants": (_("Collants"), "tights covering the legs and feet", "collants", "f"), "bas_autofixants": (_("Bas"), "thigh-high stockings", "collants", "f"),
    "mi_bas": (_("Mi-bas"), "knee-high socks", "collants", "m"), "chaussettes": (_("Chaussettes"), "ankle socks", "collants", "m"),
    "lunettes_soleil": (_("Lunettes de soleil"), "sunglasses", "lunettes", "m"), "lunettes_vue": (_("Lunettes de vue"), "eyeglasses", "lunettes", "m"),
    # 1.4.223 (Philippe, 28/12 : « on a oublié bijou »)
    "bague": (_("Bague"), "ring", "bijou", "m"), "boucles_pendantes": (_("Boucles d'oreilles pendantes"), "long drop earrings", "bijou", "m"),
    "boucles_puces": (_("Boucles d'oreilles puces"), "stud earrings", "bijou", "m"), "creoles": (_("Créoles"), "hoop earrings", "bijou", "m"),
    "bracelet": (_("Bracelet"), "chain bracelet", "bijou", "m"), "jonc": (_("Jonc"), "bangle bracelet", "bijou", "m"),
    "broche": (_("Broche"), "brooch pinned on the chest", "bijou", "m"), "collier": (_("Collier"), "necklace", "bijou", "m"),
    "ras_de_cou": (_("Collier ras de cou"), "choker necklace", "bijou", "m"), "sautoir": (_("Sautoir"), "long necklace", "bijou", "m"),
    "pendentif": (_("Pendentif"), "pendant on a thin chain", "bijou", "m"), "montre": (_("Montre"), "wristwatch", "bijou", "m"),
}
FAMILLES = (("haut", _("Hauts")), ("bas", _("Pantalons")), ("jupe", _("Jupes")), ("robe", _("Robes et combinaisons")),
            ("veste", _("Vestes et manteaux")), ("collants", _("Collants et chaussettes")), ("chaussures", _("Chaussures")), ("accessoire", _("Accessoires")),
            ("bijou", _("Bijoux")), ("lunettes", _("Lunettes")))
# pour chaque choix : identifiant : (nom, anglais, familles)
COUPES = {
    "droite": (_("Droite"), "straight-cut", "bas jupe robe veste haut"), "ajustee": (_("Ajustée"), "fitted", "bas jupe robe veste haut"),
    "ample": (_("Ample"), "loose-fitting", "bas robe veste haut"), "evasee": (_("Evasée"), "flared", "bas jupe robe"),
    "crayon": (_("Crayon"), "pencil-cut", "jupe"), "plissee": (_("Plissée"), "pleated", "jupe robe"),
    "portefeuille": (_("Portefeuille"), "wrap-style", "jupe robe"), "plate": (_("Plates"), "flat", "chaussures"),
    "talon_bas": (_("Petits talons"), "low-heeled", "chaussures"), "talon_moyen": (_("Talons moyens"), "mid-heeled", "chaussures"),
    "talon_haut": (_("Talons hauts"), "high-heeled", "chaussures"),
}
LONGUEURS = {
    "courte": (_("Courte"), "short, ending just above the knee", "jupe robe"), "genou": (_("Au genou"), "knee-length", "jupe robe veste"),
    "mi_longue": (_("Mi-longue"), "midi-length", "jupe robe"), "longue": (_("Longue"), "full-length", "bas jupe robe veste"),
    "cheville": (_("A la cheville"), "ankle-length", "bas"), "taille": (_("A la taille"), "waist-length", "veste"),
    "hanches": (_("Aux hanches"), "hip-length", "veste"), "mi_cuisse": (_("A mi-cuisse"), "thigh-length", "veste"),
    "manches_courtes": (_("Manches courtes"), "short-sleeved", "haut"), "manches_longues": (_("Manches longues"), "long-sleeved", "haut"),
}
TISSUS = "bas jupe robe veste haut accessoire"
MATIERES = {
    "cachemire": (_("Cachemire"), "cashmere", TISSUS), "coton": (_("Coton"), "cotton", TISSUS),
    "cuir": (_("Cuir"), "smooth leather", TISSUS + " chaussures"), "cuir_verni": (_("Cuir verni"), "patent leather", "chaussures accessoire"),
    "daim": (_("Daim"), "suede", TISSUS + " chaussures"), "denim": (_("Toile de jean"), "denim", TISSUS),
    "flanelle": (_("Flanelle"), "flannel", TISSUS), "laine": (_("Laine"), "wool", TISSUS), "lin": (_("Lin"), "linen", TISSUS),
    "maille": (_("Grosse maille"), "chunky knit", TISSUS), "satin": (_("Satin"), "satin", TISSUS), "soie": (_("Soie"), "silk", TISSUS),
    "toile": (_("Toile"), "canvas", TISSUS + " chaussures"), "tweed": (_("Tweed"), "tweed", TISSUS),
    "velours": (_("Velours"), "velvet", TISSUS + " chaussures"), "velours_cotele": (_("Velours côtelé"), "corduroy", TISSUS),
    "opaque": (_("Opaque"), "opaque matte", "collants"), "voile": (_("Voile"), "sheer", "collants"), "resille": (_("Résille"), "fishnet", "collants"),
    "satine": (_("Satiné"), "satin-sheen", "collants"), "laine_fine": (_("Maille de laine"), "fine wool knit", "collants"),
    "ecaille": (_("Ecaille"), "tortoiseshell", "lunettes"), "monture_fine": (_("Fine monture en métal"), "thin metal frame", "lunettes"),
    "sans_monture": (_("Sans monture"), "rimless", "lunettes"), "monture_epaisse": (_("Monture épaisse"), "thick acetate frame", "lunettes"),
    "or": (_("Or"), "gold", "bijou"), "or_rose": (_("Or rose"), "rose gold", "bijou"), "argent_metal": (_("Argent"), "silver", "bijou"),
    "acier": (_("Acier"), "polished steel", "bijou"), "perles": (_("Perles"), "pearl", "bijou"), "diamants": (_("Diamants"), "diamond", "bijou"),
    "cristal": (_("Cristal"), "sparkling crystal", "bijou"), "bois": (_("Bois"), "wooden bead", "bijou"),
    "cuir_bijou": (_("Cuir tressé"), "braided leather", "bijou"),
}
# identifiant : (nom, anglais, couleur montrée)
COULEURS = {
    "anthracite": (_("Anthracite"), "charcoal grey", "#3a3d42"), "argent": (_("Argenté"), "silver", "#c0c4ca"),
    "beige": (_("Beige"), "beige", "#d9c7a6"), "blanc": (_("Blanc"), "white", "#ffffff"), "bleu_ciel": (_("Bleu ciel"), "sky blue", "#9cc7ea"),
    "bleu_jean": (_("Bleu jean"), "denim blue", "#4a6a8f"), "bleu_marine": (_("Bleu marine"), "navy blue", "#1c2744"),
    "bleu_roi": (_("Bleu roi"), "royal blue", "#2348b5"), "bordeaux": (_("Bordeaux"), "burgundy", "#6b1a2b"),
    "camel": (_("Camel"), "camel tan", "#a9825a"), "cognac": (_("Cognac"), "cognac brown", "#a9552b"), "dore": (_("Doré"), "gold", "#c9a227"),
    "ecru": (_("Ecru"), "off-white", "#f1ead9"), "gris": (_("Gris clair"), "light grey", "#b9bcc1"), "jaune": (_("Jaune"), "yellow", "#f2cf2c"),
    "kaki": (_("Kaki"), "khaki green", "#6d6f47"), "lilas": (_("Lilas"), "lilac", "#c3a9da"), "marron": (_("Marron"), "dark brown", "#54361f"),
    "moutarde": (_("Moutarde"), "mustard yellow", "#c9962c"), "noir": (_("Noir"), "black", "#141414"), "orange": (_("Orange"), "orange", "#e8761e"),
    "rose": (_("Rose"), "pink", "#e985ab"), "rose_poudre": (_("Rose poudré"), "dusty pink", "#dcb4ae"), "rouge": (_("Rouge"), "red", "#c3202c"),
    "turquoise": (_("Turquoise"), "turquoise", "#2fb5b0"), "vert": (_("Vert"), "green", "#3f9a50"),
    "vert_fonce": (_("Vert foncé"), "dark green", "#1f4a33"), "violet": (_("Violet"), "purple", "#6b3a90"),
}
MOTIFS = {
    "uni": (_("Uni"), ""), "carreaux": (_("Carreaux"), "checked pattern"), "chevrons": (_("Chevrons"), "herringbone pattern"),
    "ecossais": (_("Ecossais"), "tartan pattern"), "fleurs": (_("Fleurs"), "floral pattern"), "pied_de_poule": (_("Pied-de-poule"), "houndstooth pattern"),
    "pois": (_("Pois"), "polka dot pattern"), "prince_de_galles": (_("Prince de Galles"), "glen check pattern"),
    "rayures_fines": (_("Rayures fines"), "thin stripes"), "rayures_larges": (_("Rayures larges"), "wide stripes"),
}
DETAILS = {
    "col_montant": (_("Col montant"), "stand-up collar", "veste"), "col_roule": (_("Col roulé"), "turtleneck", "haut robe"),
    "col_rond": (_("Col rond"), "crew neck", "haut robe"), "col_v": (_("Col en V"), "V-neck", "haut robe"),
    "col_chemise": (_("Col chemise"), "classic shirt collar", "haut robe veste"), "revers": (_("Revers"), "notched lapels", "veste"),
    "double_boutonnage": (_("Double boutonnage"), "double-breasted front", "veste"), "capuche": (_("Capuche"), "hood", "haut veste"),
    "boutons": (_("Boutons devant"), "buttons down the front", "haut veste jupe robe"), "boutons_dores": (_("Boutons dorés"), "gold buttons", "haut veste jupe robe"),
    "fermeture": (_("Fermeture à glissière"), "metal front zip", "haut veste jupe robe"),
    "epaules_matelassees": (_("Epaules matelassées"), "diamond-quilted shoulder panels", "veste"),
    "matelasse": (_("Entièrement matelassé"), "quilted all over", "veste"), "poches_zippees": (_("Poches zippées"), "zipped side pockets", "veste"),
    "poches_plaquees": (_("Poches plaquées"), "patch pockets", "veste haut bas robe"), "poches_cavalieres": (_("Poches cavalières"), "curved western front pockets", "bas jupe"),
    "couture_genou": (_("Couture au genou"), "horizontal seam across each knee", "bas"), "pli": (_("Pli marqué"), "sharp front crease", "bas"),
    "taille_haute": (_("Taille haute"), "high waist", "bas jupe"), "passants": (_("Passants de ceinture"), "belt loops and a front button", "bas jupe"),
    "revers_bas": (_("Ourlet à revers"), "turned-up cuffs", "bas"), "ceinture_nouee": (_("Ceinture nouée"), "tied fabric belt", "veste robe jupe"),
    "surpiqures": (_("Surpiqûres visibles"), "visible topstitching", "bas jupe robe veste haut chaussures"),
    "franges": (_("Franges"), "fringes", "veste jupe accessoire"), "lacets": (_("Lacets"), "laces", "chaussures"),
    "boucle": (_("Boucle"), "metal buckle", "chaussures accessoire"), "bout_pointu": (_("Bout pointu"), "pointed toe", "chaussures"),
    "bout_rond": (_("Bout rond"), "round toe", "chaussures"), "semelle_epaisse": (_("Semelle épaisse"), "thick sole", "chaussures"),
    "semelle_blanche": (_("Semelle blanche"), "white sole", "chaussures"),
    "couture_arriere": (_("Couture à l'arrière"), "straight seam up the back of the leg", "collants"),
    "gants_longs": (_("Gants longs"), "long gloves up to the elbow", "accessoire"), "gants_mitaines": (_("Mitaines (doigts nus)"), "fingerless gloves", "accessoire"),
    "forme_aviateur": (_("Forme aviateur"), "aviator shape", "lunettes"), "forme_carree": (_("Forme carrée"), "square shape", "lunettes"),
    "forme_oeil_de_chat": (_("Forme œil-de-chat"), "cat-eye shape", "lunettes"), "forme_ovale": (_("Forme ovale"), "oval shape", "lunettes"),
    "lunettes_rondes": (_("Forme ronde"), "round shape", "lunettes"), "verres_miroir": (_("Verres miroir"), "mirrored lenses", "lunettes"),
    "sur_la_tete": (_("Posées sur la tête"), "worn on top of the head", "lunettes"),
    "forme_coeur": (_("Forme de cœur"), "heart shape", "bijou"), "forme_croix": (_("Forme de croix"), "cross shape", "bijou"),
    "forme_goutte": (_("Forme de goutte"), "teardrop shape", "bijou"), "forme_ronde": (_("Forme ronde"), "round shape", "bijou"),
    "gros_maillons": (_("Gros maillons"), "chunky links", "bijou"), "tres_fin": (_("Très fin"), "very thin and delicate", "bijou"),
    "grande_pierre": (_("Grande pierre de couleur"), "large coloured gemstone", "bijou"), "plusieurs": (_("Plusieurs superposés"), "several worn together", "bijou"),
    "bracelet_cuir": (_("Bracelet en cuir"), "leather strap", "bijou"),
}
CHOIX = {"coupe": COUPES, "longueur": LONGUEURS, "matiere": MATIERES}
LIMITES_WEARACT = {"haut": "top", "bas": "bottom garment", "jupe": "bottom garment", "robe": "whole outfit", "veste": "top", "chaussures": "shoes",
                   "accessoire": "accessory", "collants": "legwear", "bijou": "jewellery", "lunettes": "glasses"}


def _tri(d):
    from .tenues import _net
    return sorted(d, key=lambda k: _net(d[k][0]))


def pieces(pour, famille):
    """Les pièces de cette famille, pour elle ou pour lui, par ordre alphabétique : [(identifiant, nom)]."""
    return [(k, PIECES[k][0]) for k in _tri(PIECES) if PIECES[k][2] == famille and PIECES[k][3] in ("m", pour)]


def possibles(quoi, famille):
    """Les coupes, longueurs, matières ou détails qui ont un sens pour cette famille : [(identifiant, nom)]."""
    d = DETAILS if quoi == "details" else CHOIX[quoi]
    return [(k, d[k][0]) for k in _tri(d) if famille in d[k][2].split()]


def famille(p):
    return p["fam"] if p["piece"] == PERSO else PIECES[p["piece"]][2]


def _perso(p):
    """Les textes et la photo d'une pièce à soi, ou None si elle n'est pas lisible."""
    fam, nom_ = p.get("fam"), " ".join(str(p.get("nom") or "").split())[:60]
    if fam not in dict(FAMILLES) or not nom_:
        return None
    return dict({k: " ".join(str(p.get(k) or "").split())[:300] for k in ("fr", "en")}, fam=fam, nom=nom_, image=str(p.get("image") or ""),
                cat=str(p.get("cat") or "")[:60], entree=str(p.get("entree") or "")[:60])


def nettoyer(compo):
    """Seulement ce qui est dans les listes, et les pièces à soi ; le reste disparaît."""
    compo = compo if isinstance(compo, dict) else {}
    pour = compo.get("pour") if compo.get("pour") in ("f", "h") else "f"
    out = []
    for p in compo.get("pieces") if isinstance(compo.get("pieces"), list) else []:
        nom = p.get("piece") if isinstance(p, dict) else None
        a_soi = _perso(p) if nom == PERSO else None
        if a_soi is None and (not isinstance(nom, str) or nom not in PIECES or PIECES[nom][3] not in ("m", pour)):
            continue
        fam = a_soi["fam"] if a_soi else PIECES[nom][2]
        q = dict(a_soi or {}, piece=nom)
        if isinstance(p.get("modele"), str) and p["modele"] in MODELES:
            q["modele"] = p["modele"]                      # sa photo, tant que ses réglages n'ont pas changé
        for c in CHOIX:
            ok = [k for k, _n in possibles(c, fam)]
            q[c] = p.get(c) if p.get(c) in ok else ""
        q["couleur"] = p.get("couleur") if p.get("couleur") in list(COULEURS) else ""
        q["motif"] = p.get("motif") if p.get("motif") in list(MOTIFS) and fam not in SANS_MOTIF else "uni"
        q["couleur2"] = p.get("couleur2") if q["motif"] != "uni" and p.get("couleur2") in list(COULEURS) else ""
        ok = [k for k, _n in possibles("details", fam)]
        voulus = p.get("details") if isinstance(p.get("details"), list) else []
        q["details"] = [k for k in ok if k in voulus][:MAX_DETAILS]
        out.append(q)
    r = {"pour": pour, "pieces": out[:MAX_PIECES]}
    b = compo.get("base") if isinstance(compo.get("base"), dict) else {}
    if b.get("nom") and (b.get("fr") or b.get("en")):      # 1.4.232 : une tenue toute faite, complétée
        r["base"] = {"id": str(b.get("id") or "")[:80], "nom": " ".join(str(b["nom"]).split())[:60], "image": str(b.get("image") or ""),
                     **{k: " ".join(str(b.get(k) or "").split())[:1500] for k in ("fr", "en")}}
    if compo.get("finition") and finition(compo["finition"]):      # « à paillettes » : pour toute la tenue
        r["finition"] = compo["finition"]
    for k in ("texte", "texte_en"):                       # la description corrigée à la main ou améliorée par l'IA : elle part à la place des listes
        t = " ".join(str(compo.get(k) or "").split())[:2500]
        if t and (k == "texte" or "texte" in r):
            r[k] = t
    return r


def finition(ident):
    from . import catalogue_prompts as CP
    e = CP.entree(ident) if isinstance(ident, str) and ident else None
    return e if e and e["rubrique"] == "matiere" else None


# les rubriques de la vue d'ensemble (Philippe, 28/12 22h42 : « ça c'est super ») : celle où se range une pièce
_RANGS = {"gants": "gants", "jupe": "bas", "bijou": "accessoire", "chapeau": "chapeau", "casquette": "chapeau", "bonnet": "chapeau", "collier": "collier", "ras_de_cou": "collier",
          "sautoir": "collier", "pendentif": "pendentif", "boucles_pendantes": "boucles", "boucles_puces": "boucles", "creoles": "boucles",
          "bracelet": "bracelet", "jonc": "bracelet", "bague": "bague"}


def rang(p):
    if p["piece"] == PERSO:
        from . import catalogue_prompts as CP
        from .vignettes_tenue import _base
        e = CP.entree(p["cat"]) if p["cat"] else None
        return e["rubrique"] if e else _RANGS.get(_base(p)) or _RANGS.get(p["fam"], p["fam"])
    return _RANGS.get(p["piece"]) or _RANGS.get(PIECES[p["piece"]][2], PIECES[p["piece"]][2])


# 1.4.232 (Philippe, 30/12 : « pour les tenues toutes faites, je ne peux pas ajouter un bracelet ou des bottes sans la refaire ; ceux que je
# compose passent avant ceux de la tenue ») : ce que chaque rubrique remplace dans la tenue de départ
REMPLACE = {"haut": "top", "bas": "trousers or skirt", "robe": "dress", "veste": "jacket or coat", "chaussures": "shoes", "collants": "legwear",
            "chapeau": "headwear", "collier": "necklace", "pendentif": "necklace", "boucles": "earrings", "bracelet": "bracelet", "bague": "ring",
            "gants": "gloves", "lunettes": "glasses"}


def depuis(t):
    """Une tenue toute faite, ou écrite, comme point de départ d'une composition."""
    t = t or {}
    if t.get("composition"):
        return t["composition"]
    en = t.get("en") or ""
    return nettoyer({"pour": "h" if " men's" in " " + en and "women's" not in en else "f", "pieces": [],
                     "base": {"id": t.get("id"), "nom": t.get("nom"), "fr": t.get("description"), "en": en, "image": t.get("image")}})


def vide(compo):
    return not (compo.get("pieces") or compo.get("base"))


def _base_en(c):
    """« The complete outfit "…", with these items in place of its own … » : tout est dit par l'affirmative."""
    b = c["base"]
    t = "The complete base outfit: " + (b["en"] or b["fr"]).rstrip(". ")
    if not c["pieces"]:
        return t
    noms = list(dict.fromkeys(REMPLACE[rang(p)] for p in c["pieces"] if rang(p) in REMPLACE))
    return (t + ". On this outfit, the following items are worn" + (f"; they take the place of its own {', '.join(noms)}" if noms else "") + ": "
            + "; ".join(_phrase_en(p, c["pour"]) for p in c["pieces"]))


def _phrase_en(p, pour):
    piece = (p["en"] or p["fr"] or p["nom"]) if p["piece"] == PERSO else PIECES[p["piece"]][1]
    avant = [COUPES[p["coupe"]][1] if p["coupe"] else "", COULEURS[p["couleur"]][1] if p["couleur"] else "",
             MATIERES[p["matiere"]][1] if p["matiere"] else ""]
    bijou = famille(p) == "bijou"
    if bijou and avant[1] and avant[2]:                    # un bijou : le métal d'abord, la couleur est celle de la pierre
        avant = [avant[2], "with " + avant[1] + " stones"]
        t = f"{avant[0]} {piece} {avant[1]}"
    else:
        t = " ".join(([] if famille(p) in SANS_MOTIF or p["piece"] == PERSO else [dict((k, e) for k, _l, e in POUR)[pour]]) + [x for x in avant if x] + [piece])
    suite = [LONGUEURS[p["longueur"]][1]] if p["longueur"] else []
    if p["motif"] != "uni":
        suite.append(MOTIFS[p["motif"]][1] + (f" in {COULEURS[p['couleur2']][1]}" if p["couleur2"] else ""))
    suite += [DETAILS[k][1] for k in p["details"]]
    return t + (", " + ", ".join(suite) if suite else "")


def anglais(compo):
    c = nettoyer(compo)
    if c.get("texte"):
        return c.get("texte_en") or c["texte"]
    f = finition(c.get("finition"))
    if c.get("base"):
        return _base_en(c) + (f"; {f['en']}" if f else "")
    return "; ".join([_phrase_en(p, c["pour"]) for p in c["pieces"]] + ([f["en"]] if f else []))


def nom_piece(p):
    return " ".join([p["nom"] if p["piece"] == PERSO else PIECES[p["piece"]][0]] + [d[p[k]][0].lower() for k, d in (("matiere", MATIERES), ("couleur", COULEURS)) if p.get(k)])


def nom(compo):
    c = nettoyer(compo)
    return ", ".join(([c["base"]["nom"]] if c.get("base") else []) + [nom_piece(p) for p in c["pieces"]])


def description(compo, listes=False):
    """Ce que dit la tenue ; `listes` : ce que disent les choix, même quand un texte a été écrit à la main."""
    c, out = nettoyer(compo), []
    if c.get("texte") and not listes:
        return c["texte"]
    for p in c["pieces"]:
        t = [p["fr"][0].upper() + p["fr"][1:]] if p["piece"] == PERSO and p["nom"].lower() in p["fr"].lower() else [nom_piece(p)] + ([p["fr"]] if p["piece"] == PERSO and p["fr"] and p["fr"].lower() != p["nom"].lower() else []) + [d[p[k]][0].lower() for k, d in (("coupe", COUPES), ("longueur", LONGUEURS)) if p[k]]
        if p["motif"] != "uni":
            t.append(MOTIFS[p["motif"]][0].lower() + (" " + COULEURS[p["couleur2"]][0].lower() if p["couleur2"] else ""))
        out.append(", ".join(t + [DETAILS[k][0].lower() for k in p["details"]]))
    f = finition(c.get("finition"))
    if c.get("base"):
        b = c["base"]["fr"] or c["base"]["nom"]
        out = [_("{t}, avec ces pièces à la place des siennes ou en plus : {p}", t=b.rstrip(". "), p=" ; ".join(out))] if out else [b]
    return " ; ".join(out + ([f["description_affichee"]] if f else []))


# ------------------------------------------------------------------ une phrase ou une photo remplit les listes
def _listes():
    def ligne(titre, d):
        return titre + " : " + ", ".join(f"{k} ({d[k][1] or 'plain'})" for k in d)
    return "\n".join([ligne("piece", PIECES), ligne("coupe", COUPES), ligne("longueur", LONGUEURS), ligne("matiere", MATIERES),
                      ligne("couleur et couleur2", COULEURS), ligne("motif", MOTIFS), ligne("details", DETAILS)])


CONSIGNE_LIRE = (
    "Tu décris des vêtements avec des listes fermées, pour un logiciel de montage. On te donne une phrase, une photo, ou les deux ; la photo "
    "montre un vêtement seul ou une personne habillée : regarde seulement les vêtements, chaussures et accessoires, et laisse la personne de "
    "côté (ni nom, ni visage, ni corps). Quand une composition actuelle est donnée, la phrase la corrige : garde tout le reste.\n"
    "Réponds {\"pour\": \"f\" ou \"h\", \"pieces\": [{\"piece\", \"coupe\", \"longueur\", \"matiere\", \"couleur\", \"couleur2\", \"motif\", "
    "\"details\": []}], \"hors_listes\": [\"...\"]}. Utilise uniquement les identifiants des listes ; \"\" quand rien ne convient. "
    "Prends le plus proche pour une couleur ou une matière. Mets dans hors_listes, en quelques mots, les vêtements et les traits "
    "importants que les listes ne savent pas dire. Seize pièces au plus, bijoux compris, quatre détails par pièce, les plus visibles.\n\nLISTES\n")


def lire(params, texte="", image="", actuelle=None):
    """(composition, [ce que les listes ne savent pas dire]) d'après une phrase et / ou une photo. La phrase et la photo s'arrêtent ici."""
    import json
    from . import ia
    t = []
    if actuelle and nettoyer(actuelle).get("base"):
        t.append("Tenue de départ, gardée telle quelle (ne la remets pas dans les pièces) : " + nettoyer(actuelle)["base"]["fr"])
    if actuelle and actuelle.get("pieces"):
        t.append("Composition actuelle : " + json.dumps(nettoyer(actuelle), ensure_ascii=False))
    t.append("Phrase : " + (" ".join((texte or "").split())[:600] or "(aucune : décris les vêtements de la photo)"))
    r = ia.demander(params, CONSIGNE_LIRE + _listes(), "\n".join(t), [image] if image else None, json_attendu=True, max_jetons=2500)
    r = r if isinstance(r, dict) else {}
    r.pop("base", None)
    if actuelle and nettoyer(actuelle).get("base"):
        r["base"] = nettoyer(actuelle)["base"]
    hors = r.get("hors_listes") if isinstance(r.get("hors_listes"), list) else []
    if actuelle:                                           # l'IA répond par les listes : mes pièces à moi restent
        r["pieces"] = (r["pieces"] if isinstance(r.get("pieces"), list) else []) + [p for p in nettoyer(actuelle)["pieces"] if p["piece"] == PERSO]
    return nettoyer(r), [str(x)[:60] for x in hors if x][:6]


# ------------------------------------------------------------------ le dessin, et la tenue validée
CONSIGNE_DESSIN = ("Fashion product photograph, plain light grey background, front view, even studio light, photorealistic, crisp fabric "
                   "texture. The picture shows only these clothes, each one entirely visible, arranged as worn on an invisible mannequin: ")


# 1.4.227 (Philippe, 28/12 22h45 : « les bracelets et bagues n'y sont pas, car on n'a pas les mains ») : un mannequin invisible n'a ni doigts, ni
# poignets, ni oreilles : ces pièces sont posées à côté, en grand.
BIJOUX_VISIBLES = (". Layout: the clothes on the invisible mannequin fill the left two thirds of the picture; the right third is a neat column of large "
                   "close-up product shots, one for each small item: every necklace, pendant, pair of earrings, bracelet, ring, watch, pair of gloves and pair of glasses "
                   "named above, each shown complete, enlarged, sharp, resting on the same light grey background. Every item named above appears once")
SI_BIJOUX = ". When jewellery, a watch, gloves or glasses are named above" + BIJOUX_VISIBLES[1:].replace(" Layout:", ", use this layout:", 1)


def traduire(compo):
    """Les pièces à soi écrites en français reçoivent leur texte anglais, une fois."""
    from . import sequence_ia as Q
    c = nettoyer(compo)
    for p in c["pieces"]:
        if p["piece"] == PERSO and not p["en"]:
            p["en"] = " ".join((Q._anglais(p["fr"] or p["nom"], True) or "").split())[:300]
    if c.get("base") and not c["base"]["en"]:
        c["base"]["en"] = " ".join((Q._anglais(c["base"]["fr"], True) or "").split())[:1500]
    if c.get("texte") and not c.get("texte_en"):
        c["texte_en"] = " ".join((Q._anglais(c["texte"], True) or "").split())[:2500]
    return c


def a_traduire(c):
    return not c.get("texte_en") if c.get("texte") else any(p["piece"] == PERSO and not p["en"] for p in c["pieces"]) or \
        bool(c.get("base") and not c["base"]["en"])


def dessiner(params, compo):
    """Le dessin de la composition par Gemini : chemin d'un PNG. Le texte des listes part, et les photos des pièces à soi."""
    from . import ia
    en = anglais(compo)
    if not en:
        raise ValueError(_("Ajoutez au moins une pièce."))
    bijoux = any(famille(p) in SANS_MOTIF or p["piece"] == "gants" for p in nettoyer(compo)["pieces"])
    texte = CONSIGNE_DESSIN + en + (SI_BIJOUX if nettoyer(compo).get("texte") else BIJOUX_VISIBLES if bijoux else "")
    photos = [p for p in nettoyer(compo)["pieces"] if p.get("image") and os.path.isfile(p["image"])][:7]
    base = nettoyer(compo).get("base") or {}
    base = base.get("image") if base.get("image") and os.path.isfile(base["image"]) else ""
    if photos or base:
        octets = ia.generer_image_refs(params, texte + ". The reference images show the exact items to use: only the item itself, same shape, materials "
                                       "and colours.", ([base] if base else []) + [p["image"] for p in photos], format_="1:1",
                                       legendes=(["THE BASE OUTFIT: its garments stay the same, apart from the items named as taking the place of its own"] if base else []) +
                                       ["the exact " + (p["en"] or p["nom"])[:120] for p in photos])
    else:
        octets = ia.generer_image(params, texte)
    f = os.path.join(tempfile.mkdtemp(prefix="philcut-tenue-"), "tenue.png")
    with open(f, "wb") as fh:
        fh.write(octets)
    return f


def empreinte(image):
    try:
        with open(image, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return ""


def en_tenue(compo, image, seulement=True):
    """La tenue validée, prête pour tous les moteurs."""
    from uuid import uuid4
    c = nettoyer(compo)
    return {"id": "essai:" + uuid4().hex[:8], "nom": nom(c)[:60], "description": description(c), "image": image, "vue": image,
            "en": "" if a_traduire(c) else anglais(c),
            "piece": bool(seulement), "source": "essai", "composition": c, "empreinte": empreinte(image)}


def _des_listes(p):
    """Une pièce des listes, ou un modèle livré dont le texte n'a pas été changé ; une pièce à soi passe par les services qui ont leur filtre."""
    if p["piece"] != PERSO:
        return True
    from . import catalogue_prompts as CP
    e = CP.entree(p["cat"]) if p["cat"] and not p["image"] else None
    return bool(e) and e["en"] == p["en"]


def valide(t):
    """Vrai si cette tenue vient bien des listes : composition entièrement connue, et le dessin fait pour elle."""
    c = t.get("composition")
    if not c or not t.get("image") or c.get("texte") or c.get("base") or not all(_des_listes(p) for p in nettoyer(c)["pieces"]):
        return False
    return nettoyer(c) == c and bool(c["pieces"]) and bool(t.get("empreinte")) and empreinte(t["image"]) == t["empreinte"]


def complete(compo):
    """Une tenue entière : une robe, ou un haut et un bas. Sinon, seules ces pièces changent : personne ne se retrouve à moitié habillé."""
    f = {famille(p) for p in nettoyer(compo)["pieces"]}
    return bool(nettoyer(compo).get("base")) or "robe" in f or ("haut" in f and bool(f & {"bas", "jupe"}))


def consigne_wearact(t):
    """Sur le modèle des exemples des auteurs : « Replace the person's top with the … in [image1], keeping … »."""
    c = nettoyer(t["composition"])
    fams = [famille(p) for p in c["pieces"]]
    garde = "the person's face, hairstyle, body, movements and the background unchanged"
    if "robe" in fams or (not t.get("piece") and complete(c)):
        return f"Replace the person's whole outfit with the outfit in [image1]: {anglais(c)}. Keep {garde}."
    remplace = []
    for f in fams:
        if LIMITES_WEARACT[f] not in remplace:
            remplace.append(LIMITES_WEARACT[f])
    return (f"Replace the person's {' and '.join(remplace)} with the ones in [image1]: {anglais(c)}. "
            + ("The new garment is worn over a plain top. " if "veste" in fams and "haut" not in fams else "")
            + f"Keep all the other clothes, {garde}.")


# ------------------------------------------------------------------ les modèles du catalogue, réglables (1.4.227)
# Philippe, 28/12 22h35 : « on n'a pas les images, ni la possibilité de modifier ou d'ajouter » : une photo du catalogue donne des réglages.
def _m(piece, **k):
    return dict(k, piece=piece)


MODELES = {
    "collier_perles": _m("collier", matiere="perles"), "collier_chaine_or": _m("collier", matiere="or", details=["tres_fin"]),
    "collier_chaine_argent": _m("collier", matiere="argent_metal", details=["tres_fin"]), "collier_ras_de_cou": _m("ras_de_cou", couleur="noir"),
    "collier_maillons": _m("collier", matiere="or", details=["gros_maillons"]), "collier_cristal": _m("collier", matiere="cristal"),
    "collier_cuir": _m("collier", matiere="cuir_bijou"), "collier_sautoir": _m("sautoir", matiere="or"),
    "pendentif_croix": _m("pendentif", matiere="argent_metal", details=["forme_croix"]), "pendentif_coeur": _m("pendentif", matiere="or", details=["forme_coeur", "tres_fin"]),
    "pendentif_medaille": _m("pendentif", matiere="or", details=["forme_ronde"]),
    "pendentif_goutte": _m("pendentif", matiere="argent_metal", couleur="bleu_roi", details=["forme_goutte", "tres_fin"]),
    "boucles_pendantes": _m("boucles_pendantes", matiere="argent_metal"), "boucles_emeraude": _m("boucles_pendantes", matiere="or", couleur="vert"),
    "boucles_creoles": _m("creoles", matiere="or"), "boucles_perles": _m("boucles_puces", matiere="perles"),
    "boucles_petites_creoles": _m("creoles", matiere="argent_metal", details=["tres_fin"]), "boucles_puces": _m("boucles_puces", matiere="diamants"),
    "bracelet_jonc": _m("jonc", matiere="or"), "bracelet_gourmette": _m("bracelet", matiere="argent_metal", details=["gros_maillons"]),
    "bracelet_cuir": _m("bracelet", matiere="cuir_bijou"), "bracelet_joncs": _m("jonc", matiere="or", details=["plusieurs"]),
    "bracelet_diamants": _m("bracelet", matiere="diamants", details=["tres_fin"]), "bracelet_perles": _m("bracelet", matiere="bois"),
    "bague_pierre": _m("bague", couleur="bleu_roi", matiere="or", details=["grande_pierre"]), "bague_solitaire": _m("bague", matiere="diamants"),
    "bague_multiples": _m("bague", matiere="or", details=["plusieurs", "tres_fin"]), "bague_alliance": _m("bague", matiere="or"),
    "montre": _m("montre", details=["bracelet_cuir"]),
    "lunettes_soleil": _m("lunettes_soleil", matiere="monture_fine", couleur="dore", details=["forme_aviateur"]),
    "lunettes_soleil_noires": _m("lunettes_soleil", matiere="monture_epaisse", couleur="noir"),
    "lunettes_soleil_chat": _m("lunettes_soleil", details=["forme_oeil_de_chat"]), "lunettes_soleil_ecaille": _m("lunettes_soleil", matiere="ecaille"),
    "lunettes_vue": _m("lunettes_vue", matiere="monture_fine"), "lunettes_vue_epaisses": _m("lunettes_vue", matiere="monture_epaisse", couleur="noir"),
    "lunettes_vue_rondes": _m("lunettes_vue", matiere="monture_fine", details=["lunettes_rondes"]), "lunettes_sans_monture": _m("lunettes_vue", matiere="sans_monture"),
    "pull_cachemire": _m("pull", matiere="cachemire", details=["col_rond"]), "sweat_capuche": _m("sweat", details=["capuche"]), "chemise_lin": _m("chemise", matiere="lin"),
    "polo": _m("polo", matiere="coton"), "gilet_costume": _m("gilet", details=["boutons"]), "tshirt": _m("tshirt", details=["col_rond"]),
    "col_roule": _m("pull", matiere="laine", details=["col_roule"]), "chemise_blanche": _m("chemise", matiere="coton", couleur="blanc", details=["col_chemise"]),
    "chino": _m("pantalon", matiere="coton", couleur="beige"), "jogging": _m("jogging"), "pantalon_cuir": _m("pantalon", matiere="cuir", couleur="noir", coupe="ajustee"),
    "jupe_crayon": _m("jupe", coupe="crayon", longueur="genou"), "minijupe": _m("jupe", coupe="evasee", longueur="courte"),
    "jupe_plissee": _m("jupe", coupe="plissee", longueur="mi_longue"), "short": _m("bermuda", matiere="toile"), "jean_slim": _m("jean", coupe="ajustee", matiere="denim"),
    "jean_droit": _m("jean", coupe="droite", couleur="bleu_jean"), "pantalon_costume": _m("pantalon", details=["pli"]), "combinaison": _m("combinaison"),
    "petite_robe_noire": _m("robe", coupe="droite", longueur="genou", couleur="noir"), "robe_longue": _m("robe", longueur="longue"),
    "robe_ete": _m("robe", motif="fleurs"), "robe_chemise": _m("robe", details=["col_chemise", "ceinture_nouee"]),
    "blazer": _m("blazer"), "blouson_aviateur": _m("blouson", matiere="cuir"), "parka": _m("parka", couleur="kaki", details=["capuche"]), "doudoune": _m("doudoune"),
    "trench": _m("trench", couleur="beige", details=["ceinture_nouee"]), "manteau_laine": _m("manteau", matiere="laine", couleur="camel", longueur="longue"),
    "manteau_cachemire": _m("manteau", matiere="cachemire", couleur="gris", longueur="longue"), "veste_jean": _m("veste", matiere="denim"),
    "bottines": _m("bottines", matiere="cuir"), "ballerines": _m("ballerines", coupe="plate"), "santiags": _m("santiags", matiere="cuir"),
    "derbies": _m("derbies", matiere="cuir", couleur="marron"), "sandales_talons": _m("sandales", coupe="talon_haut"), "escarpins_hauts": _m("escarpins", coupe="talon_haut"),
    "talons_bas": _m("escarpins", coupe="talon_bas"), "escarpins_moyens": _m("escarpins", coupe="talon_moyen"), "bottes_hautes": _m("bottes", matiere="cuir"),
    "mocassins": _m("mocassins", matiere="cuir"), "richelieus": _m("richelieus", matiere="cuir", couleur="noir"), "sandales": _m("sandales", matiere="cuir"),
    "baskets_blanches": _m("baskets", matiere="cuir", couleur="blanc"), "casquette": _m("casquette"), "bonnet": _m("bonnet", matiere="laine"),
    "borsalino": _m("chapeau"), "gants_cuir": _m("gants", matiere="cuir"), "ceinture": _m("ceinture", matiere="cuir"), "echarpe": _m("echarpe", matiere="laine"), "cravate": _m("cravate", matiere="soie"),
}
# la photo d'une pièce de base, quand aucun modèle n'a été choisi
PHOTOS = {"gants": "gants_cuir", "pantalon": "pantalon_costume", "jean": "jean_droit", "bermuda": "short", "jupe": "jupe_crayon", "robe": "petite_robe_noire", "chemise": "chemise_blanche",
          "chemisier": "chemisier_soie", "pull": "pull_cachemire", "sweat": "sweat_capuche", "gilet": "gilet_costume", "veste": "veste_jean", "blouson": "blouson_aviateur",
          "manteau": "manteau_laine", "baskets": "baskets_blanches", "bottes": "bottes_hautes", "escarpins": "escarpins_moyens", "chapeau": "borsalino",
          **{k: k for k in ("jogging", "combinaison", "tshirt", "polo", "blazer", "trench", "doudoune", "parka", "mocassins", "derbies", "richelieus", "bottines",
                            "santiags", "sandales", "ballerines", "casquette", "bonnet", "echarpe", "cravate", "ceinture")}}
RUBRIQUES = {"haut": ("haut",), "bas": ("bas",), "jupe": ("bas",), "robe": ("robe",), "veste": ("veste",), "chaussures": ("chaussures",), "collants": (),
             "accessoire": ("chapeau", "accessoire"), "bijou": ("collier", "pendentif", "boucles", "bracelet", "bague", "accessoire"), "lunettes": ("lunettes",)}


def regle(modele):
    """La pièce réglable que donne un modèle du catalogue, ou None."""
    r = nettoyer({"pour": "f", "pieces": [dict(MODELES[modele], modele=modele)]})["pieces"] if modele in MODELES else []
    r = r or (nettoyer({"pour": "h", "pieces": [dict(MODELES[modele], modele=modele)]})["pieces"] if modele in MODELES else [])
    return r[0] if r else None


def modeles(pour, fam):
    """Les modèles du catalogue de cette famille : [(nom, pièce)], réglables dans les listes, sinon gardés avec leur texte."""
    from . import catalogue_prompts as CP
    out = []
    for e in CP.entrees(RUBRIQUES[fam], pour) if RUBRIQUES[fam] else []:
        p = regle(e["id"])
        if p is None:
            jupe = "skirt" in e["en"]
            sienne = "jupe" if jupe else "bijou" if e["rubrique"] in RUBRIQUES["bijou"][:5] else next(
                k for k, r in RUBRIQUES.items() if e["rubrique"] in r)
            p = nettoyer({"pour": pour, "pieces": [{"piece": PERSO, "fam": sienne, "nom": e["nom_affiche"], "fr": e["description_affichee"], "en": e["en"],
                                                    "cat": e["id"]}]})["pieces"][0]
        if famille(p) == fam:
            out.append((e["nom_affiche"], p))
    return out
