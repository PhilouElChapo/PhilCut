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

MAX_PIECES = 10                      # 1.4.223 : les bijoux comptent aussi
MAX_DETAILS = 4
SANS_MOTIF = ("bijou", "lunettes")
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
    "cravate": (_("Cravate"), "necktie", "accessoire", "m"), "ceinture": (_("Ceinture"), "belt", "accessoire", "m"),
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
            ("veste", _("Vestes et manteaux")), ("chaussures", _("Chaussures")), ("accessoire", _("Accessoires")),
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
                   "accessoire": "accessory", "bijou": "jewellery", "lunettes": "glasses"}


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


def nettoyer(compo):
    """Seulement ce qui est dans les listes ; le reste disparaît."""
    compo = compo if isinstance(compo, dict) else {}
    pour = compo.get("pour") if compo.get("pour") in ("f", "h") else "f"
    out = []
    for p in compo.get("pieces") if isinstance(compo.get("pieces"), list) else []:
        nom = p.get("piece") if isinstance(p, dict) else None
        if not isinstance(nom, str) or nom not in PIECES or PIECES[nom][3] not in ("m", pour):
            continue
        fam = PIECES[nom][2]
        q = {"piece": nom}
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
    return {"pour": pour, "pieces": out[:MAX_PIECES]}


def _phrase_en(p, pour):
    piece = PIECES[p["piece"]][1]
    avant = [COUPES[p["coupe"]][1] if p["coupe"] else "", COULEURS[p["couleur"]][1] if p["couleur"] else "",
             MATIERES[p["matiere"]][1] if p["matiere"] else ""]
    bijou = PIECES[p["piece"]][2] == "bijou"
    if bijou and avant[1] and avant[2]:                    # un bijou : le métal d'abord, la couleur est celle de la pierre
        avant = [avant[2], "with " + avant[1] + " stones"]
        t = f"{avant[0]} {piece} {avant[1]}"
    else:
        t = " ".join(([] if PIECES[p["piece"]][2] in SANS_MOTIF else [dict((k, e) for k, _l, e in POUR)[pour]]) + [x for x in avant if x] + [piece])
    suite = [LONGUEURS[p["longueur"]][1]] if p["longueur"] else []
    if p["motif"] != "uni":
        suite.append(MOTIFS[p["motif"]][1] + (f" in {COULEURS[p['couleur2']][1]}" if p["couleur2"] else ""))
    suite += [DETAILS[k][1] for k in p["details"]]
    return t + (", " + ", ".join(suite) if suite else "")


def anglais(compo):
    c = nettoyer(compo)
    return "; ".join(_phrase_en(p, c["pour"]) for p in c["pieces"])


def nom_piece(p):
    return " ".join([PIECES[p["piece"]][0]] + [d[p[k]][0].lower() for k, d in (("matiere", MATIERES), ("couleur", COULEURS)) if p.get(k)])


def nom(compo):
    return ", ".join(nom_piece(p) for p in nettoyer(compo)["pieces"])


def description(compo):
    out = []
    for p in nettoyer(compo)["pieces"]:
        t = [nom_piece(p)] + [d[p[k]][0].lower() for k, d in (("coupe", COUPES), ("longueur", LONGUEURS)) if p[k]]
        if p["motif"] != "uni":
            t.append(MOTIFS[p["motif"]][0].lower() + (" " + COULEURS[p["couleur2"]][0].lower() if p["couleur2"] else ""))
        out.append(", ".join(t + [DETAILS[k][0].lower() for k in p["details"]]))
    return " ; ".join(out)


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
    "importants que les listes ne savent pas dire. Dix pièces au plus, bijoux compris, quatre détails par pièce, les plus visibles.\n\nLISTES\n")


def lire(params, texte="", image="", actuelle=None):
    """(composition, [ce que les listes ne savent pas dire]) d'après une phrase et / ou une photo. La phrase et la photo s'arrêtent ici."""
    import json
    from . import ia
    t = []
    if actuelle and actuelle.get("pieces"):
        t.append("Composition actuelle : " + json.dumps(nettoyer(actuelle), ensure_ascii=False))
    t.append("Phrase : " + (" ".join((texte or "").split())[:600] or "(aucune : décris les vêtements de la photo)"))
    r = ia.demander(params, CONSIGNE_LIRE + _listes(), "\n".join(t), [image] if image else None, json_attendu=True, max_jetons=2500)
    r = r if isinstance(r, dict) else {}
    hors = r.get("hors_listes") if isinstance(r.get("hors_listes"), list) else []
    return nettoyer(r), [str(x)[:60] for x in hors if x][:6]


# ------------------------------------------------------------------ le dessin, et la tenue validée
CONSIGNE_DESSIN = ("Fashion product photograph, plain light grey background, front view, even studio light, photorealistic, crisp fabric "
                   "texture. The picture shows only these clothes, each one entirely visible, arranged as worn on an invisible mannequin: ")


BIJOUX_VISIBLES = ". The jewellery and the glasses are worn at their natural place, sharp and clearly visible"


def dessiner(params, compo):
    """Le dessin de la composition par Gemini : chemin d'un PNG. Seul le texte des listes part."""
    from . import ia
    en = anglais(compo)
    if not en:
        raise ValueError(_("Ajoutez au moins une pièce."))
    bijoux = any(PIECES[p["piece"]][2] in SANS_MOTIF for p in nettoyer(compo)["pieces"])
    octets = ia.generer_image(params, CONSIGNE_DESSIN + en + (BIJOUX_VISIBLES if bijoux else ""))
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
    return {"id": "essai:" + uuid4().hex[:8], "nom": nom(c)[:60], "description": description(c), "en": anglais(c), "image": image, "vue": image,
            "piece": bool(seulement), "source": "essai", "composition": c, "empreinte": empreinte(image)}


def valide(t):
    """Vrai si cette tenue vient bien des listes : composition entièrement connue, et le dessin fait pour elle."""
    c = t.get("composition")
    if not c or not t.get("image"):
        return False
    return nettoyer(c) == c and bool(c["pieces"]) and bool(t.get("empreinte")) and empreinte(t["image"]) == t["empreinte"]


def complete(compo):
    """Une tenue entière : une robe, ou un haut et un bas. Sinon, seules ces pièces changent : personne ne se retrouve à moitié habillé."""
    f = {PIECES[p["piece"]][2] for p in nettoyer(compo)["pieces"]}
    return "robe" in f or ("haut" in f and bool(f & {"bas", "jupe"}))


def consigne_wearact(t):
    """Sur le modèle des exemples des auteurs : « Replace the person's top with the … in [image1], keeping … »."""
    c = nettoyer(t["composition"])
    fams = [PIECES[p["piece"]][2] for p in c["pieces"]]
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
