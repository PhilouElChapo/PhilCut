"""Guides pas à pas (0.9.52) : « Comment faire… » pour des cas concrets de montage.

Chaque guide a des étapes ; une étape peut avoir :
- « montrer » : ce que fait le bouton « Montrez-moi » — ouvrir un menu de la barre en surlignant la bonne ligne
  ({"menu": [...]}), ouvrir le menu du clic droit sur le plan sous la ligne rouge ({"clic_droit": [...]}), ou ouvrir
  un onglet du volet de droite et y chercher un mot ({"volet": "effets", "chercher": "..."}) ;
- « fait » : comment PhilCut voit que l'étape est faite (« plan_choisi », « partie_jaune », « fenetre:NomDeClasse »,
  « effet:id », « suivi ») ; sans cela, l'utilisateur coche lui-même « C'est fait ».
Un guide dit honnêtement ce qui manque encore (« etat » : ok, partiel, a_venir) et propose le détour le plus proche.
Les textes des menus sont ceux de PhilCut (traduits par _()) : le guide suit la langue choisie.
"""
import unicodedata

from .langue import _


def _norm(t):
    t = (t or "").replace("&", "").replace("…", "").replace("...", "").strip()
    return unicodedata.normalize("NFD", t).encode("ascii", "ignore").decode().lower()


def _version(v):
    try:
        return tuple(int(x) for x in str(v).split("."))
    except ValueError:
        return (0,)


def guides_catalogue():
    """Guides livrés par le catalogue en ligne (0.9.55), comme les Goodies : ajoutés ou corrigés sans nouvelle version.
    Textes par langue ; chemins de menus en français, traduits ici ; un guide qui demande une version plus récente de
    PhilCut est laissé de côté."""
    from . import catalogue_ligne as CL
    from .config import VERSION
    out = []
    for g in (CL.charger("guides.json").get("guides") or []):
        try:
            if _version(g.get("philcut_min", "0")) > _version(VERSION):
                continue
            etapes = []
            for e in g.get("etapes") or []:
                n = {"texte": CL.localise(e.get("texte"))}
                mo = e.get("montrer") or {}
                if mo.get("menu"):
                    n["montrer"] = {"menu": [_(x) for x in mo["menu"]]}
                elif mo.get("clic_droit"):
                    n["montrer"] = {"clic_droit": [_(x) for x in mo["clic_droit"]]}
                elif mo.get("volet"):
                    n["montrer"] = {"volet": mo["volet"], "chercher": CL.localise(mo.get("chercher", ""))}
                if e.get("fait"):
                    n["fait"] = e["fait"]
                etapes.append(n)
            if not g.get("id") or not etapes:
                continue
            out.append({"id": g["id"], "etat": g.get("etat", "ok") if g.get("etat") in ETATS else "ok",
                        "titre": CL.localise(g.get("titre")), "intro": CL.localise(g.get("intro")), "mots": g.get("mots", ""),
                        "etapes": etapes, "catalogue": True})
        except (TypeError, AttributeError, KeyError):
            continue                                       # un guide mal formé ne gêne pas les autres
    return out


def guides():
    """Les guides intégrés et ceux du catalogue (qui remplacent un guide de même id), par ordre alphabétique."""
    tous = {g["id"]: g for g in _guides_integres()}
    for g in guides_catalogue():
        tous[g["id"]] = g
    return sorted(tous.values(), key=lambda g: _norm(g["titre"]))


def _guides_integres():
    G = [
        {"id": "chantee_ma_voix", "etat": "ok",                                                           # 1.4.122
         "titre": _("Une chanson chantée avec ma vraie voix, sans m'enregistrer (Fabrique musique)"),
         "mots": "chanter chantee chanson ma voix vraie voix timbre bibliotheque seed-vc fabrique musique sans enregistrer "
                 "moi chanteur rechanter",
         "intro": _("Votre voix se range une fois dans la bibliothèque ; ensuite chaque chanson créée est rechantée avec votre "
                    "vrai timbre, toute seule, sur ce poste, gratuitement."),
         "etapes": [
             {"texte": _("Une seule fois : Fabrique IA › Ma bibliothèque de créations › « Nouveau… » › Voix : donnez un "
                         "enregistrement de vous (un plan où vous parlez ou chantez), cochez l'accord, gardez."),
              "montrer": {"menu": [_("Fabrique IA"), _("Ma bibliothèque de créations (personnages, lieux, voix, styles…)…")]}},
             {"texte": _("Fabrique IA › Musique › « Créer une musique par IA (Fabrique musique)… »."),
              "montrer": {"menu": [_("Fabrique IA"), _("Musique"), _("Créer une musique par IA (Fabrique musique)…")]},
              "fait": "fenetre:DialogueFabriqueMusique"},
             {"texte": _("Décochez « Sans paroles », puis dans « Puis rechantée avec », choisissez « Ma voix : … » (le choix reste)."),
              "montrer": {"liste": _("Puis rechantée avec")}},
             {"texte": _("Style, paroles, durée comme d'habitude, puis « Créer la musique » : le morceau est fait, puis le chant est "
                         "refait avec votre voix. « Écouter avec la voix du moteur » fait réentendre l'original."),
              "montrer": {"bouton": _("Créer la musique")}}]},
        {"id": "personnage_logo", "etat": "ok",                                                           # 1.4.127
         "titre": _("La tête d'une personne en logo cartoon, de profil, depuis une photo"),
         "mots": "tete visage logo cartoon profil droite gauche photo pilote mascotte detourer fond transparent warner annees 60 "
                 "personnage logo bibliotheque",
         "intro": _("Un seul passage : la tête entourée est redessinée dans un style, tournée du côté voulu, sur fond transparent "
                    "(environ 0,04 $), puis gardée dans la bibliothèque pour la vignette ou l'animation."),
         "etapes": [
             {"texte": _("Posez la photo dans la timeline ; clic droit sur le plan › « Retoucher l'image (effacer, ajouter, "
                         "lumière)… ».")},
             {"texte": _("Entourez le visage (pinceau ou lasso). Style : « Cartoon américain années 60 » (ou un autre) ; "
                         "précisions à côté si besoin (« casque de pilote, sourire »).")},
             {"texte": _("« Tête en logo : profil, fond transparent… » › « Tournée vers la droite » : la tête arrive comme un objet."),
              "montrer": {"bouton": _("Tête en logo : profil, fond transparent (environ {p} $)…", p="0,04")}},
             {"texte": _("Un résultat posé comme objet (tête, cartoon, logo) : choisissez-le, puis « Enregistrer ▾ » en bas › « L'objet "
                         "choisi dans ma bibliothèque… » (Logo, Objet, Personnage ou Image) ou « … sur le disque »."),
              "montrer": {"bouton": _("Enregistrer ▾")}},
             {"texte": _("« Garder dans ma bibliothèque (Logo)… » et donnez-lui un nom (ex. : Pilote Maxime, profil). Même chose pour "
                         "la deuxième personne.")}]},
        {"id": "vignette_chaine", "etat": "ok",                                                           # 1.4.127
         "titre": _("La vignette de ma chaîne avec mes propres images (têtes, avion, nom)"),
         "mots": "vignette chaine miniature youtube mes images logos tetes avion titre nom composer placer miroir retourner "
                 "16:9 1280 720",
         "intro": _("Quand la vignette n'est pas une image du film mais une composition de vos images (logos des personnes, un "
                    "objet, le nom), on la compose dans l'atelier de logo au format 1280 × 720."),
         "etapes": [
             {"texte": _("Fabrique IA › Logo, intro et vignette › « Vignette de la vidéo (miniature YouTube)… » › « Avec mes propres "
                         "images… » (ou l'atelier de logo, format « Vignette vidéo 1280 × 720 »)."),
              "montrer": {"bouton": _("Avec mes propres images…")}},
             {"texte": _("« + De ma bibliothèque… » pour chaque image (têtes en logo, avion) ; glissez-les à leur place, poignées "
                         "pour la taille. Une image du mauvais côté : « Retournée (miroir gauche-droite) ».")},
             {"texte": _("Le titre est déjà là : changez son texte, sa police (moderne), sa couleur et son contour à droite.")},
             {"texte": _("« Utiliser comme vignette de la vidéo » : jointe à l'export et à la publication YouTube. « Enregistrer et "
                         "animer… » en fait ensuite une animation (motion design)."),
              "montrer": {"bouton": _("Utiliser comme vignette de la vidéo")}}]},
        {"id": "reglages_image", "etat": "ok",                                                            # 1.4.129
         "titre": _("Régler une image : recadrer, taille, lumière, couleurs, texte, enregistrer en JPEG ou PDF"),
         "mots": "image photo recadrer rogner taille redimensionner tourner rotation redresser luminosite contraste ombres "
                 "saturation vibrance balance des blancs temperature nettete flou texte titre legende jpeg png webp pdf export",
         "intro": _("Les réglages de base d'une image fixe sont dans l'Atelier image, onglet « Réglages ». Rien ne change tant "
                    "que vous n'avez pas cliqué « Appliquer » ; le fichier d'origine n'est jamais modifié."),
         "etapes": [
             {"texte": _("Clic droit sur une photo de la timeline › « Retoucher l'image (effacer, ajouter, lumière)… », onglet "
                         "« Réglages »."),
              "montrer": {"onglet": _("Réglages")}},
             {"texte": _("Lumière et couleurs : glissez les curseurs (ou « Auto »), l'image change tout de suite ; avec une zone "
                         "peinte, seule la zone change. « Appliquer les réglages » en fait une étape."),
              "montrer": {"bouton": _("Appliquer les réglages")}},
             {"texte": _("Format et taille : un format dans la liste (ou la zone peinte) puis « Recadrer » ; une largeur puis "
                         "« Changer la taille » ; quarts de tour et « Redresser » pour un horizon penché."),
              "montrer": {"bouton": _("Recadrer")}},
             {"texte": _("Texte : écrivez-le, choisissez police et couleur, « Poser ce texte sur l'image » ; il se déplace comme "
                         "un objet."),
              "montrer": {"bouton": _("Poser ce texte sur l'image")}},
             {"texte": _("« Avant / après » compare ; « Garder cette image » la pose dans le film ; « Enregistrer sous (JPEG, PNG, "
                         "WebP, PDF)… » en fait une copie à part.")}]},
        {"id": "deformer_image", "etat": "ok",                                                            # 1.4.133
         "titre": _("Déformer une image : fluidité, marionnette, perspective"),
         "mots": "deformer fluidite liquify pousser gonfler pincer marionnette puppet epingles posture perspective point de fuite "
                 "redresser facade plan affiche mur",
         "intro": _("L'onglet « Déformer » de l'Atelier image : chaque déformation est une étape, « Revenir d'une étape » "
                    "l'annule."),
         "etapes": [
             {"texte": _("Clic droit sur une photo › « Retoucher l'image (effacer, ajouter, lumière)… », onglet « Déformer »."),
              "montrer": {"onglet": _("Déformer")}},
             {"texte": _("Fluidité : outil « Fluidité » à gauche, mode (pousser, gonfler, pincer, tourner) et force, puis glissez "
                         "dans l'image ; « Taille du pinceau » règle la zone.")},
             {"texte": _("Marionnette : outil « Epingles (marionnette) », épinglez ce qui ne doit pas bouger, glissez une autre "
                         "épingle ; « Appliquer la marionnette »."),
              "montrer": {"bouton": _("Appliquer la marionnette")}},
             {"texte": _("Perspective : outil « Plan (perspective) », quatre clics aux coins d'une surface plate ; « Redresser la "
                         "perspective », ou « Poser l'objet choisi dans ce plan » pour une affiche ou un logo sur un mur."),
              "montrer": {"bouton": _("Redresser la perspective")}}]},
        {"id": "selection_fine", "etat": "ok",                                                            # 1.4.133
         "titre": _("Choisir finement une zone : plume, cheveux, couleur, lumière"),
         "mots": "selection plume trace bezier contour cheveux fourrure affiner detourer couleur plage tolerance ombres lumieres "
                 "masque luminosite",
         "intro": _("L'onglet « Sélection » de l'Atelier image complète le pinceau, le lasso et le clic sur l'objet."),
         "etapes": [
             {"texte": _("Plume : outil « Plume », un clic par point le long du contour, un clic sur le premier point ferme."),
              "montrer": {"onglet": _("Sélection")}},
             {"texte": _("Cheveux : choisissez grossièrement la personne, puis « Affiner le contour (cheveux, fourrure, "
                         "feuillage) » ; « Détacher en objet » garde ce bord.")},
             {"texte": _("Par couleur : outil « Par couleur », un clic sur la couleur, « Tolérance » pour élargir. Par lumière : "
                         "« Hautes lumières », « Tons moyens » ou « Ombres », puis l'onglet « Réglages » pour les régler à part.")}]},
        {"id": "eclate_image", "etat": "ok",                                                              # 1.4.129
         "titre": _("L'éclaté d'une image : l'objet en couches qui s'écartent (image et vidéo)"),
         "mots": "eclate eclater vue eclatee pile d'images couches tranches hamburger montre engrenages exploser explosion separer ecarter objet blender "
                 "video photoshop",
         "intro": _("La façon conseillée : « Eclaté par Blender », d'après la photo ou une phrase ; l'IA invente les pièces, Blender les écarte en "
                    "images et en vidéo. Les autres façons restent. Gratuite, sur ce poste : l'objet est coupé en tranches droites qui s'écartent, en image et en "
                    "vidéo. Par l'IA cloud (payante) : une vraie vue éclatée, chaque élément redessiné en entier."),
         "etapes": [
             {"texte": _("Fabrique IA › « Animation (motion design) » › « Eclaté d'un objet par Blender… », ou, d'après une photo, Atelier image › « Objets » "
                         "› « Eclater cet objet… ». Ecrivez l'objet, choisissez « Détails », « Inventer les pièces », réglez, puis images et vidéo."),
              "montrer": {"bouton": _("Eclater cet objet…")}},
             {"texte": _("Clic droit sur la photo › « Retoucher l'image (effacer, ajouter, lumière)… ». Peignez l'objet (ou un clic "
                         "dessus) ; inutile si son fond est uni ou transparent.")},
             {"texte": _("Onglet « Objets » : nombre de « Couches », sens, puis « Découper en couches ». Réglez « Ecart » ; une "
                         "couche se déplace aussi à la main."),
              "montrer": {"bouton": _("Découper en couches")}},
             {"texte": _("« Vidéo de l'éclaté (les couches s'écartent)… » : la vidéo arrive dans les médias du projet. « Garder "
                         "cette image » garde l'image éclatée."),
              "montrer": {"bouton": _("Vidéo de l'éclaté (les couches s'écartent)…")}},
             {"texte": _("En vraie 3D : « Eclater en 3D (pièces par l'IA…) », choisissez la face qui ressemble à la photo ; "
                         "Blender rend l'éclaté (en pile ou en explosion). « Rendre réaliste d'après la photo » lui redonne la "
                         "matière ; « Vidéo de l'explosion 3D… » pour le mouvement."),
              "montrer": {"bouton": _("Vidéo de l'explosion 3D…")}},
             {"texte": _("Vraie vue éclatée (éléments entiers) : onglet « Effacer » › « Retouches toutes prêtes… » › « Vue "
                         "éclatée de l'objet… » › « Retoucher en cloud ». Pour un objet qui tourne dans l'espace : le brouillon "
                         "3D du motion design et ses pièces 3D.")}]},
        {"id": "spectre_son", "etat": "ok",                                                               # 1.4.129
         "titre": _("Nettoyer un son : sifflement, bourdonnement, bruit, réverbération (avec le spectre)"),
         "mots": "son audio spectre spectrogramme frequence sifflement bourdonnement ronflement bruit profil reverberation "
                 "echo piece limiteur compresseur attaque relachement multibande voix claire nettoyer audacity",
         "intro": _("L'Atelier son montre les fréquences du son et retire ce qui gêne ; tout se retire de la liste des "
                    "retouches, le fichier d'origine ne change pas."),
         "etapes": [
             {"texte": _("Clic droit sur un son › « Modifier le son (Atelier son)… » ; sur un plan vidéo : « Détacher le son et le "
                         "modifier (Atelier son)… ».")},
             {"texte": _("« Voir le spectre… » : un trait horizontal net est un sifflement ou un bourdonnement. Cliquez dessus (ou "
                         "sur une fréquence proposée), puis « Atténuer cette fréquence »."),
              "montrer": {"bouton": _("Voir le spectre…")}},
             {"texte": _("Groupe « Nettoyer » : bruit par IA pour une voix, bruit d'après un passage de bruit seul (choisissez "
                         "d'abord ce passage), réverbération réduite, bourdonnement électrique, limiteur. Un curseur « Force », "
                         "puis « Appliquer »."),
              "montrer": {"bouton": _("Appliquer")}},
             {"texte": _("« Ecouter le résultat » et « Ecouter l'original » pour comparer, puis « Garder ce son ».")}]},
        {"id": "vrai_logo", "etat": "ok",                                                                 # 1.4.123
         "titre": _("Un vrai logo : le dessin par l'IA, le nom en vraie police (lettres toujours nettes)"),
         "mots": "logo vrai nom police lettres nettes mascotte embleme badge dessin marque atelier de logo ia de ce poste gratuit",
         "intro": _("L'IA de ce poste dessine bien une marque mais écrit mal les lettres : PhilCut pose le nom en vraie police "
                    "sous le dessin, dans sa couleur."),
         "etapes": [
             {"texte": _("Fabrique IA › Logo, intro et vignette › « Image ou logo dessiné par l'IA de ce poste… » ; choisissez un "
                         "effet (mascotte, emblème, badge) et « Créer »."),
              "montrer": {"menu": [_("Fabrique IA"), _("Logo, intro et vignette"), _("Image ou logo dessiné par l'IA de ce poste…")]}},
             {"texte": _("« Finir dans l'atelier de logo (nom en vraie police)… » : écrivez le nom ; le dessin va en haut, le nom "
                         "dessous. Tout se déplace, se recolore et se change de police à la souris."),
              "montrer": {"bouton": _("Finir dans l'atelier de logo (nom en vraie police)…")}},
             {"texte": _("Dans l'atelier de logo, « Dessin par l'IA de ce poste (gratuit)… » refait seulement le dessin ; le nom ne "
                         "bouge pas. « Enregistrer » le garde dans Mes logos, proposé ensuite pour le logo animé et la vignette.")}]},
        {"id": "brouillon3d", "etat": "ok",                                                               # 1.4.88
         "titre": _("Un objet qui s'éclate, tourne ou une caméra qui traverse, dans une animation (brouillon 3D)"),
         "mots": "brouillon 3d blender eclate eclater demonter tourner rotation camera traverse survol kling grok seedance "
                 "animation libre motion design avion montre objet guide plan mannequin geste personnage fiche bibliotheque "
                 "directrice secretaire pilote raccord fondu",
         "intro": _("Dans l'animation libre, un moment difficile à dessiner (un avion qui s'éclate en pièces puis se remonte, une "
                    "montre qui se démonte, une caméra qui fait le tour) devient un « plan 3D guidé » : Blender fait un brouillon "
                    "gris gratuit qui fixe la caméra et les gestes, vous le regardez et le corrigez, puis votre modèle vidéo "
                    "(Kling, sinon Grok) le rend réel avec l'aspect de vos dessins. Le reste de l'animation (titres, dessins, "
                    "effets) se pose par-dessus."),
         "etapes": [
             {"texte": _("Fabrique IA › Animation (motion design) › « Motion design IA (look pro)… » : décrivez toute "
                         "l'animation en phrases, avec ses secondes. « Look pro » : laissez « Plan 3D guidé » coché."),
              "montrer": {"menu": [_("Fabrique IA"), _("Animation (motion design)"),
                                   _("Motion design IA (look pro) : décrivez-la, l'IA la construit…")]},
              "fait": "fenetre:DialogueMotionLibre"},
             {"texte": _("« Créer » : l'IA découpe l'animation et dit quel moment sera un plan 3D guidé, avec son prix. La "
                         "première fois, PhilCut propose de télécharger Blender (gratuit, environ 400 Mo).")},
             {"texte": _("Le brouillon gris s'affiche : regardez la caméra et les mouvements. Pour changer, écrivez-le en clair "
                         "(« les ailes s'écartent plus ») puis « Corriger ». Ensuite « Ce brouillon me va : fabriquer le plan ».")},
             {"texte": _("Pour un vrai éclaté (1.4.121) : cochez « Pièces 3D par l'IA d'après le dessin » (0,20 $ par sujet, "
                         "compris dans le prix annoncé) : le sujet dessiné devient un objet 3D déjà découpé en ses vraies pièces, "
                         "que Blender écarte puis remonte. Payé une fois par dessin ; le même dessin est repris gratuitement."),
              "montrer": {"bouton": _("Pièces 3D par l'IA d'après le dessin (OmniPart, {p} $ par sujet)", p="0,20")}},
             {"texte": _("Depuis la 1.4.251, l'éclaté du motion utilise le même moteur que l'Atelier image : écrivez « un hamburger s'ouvre en plusieurs "
                         "morceaux qui montent, puis revient » et ajoutez sa photo. « Look pro » › « Eclaté » et « Détails » règlent ses pièces ; « Comme le "
                         "Piper du 23/12 » garde l'ancien réglage.")},
             {"texte": _("PhilCut fabrique le plan, puis l'IA écrit l'animation autour : le sujet dessiné arrive à la place exacte "
                         "où commence le plan, pour un raccord propre. Regardez l'aperçu, corrigez par une remarque si besoin.")},
             {"texte": _("Un personnage de votre bibliothèque (la directrice, le pilote) : « + Personnage de ma bibliothèque… » "
                         "ajoute son nom. Il est dessiné d'après sa fiche ; dans le brouillon 3D, un mannequin gris joue ses gestes "
                         "(saluer, présenter, montrer, marcher, s'asseoir) et sa fiche l'habille dans le plan final.")},
             {"texte": _("A la fabrication, si l'image saute au début ou à la fin du plan 3D, PhilCut pose seul un fondu de 0,3 s "
                         "(gratuit), puis propose, prix affiché : refaire le plan avec l'image de départ imposée, ou tout ce "
                         "passage en 3D.")},
         ]},
        {"id": "mes_creations_animation", "etat": "ok",                                                   # 1.4.94
         "titre": _("Mettre mes propres personnages (pilotes, directrice…) et mes images (logo) dans une animation"),
         "mots": "personnage pilote cartoon directrice secretaire bibliotheque fiche logo livree image photo integrer animation "
                 "motion design creer dessin",
         "intro": _("Un personnage créé une fois dans la bibliothèque sert partout (animation, pantin, plan 3D) avec le même "
                    "visage ; une image à vous (logo, livrée, photo d'objet) se pose telle quelle ou se redessine au style."),
         "etapes": [
             {"texte": _("Créez le personnage : Fabrique IA › Ma bibliothèque de créations › Nouveau… › Personnage ; nom (ex. "
                         "Maxime) et description (« pilote cartoon, moustache, chemise blanche à épaulettes… »). Avec des photos : "
                         "« Ajouter des photos… » et Création « Inspiré de photos ». Puis « Faire sa fiche (Gemini)… », environ 0,04 $."),
              "montrer": {"menu": [_("Fabrique IA"), _("Ma bibliothèque de créations (personnages, lieux, voix, styles…)…")]}},
             {"texte": _("Ouvrez le motion design : Fabrique IA › Animation (motion design) › « Motion design IA (look pro) »."),
              "montrer": {"menu": [_("Fabrique IA"), _("Animation (motion design)"),
                                   _("Motion design IA (look pro) : décrivez-la, l'IA la construit…")]},
              "fait": "fenetre:DialogueMotionLibre"},
             {"texte": _("Ecrivez la description en nommant vos personnages (« … puis Maxime et Paul saluent face à la caméra »), "
                         "ou « + Personnage de ma bibliothèque… » qui écrit le nom pour vous.")},
             {"texte": _("Vos images : « + Mon image… », rôle « telle quelle » (logo posé sans retouche, gratuit) ou « modèle à "
                         "redessiner » (au style de l'animation). Ecrivez son nom dans la description pour dire où elle va. Pas d'image ? « + Mon image… » › « Créer "
                         "par une phrase (Gemini ou Grok)… », avec vos photos à modifier ou pour s'en inspirer.")},
             {"texte": _("« Construire » : le récapitulatif dit qui est dessiné d'après sa fiche et quelles images sont posées "
                         "telles quelles, avec le prix, avant de payer.")},
         ]},
        {"id": "goodies_vignette", "etat": "ok",                                                          # 1.4.89
         "titre": _("Poser dans le film un titre, une liste qui se coche, une flèche, au style de mes vignettes"),
         "mots": "goodies vignette style titre deux couleurs rebond liste cases cochent cocher flèche trace medaillon pinceau "
                 "elegant minimal cinema charte",
         "intro": _("Les éléments des vignettes existent aussi en Goodies animés, n'importe où dans le film : titre à deux "
                    "couleurs qui arrive avec un rebond, liste dont les cases se cochent une à une, flèche courbe qui se trace, "
                    "médaillon qui s'ouvre, coup de pinceau. Même style que la vignette (Élégant, Minimal, Cinéma…)."),
         "etapes": [
             {"texte": _("Placez la ligne rouge, clic droit sur l'image › « Goodies… », famille « Au style de mes vignettes » : "
                         "chaque élément s'anime à droite. Double-clic pour le poser.")},
             {"texte": _("Dans l'Inspecteur : le texte (mots en couleur entre astérisques : 3 erreurs *à éviter* ; pour la liste, "
                         "une virgule entre les lignes et OK ou NON à la fin), le style, la couleur d'accent, l'image du "
                         "médaillon.")},
             {"texte": _("Déplacez-le et agrandissez-le dans l'image ; il sort en fondu à sa fin.")},
         ]},
        {"id": "vignette_styles", "etat": "ok",                                                           # 1.4.87
         "titre": _("Faire la vignette de la vidéo, choisir son style et l'animer en intro"),
         "mots": "vignette miniature youtube thumbnail style kit elegant minimal cinema charte titre fleche liste cases cochees "
                 "medaillon rond intro animer animee pinceau image ia",
         "intro": _("La vignette se compose sur une image du film : vous entourez des zones de couleur (le sujet, la place du "
                    "titre, un détail à flécher, une liste, un médaillon) et PhilCut dessine le reste dans le style choisi. Elle "
                    "peut aussi devenir une courte intro animée."),
         "etapes": [
             {"texte": _("Placez la ligne rouge sur une belle image du film, puis Outils › « Vignette de la vidéo (miniature YouTube)… »."),
              "montrer": {"menu": [_("Outils"), _("Vignette de la vidéo (miniature YouTube)…")]}, "fait": "fenetre:DialogueVignette"},
             {"texte": _("Choisissez une couleur de zone à gauche et entourez dans l'image : rouge le sujet, bleu la place du titre, "
                         "jaune un détail (flèche), vert une liste (« Couloir OK, Cuisine NON »), violet un médaillon rond.")},
             {"texte": _("« Voir tous les styles… » montre votre vignette dans chaque style : cliquez celui qui vous plaît (Élégant, "
                         "Minimal, Cinéma, Ma charte, Chaîne YouTube…).")},
             {"texte": _("Image terne ? « Embellir par l'IA » la refait (prix demandé avant) ; un second clic revient à "
                         "l'image du film.")},
             {"texte": _("« Utiliser comme vignette de la vidéo » la joint à l'export. « Animer en intro… » en fait une intro : "
                         "« Fabriquer », regardez, puis « Poser au début du film ».")},
         ]},
        {"id": "bouger_element", "etat": "ok",                                                            # 1.4.85
         "titre": _("Faire bouger un titre, un Goodie ou une image (images clefs, allure du mouvement)"),
         "mots": "bouger deplacer animer animation image clef keyframe trajet trace chemin mouvement doux rebond accelere freine "
                 "fleche suit orienter grossir tourner apparaitre disparaitre opacite titre goodie incrustation",
         "intro": _("Une image clef ◆ fige les réglages d'un élément (place, taille, angle, opacité) à un instant. Avec deux images "
                    "clefs, il passe de l'une à l'autre ; l'allure du trajet se choisit : régulière, douce, qui accélère, qui freine "
                    "ou avec rebond. Une flèche peut regarder toute seule là où elle va."),
         "etapes": [
             {"texte": _("Cliquez l'élément dans la timeline (titre, Goodie, ou plan d'une piste du dessus) : l'Inspecteur s'ouvre à "
                         "droite, rubrique « Animation (images clefs) ».")},
             {"texte": _("Ligne rouge au début du mouvement, placez l'élément à son point de départ, puis « ◆ Image clef ici ».")},
             {"texte": _("Ligne rouge à la fin du mouvement : glissez l'élément dans l'aperçu (ou bougez ses curseurs). Une seconde "
                         "image clef se pose toute seule ; les losanges ◆ se voient sur la timeline.")},
             {"texte": _("« Allure de ce trajet » : « Douce » pour un mouvement naturel, « Avec rebond » pour une arrivée vivante. "
                         "« Même allure pour tous les trajets » l'applique partout.")},
             {"texte": _("Pour une flèche : cochez « Regarde là où il va » ; avec trois ou quatre images clefs, elle suit un tracé en "
                         "tournant d'elle-même.")},
             {"texte": _("Lecture pour vérifier. ◀ et ▶ vont d'une image clef à l'autre ; « Supprimer celle-ci » en retire une.")},
         ]},
        {"id": "scintillement", "etat": "ok",
         "titre": _("Enlever le scintillement d'un plan (LED, néon, écran filmé, timelapse)"),
         "mots": "scintillement scintille video clignote clignotement flicker led neon ecran filme bandes timelapse accelere lumiere instable",
         "intro": _("L'effet « Anti-scintillement » rend la lumière stable d'une image à l'autre. Sur ce poste, gratuit."),
         "etapes": [
             {"texte": _("Cliquez le plan qui scintille dans la timeline."), "fait": "plan_choisi"},
             {"texte": _("Volet Effets : cherchez « scintillement » et glissez « Anti-scintillement » sur le plan."),
              "montrer": {"volet": "effets", "chercher": _("Anti-scintillement")}, "fait": "effet:anti_scintillement"},
             {"texte": _("Dans l'Inspecteur : « Toute l'image clignote » (LED, néon, timelapse) ou « Bandes qui défilent » (écran "
                         "filmé) ; montez la force si le scintillement reste. Les bandes très marquées ne partent pas toujours.")},
         ]},
        {"id": "video360", "etat": "ok",
         "titre": _("Utiliser un rush de caméra 360°"),
         "mots": "360 insta360 gopro max panorama equirectangulaire spherique recadrer vue regarder fisheye",
         "intro": _("Un rush 360° apparaît comme un panorama étiré. L'effet « Vidéo 360° : choisir la vue » en tire une vue normale, "
                    "dans la direction voulue. La vue est fixe sur tout le plan : pour changer de direction, coupez le plan et "
                    "réglez chaque morceau."),
         "etapes": [
             {"texte": _("Posez le rush 360° dans la timeline et cliquez-le."), "fait": "plan_choisi"},
             {"texte": _("Volet Effets : cherchez « 360 » et glissez « Vidéo 360° : choisir la vue » sur le plan."),
              "montrer": {"volet": "effets", "chercher": _("Vidéo 360°")}, "fait": "effet:video360"},
             {"texte": _("Dans l'Inspecteur : « Regarder à gauche / à droite », « en bas / en haut », et la largeur du champ (100° "
                         "ressemble à une caméra d'action). Si l'image montre deux cercles côte à côte, choisissez « Deux cercles ».")},
         ]},
        {"id": "ecran_image", "etat": "ok",
         "titre": _("Faire passer une vidéo sur un mur, une télé ou une fenêtre du plan"),
         "mots": "ecran dans l'image mur tele television fenetre panneau perspective incruster video suivre nouveau decor",
         "intro": _("L'effet « Écran dans l'image » transforme une surface du plan en écran : une vidéo ou une image du projet y "
                    "passe en perspective, suit la caméra, et les personnes qui passent devant restent devant."),
         "etapes": [
             {"texte": _("Cliquez le plan, puis volet Effets : cherchez « écran » et glissez « Écran dans l'image » dessus."),
              "montrer": {"volet": "effets", "chercher": _("Écran dans l'image")}, "fait": "effet:ecran"},
             {"texte": _("Inspecteur : choisissez la vidéo ou l'image à faire passer, puis « Placer l'écran… » : tirez les quatre coins "
                         "sur les coins du mur, de la télé ou de la fenêtre.")},
             {"texte": _("Si la caméra bouge : « Suivre l'écran… » (calcul sur ce poste). Cochez « Les personnes passent devant » pour qu'elles "
                         "passent devant l'écran.")},
         ]},
        {"id": "atelier_image_effacer", "etat": "ok",
         "titre": _("Retoucher une photo : effacer, reflets, flou, agrandir le cadre, objet en 3D"),
         "mots": "photo image retoucher effacer objet reflet vitre lunettes lumiere lampe halo flou deflouter net debruiter bruit "
                 "agrandir cadre bords etendre elargir outpainting format vertical horizontal 3d tourner pivoter objet distractions",
         "intro": _("L'Atelier image retouche une photo du film. Sur ce poste (gratuit) : effacer un objet avec son ombre, débruiter, "
                    "déflouter, tourner un objet en 3D. Par l'IA cloud (environ 0,04 $, prix demandé avant) : reflets, flou plus "
                    "fort, retouche par une phrase, cadre agrandi dont l'IA invente les bords."),
         "etapes": [
             {"texte": _("Tourner un objet ou une personne : onglet Objets, choisissez l'objet, « Tourner en 3D… » ; tournez-le à la "
                         "souris (gratuit), puis « Appliquer et finir par l'IA » : la 3D donne la pose, votre image d'origine donne "
                         "l'aspect, le résultat est net. Pour une personne, ajoutez une ou deux photos (face, trois quarts).")},
             {"texte": _("Retouches rapides (onglet Retouche, gratuit) : « Yeux rouges », « Boutons et taches », « Blanchir les "
                         "dents » (peignez-les d'abord), « Trouver les fils et câbles » (montrés en rouge, puis onglet Effacer). "
                         "Pas assez bon : la retouche toute prête du même nom, en cloud ; avec une zone peinte, rien d'autre ne change.")},
             {"texte": _("Clic droit sur une photo de la timeline › « Retoucher l'image (effacer, ajouter, lumière)… » (pour une "
                         "vidéo : arrêtez-vous sur l'image voulue, bouton « Atelier image » de la barre de la timeline).")},
             {"texte": _("Onglet Effacer : peignez ou cliquez l'objet, puis « Effacer » ; « Chercher son ombre, son reflet et sa "
                         "lumière » les ajoute. « Reflets » : choisissez vitre, lunettes, verre ou objectif, puis « Enlever ».")},
             {"texte": _("Photo floue : « Déflouter » (gratuit, modeste) ou « Déflouter en cloud » (plus fort). Photo avec du grain : "
                         "« Débruiter ».")},
             {"texte": _("« Agrandir le cadre » : choisissez le format (16:9, 9:16…) et la marge, où placer la photo, puis "
                         "« Agrandir ». La phrase au-dessus, si elle est remplie, dit quoi peindre dans les bords.")},
             {"texte": _("Onglet Objets : « Détacher en objet » ou ajoutez-en un, puis « Tourner en 3D… » : choisissez « Ce poste "
                         "(TripoSR, gratuit) » ou le cloud, tournez-le à la souris, puis « Harmoniser » accorde sa lumière au décor.")},
             {"texte": _("« Avant / après » en bas pour comparer ; « Revenir d'une étape » annule la dernière retouche.")},
         ]},
        {"id": "zone_seule_et_style", "etat": "ok",                                                       # 1.4.95
         "titre": _("Changer un seul objet d'une photo (le reste intact), ou redessiner une partie en cartoon"),
         "mots": "changer remplacer un seul objet zone seulement reste intact canette coca pepsi nano banana cartoon manga "
                 "aquarelle style partie photo visage profil fond transparent redessiner",
         "intro": _("Dans l'Atelier image, vous entourez la zone ; Nano Banana 3 (ou Gemini, Grok) ne change qu'elle, et PhilCut "
                    "recolle l'image d'origine tout autour : rien d'autre ne bouge. Ou la zone est redessinée seule dans un "
                    "style (cartoon, manga, aquarelle…), fond transparent. Environ 0,04 $, prix demandé avant."),
         "etapes": [
             {"texte": _("Clic droit sur une photo de la timeline › « Retoucher l'image (effacer, ajouter, lumière)… » (pour une "
                         "vidéo : arrêtez-vous sur l'image, bouton « Atelier image » de la barre de la timeline).")},
             {"texte": _("Choisissez la zone : un clic sur l'objet (la canette), le lasso ou le pinceau. IA cloud : « Nano Banana 3 ».")},
             {"texte": _("Changer l'objet : « Par une phrase » (« remplace par une canette de Pepsi »), case « Hors de la zone, "
                         "garder l'image d'origine » cochée, puis « Retoucher en cloud ».")},
             {"texte": _("Ou le redessiner : « Redessiner la zone dans un style », choisissez le style, écrivez vos précisions "
                         "(« vu de profil »), « Fond transparent », puis « Redessiner » : il arrive comme un objet à placer ou à "
                         "enregistrer.")},
             {"texte": _("Pour une animation : dans le motion design, « + Mon image… » › « Une partie de l'image, redessinée dans "
                         "un style » fait la même chose sans passer par l'Atelier.")},
         ]},
        {"id": "agrandir_hd", "etat": "ok",                                                                 # 1.4.99
         "titre": _("Agrandir un plan en 4K (haute définition, chez Modal)"),
         "mots": "agrandir 4k 2160 1440 1080 haute definition upscale upscaling seedvr2 modal resolution nettete detail",
         "intro": _("SeedVR2, chez Modal, agrandit un plan jusqu'à la 4K et retrouve les détails, sans scintillement. Payant "
                    "(environ 0,30 $ pour 2 s en 4K), pris sur vos 30 $ offerts chaque mois ; prix montré avant."),
         "etapes": [
             {"texte": _("Préférences › IA : mettez votre jeton Modal (identifiant:secret).")},
             {"texte": _("Si besoin, choisissez la partie en jaune sur le plan (sinon tout le plan, 20 s au plus).")},
             {"texte": _("Clic droit sur le plan › « Agrandir en haute définition (Modal, jusqu'à la 4K)… ».")},
             {"texte": _("Choisissez la taille (1080p, 1440p ou 4K), « Agrandir » : le plan agrandi se pose au-dessus du film. "
                         "Exportez en « YouTube 4K » pour en profiter.")},
         ]},
        {"id": "voix_zonos", "etat": "ok",                                                                  # 1.4.99
         "titre": _("Faire dire un texte avec ma voix (ZONOS3, sur ce poste)"),
         "mots": "voix ma voix dire texte lire cloner clonage zonos zonos3 narration commentaire sans enregistrer",
         "intro": _("Tapez un texte : ZONOS3-Mini le dit avec votre voix, d'après un extrait de vous, sur ce poste et "
                    "gratuitement (43 langues). Seulement votre voix ou celle d'une personne d'accord."),
         "etapes": [
             {"texte": _("Préférences › IA locale : installez « Voix ZONOS3 » (environ 0,9 Go).")},
             {"texte": _("Clic droit sur un plan où vous parlez › « Continuer avec cette voix… » (ou une voix gardée).")},
             {"texte": _("« Moteur » : ZONOS3-Mini ; cochez l'accord ; écrivez le texte, même long.")},
             {"texte": _("« Fabriquer la voix », écoutez, puis « Poser dans le film ».")},
         ]},
        {"id": "aide_pilote", "etat": "ok",                                                                # 1.4.98
         "titre": _("Faire piloter PhilCut par l'aide, étape par étape"),
         "mots": "aide assistante piloter pilote etape suivant guider fabrique tarmac faire pour moi",
         "intro": _("Cochez « Piloter avec moi, étape par étape » dans l'aide, écrivez ce que vous voulez (« fais le plan 3 du "
                    "tarmac ») : l'assistante agit dans PhilCut une étape à la fois. Elle pose une question quand c'est "
                    "ambigu et ne clique jamais un bouton payant : elle vous le montre."),
         "etapes": [
             {"texte": _("Aide › « Demander à l'aide » ; cochez « Piloter avec moi, étape par étape ».")},
             {"texte": _("Ecrivez la demande, « Envoyer » : l'assistante annonce sa première étape.")},
             {"texte": _("« Suivant » : PhilCut la fait (ouvrir, remplir, cocher, choisir), relit l'écran et prépare la suivante. "
                         "« Montrez-moi » fait clignoter l'endroit.")},
             {"texte": _("Une question ? Cliquez un choix, ou écrivez votre réponse puis « Envoyer ».")},
             {"texte": _("Un bouton payant : cliquez-le vous-même (le prix s'affiche), puis « Suivant ». « Arrêter » à tout moment.")},
         ]},
        {"id": "objet_video_change", "etat": "ok",                                                         # 1.4.97
         "titre": _("Changer un objet dans une vidéo (le reste intact)"),
         "mots": "changer remplacer objet canette coca pepsi reste intact ltx inpaint detourer",
         "intro": _("Un clic sur l'objet, une phrase : fal (LTX-2.3) refait seulement l'objet sur la partie en jaune (ou tout le "
                    "plan) ; PhilCut recolle l'image d'origine autour, image par image. Le détourage se fait sur ce PC (gratuit, "
                    "plus lent) ou chez Modal (précis). Payant, prix montré avant."),
         "etapes": [
             {"texte": _("Si besoin, choisissez la partie en jaune sur le plan (sinon tout le plan, 20 s au plus).")},
             {"texte": _("Clic droit sur le plan › « Changer un objet dans ce plan (le reste intact)… ».")},
             {"texte": _("Cliquez l'objet, ou glissez un rectangle autour ; écrivez ce qu'il devient (« une canette de Pepsi "
                         "bleue »). Détourage : « Sur ce PC » ou « Modal ».")},
             {"texte": _("« Changer l'objet » : le plan refait se pose au-dessus du film, à la même place ; l'original reste "
                         "dessous.")},
         ]},
        {"id": "objet_qui_bouge", "etat": "ok",
         "titre": _("Flouter, éclairer ou effacer un objet ou une personne qui bouge ; refaire la mise au point"),
         "mots": "flouter visage plaque objet qui bouge masque effet eclaircir mettre en valeur effacer mise au point "
                 "net flou arriere-plan bascule de point",
         "intro": _("Un clic sur l'objet ou la personne : PhilCut le suit sur tout le plan (sur ce poste, gratuit), puis applique un "
                    "effet sur lui ou autour de lui, ou l'efface. « Mise au point après coup » rend net ce que vous cliquez et "
                    "floute le reste selon la distance."),
         "etapes": [
             {"texte": _("Clic droit sur le plan › « Effet sur un objet qui bouge… » : cliquez l'objet, « Suivre l'objet », vérifiez "
                         "au curseur, puis choisissez l'effet (flou, pixels, éclaircir, noir et blanc autour…)."),
              "montrer": {"clic_droit": [_("Effet sur un objet qui bouge…")]}},
             {"texte": _("Pour le faire disparaître : clic droit › « Effacer un objet de ce plan… »."),
              "montrer": {"clic_droit": [_("Effacer un objet de ce plan…")]}},
             {"texte": _("Pour choisir ce qui est net : clic droit › « Mise au point après coup… » ; un clic sur le sujet. Deux clics "
                         "à deux instants : la netteté passe de l'un à l'autre."),
              "montrer": {"clic_droit": [_("Mise au point après coup…")]}},
             {"texte": _("Une personne : clic droit › Personnages › « Mettre en valeur », « Visages plus nets », « Retouche beauté » ou "
                         "« Silhouette » (les deux dernières : photo ou passage court).")},
         ]},
        {"id": "effets_ia_style", "etat": "ok",
         "titre": _("Transformer une image ou un passage en dessin animé, aquarelle, 3D… par l'IA"),
         "mots": "effet ia style dessin anime anime aquarelle crayon pate a modeler 3d cyberpunk neige grok gemini capcut transformer tenue vetement habit fondre fonte glace chocolat gateau gonfler exploser or cristal briques leviter hologramme pluie orage aurore confettis terre drone",
         "intro": _("L'Atelier IA refait une image ou un passage dans un style. Une image : sur ce poste (gratuit), ou par Gemini ou "
                    "Grok (environ 0,04 $). Un passage vidéo : par Grok, le coût est affiché avant l'envoi. Rien ne part sans "
                    "votre accord."),
         "etapes": [
             {"texte": _("Pour un passage : posez la partie jaune dessus (fanions [ et ] sur la règle). Pour une image : placez la "
                         "ligne rouge dessus.")},
             {"texte": _("Fabrique IA › Vidéo › « Effets tout faits sur le film… »."),
              "montrer": {"menu": [_("Fabrique IA"), _("Vidéo"), _("Effets tout faits sur le film (en images)…")]},
              "fait": "fenetre:DialogueAtelierIA"},
             {"texte": _("Image : choisissez le style à gauche, puis « Fait par » : ce poste, Gemini ou Grok. Vidéo : choisissez un "
                         "effet « Grok : … » (anime, 3D, pâte à modeler, aquarelle, ou « mon effet » décrit en une phrase).")},
             {"texte": _("« Créer », regardez le résultat, puis posez-le dans le film ou jetez-le.")},
         ]},
        {"id": "fond", "etat": "ok",
         "titre": _("Changer le fond (décor, paysage) d'un rush"),
         "mots": "fond decor paysage arriere-plan detourer remplacer chroma vert objet animal avion cloud bria sujet",
         "intro": _("Un rush tourné devant un fond uni (vert, bleu) se détoure par la couleur. Un rush filmé n'importe où : l'effet "
                    "« Changer le fond (détourage) » sépare le sujet du fond et le pose sur une image, une vidéo, une couleur ou le "
                    "fond flouté. Méthode « IA de ce poste » : une personne, gratuit (modèle « Détourage de personne »). Méthode "
                    "« IA cloud, tout sujet » : personne, animal, objet, avion…, environ 0,05 $ la seconde, payé une seule fois par "
                    "passage."),
         "etapes": [
             {"texte": _("Rush tourné devant un fond uni : cliquez le plan dans la timeline."), "fait": "plan_choisi"},
             {"texte": _("Dans le volet Effets, cherchez « Fond vert » et glissez « Fond vert (chroma key) » sur le plan."),
              "montrer": {"volet": "effets", "chercher": _("Fond vert")}, "fait": "effet:chroma_key"},
             {"texte": _("Dans l'Inspecteur, « Nouveau décor » : choisissez l'image ou la vidéo du paysage ; réglez la couleur du "
                         "fond et la tolérance jusqu'à ce que le sujet soit net.")},
             {"texte": _("Rush filmé n'importe où : volet Effets, cherchez « Changer le fond », glissez « Changer le fond (détourage) » "
                         "sur le plan ; dans l'Inspecteur, « Nouveau fond » : image ou vidéo du projet, couleur, ou fond flouté."),
              "montrer": {"volet": "effets", "chercher": _("Changer le fond")}, "fait": "effet:detourage"},
             {"texte": _("Un sujet qui n'est pas une personne (avion, animal, objet), ou un détourage plus fin : dans l'Inspecteur, "
                         "« Préparer par l'IA cloud (environ … $)… » : le prix est demandé, la barre du bas suit, puis la méthode passe "
                         "seule à « IA cloud, tout sujet ».")},
             {"texte": _("Ou seulement flouter le fond : ligne rouge sur le plan, puis Fabrique IA › Vidéo › Effets tout faits sur le film… › "
                         "« Flou d'arrière-plan (effet portrait) » › Créer."),
              "montrer": {"menu": [_("Fabrique IA"), _("Vidéo"), _("Effets tout faits sur le film (en images)…")]},
              "fait": "fenetre:DialogueAtelierIA"},
         ]},
        {"id": "suite_voix", "etat": "ok",
         "titre": _("Continuer un commentaire avec la même voix"),
         "mots": "voix commentaire continuer suite clone ma voix narration phrase dire",
         "intro": _("PhilCut fait dire une nouvelle phrase avec la voix d'un extrait de 5 à 30 secondes du film : votre voix, ou "
                    "celle d'une personne qui vous a donné son accord (case à cocher), jamais une personne connue. Tout se fait sur "
                    "ce poste, gratuitement (modèle d'environ 1,6 Go à installer une fois)."),
         "etapes": [
             {"texte": _("Placez la ligne rouge là où le commentaire doit reprendre (juste après la voix à continuer).")},
             {"texte": _("Clic droit sur le plan qui porte la voix › « Continuer avec cette voix… » (ou Montage › Son › « Continuer "
                         "avec ma voix… »)."),
              "montrer": {"clic_droit": [_("Continuer avec cette voix…")]}, "fait": "fenetre:DialogueVoixSuite"},
             {"texte": _("Ecoutez l'extrait proposé (les dernières secondes de voix avant la ligne rouge) ; déplacez-le si besoin. "
                         "Musique derrière ? Cochez « Isoler d'abord la voix ».")},
             {"texte": _("Cochez l'accord, écrivez la phrase (ex. : « Et maintenant, passons à autre chose. »), puis « Fabriquer la "
                         "voix ». Ecoutez ; refabriquez en changeant la ponctuation ou l'expressivité si besoin.")},
             {"texte": _("« Poser dans le film » : la phrase va sur la piste Voix à la ligne rouge. Après un plan de liaison, le bouton "
                         "« Une phrase avec ma voix sur ce plan… » la pose au début du plan de liaison."), "fait": "voix_ia"},
         ]},
        {"id": "couper", "etat": "ok",
         "titre": _("Couper des images dans un rush"),
         "mots": "couper coupe retirer supprimer passage morceau partie jaune enlever",
         "intro": _("Couper un plan en deux, ou retirer un passage : la suite se recolle toute seule."),
         "etapes": [
             {"texte": _("Placez la ligne rouge au début du passage à retirer (clic sur la règle des temps).")},
             {"texte": _("Clic droit sur le plan › « Couper ici » coupe le plan en deux à la ligne rouge."),
              "montrer": {"clic_droit": [_("Couper ici")]}},
             {"texte": _("Pour retirer tout un passage : posez la partie jaune (fanions [ et ] sur la règle, ou Montage › Pistes et "
                         "passage choisi › « Partie jaune : la faire commencer à la ligne rouge », puis « … finir à la ligne "
                         "rouge »)."),
              "montrer": {"menu": [_("Montage"), _("Pistes et passage choisi (partie jaune)"),
                                   _("Partie jaune : la faire commencer à la ligne rouge")]},
              "fait": "partie_jaune"},
             {"texte": _("Montage › Pistes et passage choisi › « Partie jaune : supprimer ce passage »."),
              "montrer": {"menu": [_("Montage"), _("Pistes et passage choisi (partie jaune)"), _("Partie jaune : supprimer ce passage")]}},
             {"texte": _("Un vide est resté entre deux plans ? Clic droit dans le vide › « Refermer ce vide : recoller les plans ».")},
         ]},
        {"id": "copier_coller", "etat": "ok",
         "titre": _("Copier, couper, coller ou déplacer plusieurs plans (aussi d'un projet à l'autre)"),
         "mots": "copier coller couper dupliquer deplacer plusieurs selection plans projet autre onglet ctrl",
         "intro": _("Les plans copiés gardent leurs effets, leur transition et leur réglage de son ; leur média vient avec eux "
                    "quand on les colle dans un autre projet ouvert."),
         "etapes": [
             {"texte": _("Sélectionnez les plans : un clic, puis Ctrl + clic sur les autres.")},
             {"texte": _("Pour les déplacer ensemble : glissez l'un d'eux, tous suivent du même écart.")},
             {"texte": _("Ctrl+C pour copier, Ctrl+X pour couper (clic droit sur un plan, ou menu Edition, fait la même chose).")},
             {"texte": _("Placez la ligne rouge, dans ce projet ou dans l'onglet d'un autre projet ouvert, puis Ctrl+V : les plans "
                         "se posent à la ligne rouge ; si un plan y est déjà, ils viennent juste après lui et la suite est poussée.")},
         ]},
        {"id": "assistant_creation", "etat": "ok",
         "titre": _("Etre guidé pour continuer un rush ou créer une scène par IA (mode assisté)"),
         "mots": "assistant assiste guide aide pas a pas continuer rallonger rush suite scene histoire personnages plans budget "
                 "facile automatique idee carte fiche cadre ameliorer reformuler continuite",
         "intro": _("Vous dites en quelques mots ce que vous voulez ; l'assistant (Claude, Gemini ou l'IA de ce poste) regarde la "
                    "dernière image, en déduit une carte par personne et par objet (cadre proposé sur l'image), et les plans d'une "
                    "action. Vous validez ou corrigez carte par carte : dans l'image, une photo à vous, ou inventé d'après la "
                    "description. Tout texte a son « ✨ Améliorer » (l'IA reformule, vous choisissez). Puis images avant la vidéo, "
                    "fabrication relue, budget prévu et dépensé (rouge s'il est dépassé)."),
         "etapes": [
             {"texte": _("Cliquez le plan à continuer dans la timeline."), "fait": "plan_choisi"},
             {"texte": _("Clic droit sur le plan › « Continuer ce plan avec l'assistant IA… » (ou Fabrique IA › Vidéo › Assistant de création)."),
              "montrer": {"clic_droit": [_("Continuer ce plan avec l'assistant IA…")]}, "fait": "fenetre:DialogueAssistant"},
             {"texte": _("« Que voulez-vous faire ? » : écrivez la suite d'un trait (« ✨ Améliorer » si vous voulez), vérifiez ce que "
                         "l'assistant comprend, puis « Voir ce qu'il faut ».")},
             {"texte": _("Une carte par personne et par objet : pas la bonne personne ? Cliquez la carte puis la personne sur l'image (ou "
                         "tracez son cadre). Choisissez d'où vient chacun ; « Compléter la description » aide pour les inventés.")},
             {"texte": _("Les plans : « Qui » dit qui on voit (vide = personne ; survolez pour savoir où sont les autres), « Cadrage » "
                         "dit plan large, serré, ce que fait la caméra. « ✨ Vérifier la continuité » les remplit d'après l'histoire "
                         "(quelqu'un monté en voiture ne réapparaît pas). Corrigez dans le tableau ou en clair en bas.")},
             {"texte": _("« Images de contrôle » : Gemini (visages fidèles, payant), l'IA de ce poste (gratuite, visages "
                         "approximatifs) ou aucune. Puis confirmez le budget : l'assistant prépare fiches et images.")},
             {"texte": _("Regardez chaque image, « Corriger… » celles qui ne vont pas (dites aussi le cadrage : « plan large, on voit "
                         "toute la voiture ») : l'image refaite est entourée en orange, et l'assistant propose de refaire l'image "
                         "suivante qui en part. Puis lancez la vidéo.")},
             {"texte": _("Revenir en arrière : « ‹ Précédent » ou un clic sur une étape du fil en haut ; en avançant à nouveau, seul ce "
                         "qui a changé est refait. « Régler moi-même… » ouvre la Séquence IA, et « ‹ Retour à l'assistant » y "
                         "ramène.")},
             {"texte": _("Chaque plan est relu : ✓ ou ⚠ avec la raison. « Une autre prise… » si besoin (chaque prise est gardée ; « Prise » choisit la meilleure), puis « Poser dans le film ».")},
         ]},
        {"id": "atelier_bibliotheque", "etat": "ok",
         "titre": _("Créer ses personnages, lieux et tenues dans la bibliothèque (réels, inspirés ou inventés)"),
         "mots": "creer personnage lieu tenue vetement habit costume bibliotheque atelier invente inspire photo reel directrice "
                 "secretaire bureau planche fiche rush",
         "intro": _("Ce que vous créez une fois se réutilise partout. Un personnage ou un lieu est réel (vos photos, plusieurs "
                    "angles), inspiré de photos (ressemblance gardée, adapté par la description) ou inventé (description). Les "
                    "photos peuvent venir de vos fichiers ou de n'importe quel rush (ligne rouge). Les tenues se rangent à part et "
                    "se mettent à n'importe quel personnage."),
         "etapes": [
             {"texte": _("Fabrique IA › « Ma bibliothèque de créations… » › « Nouveau… » › Personnage (ou Lieu, Objet, Tenue)."),
              "fait": "fenetre:DialogueBibliothequeCreations"},
             {"texte": _("Nom, description (« ✨ Améliorer »), « Création » : réel, inspiré de photos ou inventé.")},
             {"texte": _("« Ajouter des photos… » ou « Image d'un rush… » (ligne rouge sur un rush, puis encadrez) : plusieurs "
                         "angles donnent un meilleur résultat. Pour une personne réelle ou inspirée, cochez l'accord.")},
             {"texte": _("Tenue : « Toute faite… », « Composer… » pièce par pièce, ou une tenue à vous ; choisissez-la sur le "
                         "personnage.")},
             {"texte": _("« Faire sa fiche » (personnage, objet) ou « Faire sa planche » (lieu) : quatre vues, environ 0,04 $, "
                         "puis « Enregistrer ».")},
             {"texte": _("Dans l'assistant, sur chaque carte : « Dans ma bibliothèque », et « Tenue dans cette scène ».")},
         ]},
        {"id": "labo_grok", "etat": "ok",
         "titre": _("Essayer une vidéo Grok à la main (Labo Grok) : image de départ, instants clés, références nommées"),
         "mots": "grok xai labo essai video reference image cle keyframe instant rencontre ressemblance visage depart",
         "intro": _("Le Labo Grok envoie à Grok exactement ce que vous voyez : utile pour essayer une idée, comprendre une "
                    "dérive et comparer des essais. Avec une image de départ, elle est <IMAGE_0> ; les références suivent "
                    "(<IMAGE_1>, <IMAGE_2>…) et PhilCut les nomme lui-même dans la consigne."),
         "etapes": [
             {"texte": _("Fabrique IA › Vidéo › « Labo Grok : essayer une vidéo à la main… »."),
              "montrer": {"menu": [_("Fa&brique IA"), _("Vidéo"), _("Labo Grok : essayer une vidéo à la main…")]},
              "fait": "fenetre:DialogueLaboGrok"},
             {"texte": _("Image de départ : « Choisir… ». Références : « Ajouter des images… », 2 à 4 photos nettes par "
                         "personne ; rôle « Personne » et le même nom pour les photos d'une même personne ; cochez l'accord.")},
             {"texte": _("Pour un moment précis (la rencontre) : « Composer une image clé… », décrivez-la, regardez l'image "
                         "(environ 0,04 $), puis réglez son instant (par exemple 5 s sur 8).")},
             {"texte": _("« Ce qui se passe » : deux ou trois phrases, sans décrire les visages et sans contredire l'image "
                         "de départ ; « Écrire la consigne anglaise », relisez.")},
             {"texte": _("« Générer » (prix annoncé). « Essais précédents » › « Reprendre » : changez une seule chose, "
                         "regénérez, comparez.")},
         ]},
        {"id": "bibliotheque_toute_faite", "etat": "ok",
         "titre": _("Prendre une description toute faite (tenue, lieu, véhicule, avion, personnage type) ou composer une tenue"),
         "mots": "toute faite pret catalogue prompt description tenue vetement chaussures chapeau matiere lieu piscine plage "
                 "monument vehicule limousine berline suv avion helicoptere personnage composer",
         "intro": _("PhilCut contient une bibliothèque toute faite : tenues complètes, pièces (hauts, bas, robes, vestes, "
                    "chaussures, chapeaux, accessoires, matières), lieux, véhicules, avions et autres transports, personnages "
                    "types inventés. Chaque description a ses mots anglais pour les IA. Prenez-en une : elle devient la vôtre, "
                    "modifiable ; vos propres créations s'ajoutent à côté."),
         "etapes": [
             {"texte": _("Fabrique IA › « Ma bibliothèque de créations… » › « Toute faite… »."),
              "fait": "fenetre:DialogueBibliothequeCreations"},
             {"texte": _("Choisissez la rubrique, Femme ou Homme, ou cherchez un mot (piscine, cuir, berline…) ; l'image "
                         "d'exemple montre le résultat.")},
             {"texte": _("« Ajouter à ma bibliothèque » : modifiez la description si vous voulez, ajoutez vos photos, faites sa "
                         "fiche ou sa planche.")},
             {"texte": _("Pour une tenue sur mesure : sur une tenue, « Composer… » ; choisissez pièce par pièce et la matière.")},
             {"texte": _("Dans l'assistant, sur chaque carte : « Dans ma bibliothèque » › « Toute faite… ».")},
         ]},
        {"id": "sous_titres_habillage", "etat": "ok",
         "titre": _("Sous-titres animés, bandeau, barre de progression, et animations calées sur la voix ou la musique"),
         "mots": "sous-titres animes karaoke mot surligne habillage bandeau nom fonction barre progression chapitres capture defile "
                 "caler voix musique temps rythme",
         "intro": _("Les mots dits s'animent au rythme de la voix ; le nom de qui parle, la progression de la vidéo et une capture qui "
                    "défile habillent le film ; les chiffres arrivent quand ils sont dits, ou sur les temps de la musique."),
         "etapes": [
             {"texte": _("Sous-titres : mettez la partie en jaune sur ce qui est dit, Fabrique IA › Animation › « Sous-titres "
                         "animés… », « Prendre les mots dits » (PhilCut transcrit si besoin), choisissez le style, regardez.")},
             {"texte": _("Bandeau : « Habillage… », écrivez le nom et la fonction ; barre de progression : « Toute la vidéo, avec "
                         "les repères comme chapitres » (posez des repères avec la touche M) ; capture : « Choisir la capture… ».")},
             {"texte": _("Calage : sur une animation de chiffres, « Caler sur » › la voix (le chiffre finit de monter quand il est "
                         "dit, chaque barre arrive quand son mois est dit) ou la musique (sur les temps), puis « Caler ».")},
             {"texte": _("« Fabriquer », puis « Poser au-dessus du film » : l'animation tombe exactement là où elle a été calée.")},
         ]},
        {"id": "animation_motion", "etat": "ok",
         "titre": _("Animer des chiffres, des graphiques ou un titre (motion design)"),
         "mots": "animation motion design chiffre compteur barres graphique courbe infographie titre anime charte couleurs logo "
                 "hyperframes remotion heygen tableau excel camembert jauge pourcentage comparaison avant apres classement "
                 "chiffres cles chronologie frise liste points citation appel action abonner bouton",
         "intro": _("Un chiffre qui monte, des barres qui poussent, une courbe qui se trace ou un titre animé, aux couleurs de votre "
                    "charte. PhilCut dessine l'aperçu tout de suite et conseille le moteur ; vous choisissez."),
         "etapes": [
             {"texte": _("Fabrique IA › Animation (motion design) › « Ma charte… » : tirez-la de votre logo ou de votre site, "
                         "corrigez, OK. Une fois pour toutes.")},
             {"texte": _("Fabrique IA › Animation › « Animation simple : chiffres, graphiques, titre (avec 1 ou 2 images)… » : écrivez ce que vous voulez et "
                         "« ✨ Préparer avec l'IA », ou remplissez la fiche ; « Coller un tableau » prend vos lignes d'Excel.")},
             {"texte": _("Le type : chiffre, barres, courbe, camembert (parts d'un tout), jauge (un pourcentage), comparaison "
                         "avant / après, classement, chiffres clefs en cartes, chronologie, liste de points, citation, titre ou "
                         "appel à l'action (« S'abonner », cliqué par la souris). Chronologie et liste : une ligne par élément.")},
             {"texte": _("« Images » : une ou deux images (photo, logo, produit…), à droite, à gauche, en haut, dans un coin "
                         "ou en fond discret ; elles apparaissent sous les textes, dans les trois moteurs.")},
             {"texte": _("Regardez (▶), choisissez une des trois propositions, réglez les curseurs ; une remarque à l'instant "
                         "(« à 0:03 la barre est trop rouge ») et « Corriger par l'IA ».")},
             {"texte": _("Moteur : celui marqué ★ est conseillé. HyperFrames et Remotion s'installent une fois (« Installer… ») ; "
                         "HeyGen demande votre clef et affiche son prix ; Remotion demande de confirmer votre droit à sa licence.")},
             {"texte": _("« Fabriquer », regardez, puis « Poser au-dessus du film » (transparent) ou « Insérer à la ligne rouge ».")},
         ]},
        {"id": "animation_libre", "etat": "ok",
         "titre": _("Motion design IA (look pro) : décrire une animation, l'IA la construit"),
         "mots": "animation libre decrire phrase motion design hyperframes remotion react ia claude reduire plan bruitage son musique caler cadeau feu artifice confettis graphique compteur look pro dessins gemini effets video explosion feu fumee blocs bibliotheque relecture opus sonnet 3d three physique cubes lueur grain pixel art retro shotcraft camera",
         "intro": _("Pour tout ce que les types tout faits ne savent pas faire : vous décrivez, l'IA écrit la composition, vous "
                    "regardez et demandez des changements."),
         "etapes": [
             {"texte": _("Fabrique IA › Animation (motion design) › « Motion design IA (look pro) : décrivez-la, l'IA la construit… ».")},
             {"texte": _("Décrivez comme à un graphiste : ce qui apparaît, comment ça bouge, dans quel ordre, les chiffres et les "
                         "textes exacts. Choisissez le format, la durée (ou laissez l'IA choisir), la charte.")},
             {"texte": _("« Look pro » : vrais dessins (Gemini dessine chaque objet, détouré), effets réalistes en vidéo IA (feu, "
                         "fumée, explosion filmés sur fond noir et posés en mode écran), blocs éprouvés de la bibliothèque "
                         "HyperFrames, relectures (l'IA regarde son aperçu et corrige ce qui ne se voit pas) et modèle qui écrit "
                         "(selon la complexité : Sonnet, ou Opus pour une animation riche). L'IA prépare d'abord, puis montre le "
                         "détail des coûts avant de fabriquer.")},
             {"texte": _("« 3D, physique et effets pixel » (gratuits, sur ce poste) : quand la description le demande, l'IA "
                         "construit une vraie scène 3D (objets arrondis, lumière, ombres, caméra qui tourne), avec une physique "
                         "réelle (des cubes qui tombent, rebondissent, s'effondrent), de la lueur, du grain, du flou, ou pose des "
                         "effets pixel art (feu, explosions, magie, météo…). « Blocs éprouvés » ajoute 124 plans tout prêts de "
                         "Video ShotCraft (mouvements de caméra, ouvertures, transitions). La 3D et les effets pixel existent avec "
                         "HyperFrames ; avec Remotion, les plans servent de recettes.")},
             {"texte": _("« Ecrite pour » : HyperFrames (libre, aussi rendu chez HeyGen) ou Remotion (gratuit pour un particulier, "
                         "3 personnes au plus ou une association : cochez la case de licence). Le choix d'office se règle dans "
                         "Préférences › Assistant et IA ; changer en cours fait réécrire l'animation par « Changer ».")},
             {"texte": _("Mes images : « Ajouter mon image ». Objet, logo ou personnage à animer : PhilCut propose de retirer le fond "
                         "(gratuit, sur ce poste, l'original reste intact) ; sinon l'image bouge avec son rectangle. Décor ou image "
                         "entière : choisissez « Décor », le fond est gardé. Le réglage « Image avec un fond » (sous la liste) "
                         "évite la question. Retoucher un décor (fils électriques…) : clic droit sur un plan › « Retoucher l'image… ».")},
             {"texte": _("Pour un titre qui s'illumine, des confettis, de la 3D : choisissez HyperFrames. Remotion n'utilise pas les "
                         "blocs éprouvés, les effets pixel ni la 3D. Avec un avion qui éclate, laissez « Plaquer les dessins sur le "
                         "brouillon 3D » décoché, sinon le modèle vidéo recopie la forme du brouillon.")},
             {"texte": _("« Construire l'animation » : le prix est demandé ; PhilCut vérifie la composition puis montre un aperçu "
                         "léger, gratuit, rendu sur ce poste (le moteur choisi, installé une fois). Le plan de l'IA s'affiche, "
                         "une ligne par étape avec ses secondes : chaque étape de votre texte doit y être.")},
             {"texte": _("« Bruitages » : l'IA place les sons de PhilCut sur son plan (pop, boum, machine à écrire, souffle…) ; "
                         "l'aperçu les fait entendre, et ils sont posés avec l'animation sur des pistes de son, chacun modifiable. "
                         "« Caler sur la musique du film » : placez d'abord la ligne rouge où l'animation commencera ; les moments "
                         "forts tombent sur les temps forts de la musique.")},
             {"texte": _("Ecrivez ce qu'il faut changer, « Changer » ; « Version d'avant » revient en arrière. Si PhilCut trouve "
                         "une erreur, « Faire corriger ces erreurs par l'IA ».")},
             {"texte": _("« Fabriquer en qualité et poser… » : sur ce poste (gratuit) ou chez HeyGen ; puis au-dessus du film ou à "
                         "la ligne rouge. Une animation qui remplit tout l'écran : « Insérer à la ligne rouge » (lecture directe, son "
                         "gardé) ; « Poser au-dessus » sert aux animations transparentes.")},
             {"texte": _("« Réduire » ou « Fermer » rangent la fenêtre sans rien perdre : la barre du bas ou le même menu la "
                         "rouvrent telle quelle ; « Nouvelle animation » repart de zéro.")},
         ]},
        {"id": "credits_recharges", "etat": "ok",
         "titre": _("Voir le crédit de chaque IA payante et le recharger"),
         "mots": "credit solde recharger recharge payer compte depense mois claude gemini fal higgsfield heygen clef modele",
         "intro": _("Chaque service payant se paie avec votre compte. PhilCut montre son crédit quand le service le donne, ce qu'il "
                    "y a dépensé ce mois sur ce poste, et ouvre la page de votre compte pour recharger."),
         "etapes": [
             {"texte": _("Fabrique IA › « Crédits et recharges des IA… » : un cadre par service, à quoi il sert, ses modèles, son "
                         "crédit, « Recharger… » et « Connecter… ».")},
             {"texte": _("Dans la Fabrique (plan généré par IA), la ligne de crédit suit le modèle choisi : changer de modèle "
                         "montre le service qui le fabrique et son bouton « Recharger… ».")},
             {"texte": _("Préférences › Assistant et IA : « Recharger… » à côté de chaque clef.")},
             {"texte": _("Si un service répond « crédit épuisé », rien n'est payé et son bouton « Recharger… » passe en rouge.")},
         ]},
        {"id": "realisateur_correcteur", "etat": "ok",
         "titre": _("Laisser le Réalisateur enchaîner et corriger ce qui ne va pas"),
         "mots": "realisateur correcteur defaut remarque relecture corriger refaire plan fiche barbe raccord enchainer automatique",
         "intro": _("Le Réalisateur fait les étapes à votre place et ne s'arrête que sur le brouillon et avant de payer. Le "
                    "correcteur note ce qui ne va pas, trouve la cause et propose une correction avec son prix."),
         "etapes": [
             {"texte": _("Dans l'assistant, première page : laissez cochée « Le Réalisateur enchaîne tout ». Décrivez la scène et "
                         "faites « Suivant » : il prend dans votre bibliothèque ce qui porte le même nom et prépare tout.")},
             {"texte": _("Sur le brouillon : « Tout me va : fabriquer la vidéo », ou « Je corrige d'abord ».")},
             {"texte": _("Après la fabrication, il demande s'il faut faire relire chaque plan par l'IA (environ 0,01 $ par plan) : "
                         "les défauts trouvés s'ajoutent à la liste « Ce qui ne va pas ».")},
             {"texte": _("Vos remarques : arrêtez l'aperçu au bon instant et écrivez ce qui ne va pas, ou écrivez l'instant "
                         "vous-même (« à 0:12 le pilote n'a plus sa barbe »), puis « Ajouter ».")},
             {"texte": _("Choisissez un défaut, « Proposer une correction » : la cause, ce qui sera refait et le prix ; rien ne "
                         "part sans votre accord.")},
             {"texte": _("Deux remarques sur le même personnage ou objet : il propose de l'écrire dans sa fiche (et dans votre "
                         "bibliothèque) pour que ça ne revienne plus.")},
         ]},
        {"id": "brouillon_sequence", "etat": "ok",
         "titre": _("Voir un brouillon de toute la séquence avant de payer la vraie fabrication"),
         "mots": "brouillon animatique apercu essai sequence entiere avant payer gratuit omni 360p ia locale",
         "intro": _("Le brouillon montre la séquence entière, plan après plan, à la bonne durée. Rien n'est posé dans le film : "
                    "on corrige ce qui ne va pas, puis on lance la vraie fabrication."),
         "etapes": [
             {"texte": _("Dans l'assistant, à l'étape « 4. Les images » : « Brouillon de toute la séquence… ».")},
             {"texte": _("« Images et textes, plan par plan » : gratuit et immédiat ; chaque plan montre son image connue, son "
                         "action et sa durée, en fondu vers son image clef.")},
             {"texte": _("« IA vidéo de ce poste » (gratuit, lent) ou « Gemini Omni 360p » (prix demandé) : une vraie vidéo, en "
                         "petite qualité.")},
             {"texte": _("« Revoir le brouillon » le rouvre ; si tout va bien, « Tout me convient : fabriquer la vidéo ».")},
         ]},
        {"id": "pas_a_pas", "etat": "ok",
         "titre": _("Construire une séquence IA pas à pas (un plan à la fois)"),
         "mots": "pas a pas plan par plan derniere image depart suivant enchainer longue video animation plus de 5 secondes "
                 "cadrage brouillon qualite garder prise derive parler parole elle dit levres voix narrer",
         "intro": _("Une vidéo IA longue se construit plan par plan : on fabrique le plan 1, on le regarde, on choisit sa "
                    "dernière image, et elle devient la première image du plan 2. Aucune image n'est inventée à l'avance : ni "
                    "faux lieu, ni objet disparu, ni personne en double. Les fiches des personnes et du lieu restent jointes "
                    "à chaque plan pour que les visages et le décor ne glissent pas."),
         "etapes": [
             {"texte": _("Dans l'assistant, à l'étape « 3. Les plans », laissez cochée « Construire pas à pas (conseillé) », "
                         "puis « Préparer les images » : seule l'image de départ du plan 1 est préparée.")},
             {"texte": _("Regardez cette image (« Corriger le départ… » si besoin), puis « Tout me convient : fabriquer le "
                         "plan 1 ». Un seul plan part ; son prix est sur le bouton.")},
             {"texte": _("Regardez le plan. Il vous convient : « ✓ Garder ce plan… ». Sinon « Une autre prise… » ou « Modifier "
                         "le texte du plan… ».")},
             {"texte": _("PhilCut montre ses quatre dernières images et dit ce qu'on cherche : visages nets, geste fini, lieu "
                         "et tenues justes. Choisissez-en une : la vidéo s'arrête exactement dessus et le plan suivant en "
                         "part.")},
             {"texte": _("Le plan suivant est filmé autrement (de face, de plus près) ? Ecrivez son cadrage : son départ est "
                         "recomposé à partir de l'image choisie, même décor et même tenue (Gemini, environ 0,04 $).")},
             {"texte": _("« Fabriquer le plan 2 », et ainsi de suite. Refaire un plan du milieu défait ceux d'après : leurs "
                         "vidéos restent dans leurs prises.")},
             {"texte": _("Pour que rien ne change : faites le gros plan du visage de chaque personnage dans « Ma bibliothèque » ; "
                         "« Continuité… » fait écrire la liste de ce qui ne doit pas changer (chaise en cuir marron, collier…), "
                         "que vous corrigez ; « Images jointes… » montre ce que le moteur reçoit, dans sa limite.")},
             {"texte": _("Quelqu'un revient dans un plan ? PhilCut le signale : « Faire entrer… » l'ajoute à l'image de départ "
                         "d'après sa fiche, avant la vidéo.")},
             {"texte": _("Quelqu'un parle dans un plan ? « Elle dit… » : écrivez sa phrase, choisissez une voix de votre bibliothèque, écoutez-la. Le plan est fabriqué face à nous ; une fois gardé, « Faire parler » pose la voix et cale les lèvres dessus (sur ce poste gratuit, ou par fal.ai avec le prix). « Retirer la parole » rend le plan muet.")},
             {"texte": _("Pour un brouillon : choisissez un moteur économique à « 3. Les plans », construisez tout, puis « Tout "
                         "refaire avec un autre moteur… » refait la séquence en vraie qualité, plan par plan.")},
         ]},
        {"id": "sequence_continue", "etat": "ok",
         "titre": _("Fabriquer d'un seul tenant les plans d'un même moment (gestes enchaînés)"),
         "mots": "continu seul tenant enchaine gestes moment plusieurs plans un calcul kling multi sequence continue",
         "intro": _("Avec Kling O3 Référence, les plans qui se suivent jusqu'à la prochaine image clef (15 s et six plans au "
                    "plus) sont fabriqués en un seul calcul : les gestes continuent d'un plan à l'autre, sans arrêt ni saut, "
                    "puis la vidéo est coupée en ses plans. Le prix est le même (à la seconde)."),
         "etapes": [
             {"texte": _("Dans l'assistant, à l'étape des images, cochez « Image clef » là où la scène doit être respectée : "
                         "chaque image clef ferme un moment.")},
             {"texte": _("Lancez la vidéo : « Fabrication des plans 2 à 4 d'un seul tenant » ; dans la liste, ⛓ relie les plans "
                         "faits ensemble.")},
             {"texte": _("« Une autre prise… » refait aussi les plans suivants du même calcul (ils partent de sa fin).")},
             {"texte": _("Pour revenir au plan par plan : Edition › Préférences › IA locale, décochez « Faire d'un seul "
                         "calcul les plans d'un même moment ».")},
         ]},
        {"id": "relier_rushes", "etat": "ok",
         "titre": _("Recréer ce qui n'a pas été filmé entre deux rushes (relier deux plans)"),
         "mots": "relier raccord trou manquant pas filme entre deux rushes jonction reconstituer scene image clef keyframe sortie "
                 "attendre",
         "intro": _("La vidéo part de la dernière image du premier rush et arrive exactement sur la première image du suivant : "
                    "deux images réelles. Entre les deux, l'assistant prévoit les images clefs (quelqu'un qui attend, un "
                    "nouveau lieu), créées avec les fiches de vos personnes, objets et véhicules et les photos réelles des lieux, ou "
                    "prises dans un autre rush. Entre deux images clefs, les gestes s'enchaînent sur la vraie vidéo."),
         "etapes": [
             {"texte": _("Clic droit sur le premier des deux plans › « Continuer ce plan avec l'assistant IA… »."),
              "montrer": {"clic_droit": [_("Continuer ce plan avec l'assistant IA…")]}, "fait": "fenetre:DialogueAssistant"},
             {"texte": _("Racontez ce qui s'est passé entre les deux et choisissez « Ce qui n'a pas été filmé entre ce plan et le "
                         "suivant ».")},
             {"texte": _("Qui et quoi : l'image montre avant | après ; vérifiez le cadre de chaque personne, objet ou véhicule.")},
             {"texte": _("Les images : cochez « Image clef » là où la scène doit être respectée ; « Créer… » (dites ce qu'on voit et "
                         "le cadrage) ou « Image de la ligne rouge » pour une vraie image d'un rush.")},
             {"texte": _("Fabriquez, regardez, puis « Poser dans le film » : la reconstitution s'insère entre les deux rushes.")},
         ]},
        {"id": "images_une_a_une", "etat": "ok",
         "titre": _("Avancer image par image et supprimer quelques images d'un rush"),
         "mots": "image par image frame trame avancer reculer supprimer images couper precis une image rush debut fin partie jaune",
         "intro": _("Au-dessus de la timeline, ◀| et |▶ avancent d'une image exactement ; [ et ] choisissent les images à retirer "
                    "(la partie jaune, l'image affichée comprise) ; « Supprimer N image(s) » les retire et recolle la suite."),
         "etapes": [
             {"texte": _("Agrandissez la timeline (+ ou molette) pour bien voir les images.")},
             {"texte": _("◀| ou |▶ (ou les flèches du clavier) jusqu'à la première image à retirer, puis [ .")},
             {"texte": _("|▶ jusqu'à la dernière image à retirer, puis ] (Maj + flèche : une image de plus ou de moins).")},
             {"texte": _("« Supprimer N image(s) » : la suite se recolle. Ctrl+Z revient.")},
         ]},
        {"id": "assistant_musique", "etat": "ok",
         "titre": _("Créer une musique ou une chanson guidé pas à pas (style d'un groupe, voix, paroles, passage lent)"),
         "mots": "assistant musique chanson ballade rock style groupe a la maniere voix feminine chaude paroles tempo lent rapide "
                 "partie deroule reorchestrer morceau guide",
         "intro": _("Dites en quelques mots la musique voulue (« une chanson pop de 2 minutes, joyeuse, avec un passage calme au "
                    "milieu, dans le style d'un de mes morceaux, voix de femme »). L'assistant en déduit trois cartes (style, voix, "
                    "paroles) et le déroulé ; pour chaque carte vous choisissez d'où elle vient, chaque possibilité expliquée. La "
                    "musique est créée partie par partie à son tempo, sur ce poste, puis enchaînée."),
         "etapes": [
             {"texte": _("Fabrique IA › Musique › « Assistant de création : une musique ou une chanson… »."),
              "montrer": {"menu": [_("Fabrique IA"), _("Musique"), _("Assistant de création : une musique ou une chanson, guidé pas à pas…")]},
              "fait": "fenetre:DialogueAssistant"},
             {"texte": _("Ecrivez votre idée (« ✨ Améliorer » si vous voulez), puis « Voir ce qu'il faut ».")},
             {"texte": _("Carte Style : un morceau à vous ou trouvé en ligne, puis « S'en inspirer » (style mesuré) ou « Repartir du "
                         "morceau » (seulement à vous ou libre, déclaré) ; ou le décrire, ou la liste.")},
             {"texte": _("Carte Voix : la voix d'un morceau, « Décrire sa manière de chanter » ou « Garder son timbre » (accord de la "
                         "personne) ; « A changer dans cette voix » : plus féminine, plus chaude… ; ou la décrire, la liste, aucune.")},
             {"texte": _("Le déroulé : une ligne par partie (durée, tempo, énergie, chantée) ; « Recaler les parties » sur la durée totale.")},
             {"texte": _("Les paroles : écrivez-les ou « Ecrire avec l'IA », une balise par partie chantée ; « ✨ Améliorer » propose une "
                         "version, vous choisissez.")},
             {"texte": _("« Créer la musique » : chaque partie à son tempo, puis l'enchaînement. Ecoutez les raccords, « Refaire la "
                         "partie choisie » si besoin, puis « Poser sous la vidéo ».")},
         ]},
        {"id": "assistant_intro", "etat": "ok",
         "titre": _("Créer une intro ou un logo animé guidé pas à pas (logo, style, fond, son)"),
         "mots": "assistant intro logo anime generique ouverture fin titre jingle whoosh impact bruitage fond style cinema guide",
         "intro": _("Dites en quelques mots l'intro voulue (« 3 s style cinéma avec mon logo et un impact »). L'assistant en déduit "
                    "quatre cartes : le logo (un des vôtres, une image, dessiné par l'IA, de la bibliothèque, aucun), le style (un "
                    "modèle animé, sa couleur), le fond (dégradé, uni, images du film, posé sur le film, une image) et le son (bruitage, "
                    "jingle créé sur ce poste, un son à vous). Puis le titre, l'aperçu animé, la fabrication avec le son, et la pose."),
         "etapes": [
             {"texte": _("Fabrique IA › Logo, intro et vignette › « Assistant de création : une intro ou un logo animé… »."),
              "montrer": {"menu": [_("Fabrique IA"), _("Logo, intro et vignette"),
                                   _("Assistant de création : une intro ou un logo animé, guidé pas à pas…")]},
              "fait": "fenetre:DialogueAssistant"},
             {"texte": _("Ecrivez votre idée, puis « Voir ce qu'il faut ».")},
             {"texte": _("Vérifiez les cartes Logo, Style, Fond et Son ; choisissez d'où vient chacun.")},
             {"texte": _("Le titre et le sous-titre (« ✨ Améliorer »), la durée, où la poser : l'aperçu animé suit.")},
             {"texte": _("« Fabriquer l'intro » : regardez-la avec son son, puis « Poser l'intro ». « ☆ Garder ce style d'intro » "
                         "pour refaire la même allure plus tard.")},
         ]},
        {"id": "bibliotheque_creations", "etat": "ok",
         "titre": _("Garder un personnage, un lieu, une voix ou un style pour le réutiliser (ma bibliothèque de créations)"),
         "mots": "bibliotheque garder reutiliser personnage musicien lieu endroit decor objet voix chanteur chanteuse narration style "
                 "nommer musique image fiche creer",
         "intro": _("Ce que vous gardez se réutilise tel quel : la fiche d'un personnage (sans la repayer), un lieu, une voix décrite ou "
                    "son timbre (avec accord), un style nommé, une musique. La bibliothèque est rangée avec vos réglages : elle vous "
                    "suit sur vos autres postes, et servira aussi aux autres logiciels PhilFactory. On n'y range que sur clic."),
         "etapes": [
             {"texte": _("Dans l'assistant de création, « ☆ Garder » sur une carte (ou sur une fiche, à l'étape des images ; ou "
                         "sur la musique créée) : donnez-lui un nom.")},
             {"texte": _("Pour la reprendre : sur une carte, « Dans ma bibliothèque », puis choisissez-la dans la liste.")},
             {"texte": _("Fabrique IA › « Ma bibliothèque de créations… » : voir, chercher, renommer, retirer ; « Nouveau… » pour "
                         "créer un personnage, un musicien, un lieu, une voix, un style ; « Faire sa fiche », « Décrire d'après un "
                         "morceau », « Ecouter un morceau ».")},
             {"texte": _("Style musical, voix, style visuel : « Chercher en ligne… » ouvre la même recherche que pour créer une "
                         "musique (archives libres, YouTube Music, YouTube) ou les extraits vidéo libres ; ce qui est téléchargé "
                         "est écouté ou regardé, puis décrit « à la manière de », jamais copié. Un timbre n'est gardé qu'avec "
                         "l'accord de la personne.")},
             {"texte": _("Un style visuel gardé sert dans l'assistant de création : « Style visuel : » › « Dans ma "
                         "bibliothèque… » ; il est donné à toutes les images et vidéos de la création.")},
         ]},
        {"id": "maj_ia", "etat": "ok",
         "titre": _("Mettre à jour les IA (moteurs et modèles locaux, services cloud)"),
         "mots": "mise a jour maj ia modele moteur version nouvelle ancienne revenir retour arriere essai cloud prix fal retire "
                 "remplace catalogue",
         "intro": _("Les IA changent souvent. Chaque semaine, PhilCut regarde s'il y a du nouveau et le dit dans la barre du bas "
                    "(« ✦ IA : … mise(s) à jour ») ; rien ne s'installe sans vous. Chaque mise à jour est essayée : si l'essai "
                    "rate, l'ancienne version revient toute seule. Les IA cloud, elles, se mettent à jour chez leur fournisseur : "
                    "PhilCut relit leur adresse et leur prix, et remplace un service retiré en vous le disant."),
         "etapes": [
             {"texte": _("Aide › « Mises à jour des IA (locales et cloud)… » (ou le bouton dans la barre du bas)."),
              "montrer": {"menu": [_("Aide"), _("Mises à jour des IA (locales et cloud)…")]},
              "fait": "fenetre:DialogueMajIA"},
             {"texte": _("Onglet « Sur ce poste » : cochez ce que vous voulez, « Mettre à jour la sélection ». Le téléchargement "
                         "continue si vous fermez ou réduisez la fenêtre.")},
             {"texte": _("Les moteurs passent en tête de liste : mettez-les à jour avant leurs modèles. Exemple : le nouveau moteur "
                         "« voix » lit les nouvelles voix de synthèse, l'ancien ne les lit pas.")},
             {"texte": _("Si une IA marche moins bien : « Revenir » dans « Anciennes versions gardées ». « Libérer la place » "
                         "efface ces anciennes versions.")},
             {"texte": _("Onglet « Dans le cloud » : chaque service, à quoi il sert, son prix indicatif et son état. Le prix est "
                         "toujours redemandé avant de payer.")},
             {"texte": _("Pour ne plus chercher chaque semaine : Préférences › IA locale, décochez « Chercher les mises à jour "
                         "des IA ».")},
         ]},
        {"id": "personnages", "etat": "ok",
         "titre": _("Garder le même personnage d'un plan à l'autre (Séquence IA)"),
         "mots": "personnage personne jouer parler replique dialogue visage acteur histoire sequence ressemblant fidele identique "
                 "fiche planche reference kling enchainer raccord table traverse",
         "intro": _("Une seule image de départ ne suffit pas : le moteur invente le reste et le visage dérive. Quatre verrous : la "
                    "fiche du personnage (face, profil, en pied), l'image de départ, l'image d'arrivée, et le moteur « Kling O3 "
                    "Référence » qui garde le visage ; chaque plan démarre sur la dernière image du précédent. Seulement des "
                    "personnes d'accord, jamais une célébrité."),
         "etapes": [
             {"texte": _("Fabrique IA › Vidéo › « Histoire en plusieurs plans (Séquence IA)… » : écrivez la scène, une action "
                         "simple par plan."),
              "montrer": {"menu": [_("Fabrique IA"), _("Vidéo"), _("Histoire en plusieurs plans (Séquence IA)…")]},
              "fait": "fenetre:DialogueSequence"},
             {"texte": _("Onglet des personnages : cliquez la ligne › « Images du personnage… » (une image nette de face, bien "
                         "éclairée), puis « Fiche personnage… » : regardez la planche avant de la garder.")},
             {"texte": _("Moteur « Kling O3 Référence : personnage fidèle (fal) » ; laissez cochées « Image de départ » et « Image "
                         "d'arrivée et fiche personnage » : le plan doit rejoindre la pose finale, il ne traverse plus la table.")},
             {"texte": _("Dans chaque plan, « Enchaîner » (coché d'office) : le plan démarre sur la dernière image du précédent. "
                         "Jusqu'à 15 s par plan ; le prix total est demandé avant l'envoi.")},
             {"texte": _("Un plan raté ? Refaites seulement celui-là ; les suivants repartent de sa nouvelle dernière image.")},
         ]},
        {"id": "rallonger", "etat": "ok",
         "titre": _("Rallonger un rush ou créer sa suite (même personnage)"),
         "mots": "rallonger prolonger allonger suite continuer fin rush plan plus long 6 secondes duree extend",
         "intro": _("La suite démarre sur la dernière image exacte du plan : le raccord est parfait. Sur ce poste (gratuit, moins "
                    "fidèle) ou par le cloud (Kling O3 Référence : les personnes et objets du plan sont gardés, jusqu'à 15 s, prix "
                    "demandé avant). Plus long encore : prolongez le morceau posé, il repart de sa propre fin."),
         "etapes": [
             {"texte": _("Cliquez le plan dans la timeline."), "fait": "plan_choisi"},
             {"texte": _("Clic droit sur le plan › « Prolonger ce plan (image tenue, ralenti ou IA)… »."),
              "montrer": {"clic_droit": [_("Prolonger ce plan (image tenue, ralenti ou IA)…")]}, "fait": "fenetre:DialogueProlonger"},
             {"texte": _("« Comment » : « Prolongé par l'IA cloud, fidèle » ; la durée (jusqu'à 15 s) ; « Suite » : ce qui se passe "
                         "ensuite, dans votre langue (l'anglais envoyé reste visible et modifiable).")},
             {"texte": _("« Fabriquer », regardez, puis « Poser dans le film » : la suite du montage est décalée, Ctrl+Z l'enlève.")},
         ]},
        {"id": "credit_ia", "etat": "ok",
         "titre": _("Voir le crédit restant chez l'IA et le recharger"),
         "mots": "credit solde reste argent recharger payer compte fal gemini prix cout budget",
         "intro": _("Les fenêtres qui paient un calcul (Séquence IA, Prolonger, Faire parler) montrent le crédit fal.ai restant et "
                    "un bouton « Recharger… » qui ouvre votre compte. Google ne donne pas le solde d'une clef Gemini : le bouton "
                    "ouvre le suivi des dépenses."),
         "etapes": [
             {"texte": _("Ouvrez par exemple la Séquence IA, choisissez un moteur fal.ai : la ligne « Crédit fal.ai restant » "
                         "apparaît sous le prix.")},
             {"texte": _("« Recharger… » ouvre la page de facturation de fal.ai dans le navigateur ; le solde se relit à la "
                         "prochaine ouverture de la fenêtre.")},
         ]},
        {"id": "liaison", "etat": "ok",
         "titre": _("Lier deux rushes par un plan de passage"),
         "mots": "liaison lier raccord passage transition entre deux rushes plans enchainer vide trou",
         "intro": _("Un plan de liaison part de la dernière image du premier rush et arrive à la première image du suivant. "
                    "PhilCut mesure les deux images et propose des passages ; une IA peut aussi les regarder pour proposer mieux. "
                    "Trois façons de fabriquer : transition 3D (gratuite), IA de ce poste (gratuite), Gemini Omni (prix annoncé)."),
         "etapes": [
             {"texte": _("Cliquez le premier des deux plans dans la timeline (ou faites un clic droit dans le vide entre eux : "
                         "« Remplir ce vide par un plan de liaison… »)."), "fait": "plan_choisi"},
             {"texte": _("Clic droit sur ce plan › « Plan de liaison avec le plan suivant… ». La fenêtre montre les deux images "
                         "du raccord et des propositions."),
              "montrer": {"clic_droit": [_("Plan de liaison avec le plan suivant…")]}, "fait": "fenetre:DialogueLiaison"},
             {"texte": _("Ou par le menu : Montage › Pistes et passage choisi › « Plan de liaison entre deux plans… » (la ligne "
                         "rouge sur le premier plan)."),
              "montrer": {"menu": [_("Montage"), _("Pistes et passage choisi (partie jaune)"), _("Plan de liaison entre deux plans…")]},
              "fait": "fenetre:DialogueLiaison"},
             {"texte": _("Choisissez une proposition, ou « Analyser avec l'IA de ce poste » pour des idées qui tiennent compte de ce "
                         "que montrent les images. La consigne reste modifiable.")},
             {"texte": _("Choisissez comment fabriquer, cochez l'accord des personnes visibles si c'est une IA, puis « Fabriquer le "
                         "plan ». Regardez le résultat ; refabriquez si besoin.")},
             {"texte": _("« Poser entre les deux plans » : la suite du film se décale d'autant. Edition › Annuler revient en arrière."),
              "fait": "liaison"},
         ]},
        {"id": "narration", "etat": "ok",
         "titre": _("Illustrer ce qui est dit : vidéo de narration"),
         "mots": "narration illustrer voix off explication images plans b-roll presentateur commentaire explicative tuto",
         "intro": _("La voix d'abord : PhilCut la transcrit sur ce poste, la découpe en idées et propose une image animée pour "
                    "chacune, posée exactement sous les mots. Un présentateur inventé peut apparaître et dire la voix. "
                    "Fabrication par le cloud, prix total demandé avant."),
         "etapes": [
             {"texte": _("Posez la voix (piste Voix : enregistrement, voix IA…), puis clic droit dessus › « Illustrer ce qui est dit "
                         "(vidéo de narration)… », ou Fabrique IA › Vidéo › « Vidéo de narration d'après ce qui est dit… »."),
              "montrer": {"menu": [_("Fabrique IA"), _("Vidéo"), _("Vidéo de narration d'après ce qui est dit…")]},
              "fait": "fenetre:DialogueNarration"},
             {"texte": _("« Ecouter et découper » : la voix est transcrite et coupée en idées de 2 à 8 secondes.")},
             {"texte": _("Choisissez le rendu ; cochez « Un présentateur… » si vous voulez le voir parler par moments (une image, ou "
                         "« Le créer avec Gemini »).")},
             {"texte": _("Relisez les images proposées (modifiables), ou « Idées d'images avec l'IA ».")},
             {"texte": _("Choisissez le moteur, « Fabriquer les plans » (prix demandé), regardez chaque ligne, puis « Poser sous les "
                         "mots ». Edition › Annuler pour revenir.")},
         ]},
        {"id": "clip_groupe", "etat": "ok",
         "titre": _("Créer le clip d'un groupe d'après une chanson"),
         "mots": "clip groupe concert scene chanson musique musiciens chanteur batteur guitariste video clip dessin anime refrain",
         "intro": _("PhilCut écoute la chanson (tempo, mesures, intro, couplets, refrains, voix), invente le groupe et propose les "
                    "plans calés sur les mesures : 6 à 10 s, environ un plan sur quatre où l'on voit chanter (lèvres synchronisées, "
                    "sur ce poste d'abord), les autres en ambiance, instruments en partie cachés. Vous corrigez tout ; la "
                    "fabrication passe par le cloud, prix total demandé avant. Musiciens inventés ou les vôtres (d'accord), "
                    "jamais un groupe connu."),
         "etapes": [
             {"texte": _("Clic droit sur la chanson dans la timeline › « Créer le clip du groupe d'après ce morceau… » (ou Fabrique "
                         "IA › Vidéo › « Clip de groupe d'après une chanson… »). Depuis la Fabrique musique : ligne « Clip vidéo » "
                         "avant de créer, la fenêtre s'ouvre quand le morceau est posé."),
              "montrer": {"menu": [_("Fabrique IA"), _("Vidéo"), _("Clip de groupe d'après une chanson…")]},
              "fait": "fenetre:DialogueClipGroupe"},
             {"texte": _("« Ecouter le morceau » : la bande de couleurs montre les parties ; gardez « Séparer la voix » pour que le "
                         "chanteur chante au bon moment.")},
             {"texte": _("Lieu (concert ou ailleurs), dessin animé ou non ; décrivez les musiciens comme vous les voulez.")},
             {"texte": _("Relisez les plans (modifiables), ou « Idées avec l'IA » ; gardez « Un refrain qui revient reprend les "
                         "plans du premier » pour payer moins.")},
             {"texte": _("Choisissez le moteur, cochez la case des musiciens (inventés, ou les vôtres et d'accord), « Fabriquer les plans » (prix demandé). Vous pouvez "
                         "fermer : la barre du bas suit.")},
             {"texte": _("Cliquez chaque ligne pour regarder le plan. Lèvres ratées : « Refaire les lèvres de ce plan » (gratuit "
                         "sur ce poste), ou « Lèvres par le cloud… ».")},
             {"texte": _("« Poser le clip sous la chanson » (les plans sont remis au format du projet pour une lecture fluide), "
                         "ou « Enregistrer le clip avec la chanson… » pour un fichier à part. Edition › Annuler pour revenir.")},
         ]},
        {"id": "ma_voix", "etat": "ok",                  # 1.3.13 (Philippe, 27/11)
         "titre": _("Faire dire un texte avec ma voix, sans l'enregistrer"),
         "mots": "ma voix cloner voix texte dire lire narration voix off continuer enregistrer bibliotheque variante calme",
         "intro": _("PhilCut écoute 10 à 15 s de votre voix et dit ensuite n'importe quel texte avec elle, sur ce poste, "
                    "gratuitement : il reprend le timbre et la manière de parler de l'extrait, il ne prolonge pas l'enregistrement. "
                    "Votre voix, ou celle d'une personne d'accord ; jamais une personne connue."),
         "etapes": [
             {"texte": _("Enregistrez une fois 10 à 15 s de vous qui parlez naturellement, au calme, sans musique, avec le ton "
                         "voulu (Voix › « Enregistrer une voix off au micro… »).")},
             {"texte": _("Voix › « Continuer avec ma voix… » : prenez le plan ou le fichier, cochez « C'est ma voix », puis "
                         "« ☆ Garder cette voix… » (nom « Ma voix » ; une variante comme « calme » ou « enjouée » si vous voulez)."),
              "fait": "fenetre:DialogueVoixSuite"},
             {"texte": _("Ensuite, plus d'extrait à chercher : choisissez-la dans « Voix gardée », tapez le texte, « Fabriquer la "
                         "voix », écoutez, « Poser dans le film ».")},
             {"texte": _("Pour un long texte : Voix › « Voix off lue par une voix de synthèse… » ; vos voix gardées sont en tête "
                         "de la liste « Voix ». Mettez des points plutôt que de longues virgules.")},
         ]},
        {"id": "piloter", "etat": "ok",                  # 1.4.0 (Philippe, 27/11)
         "titre": _("Monter en le disant : « Dites-le en clair »"),
         "mots": "dites le en clair piloter ia phrase commande supprimer plan ordre deplacer raccourcir piste trous claude",
         "intro": _("Une phrase devient des actions de montage : supprimer ou déplacer un plan, changer l'ordre, raccourcir, "
                    "dupliquer, retirer une partie, refermer les trous, régler une piste, le son d'un plan, en plus de la musique, "
                    "des textes, des effets et de l'étalonnage. Rien n'est fait sans votre clic, et un seul Annuler défait tout."),
         "etapes": [
             {"texte": _("Ouvrez « Dites-le en clair… » et écrivez, par exemple : « mets le plan 3 en premier, supprime le plan 5 "
                         "et referme les trous »."), "fait": "fenetre:DialogueCommande"},
             {"texte": _("Choisissez qui comprend : sans IA (les demandes simples), l'IA de ce poste (gratuit), ou Claude ou Gemini "
                         "avec votre clef (coût affiché), qui voient tout le montage : médias, pistes, plans numérotés.")},
             {"texte": _("Lisez la liste des actions, décochez celles que vous ne voulez pas, puis faites-les. Une piste "
                         "verrouillée n'est jamais modifiée. Edition › Annuler défait tout d'un coup.")},
         ]},
        {"id": "volume_film", "etat": "ok",              # 1.4.1 (Philippe, 27/11)
         "titre": _("Mettre le film au bon volume (LUFS)"),
         "mots": "volume son lufs niveau fort faible youtube instagram television ebur128 normaliser crete sature cible",
         "intro": _("Le volume d'un film se mesure en LUFS (norme EBU R128). YouTube et Instagram visent -14 LUFS, la télévision "
                    "-23. PhilCut mesure le film sur ce poste, gratuitement, et l'export le ramène à la cible."),
         "etapes": [
             {"texte": _("Sans rien sélectionner, l'Inspecteur montre « Volume du film » : choisissez la cible, puis « Mesurer le "
                         "volume du film ». La mesure tourne en arrière-plan (barre du bas).")},
             {"texte": _("Dans la barre du bas, « ♪ … LUFS » donne le volume sur 3 s à la ligne rouge pendant la lecture, et celui du "
                         "film entier : vert au bon niveau, jaune trop faible, orange trop fort, rouge si les crêtes saturent. Un clic "
                         "ouvre le même menu (mesurer, cible).")},
             {"texte": _("A l'export, le film est ramené à sa cible, et le volume du fichier fait est mesuré et affiché. Préférences "
                         "› Export : décochez « Ramener le volume du film à la cible » pour le laisser tel quel ; PhilCut prévient "
                         "alors s'il est loin de la cible, avec « Corriger ».")},
         ]},
        {"id": "multicam", "etat": "ok",                 # 1.4.2 (Philippe, 27/11)
         "titre": _("Monter plusieurs caméras du même moment (multicaméra)"),
         "mots": "multicamera multicam angles cameras gopro telephone lunettes synchroniser caler son mosaique vol cockpit",
         "intro": _("Jusqu'à 4 caméras du même moment (GoPro du cockpit, téléphone, lunettes) : PhilCut les cale entre elles par le "
                    "son, sinon par l'heure des fichiers, puis vous choisissez l'angle dans une mosaïque pendant la lecture. Une "
                    "seule source son court sous tous les angles."),
         "etapes": [
             {"texte": _("Dans la colonne des médias, choisissez 2 à 4 vidéos (Ctrl-clic), clic droit › « Synchroniser en "
                         "multicaméra » (ou Montage › Montage automatique › Multicaméra).")},
             {"texte": _("« Caler les angles » (sur ce poste, gratuit). Corrigez un décalage à la main si besoin, choisissez l'angle "
                         "principal (première ligne) et le son du film, puis « Créer le plan multicaméra »."),
              "fait": "fenetre:DialogueMulticam"},
             {"texte": _("La mosaïque s'ouvre : lancez la lecture et cliquez l'angle voulu (ou touches 1 à 4) ; le cadre rouge montre "
                         "l'angle à l'écran. « Proposer les angles » fait un premier montage que vous corrigez."),
              "fait": "fenetre:DialogueMosaique"},
             {"texte": _("Chaque coupe est un plan normal : clic droit › « Changer d'angle » ou « Mosaïque multicaméra… ». Edition › "
                         "Annuler défait chaque coupe.")},
         ]},
        {"id": "levres", "etat": "ok",
         "titre": _("Faire parler un personnage sur ma voix (lèvres synchronisées)"),
         "mots": "levres bouche parler synchroniser lipsync personnage presentateur avatar chanter chanteur voix doublage",
         "intro": _("Le son d'abord : posez la voix (ou la chanson) sur la timeline, puis le moteur fabrique les lèvres dessus. "
                    "Un plan déjà fait garde tout sauf la bouche ; une image du personnage devient une vidéo complète. Calcul par "
                    "fal.ai (clef à connecter une fois), prix annoncé avant. Jamais une personnalité."),
         "etapes": [
             {"texte": _("Posez la voix sous le plan (piste Voix : enregistrement, voix IA, « Continuer avec ma voix »…).")},
             {"texte": _("Un plan déjà fait : clic droit sur le plan › « Faire parler ce plan sur le son dessous… ». Une image : "
                         "Fabrique IA › Vidéo › « Personnage qui parle (une image et votre son)… »."),
              "montrer": {"clic_droit": [_("Faire parler ce plan sur le son dessous…")]}, "fait": "fenetre:DialogueLevres"},
             {"texte": _("Vérifiez la ligne bleue « Son : ce qui passe de … à … ». Musique derrière ou chanson : cochez « Isoler "
                         "d'abord la voix ».")},
             {"texte": _("Choisissez le moteur (le prix s'affiche), cochez la case du visage, puis « Faire parler ». Vous pouvez "
                         "fermer la fenêtre : la barre du bas suit le calcul.")},
             {"texte": _("Regardez le résultat, puis « Poser à la place du plan » (ou « au-dessus du film ») : le son reste celui "
                         "de la timeline. Edition › Annuler pour revenir.")},
             {"texte": _("Gratuit sur ce poste (Windows, carte NVIDIA de 8 Go) : installez une fois « Lèvres synchronisées sur ce "
                         "poste » dans Edition › Préférences › IA locale (environ 9 Go), puis choisissez le moteur « LatentSync 1.5 "
                         "sur ce poste ».")},
         ]},
        {"id": "musique_maniere", "etat": "ok",
         "titre": _("Créer une musique à la manière de… (style, voix, passage d'un morceau)"),
         "mots": "musique maniere style comme metal compositeur groupe chanteur voix chanter inspirer passage refrain morceau decrire",
         "intro": _("La Fabrique musique crée sur ce poste, gratuitement. « À la manière de » décrit un style ou une manière de "
                    "chanter, jamais un nom ni une voix copiée ; la liste s'enrichit en ligne. On peut aussi s'inspirer d'un passage "
                    "d'un morceau, ou décrire la voix d'une chanson."),
         "etapes": [
             {"texte": _("Fabrique IA › Musique › « Créer une musique par IA (Fabrique musique)… »."),
              "montrer": {"menu": [_("Fabrique IA"), _("Musique"), _("Créer une musique par IA (Fabrique musique)…")]},
              "fait": "fenetre:DialogueFabriqueMusique"},
             {"texte": _("Ligne Phrase › « Style « à la manière de »… » : choisissez une famille ou tapez (« metal », « Einaudi »…), "
                         "double-cliquez un nom. Absent de la liste ? « Utiliser », puis « Améliorer avec l'IA ».")},
             {"texte": _("Ligne Voix › « Mes voix… » : vos voix gardées et leurs variantes, ou la branche « À la manière de "
                         "(catalogue) » ; « Nouvelle voix » décrit la voix d'un morceau (PhilCut l'isole de la musique et la décrit).")},
             {"texte": _("« S'inspirer d'un morceau » › Choisir un morceau : un fichier, ou en ligne (« S'inspirer de ce morceau » "
                         "télécharge tout seul ; « Plus de résultats » si besoin). Gardez tout le morceau ou seulement un passage.")},
             {"texte": _("Relisez la consigne anglaise en bas, puis « Créer la musique ».")},
         ]},
        {"id": "mes_voix", "etat": "ok",
         "titre": _("Mes voix : une voix, ses variantes (chaude, aiguë, rapide…), une voix réelle"),
         "mots": "voix variante famille modele principal chaude aigue rapide reel reelle timbre chanteur chanteuse groupe "
                 "archangel maniere preecoute ecouter reglages curseurs",
         "intro": _("Une voix gardée est un modèle principal ; ses variantes (chaude, aiguë, rapide…) partent de lui. Une voix "
                    "réelle (la vôtre, ou celle d'une personne d'accord) donne aussi son timbre. Ecrire « à la manière d'Archangel, "
                    "voix chaude » dans la phrase prend la voix et sa variante."),
         "etapes": [
             {"texte": _("Fabrique IA › Musique › « Créer une musique par IA (Fabrique musique)… », puis ligne Voix › « Mes voix… »."),
              "montrer": {"menu": [_("Fabrique IA"), _("Musique"), _("Créer une musique par IA (Fabrique musique)…")]},
              "fait": "fenetre:DialogueMesVoix"},
             {"texte": _("« Nouvelle voix » : d'après un morceau (manière décrite) ou voix réelle (fichier, timeline, micro, en ligne) ; "
                         "PhilCut sépare la voix de la musique, la mesure et la garde comme modèle principal.")},
             {"texte": _("« + Ajouter une variante » : chaude, aiguë, rapide… ; réglez les curseurs, puis « Garder comme variante… ».")},
             {"texte": _("Un clic écoute l'extrait gardé ; « ▶ Pré-écouter » le fabrique une fois (sur ce poste, ou par le cloud avec "
                         "le prix demandé).")},
             {"texte": _("Double-clic : la voix est prise. Des curseurs changés sans « Garder » ne valent que pour ce morceau.")},
         ]},
        {"id": "pantin", "etat": "ok",
         "titre": _("Personnage animé (pantin) : il bouge, il parle"),
         "mots": "personnage anime pantin cartoon marionnette squelette articulation bouche voix synchro levres rhubarb mouvement saluer marcher sauter expression photo explainer infographics dessin anime",
         "intro": _("Un personnage découpé en pièces (tête, buste, bras, jambes) qui tournent autour de leurs articulations, comme "
                    "dans les vidéos d'explication : il fait des gestes, change d'expression, et sa bouche suit la voix. Tout se "
                    "modifie à tout moment."),
         "etapes": [
             {"texte": _("Fabrique IA › Animation (motion design) › « Personnage animé (pantin) : il bouge, il parle… ».")},
             {"texte": _("Onglet Personnages › « + Nouveau personnage » : créé par l'IA (décrivez-le, choisissez le style) ou depuis "
                         "une photo (seulement une personne d'accord, ou vous-même : cochez la case). Gemini le dessine en pose en "
                         "T, puis ses yeux et ses bouches ; environ 0,09 $, prix montré avant. Il est gardé dans « Mes "
                         "personnages » pour d'autres scènes.")},
             {"texte": _("« Squelette… » montre le dessin : glissez les points jaunes sur les articulations et les carrés bleus "
                         "sur les yeux et la bouche, puis « Appliquer le squelette » : les pièces sont redécoupées.")},
             {"texte": _("Place et taille avec les curseurs ; « Noter la place à cet instant » à deux moments différents fait "
                         "traverser l'image au personnage (avec « Marcher », il marche en avançant).")},
             {"texte": _("Onglet Mouvements : placez le curseur de temps, choisissez un mouvement (saluer, marcher, montrer, "
                         "sauter…), « Ajouter à cet instant » ; début et durée se changent dans la liste. Les mouvements "
                         "s'enchaînent en douceur.")},
             {"texte": _("Onglet Visage : expressions à poser à un instant ; les yeux clignent tout seuls. « Voix… » : un fichier, "
                         "la partie en jaune du film, ou un texte lu par la voix de synthèse ; puis « Synchroniser les bouches » "
                         "(Rhubarb Lip Sync, gratuit, installé une fois par Aide › Mises à jour des IA).")},
             {"texte": _("Onglet Scène : format, durée, fond (couleur, image, ou transparent pour poser le personnage sur le film). "
                         "« ▶ Lire » montre exactement la vidéo finale.")},
             {"texte": _("« Fabriquer et poser… » : la vidéo est calculée sur ce poste (gratuit), vous la regardez, puis vous la "
                         "posez. Plus tard, « Modifier la création IA » sur le média rouvre la scène telle qu'elle était.")},
         ]},
        {"id": "motion_film", "etat": "ok",
         "titre": _("Motion long, comme un film : un seul texte, plusieurs plans"),
         "mots": "film motion long plans plan par plan histoire texte decoupage raccord suite derniere image personnages decor portrait",
         "intro": _("L'IA découpe votre texte en plans ; PhilCut les fabrique un par un, et chacun peut repartir de la dernière image du "
                    "précédent. Le découpage n'a pas encore été essayé avec tous les genres de films : relisez-le."),
         "etapes": [
             {"texte": _("Dans Motion design, ajoutez vos photos de lieux (choix « Décor ou image entière ») et vos objets détourés ; les personnes sont "
                         "prises dans votre bibliothèque, par leur nom.")},
             {"texte": _("Collez tout votre texte, cochez « Motion long, comme un film », puis « Découper en plans ».")},
             {"texte": _("Relisez chaque plan : le texte, la durée, l'image de départ. Puis « Fabriquer le plan 1 » : le prix est sur le bouton.")},
             {"texte": _("Regardez, refaites si besoin, passez au suivant. A la fin : « Poser le film à la ligne rouge ».")},
         ]},
        {"id": "reprendre_creation", "etat": "ok",
         "titre": _("Reprendre une création en cours (après une fermeture ou un plantage)"),
         "mots": "reprendre creation en cours plantage perdu fermer sauvegarde musique clip groupe motion assistant retrouver",
         "intro": _("La Fabrique musique, l'assistant (musique ou vidéo), le clip de groupe et le motion design IA sont gardés à "
                    "chaque changement : rien de ce qui est fait ou payé n'est perdu."),
         "etapes": [
             {"texte": _("Fabrique IA › « Reprendre une création en cours… »."),
              "montrer": {"menu": [_("Fabrique IA"), _("Reprendre une création en cours…")]}},
             {"texte": _("Choisissez la création (genre, titre, date) : elle rouvre là où vous en étiez ; continuez.")},
         ]},
        {"id": "groupe_musique", "etat": "ok",
         "titre": _("Mon groupe : son style et sa voix dans la Fabrique musique, ses musiciens dans le clip"),
         "mots": "groupe musique style voix chanteur chanteuse musiciens clip archangel bibliotheque",
         "intro": _("Un groupe gardé (clip de groupe › « ☆ Garder ce groupe… », qui reprend d'office la voix de même nom de la bibliothèque) donne son style et la voix "
                    "de son chanteur ou de sa chanteuse ; tout reste modifiable."),
         "etapes": [
             {"texte": _("Fabrique IA › Musique › « Créer une musique par IA (Fabrique musique)… »."),
              "montrer": {"menu": [_("Fabrique IA"), _("Musique"), _("Créer une musique par IA (Fabrique musique)…")]},
              "fait": "fenetre:DialogueFabriqueMusique"},
             {"texte": _("En haut : « Mon groupe… » ; le style et la voix du groupe se posent sur la fiche.")},
             {"texte": _("Choisissez « Clip » en bas de la fiche : après la création, le clip de groupe s'ouvre avec ses musiciens.")},
         ]},
        {"id": "voix_retouches", "etat": "ok",
         "titre": _("Retoucher une voix (studio, narration, plus grave ou plus aiguë) et l'entendre"),
         "mots": "voix retouche studio narration diction grave aigu timbre feminine masculine changer transformer ecouter "
                 "ameliorer radio echo appliquer rush plans",
         "intro": _("Les retouches se posent sur le plan et se rendent à l'export ; « Ecouter » fait entendre 15 s avec elles, à "
                    "partir de la ligne rouge. Un seul traitement complet à la fois (studio, narration…) : en cocher un remplace "
                    "l'autre ; les petites retouches (plus grave, plus chaude, « s » qui sifflent…) s'ajoutent. Pour changer "
                    "vraiment la voix (masculine, féminine, enfant), « Transformer la voix… »."),
         "etapes": [
             {"texte": _("Cliquez le plan de la voix dans la timeline (piste Voix, ou un rush avec du son)."), "fait": "plan_choisi"},
             {"texte": _("Inspecteur (volet de droite), groupe « Voix et son » : cochez les retouches voulues.")},
             {"texte": _("« ▶ Ecouter avec ces retouches » : 15 s jouées depuis la ligne rouge ; second clic pour arrêter. Depuis le "
                         "bouton « Voix et son » de la barre, choisir une retouche la fait entendre aussitôt.")},
             {"texte": _("« Appliquer à… » : les mêmes retouches sur les plans sélectionnés, toute la piste, ou tous les plans du "
                         "même rush (Ctrl+Z pour revenir).")},
         ]},
        {"id": "voix_transformer", "etat": "ok",
         "titre": _("Transformer une voix : plus grave, plus aiguë, masculine, féminine, enfant"),
         "mots": "voix transformer changer grave aigue masculine feminine homme femme enfant timbre hauteur narrateur diction",
         "intro": _("Sur ce poste : hauteur et timbre réglés, gratuit, s'entend aussitôt (un peu artificiel si on force). IA cloud : "
                    "la voix est redite par une voix toute faite avec vos intonations, plus naturel (0,30 $ la minute, prix "
                    "demandé). Seulement votre voix ou celle d'une personne d'accord."),
         "etapes": [
             {"texte": _("Cliquez le plan de la voix dans la timeline."), "fait": "plan_choisi"},
             {"texte": _("Inspecteur › « Voix et son » › « Transformer la voix… » (ou bouton Voix et son de la barre)."),
              "fait": "fenetre:DialogueVoixTransfo"},
             {"texte": _("Sur ce poste : choisissez « Plus masculine », « Plus féminine »… ou réglez hauteur et timbre, « ▶ Ecouter », "
                         "puis « Appliquer au plan ».")},
             {"texte": _("Par l'IA cloud : choisissez la nouvelle voix, cochez l'accord, « Transformer », écoutez, puis « Poser sur "
                         "la piste Voix » (le son d'origine du plan est coupé ; Ctrl+Z pour revenir).")},
         ]},
        {"id": "suivre_element", "etat": "ok",
         "titre": _("Une flèche, un texte ou un goodie qui suit une personne ou un objet"),
         "mots": "fleche suivre suit accrocher goodie texte etiquette personne objet avion voiture narration montrer designer",
         "intro": _("Un élément posé (flèche, étiquette, goodie, image) peut suivre une personne ou un objet du plan : il se déplace "
                    "avec lui, à l'export comme à l'aperçu."),
         "etapes": [
             {"texte": _("Posez la flèche (bouton Goodies) ou le texte au-dessus du plan, au moment voulu.")},
             {"texte": _("Clic droit sur l'élément dans la timeline › « Accrocher à une personne (suit ses mouvements)… ».")},
             {"texte": _("La personne est trouvée seule ; pour un objet (avion, voiture), tracez un cadre autour à la souris, puis OK : "
                         "la barre du bas suit le calcul.")},
             {"texte": _("Pour un suivi précis (le sujet se tourne, se cache un instant, change de taille) : cochez « Suivi précis par "
                         "l'IA cloud » avant OK ; le prix (quelques centimes) est demandé. Pour une zone floutée : Inspecteur › « Suivre "
                         "précisément (IA cloud) ».")},
             {"texte": _("Il décroche à un moment ? Clic droit sur l'élément › « Décrocher (position fixe) », puis accrochez-le à nouveau.")},
         ]},
        {"id": "tampons_son", "etat": "ok",
         "titre": _("Créer un tampon IA avec un vrai son (voix, tambour, cymbales…)"),
         "mots": "tampon ia son bruitage bruit tambour cymbale voix commentateur gemini cloud victoire animation",
         "intro": _("La phrase d'image ne fait aucun son : le son se décrit à part. « Son : IA cloud » fabrique les bruitages "
                    "d'après la vidéo du tampon (fal.ai, environ 0,001 $ la seconde) et fait dire la phrase par la voix Gemini, "
                    "dans le style choisi. Sur ce poste, gratuit, les sons sont plus simples."),
         "etapes": [
             {"texte": _("Menu Montage › « Tampons vidéo… », onglet « Tampons IA » ; choisissez un modèle.")},
             {"texte": _("« Phrase dite » : les mots dits à voix haute (« Victoire ! »). « Son décrit » : les bruitages (« roulement "
                         "de tambour, quelques cymbales »). Ecrit dans la phrase d'image, le son y est retiré et passé à « Son décrit ».")},
             {"texte": _("« Son » : « IA cloud : voix Gemini, bruitages d'après la vidéo » ; le prix est demandé, le crédit fal.ai "
                         "restant s'affiche.")},
             {"texte": _("« Créer ce tampon » : il rejoint « Ma bibliothèque » ; « ▶ Écouter » pour l'entendre.")},
         ]},
        {"id": "voix_musique", "etat": "ok",
         "titre": _("Retirer la voix d'une musique (garder la musique)"),
         "mots": "retirer enlever voix chant musique instrumental karaoke separer bruit vent ambiance isoler",
         "intro": _("PhilCut sépare le son en voix, musique et bruits de fond, sur ce poste. Les trois pistes ensemble redonnent le "
                    "son d'origine : on garde ce qu'on veut. Il faut une fois le modèle « Séparer voix, musique et bruits » "
                    "(Préférences › IA locale, environ 170 Mo)."),
         "etapes": [
             {"texte": _("Cliquez le plan (ou la musique) dans la timeline."), "fait": "plan_choisi"},
             {"texte": _("Clic droit sur le plan › « Séparer voix, musique et bruits… »."),
              "montrer": {"clic_droit": [_("Séparer voix, musique et bruits…")]}, "fait": "fenetre:DialogueSeparation"},
             {"texte": _("« Retirer la voix » (ou « Garder la voix seule », ou « Les trois pistes »), puis « Séparer » : la progression "
                         "s'affiche. Ecoutez chaque piste.")},
             {"texte": _("« Poser dans le film » : les pistes se posent sous le plan, le son d'origine est coupé. Edition › Annuler "
                         "pour revenir."), "fait": "separe"},
             {"texte": _("Pour un fichier qui n'est pas dans le film : Fabrique IA › Musique › « Séparer voix, musique et bruits… »."),
              "montrer": {"menu": [_("Fabrique IA"), _("Musique"), _("Séparer voix, musique et bruits…")]}},
         ]},
        {"id": "instruments", "etat": "ok",
         "titre": _("Séparer les instruments d'une musique (guitare, violon, batterie…)"),
         "mots": "separer instrument guitare violon piano batterie basse cordes piste isoler deformer retirer baisser musique",
         "intro": _("PhilCut met chaque famille d'instruments sur sa piste, sur ce poste, gratuitement. Le modèle DeFormer (Préférences › IA "
                    "locale) est réservé à un usage non commercial."),
         "etapes": [
             {"texte": _("Cliquez la musique (ou le plan) dans la timeline."), "fait": "plan_choisi"},
             {"texte": _("Clic droit › « Séparer les instruments (12 pistes)… »."),
              "montrer": {"clic_droit": [_("Séparer les instruments (12 pistes)…")]}, "fait": "fenetre:DialogueInstruments"},
             {"texte": _("« Séparer », puis écoutez chaque piste : ce que l'on entend vraiment est déjà coché.")},
             {"texte": _("« Poser dans le film » : une piste par instrument coché, et « Le reste » avec tout ce qui n'est pas coché.")},
         ]},
        {"id": "suivi", "etat": "ok",
         "titre": _("Suivre une personne et recadrer"),
         "mots": "suivre suivi personne recadrer recadrage cadrage vertical short reel 9:16",
         "intro": _("Le cadre suit la personne tout seul ; utile surtout pour un film vertical (Shorts, Reels)."),
         "etapes": [
             {"texte": _("Cliquez le plan dans la timeline."), "fait": "plan_choisi"},
             {"texte": _("Clic droit sur le plan › Cadrage › « Suivre la personne (recadrage automatique)… »."),
              "montrer": {"clic_droit": [_("Cadrage"), _("Suivre la personne (recadrage automatique)…")]}, "fait": "suivi"},
             {"texte": _("Le suivi se trompe à un moment ? Ligne rouge à cet instant, clic droit sur le plan › Cadrage › « Corriger "
                         "le suivi à la ligne rouge… », retracez la zone : la suite est refaite."),
              "montrer": {"clic_droit": [_("Cadrage"), _("Corriger le suivi à la ligne rouge…")]}},
         ]},
        {"id": "projets_cloud", "etat": "ok",
         "titre": _("Retrouver mes projets et mes rushes sur un autre PC (cloud)"),
         "mots": "cloud pcloud drive nas projet autre pc poste ordinateur ouvrir enregistrer retrouver rushes original copie",
         "intro": _("Chaque compte a son rôle : un pour les réglages, un pour déposer et retrouver les projets, un pour les rushes "
                    "(gros fichiers). Un projet ouvert depuis un compte y retourne à chaque Enregistrer ; sur un autre PC, chaque rush "
                    "absent se télécharge au choix en copie légère ou en original."),
         "etapes": [
             {"texte": _("Edition › Préférences › Comptes et synchro : ajoutez vos comptes (pCloud, Google Drive, NAS…), puis, dans "
                         "« Rôle de chaque compte », choisissez le compte des projets et celui des rushes."),
              "montrer": {"menu": [_("&Edition"), _("Préférences…")]}},
             {"texte": _("Projet ouvert : Fichier › « Enregistrer le projet vers un emplacement (cloud, NAS)… ». Ensuite, chaque "
                         "Enregistrer le renvoie là-bas (☁ devant son nom)."),
              "montrer": {"menu": [_("&Fichier"), _("Enregistrer le projet vers un emplacement (cloud, NAS)…")]}},
             {"texte": _("Pour l'autre PC : après l'enregistrement, cochez « Les originaux » (ou la copie légère) des rushes à "
                         "déposer.")},
             {"texte": _("Sur l'autre PC : Fichier › « Ouvrir un projet depuis un emplacement (cloud, NAS)… », ou double-clic sur le "
                         "projet dans l'Accueil (☁)."),
              "montrer": {"menu": [_("&Fichier"), _("Ouvrir un projet depuis un emplacement (cloud, NAS)…")]}},
             {"texte": _("Rushes absents : Fichier › « Médias introuvables sur ce poste… » : « Télécharger la copie légère » ou "
                         "« Télécharger l'original », rush par rush."),
              "montrer": {"menu": [_("&Fichier"), _("Médias introuvables sur ce poste…")]}},
         ]},
        {"id": "derniere_image", "etat": "ok",
         "titre": _("Passer d'un rush à l'autre par la dernière image ou une animation"),
         "mots": "derniere image figer arret sur image animer animation photo 3d transition fin",
         "intro": _("Arrêt sur la dernière image, image qui s'anime, ou transition classique entre les deux plans."),
         "etapes": [
             {"texte": _("Placez la ligne rouge sur la dernière image du premier rush.")},
             {"texte": _("Arrêt sur image : clic droit sur le plan › « Figer l'image à cet endroit (cadre photo, légende)… »."),
              "montrer": {"clic_droit": [_("Figer l'image à cet endroit (cadre photo, légende)…")]}},
             {"texte": _("Ou l'animer : Fabrique IA › Vidéo › Effets tout faits sur le film… › « Photo 3D à partir de "
                         "l'image (3 s) » › Créer, regarder, Poser."),
              "montrer": {"menu": [_("Fabrique IA"), _("Vidéo"), _("Effets tout faits sur le film (en images)…")]},
              "fait": "fenetre:DialogueAtelierIA"},
             {"texte": _("Ou une transition : volet Effets, cherchez « transition », glissez-la sur le début du plan qui arrive. "
                         "Montage › Montage automatique › « Transitions automatiques… » en pose une à chaque coupe."),
              "montrer": {"volet": "effets", "chercher": _("transition")}},
         ]},
    ]
    return G


ETATS = {"ok": ("✓", "#3fb950"), "partiel": ("◐", "#e3b341"), "a_venir": ("…", "#8a94a6")}


def libelle_etat(etat):
    return {"ok": _("Faisable aujourd'hui"), "partiel": _("En partie (avec un détour)"), "a_venir": _("Pas encore : prévu")}.get(etat, "")


def chercher(phrase):
    """Les guides qui répondent à une question (« comment retirer la voix »), du plus proche au moins proche."""
    mots = [m for m in _norm(phrase).replace("'", " ").split() if (len(m) > 3 or (m.isdigit() and len(m) > 1)) and m not in
            ("comment", "faire", "pour", "dans", "avec", "veux", "voudrais", "faut", "est-ce", "quoi", "rush", "rushes")]
    res = []
    for g in guides():
        cible = _norm(g["titre"] + " " + g.get("mots", ""))
        score = sum(1 for m in mots if m in cible or (len(m) > 5 and m[:5] in cible))
        if score:
            res.append((score, g))
    return [g for _s, g in sorted(res, key=lambda x: -x[0])]


# ---------------------------------------------------------------- « Montrez-moi »
def _trouver(actions, texte):
    n = _norm(texte)
    for a in actions:
        if a.isSeparator():
            continue
        t = _norm(a.text())
        if t == n or (n and t.startswith(n)) or (t and n.startswith(t) and len(t) > 6):
            return a
    return None


def surligner(menu, chemin, delai=180):
    """Dans un menu ouvert : surligne la ligne voulue, en ouvrant les sous-menus du chemin un par un."""
    from PySide6.QtCore import QTimer
    if not chemin or menu is None:
        return
    a = _trouver(menu.actions(), chemin[0])
    if a is None:
        return
    menu.setActiveAction(a)
    if a.menu() is not None and len(chemin) > 1:
        sous = a.menu()
        r = menu.actionGeometry(a)
        sous.popup(menu.mapToGlobal(r.topRight()))
        QTimer.singleShot(delai, lambda: surligner(sous, chemin[1:], delai))


def montrer_menu(fenetre, chemin):
    """Ouvre le menu de la barre (Montage, Fabrique IA…) et surligne la ligne du chemin. Renvoie False si introuvable."""
    from PySide6.QtCore import QTimer
    mb = fenetre.menuBar()
    top = _trouver(mb.actions(), chemin[0]) if chemin else None
    if top is None or top.menu() is None:
        return False
    mb.setActiveAction(top)
    QTimer.singleShot(200, lambda: surligner(top.menu(), chemin[1:]))
    return True


def clip_a_montrer(ed):
    """Le plan vidéo sous la ligne rouge (sinon celui choisi, sinon le premier)."""
    p = ed.projet
    c = p.clip_a(ed.timeline.position, "video") or ed._clip_selectionne()
    if not c:
        vs = sorted(p.clips_piste("video"), key=lambda x: x["debut"])
        c = vs[0] if vs else None
    return c


def montrer_clic_droit(ed, chemin):
    """Ouvre le menu du clic droit sur le plan sous la ligne rouge, ligne du chemin surlignée."""
    c = clip_a_montrer(ed)
    if not c:
        return False
    tl = ed.timeline
    tl.selectionner(c["id"])
    it = tl.items_clips.get(c["id"])
    if it is None:
        return False
    from PySide6.QtCore import QPointF
    r = it.sceneBoundingRect()
    x = min(max(r.left() + 20, tl.mapToScene(0, 0).x() + 20), r.right() - 10)
    pos = tl.viewport().mapToGlobal(tl.mapFromScene(QPointF(x, r.center().y())))
    tl.surligner_menu = list(chemin)
    t = tl.position if c["debut"] <= tl.position <= c["debut"] + 1e9 else c["debut"]
    tl.menu_clip(c, pos, t)
    return True


def montrer_volet(ed, onglet, chercher=""):
    noms = {"effets": ed.catalogue, "inspecteur": ed.inspecteur}
    w = noms.get(onglet)
    if w is None:
        return False
    i = ed.volet.indexOf(w)
    if i < 0:
        return False
    ed._ouvrir_volet(i)
    if chercher and hasattr(w, "recherche"):
        w.recherche.setText(chercher)
        w.recherche.setFocus()
    return True


def montrer(fenetre, ed, m):
    if not m:
        return False
    if "menu" in m:
        return montrer_menu(fenetre, m["menu"])
    if "clic_droit" in m and ed is not None:
        return montrer_clic_droit(ed, m["clic_droit"])
    if "volet" in m and ed is not None:
        return montrer_volet(ed, m["volet"], m.get("chercher", ""))
    return False


# ---------------------------------------------------------------- étapes faites
def est_fait(cond, ed):
    """PhilCut voit-il que l'étape est faite ?"""
    if not cond or ed is None:
        return False
    try:
        if cond == "plan_choisi":
            return ed._clip_selectionne() is not None
        if cond == "partie_jaune":
            return bool(ed.timeline.zone_valide())
        if cond == "separe":
            return any(c.get("separe_de") for c in ed.projet.clips)
        if cond == "voix_ia":
            return any(c.get("voix_ia") for c in ed.projet.clips)
        if cond == "liaison":
            return any(c.get("liaison") for c in ed.projet.clips)
        if cond == "suivi":
            return any(c.get("ajustement") == "suivi" for c in ed.projet.clips_piste("video"))
        if cond.startswith("effet:"):
            eid = cond.split(":", 1)[1]
            return any(any(e.get("id") == eid for e in (c.get("effets") or [])) for c in ed.projet.clips)
        if cond.startswith("fenetre:"):
            from PySide6.QtWidgets import QApplication
            nom = cond.split(":", 1)[1]
            return any(w.isVisible() and type(w).__name__ == nom for w in QApplication.topLevelWidgets())
    except (RuntimeError, AttributeError, TypeError):
        return False
    return False
