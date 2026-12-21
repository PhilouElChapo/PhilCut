"""Catalogue des effets de PhilCut et leur traduction en filtres FFmpeg.

Un effet est pose sur un clip : {"id": "glow", "params": {...}}. A l'export, `filtre(effet, contexte)` renvoie
la chaine de filtres video (ou None si l'effet est un calque genere : voir generateurs.py).

Le catalogue (CATALOGUE) est ce que l'on voit dans le volet Effets : famille, nom, description, parametres
reglables, et `pack` quand l'effet demande un telechargement (modele IA, images) qu'on coche pour l'obtenir.
Il est complete en ligne (catalogue_en_ligne) sans reinstaller.
"""
from .langue import _

FAMILLES = [
    ("look", _("Look et couleur")),
    ("wahou", _("Effets wahou")),
    ("mouvement", _("Vitesse et mouvement")),
    ("transition", _("Transitions")),
    ("personne", _("Sur une personne (IA)")),
    ("matrix", _("Matrix")),
    ("correction", _("Corrections")),
]

# id : famille, nom, description, parametres [(cle, libelle, type, defaut, min, max)], pack (None = livre avec PhilCut)
CATALOGUE = {
    # ---- look
    "ciel_altitude": ("look", _("Ciel et altitude"), _("Etalonnage aviation : ciel profond, contraste doux, bleus purs."),
                      [("force", _("Force"), "float", 1.0, 0.0, 2.0)], None),
    "nuit_chaude": ("look", _("Nuit chaude"), _("Eclaircit et débruite une vidéo de nuit, tons chauds pour les lumières."),
                    [("force", _("Force"), "float", 1.0, 0.0, 2.0)], None),
    "cinema": ("look", _("Cinéma"), _("Grain léger, bandes noires, contraste de film."),
               [("bandes", _("Bandes noires"), "bool", True, 0, 1), ("grain", _("Grain"), "float", 0.3, 0.0, 1.0)], None),
    # 1.4.171 (guide RFIA du film réaliste : plus sombre, grain, vignette, plus doux, bandes noires, avec avant / après)
    "cinema_film": ("look", _("Cinéma réaliste (film)"), _("Le rendu d'un film : un peu plus sombre, image adoucie, grain, vignette, bandes noires. "
                                                           "« Avant / après » montre l'image d'origine à gauche et le look à droite."),
                    [("sombre", _("Plus sombre"), "float", 0.4, 0.0, 1.0), ("douceur", _("Adoucir"), "float", 0.3, 0.0, 1.0),
                     ("grain", _("Grain"), "float", 0.3, 0.0, 1.0), ("vignette", _("Vignette"), "float", 0.5, 0.0, 1.0),
                     ("bandes", _("Bandes noires"), "bool", True, 0, 1), ("comparer", _("Avant / après (moitié-moitié)"), "bool", False, 0, 1)], None),
    "lut": ("look", _("Mon look (fichier LUT)"), _("Applique un look tout fait d'un fichier .cube ou .3dl (étalonnage de cinéaste, preset de "
                                                    "votre caméra, téléchargé sur Internet)."),
            [("fichier", _("Fichier LUT"), "fichier", "", "LUT (*.cube *.3dl)", 0), ("force", _("Force"), "float", 1.0, 0.1, 1.0)], None),
    "cadre_photo": ("look", _("Cadre photo"), _("Le plan devient une photo : bord blanc, légère inclinaison, posée sur l'image floutée (image figée, souvenir)."),
                    [("inclinaison", _("Inclinaison (°)"), "float", -3.0, -15.0, 15.0), ("taille", _("Taille"), "float", 0.78, 0.4, 0.95)], None),
    "etalonnage": ("look", _("Étalonnage"), _("Exposition, contraste, saturation, température, teinte et roues de couleur (ombres, "
                                               "tons moyens, hautes lumières) ; avant / après, auto, accorder sur un autre plan."),
                   [(k, k, "float", 0.0, -1.0, 1.0) for k in ("exposition", "contraste", "saturation", "temperature", "teinte", "ombres_x",
                                                               "ombres_y", "moyens_x", "moyens_y", "hautes_x", "hautes_y")], None),
    "lumiere": ("look", _("Lumière"), _("Une lumière qui vient d'une direction, avec sa couleur : le côté de la source s'éclaire, "
                                         "l'autre s'assombrit (comme la lumière de l'Atelier image)."),
                [("direction", _("D'où vient la lumière"), "choix", "haut_gauche",
                  [("gauche", _("De la gauche")), ("haut_gauche", _("D'en haut à gauche")), ("haut", _("D'en haut")),
                   ("haut_droite", _("D'en haut à droite")), ("droite", _("De la droite")), ("bas_droite", _("D'en bas à droite")),
                   ("bas", _("D'en bas")), ("bas_gauche", _("D'en bas à gauche")), ("face", _("De face"))], 0),
                 ("couleur", _("Couleur"), "couleur", "#ffd9a0", 0, 0), ("force", _("Force"), "float", 0.6, 0.1, 1.0)], None),
    # 1.4.74 (Philippe, 09/12 : « un projecteur sur une vidéo… cône comme dans la fumée », qui suit une personne)
    "projecteur": ("look", _("Projecteur"), _("Un faisceau de lumière d'une source vers une cible : tache lumineuse, cône visible "
                                               "comme dans la fumée, reste de l'image assombri. Fixe, en balayage, ou qui suit une "
                                               "personne ou un objet (bouton « Suivre… » dans l'Inspecteur)."),
                   [("couleur", _("Couleur"), "couleur", "#fff2d0", 0, 0), ("force", _("Force"), "float", 0.8, 0.1, 1.0),
                    ("largeur", _("Largeur du faisceau"), "float", 0.18, 0.03, 0.6),
                    ("fumee", _("Cône visible (fumée)"), "float", 0.6, 0.0, 1.0),
                    ("assombrir", _("Assombrir le reste"), "float", 0.35, 0.0, 0.9),
                    ("mouvement", _("Mouvement"), "choix", "fixe", [("fixe", _("Fixe")), ("balayage", _("Balayage de la cible 1 à la cible 2")),
                                                                    ("suivi", _("Suit une personne ou un objet"))], 0),
                    ("source_x", _("Source : x"), "float", 0.15, -0.3, 1.3), ("source_y", _("Source : y"), "float", -0.1, -0.3, 1.3),
                    ("cible_x", _("Cible : x"), "float", 0.5, 0.0, 1.0), ("cible_y", _("Cible : y"), "float", 0.65, 0.0, 1.0),
                    ("cible2_x", _("Cible 2 : x"), "float", 0.75, 0.0, 1.0), ("cible2_y", _("Cible 2 : y"), "float", 0.65, 0.0, 1.0)], None),
    "vintage": ("look", _("Vintage"), _("Couleurs passées, vignettage, un peu de grain."), [], None),
    "noir_blanc": ("look", _("Noir et blanc"), _("Noir et blanc contrasté."), [], None),
    "y2k": ("look", _("Y2K"), _("Saturé, lumineux, légère aberration colorée : le style des années 2000."), [], None),
    "cosy": ("look", _("Cosy"), _("Doux, chaud, contraste bas."), [], None),
    "epure": ("look", _("Epuré"), _("Clair, propre, blancs lumineux."), [], None),
    # ---- wahou
    "glow": ("wahou", _("Glow"), _("Lumière diffuse : les hautes lumières rayonnent, rendu rêveur."),
             [("rayon", _("Rayon"), "float", 12.0, 2.0, 40.0), ("intensite", _("Intensité"), "float", 0.6, 0.1, 1.0)], None),
    "glitch": ("wahou", _("Glitch numérique"), _("Décalage des couleurs, bruit, scintillement : interférences."),
               [("force", _("Force"), "float", 1.0, 0.2, 3.0)], None),
    "avant_apres": ("wahou", _("Avant / après"), _("Compare ce plan à une autre image ou vidéo du projet : un rideau glisse de l'« avant » à "
                                                   "l'« après », ou l'image reste coupée en deux. Libellés AVANT / APRES."),
                    [("media", _("Image ou vidéo « avant »"), "media", "", 0, 0),
                     ("mode", _("Présentation"), "choix", "rideau", [("rideau", _("Rideau qui glisse")), ("moitie", _("Moitié / moitié"))], 0),
                     ("debut", _("Le rideau part à (s)"), "float", 0.5, 0.0, 60.0), ("duree", _("Durée du rideau (s)"), "float", 2.0, 0.3, 10.0),
                     ("libelles", _("Libellés AVANT / APRES"), "bool", True, 0, 1)], None),
    "double_exposition": ("wahou", _("Double exposition"), _("Superpose un autre plan ou une image en transparence."),
                          [("media", _("Image ou vidéo à superposer"), "media", "", 0, 0), ("opacite", _("Opacité"), "float", 0.5, 0.1, 0.9)], None),
    # 1.4.82 (Philippe, 09/12 : « le B c'est encore mieux ») : une zone du plan devient un écran où passe une vidéo
    "ecran": ("wahou", _("Écran dans l'image"), _("Un mur, une fenêtre, une télévision, un panneau du plan devient un écran : une "
                                                   "vidéo ou une image du projet y passe en épousant la perspective, et suit la zone "
                                                   "quand la caméra bouge ; les personnes qui passent devant restent devant."),
              [("media", _("Vidéo ou image à poser"), "media", "", 0, 0),
               ("ajuster", _("Ajuster"), "choix", "remplir", [("remplir", _("Remplir la zone (recadrer)")),
                                                             ("contenir", _("Image entière (bandes)"))], 0),
               ("bords", _("Bords adoucis"), "float", 1.0, 0.0, 4.0),
               ("devant", _("Les personnes passent devant"), "bool", True, 0, 0)], None),
    "chroma_key": ("wahou", _("Fond vert (chroma key)"), _("Détoure sur fond uni et pose le sujet sur un autre décor."),
                   [("media", _("Nouveau décor"), "media", "", 0, 0), ("couleur", _("Couleur du fond"), "couleur", "#00ff00", 0, 0),
                    ("tolerance", _("Tolérance"), "float", 0.3, 0.05, 0.6),
                    ("taille", _("Taille du sujet"), "float", 1.0, 0.2, 2.0),
                    ("decal_x", _("Place : gauche / droite"), "float", 0.0, -0.5, 0.5),
                    ("decal_y", _("Place : haut / bas"), "float", 0.0, -0.5, 0.5)], None),
    "fuite_lumiere": ("wahou", _("Fuite de lumière"), _("Voile lumineux chaud qui traverse l'image."),
                      [("force", _("Force"), "float", 0.6, 0.1, 1.0)], None),
    "separation_rvb": ("wahou", _("Séparation RVB"), _("Les trois couleurs se décalent puis se rejoignent."),
                       [("force", _("Force"), "float", 1.0, 0.2, 3.0)], None),
    "feu_artifice": ("wahou", _("Feu d'artifice"), _("Gerbes de particules sur l'image (ou derrière la personne avec le pack IA)."),
                     [("quantite", _("Quantité"), "int", 6, 1, 20)], None),
    "eclairs": ("wahou", _("Eclairs"), _("Eclairs brefs et flashs."), [("quantite", _("Quantité"), "int", 4, 1, 12)], None),
    # ---- mouvement
    "flou_mouvement": ("mouvement", _("Flou de mouvement"), _("Rend les mouvements et les textes animés plus fluides."),
                       [("images", _("Images mélangées"), "int", 4, 2, 8)], None),
    "ralenti_fluide": ("mouvement", _("Ralenti fluide"), _("Images intermédiaires calculées : ralenti sans saccades (lent à exporter)."),
                       [], None),
    "stabiliser": ("correction", _("Stabiliser"), _("Supprime les tremblements d'un plan filmé à la main."),
                   [("force", _("Lissage"), "int", 10, 2, 30)], None),
    "hyperlapse": ("mouvement", _("Hyperlapse"), _("Accélération forte et stabilisée d'une phase longue."),
                   [("facteur", _("Facteur"), "int", 8, 2, 32)], None),
    "zoom_lent": ("mouvement", _("Zoom lent (Ken Burns)"), _("L'image avance doucement vers le centre pendant tout le plan : photo, image figée, paysage."),
                  [("force", _("Grossissement"), "float", 0.15, 0.03, 0.6), ("sens", _("Sens"), "choix", "avant", [("avant", _("Vers l'avant")), ("arriere", _("Vers l'arrière"))], 0)], None),
    # 1.4.78 (Philippe, 09/12 : « Mouvement de caméra d'un geste (travelling, panoramique, zoom cinéma) »)
    "camera": ("mouvement", _("Mouvement de caméra"), _("Un mouvement de caméra d'un geste sur tout le plan : travelling, panoramique, "
                                                         "zoom cinéma ou recul, avec un départ et une arrivée en douceur."),
               [("geste", _("Geste"), "choix", "zoom_cinema", [("zoom_cinema", _("Zoom cinéma (on avance)")), ("recul", _("Recul")),
                                                             ("travelling_d", _("Travelling vers la droite")),
                                                             ("travelling_g", _("Travelling vers la gauche")),
                                                             ("pano_haut", _("Panoramique vers le haut")),
                                                             ("pano_bas", _("Panoramique vers le bas")),
                                                             ("diagonale", _("Diagonale (zoom et glissé)"))], 0),
                ("amplitude", _("Amplitude"), "float", 0.2, 0.05, 0.6),
                ("courbe", _("Courbe"), "choix", "douce", [("douce", _("Douce (départ et arrivée lents)")), ("lineaire", _("Régulière")),
                                                          ("acceleree", _("Accélère")), ("freinee", _("Freine"))], 0)], None),
    "orbite": ("mouvement", _("Orbite (bullet time)"), _("La caméra semble tourner autour de la scène : à poser sur une image figée pour un bullet time."),
               [("amplitude", _("Amplitude"), "float", 1.0, 0.2, 2.0), ("vitesse", _("Vitesse"), "float", 1.0, 0.3, 3.0)], None),
    "tremblement": ("mouvement", _("Tremblement (secousse)"), _("La caméra tremble : choc, turbulence, explosion, moteur qui démarre. Peut s'amortir."),
                    [("force", _("Force"), "float", 1.0, 0.2, 3.0), ("vitesse", _("Vitesse"), "float", 1.0, 0.3, 3.0),
                     ("amorti", _("S'amortit (choc)"), "bool", False, 0, 1)], None),
    # ---- corrections
    "debruiter": ("correction", _("Débruiter"), _("Réduit le grain des vidéos sombres."), [("force", _("Force"), "float", 1.0, 0.2, 3.0)], None),
    # 1.4.78 : masque par couleur (garder une seule couleur, l'enlever, la changer) et retouche de peau
    "masque_couleur": ("look", _("Masque par couleur"), _("Une couleur choisie (la pipette du sélecteur prend une couleur à l'écran) : la "
                                                           "garder seule (le reste en noir et blanc), l'enlever, la changer ou la renforcer."),
                       [("couleur", _("Couleur"), "couleur", "#d02020", 0, 0),
                        ("mode", _("Que faire"), "choix", "garder", [("garder", _("La garder seule (reste en noir et blanc)")),
                                                                   ("enlever", _("L'enlever (en gris)")), ("changer", _("Changer sa teinte")),
                                                                   ("renforcer", _("La rendre plus vive"))], 0),
                        ("tolerance", _("Tolérance"), "float", 0.3, 0.05, 0.8), ("teinte", _("Nouvelle teinte (°)"), "float", 120.0, -180.0, 180.0)], None),
    "peau": ("correction", _("Retouche de peau"), _("Adoucit la peau (rougeurs, petites marques) en gardant le grain : seules les zones "
                                                     "couleur peau sont lissées, les yeux, cheveux et le décor restent nets."),
             [("force", _("Lissage"), "float", 0.5, 0.1, 1.0), ("texture", _("Grain gardé"), "float", 0.4, 0.0, 1.0)], None),
    "eclaircir": ("correction", _("Eclaircir"), _("Remonte les basses lumières sans brûler les hautes."), [("force", _("Force"), "float", 1.0, 0.2, 2.0)], None),
    "nettete": ("correction", _("Netteté"), _("Accentue les détails d'un clip un peu mou (clips IA, proxys)."), [("force", _("Force"), "float", 0.8, 0.2, 2.0),
                 ("methode", _("Méthode"), "choix", "adaptative", [("adaptative", _("Adaptative : sans halo (conseillée)")),
                                                                  ("fine", _("Détails fins (textures, cheveux)")),
                                                                  ("classique", _("Classique (plus forte)"))], 0)], None),
    "anti_scintillement": ("correction", _("Anti-scintillement"), _("Supprime le scintillement d'un plan : éclairage LED ou néon, écran "
                           "filmé, accéléré (timelapse), vieux film. La lumière redevient stable d'une image à l'autre."),
                           [("force", _("Force"), "float", 1.0, 0.3, 2.0),
                            ("genre", _("Scintillement"), "choix", "lumiere",
                             [("lumiere", _("Toute l'image clignote (LED, néon, timelapse)")),
                              ("bandes", _("Bandes qui défilent (écran filmé, LED rapide)"))], 0)], None),
    "video360": ("correction", _("Vidéo 360° : choisir la vue"), _("Un rush de caméra 360° (image étirée en panorama) devient une vue "
                 "normale : on choisit où regarder (gauche-droite, haut-bas) et la largeur du champ."),
                 [("lacet", _("Regarder à gauche / à droite (°)"), "float", 0.0, -180.0, 180.0),
                  ("tangage", _("Regarder en bas / en haut (°)"), "float", 0.0, -90.0, 90.0),
                  ("roulis", _("Pencher (°)"), "float", 0.0, -45.0, 45.0),
                  ("champ", _("Largeur du champ (°)"), "float", 100.0, 50.0, 150.0),
                  ("source", _("Rush"), "choix", "panorama",
                   [("panorama", _("Panorama 2:1 (le plus courant)")), ("deux_yeux", _("Deux cercles côte à côte (double fisheye)"))], 0)],
                 None),
    "horizon": ("correction", _("Redresser l'horizon"), _("Pivote légèrement l'image."), [("angle", _("Angle (°)"), "float", 0.0, -15.0, 15.0)], None),
    # ---- transitions (posees sur le clip qui ARRIVE ; sans changement de duree)
    "t_fondu_noir": ("transition", _("Fondu au noir"), _("Sortie au noir puis entrée du plan suivant."), [("duree", _("Durée (s)"), "float", 0.6, 0.2, 2.0)], None),
    "t_fondu_blanc": ("transition", _("Flash blanc"), _("Eclair blanc à la coupe."), [("duree", _("Durée (s)"), "float", 0.4, 0.1, 1.0)], None),
    "t_puzzle": ("transition", _("Puzzle"), _("Le plan arrive en morceaux inclinés qui se rassemblent puis zooment."),
                 [("pieces", _("Morceaux"), "int", 4, 2, 9), ("duree", _("Durée (s)"), "float", 1.2, 0.5, 3.0)], None),
    "t_explosion": ("transition", _("Explosion d'images"), _("Le plan précédent éclate en fragments."),
                    [("pieces", _("Morceaux"), "int", 16, 4, 36), ("duree", _("Durée (s)"), "float", 1.0, 0.4, 2.5)], None),
    "t_glitch": ("transition", _("Glitch"), _("Interférences brèves à la coupe."), [("duree", _("Durée (s)"), "float", 0.4, 0.1, 1.0)], None),
    "t_zoom": ("transition", _("Zoom"), _("Zoom rapide vers l'avant à la coupe."), [("duree", _("Durée (s)"), "float", 0.5, 0.2, 1.5)], None),
    "t_balayage": ("transition", _("Balayage"), _("Un volet traverse l'image."), [("duree", _("Durée (s)"), "float", 0.5, 0.2, 1.5)], None),
    "t_code": ("transition", _("Dissolution en code"), _("L'image se dissout en caractères verts (Matrix)."), [("duree", _("Durée (s)"), "float", 1.0, 0.4, 2.5)], None),
    "t_choc": ("transition", _("Choc"), _("Coupe sèche avec flash et secousse de l'image : impact, atterrissage, saut."),
               [("duree", _("Durée (s)"), "float", 0.5, 0.2, 1.5)], None),
    "t_rotation": ("transition", _("Rotation"), _("Le plan arrive en tournant sur lui-même."), [("duree", _("Durée (s)"), "float", 0.6, 0.2, 2.0)], None),
    # ---- transitions « fusion » : les deux plans se mélangent (FFmpeg xfade) ; la fin du plan précédent se prolonge
    #      pendant la transition (images suivantes du rush, ou dernière image figée) : la durée du montage ne change pas
    "t_fondu_enchaine": ("transition", _("Fondu enchaîné"), _("Les deux plans se mélangent en douceur."), [("duree", _("Durée (s)"), "float", 0.8, 0.2, 3.0)], None),
    "t_dissolution": ("transition", _("Dissolution"), _("Le plan suivant apparaît par petits points."), [("duree", _("Durée (s)"), "float", 0.8, 0.2, 3.0)], None),
    "t_glisse": ("transition", _("Glissé"), _("Le plan suivant pousse le précédent vers la gauche."), [("duree", _("Durée (s)"), "float", 0.6, 0.2, 2.0)], None),
    "t_cercle": ("transition", _("Cercle"), _("Le plan suivant s'ouvre en cercle depuis le centre."), [("duree", _("Durée (s)"), "float", 0.8, 0.2, 2.0)], None),
    "t_pixels": ("transition", _("Pixels"), _("L'image se pixellise puis se reforme sur le plan suivant."), [("duree", _("Durée (s)"), "float", 0.7, 0.2, 2.0)], None),
    # 1.4.168 (Philippe, 21/12 : la transition que Muse a faite seul dans le tarmac, « une sorte de flou qui passe d'un plan à
    # l'autre ; imite-la et nomme-la Flou ») : l'image devient floue, les deux plans se mélangent, puis elle redevient nette
    "t_flou": ("transition", _("Flou"), _("L'image se trouble, passe au plan suivant, puis redevient nette : un raccord doux, "
                                          "comme une mise au point."), [("duree", _("Durée (s)"), "float", 0.9, 0.3, 3.0)], None),
    "t_flou_fondu": ("transition", _("Fondu flou"), _("Passage flou et lumineux d'un plan à l'autre."), [("duree", _("Durée (s)"), "float", 0.7, 0.2, 2.0)], None),
    "t_file": ("transition", _("Filé (whip pan)"), _("Panoramique très rapide et flou : la caméra « fouette » d'un plan à l'autre."),
               [("duree", _("Durée (s)"), "float", 0.35, 0.15, 1.0)], None),
    "t_diagonale": ("transition", _("Diagonale"), _("Le plan suivant arrive en biais depuis un coin."), [("duree", _("Durée (s)"), "float", 0.6, 0.2, 2.0)], None),
    # ---- transitions modernes (0.5.1) : courtes, nettes, avec du mouvement
    "t_zoom_avant": ("transition", _("Zoom avant (moderne)"), _("On plonge dans l'image et le plan suivant apparaît : très utilisé sur les réseaux."),
                     [("duree", _("Durée (s)"), "float", 0.45, 0.2, 1.5)], None),
    "t_lisse": ("transition", _("Poussée douce"), _("Le plan suivant glisse en douceur, sans à-coup : élégant et sobre."),
                [("duree", _("Durée (s)"), "float", 0.6, 0.2, 2.0)], None),
    "t_file_vertical": ("transition", _("Filé vertical"), _("La caméra « fouette » vers le haut, flou de mouvement vertical."),
                        [("duree", _("Durée (s)"), "float", 0.35, 0.15, 1.0)], None),
    "t_radial": ("transition", _("Balayage radial"), _("Le plan suivant apparaît comme l'aiguille d'une horloge."),
                 [("duree", _("Durée (s)"), "float", 0.7, 0.2, 2.0)], None),
    "t_vent": ("transition", _("Coup de vent"), _("Le plan s'envole en filaments vers la droite."), [("duree", _("Durée (s)"), "float", 0.6, 0.2, 2.0)], None),
    "t_tranches": ("transition", _("Tranches"), _("Le plan suivant arrive par tranches décalées, effet graphique."),
                   [("duree", _("Durée (s)"), "float", 0.6, 0.2, 2.0)], None),
    "t_couverture": ("transition", _("Recouvrement"), _("Le plan suivant passe par-dessus le précédent, qui reste en place."),
                     [("duree", _("Durée (s)"), "float", 0.5, 0.2, 2.0)], None),
    "t_page": ("transition", _("Page qui se tourne"), _("Le plan précédent se tourne comme la page d'un livre et découvre le suivant."),
               [("duree", _("Durée (s)"), "float", 1.0, 0.4, 2.5)], None),
    "t_gris": ("transition", _("Passage par le gris"), _("Les couleurs s'éteignent puis reviennent sur le plan suivant : cinéma."),
               [("duree", _("Durée (s)"), "float", 0.9, 0.3, 3.0)], None),
    # ---- personne (IA)
    "halo": ("personne", _("Halo"), _("Aura lumineuse autour de la personne détourée."),
             [("couleur", _("Couleur"), "couleur", "#ffd36b", 0, 0), ("force", _("Force"), "float", 1.0, 0.2, 2.0)], "segmentation"),
    "feu_artifice_derriere": ("personne", _("Feu d'artifice derrière"), _("Les gerbes passent derrière la personne."),
                              [("quantite", _("Quantité"), "int", 6, 1, 20)], "segmentation"),
    "detourage": ("personne", _("Changer le fond (détourage)"),
                  _("Enlève le fond sans fond vert et pose la personne sur un autre décor : une image ou une vidéo du projet "
                    "(un plan généré par la Fabrique, par exemple), le fond d'origine flouté, ou une couleur."),
                  [("fond", _("Nouveau fond"), "choix", "media", [("media", _("Image ou vidéo du projet")), ("flou", _("Fond d'origine flouté")),
                                                                   ("couleur", _("Couleur unie"))], 0),
                   ("media", _("Image ou vidéo"), "media", "", 0, 0), ("couleur", _("Couleur"), "couleur", "#1d2b3a", 0, 0),
                   ("adoucir", _("Bords adoucis"), "float", 1.0, 0.0, 4.0),
                   ("taille", _("Taille de la personne"), "float", 1.0, 0.2, 2.0),
                   ("decal_x", _("Place : gauche / droite"), "float", 0.0, -0.5, 0.5),
                   ("decal_y", _("Place : haut / bas"), "float", 0.0, -0.5, 0.5),
                   ("methode", _("Méthode"), "choix", "local", [("local", _("IA de ce poste (personnes, gratuit)")),
                                                               ("cloud", _("IA cloud, tout sujet (environ 0,05 $/s)"))], 0)], "segmentation"),
    "code_personne": ("matrix", _("Personne en code"), _("La silhouette se remplit de caractères qui défilent puis redevient réelle."),
                      [("duree", _("Durée (s)"), "float", 2.0, 0.5, 6.0)], "segmentation"),
    # ---- matrix
    "pluie_code": ("matrix", _("Pluie de code"), _("Caractères verts qui tombent en surimpression."),
                   [("densite", _("Densité"), "float", 1.0, 0.2, 3.0), ("opacite", _("Opacité"), "float", 0.7, 0.1, 1.0)], None),
    "matrix_vert": ("matrix", _("Etalonnage Matrix"), _("Vert numérique, contraste fort."), [], None),
    "bullet_time": ("matrix", _("Bullet time"), _("Image figée avec traînées et ralenti extrême."), [("duree", _("Durée (s)"), "float", 1.5, 0.5, 4.0)], None),
}

# Packs a telecharger (cases a cocher dans Preferences > Effets) : nom, description, taille indicative, comment l'obtenir
PACKS = {
    "segmentation": {"nom": _("Détourage de personne (IA locale)"), "taille": "≈ 5 à 170 Mo",
                     "description": _("Modèle qui sépare la personne du fond, sur ce poste, sans envoi. Nécessaire aux effets « sur une personne »."),
                     "ia": "detourage"},
    "whisper": {"nom": _("Sous-titres automatiques (Whisper local)"), "taille": "≈ 150 Mo à 600 Mo selon le modèle",
                "description": _("Transcrit la voix sur ce poste pour les sous-titres et l'assistant."), "ia": "whisper"},
    "suivi": {"nom": _("Suivi d'objet avancé"), "taille": "≈ 60 Mo", "description": _("Suivi plus robuste (CSRT) pour les étiquettes accrochées."),
              "pip": ["opencv-contrib-python-headless"]},
}

GENERES = {"ecran", "projecteur", "feu_artifice", "eclairs", "fuite_lumiere", "t_puzzle", "t_explosion", "t_page", "t_glitch", "t_balayage", "t_code",
           "pluie_code", "halo", "feu_artifice_derriere", "code_personne", "detourage"}


def pack_pret(cle, params=None):
    """Le pack demandé par un effet est-il prêt sur ce poste ?"""
    p = PACKS.get(cle) or {}
    if p.get("ia"):
        from . import packs_ia
        return packs_ia.modele_actif(p["ia"], params) is not None
    return cle in set((params or {}).get("effets_coches") or [])


def actif(effet):
    """Un effet ou une transition désactivé (case décochée dans l'Inspecteur) reste posé mais ne s'applique pas."""
    return bool(effet) and effet.get("actif", True)


def actifs(clip):
    """Effets vidéo actifs d'un plan, dans l'ordre."""
    return [e for e in (clip.get("effets") or []) if actif(e)]


def actifs_entre(clip, a, b):
    """Effets actifs du plan qui touchent l'intervalle [a, b] du montage (un effet peut ne couvrir qu'une partie du plan)."""
    out = []
    for e in actifs(clip):
        if e.get("de") is None and e.get("a") is None:
            out.append(e)
            continue
        d0 = clip["debut"] + float(e.get("de") or 0.0)
        d1 = clip["debut"] + float(e.get("a") if e.get("a") is not None else 1e9)
        if d1 > a and d0 < b:
            out.append(e)
    return out


def transition_active(clip):
    t = clip.get("transition")
    return t if actif(t) else None


# 1.4.58 (Philippe, 07/12 : « au choix » sur le raccord) : où se place une transition par rapport à la coupe
PLACEMENTS = ("avant", "centre", "apres")


def placement(effet):
    """« avant », « centre » ou « apres » (par défaut : après la coupe, comme avant la 1.4.58)."""
    v = (effet or {}).get("position") or "apres"
    return v if v in PLACEMENTS else "apres"


def avant_coupe(effet):
    """Secondes de la transition qui se passent AVANT la coupe (0 à sa durée)."""
    if not effet:
        return 0.0
    d = max(0.1, float(_p(effet, "duree") or 0.5))
    return {"avant": d, "centre": d / 2, "apres": 0.0}[placement(effet)]


# 1.4.58 (Philippe : « pour nos transitions, rajouter les bruitages qui vont avec ») : (bruitage, moment) ;
# moment : « debut » de la transition, « milieu », « coupe »
SON_TRANSITION = {"t_balayage": ("whoosh", "milieu"), "t_choc": ("impact", "coupe"), "t_cercle": ("whoosh", "milieu"),
                  "t_code": ("glitch", "debut"), "t_couverture": ("whoosh", "milieu"), "t_diagonale": ("whoosh", "milieu"),
                  "t_explosion": ("impact", "debut"), "t_file": ("whoosh", "milieu"), "t_file_vertical": ("whoosh", "milieu"),
                  "t_fondu_blanc": ("declic", "coupe"), "t_glisse": ("whoosh", "milieu"), "t_glitch": ("glitch", "debut"),
                  "t_lisse": ("whoosh", "milieu"), "t_page": ("page", "debut"), "t_pixels": ("glitch", "debut"),
                  "t_puzzle": ("whoosh", "milieu"), "t_radial": ("whoosh", "milieu"), "t_rotation": ("whoosh", "milieu"),
                  "t_tranches": ("whoosh", "milieu"), "t_vent": ("vent_court", "debut"), "t_zoom": ("whoosh", "milieu"),
                  "t_zoom_avant": ("whoosh_inverse", "debut")}


def son_transition(effet):
    """(identifiant du bruitage, moment) qui va avec cette transition, ou None (fondus doux : silence)."""
    return SON_TRANSITION.get((effet or {}).get("id"))


def fiche(ident):
    e = CATALOGUE.get(ident)
    if not e:
        return None
    return {"id": ident, "famille": e[0], "nom": e[1], "description": e[2], "parametres": e[3], "pack": e[4], "genere": ident in GENERES}


def defauts(ident):
    e = CATALOGUE.get(ident)
    return {p[0]: p[3] for p in e[3]} if e else {}


def par_famille():
    out = {f: [] for f, _n in FAMILLES}
    for k, e in CATALOGUE.items():
        out.setdefault(e[0], []).append(k)
    return out


def _p(effet, cle):
    d = defauts(effet["id"])
    d.update(effet.get("params") or {})
    return d.get(cle)


SOURCES_LUMIERE = {"gauche": ("0", "h/2"), "haut_gauche": ("0", "0"), "haut": ("w/2", "0"), "haut_droite": ("w", "0"),
                   "droite": ("w", "h/2"), "bas_droite": ("w", "h"), "bas": ("w/2", "h"), "bas_gauche": ("0", "h"), "face": ("w/2", "h/2")}


def filtre_lumiere(direction, couleur, force):
    """Lumière d'une direction : un vignettage centré sur la source (le côté opposé s'assombrit), un peu de clarté et la couleur
    de la lumière dans les tons moyens et clairs."""
    x0, y0 = SOURCES_LUMIERE.get(direction or "", SOURCES_LUMIERE["haut_gauche"])
    force = max(0.0, min(1.0, float(force)))
    c = str(couleur or "#ffd9a0").lstrip("#")
    try:
        r, g, b = (int(c[k:k + 2], 16) / 255.0 for k in (0, 2, 4))
    except ValueError:
        r, g, b = 1.0, 0.85, 0.63
    moy = (r + g + b) / 3
    d = [max(-1.0, min(1.0, (x - moy) * force * 0.9)) for x in (r, g, b)]
    angle = 0.25 + 0.6 * force if direction != "face" else 0.15 + 0.3 * force
    return (f"vignette=angle={angle:.3f}:x0={x0}:y0={y0},eq=brightness={0.04 * force:.3f}:contrast={1 + 0.06 * force:.3f},"
            f"colorbalance=rm={d[0] * 0.5:.3f}:gm={d[1] * 0.5:.3f}:bm={d[2] * 0.5:.3f}:rh={d[0]:.3f}:gh={d[1]:.3f}:bh={d[2]:.3f}")


def famille_couleur(hexa):
    """r, y, g, c, b ou m : la famille de teinte de la couleur (pour huesaturation)."""
    import colorsys
    h = (hexa or "#ff0000").lstrip("#")
    r, g, b = (int(h[k:k + 2], 16) / 255 for k in (0, 2, 4))
    t, _l, s = colorsys.rgb_to_hls(r, g, b)
    return "rygcbm"[int(((t * 360 + 30) % 360) // 60)]


def filtre_masque_couleur(couleur, mode, tolerance, teinte):
    hexa = (couleur or "#d02020").lstrip("#")
    tol = max(0.02, min(0.9, float(tolerance)))
    if mode == "garder":
        return f"colorhold=color=0x{hexa}:similarity={tol:.3f}:blend={min(0.3, tol / 2):.3f}"
    from .moteur import filtre_disponible
    if not filtre_disponible("huesaturation"):           # FFmpeg ancien (Linux) : seul « garder » est possible
        return None
    fam = famille_couleur("#" + hexa)
    force = 1 + 4 * tol
    if mode == "enlever":
        return f"huesaturation=saturation=-1:colors={fam}:strength={force:.2f}"
    if mode == "renforcer":
        return f"huesaturation=saturation=0.6:colors={fam}:strength={force:.2f}"
    return f"huesaturation=hue={float(teinte):.1f}:colors={fam}:strength={force:.2f}"


COURBES_CAMERA = {"douce": "({p})*({p})*(3-2*({p}))", "lineaire": "({p})", "acceleree": "({p})*({p})",
                  "freinee": "(1-(1-({p}))*(1-({p})))"}


def filtre_camera(geste, amplitude, courbe, ctx):
    """1.4.78 : mouvement de caméra (zoompan, image par image) : zoom et position suivent la courbe choisie."""
    L, H = int(ctx.get("largeur") or 1920), int(ctx.get("hauteur") or 1080)
    cad = int(ctx.get("cadence") or 30)
    n = max(1, int(float(ctx.get("duree") or 5) * cad) - 1)
    a = max(0.02, min(0.8, float(amplitude)))
    e = COURBES_CAMERA.get(courbe or "douce", COURBES_CAMERA["douce"]).format(p=f"min(1,on/{n})")
    cx, cy = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    if geste == "recul":
        z, x, y = f"{1 + a:.3f}-{a:.3f}*{e}", cx, cy
    elif geste in ("travelling_d", "travelling_g", "pano_haut", "pano_bas"):
        z = f"{1 + a:.3f}"
        sens = e if geste in ("travelling_d", "pano_bas") else f"(1-{e})"
        if geste.startswith("travelling"):
            x, y = f"(iw-iw/zoom)*{sens}", cy
        else:
            x, y = cx, f"(ih-ih/zoom)*{sens}"
    elif geste == "diagonale":
        z = f"1+{a:.3f}*{e}"
        x, y = f"(iw-iw/zoom)*(0.5+0.5*{e})", f"(ih-ih/zoom)*(0.5-0.3*{e})"
    else:                                                     # zoom cinéma
        z, x, y = f"1+{a:.3f}*{e}", cx, cy
    return f"scale={L * 2}:{H * 2},zoompan=z='{z}':d=1:x='{x}':y='{y}':s={L}x{H}:fps={cad}"


def positions_projecteur(p, duree):
    """t (secondes depuis le début du plan) -> (sx, sy, cx, cy) normalisés, selon le mouvement choisi."""
    g = lambda k, d: float(p.get(k, d) if p.get(k) is not None else d)
    sx, sy, cx, cy = g("source_x", 0.15), g("source_y", -0.1), g("cible_x", 0.5), g("cible_y", 0.65)
    mvt = p.get("mouvement") or "fixe"
    pts = sorted((tuple(x) for x in (p.get("suivi") or []) if len(x) >= 3), key=lambda x: x[0])

    def f(t):
        if mvt == "balayage" and duree > 0:
            u = max(0.0, min(1.0, t / duree))
            u = u * u * (3 - 2 * u)
            return sx, sy, cx + (g("cible2_x", 0.75) - cx) * u, cy + (g("cible2_y", 0.65) - cy) * u
        if mvt == "suivi" and pts:
            if t <= pts[0][0]:
                return sx, sy, pts[0][1], pts[0][2]
            for a, b in zip(pts, pts[1:]):
                if a[0] <= t <= b[0]:
                    k = (t - a[0]) / max(1e-6, b[0] - a[0])
                    return sx, sy, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k
            return sx, sy, pts[-1][1], pts[-1][2]
        return sx, sy, cx, cy
    return f


def filtre(effet, ctx=None):
    """Chaine de filtres FFmpeg pour un effet « simple » (applique dans la chaine du clip). None pour un calque genere.
    ctx : {"cadence": 30, "largeur": .., "hauteur": .., "duree": duree du clip, "debut": position timeline}"""
    i = effet["id"]
    f = lambda k: float(_p(effet, k))
    ctx = ctx or {}
    if i == "etalonnage":
        from .etalonnage import filtre as filtre_etalonnage
        return filtre_etalonnage({k: _p(effet, k) for k in defauts(i)}) or "null"
    if i == "ciel_altitude":
        s = f("force")
        return f"eq=saturation={1 + 0.25 * s:.3f}:contrast={1 + 0.08 * s:.3f},colorbalance=bs={0.08 * s:.3f}:gm={0.03 * s:.3f}:rh={-0.03 * s:.3f}"
    if i == "nuit_chaude":
        s = f("force")
        return (f"eq=brightness={0.06 * s:.3f}:gamma={1 + 0.3 * s:.3f}:saturation={1 + 0.1 * s:.3f},"
                f"colorbalance=rs={0.05 * s:.3f}:bs={-0.05 * s:.3f},hqdn3d={4 * s:.1f}:{3 * s:.1f}:{6 * s:.1f}:{4 * s:.1f}")
    if i == "cinema":
        out = ["eq=contrast=1.1:saturation=0.9", f"noise=alls={int(12 * f('grain'))}:allf=t"]
        if _p(effet, "bandes"):
            h = int(ctx.get("hauteur") or 1080)
            out.append(f"drawbox=y=0:w=iw:h={int(h * 0.12)}:c=black:t=fill,drawbox=y=ih-{int(h * 0.12)}:w=iw:h={int(h * 0.12)}:c=black:t=fill")
        return ",".join(out)
    if i == "cinema_film":
        out = [f"eq=brightness={-0.08 * f('sombre'):.3f}:contrast={1 + 0.1 * f('sombre'):.3f}:saturation={1 - 0.12 * f('sombre'):.3f}"]
        if f("douceur") > 0.01:
            out.append(f"gblur=sigma={0.2 + 1.2 * f('douceur'):.2f}")
        if f("vignette") > 0.01:
            out.append(f"vignette=angle={3.14159 / (6.0 - 3.2 * f('vignette')):.4f}")
        if f("grain") > 0.01:
            out.append(f"noise=alls={int(14 * f('grain'))}:allf=t")
        if _p(effet, "bandes"):
            h = int(ctx.get("hauteur") or 1080)
            out.append(f"drawbox=y=0:w=iw:h={int(h * 0.12)}:c=black:t=fill,drawbox=y=ih-{int(h * 0.12)}:w=iw:h={int(h * 0.12)}:c=black:t=fill")
        chaine = ",".join(out)
        if _p(effet, "comparer"):                          # l'image d'origine à gauche, le look à droite
            n = _etiquette()
            return (f"split[{n}a][{n}b];[{n}b]{chaine}[{n}c];[{n}a]crop=iw/2:ih:0:0[{n}l];[{n}c]crop=iw/2:ih:iw/2:0[{n}r];"
                    f"[{n}l][{n}r]hstack")
        return chaine
    if i == "vintage":
        return "curves=preset=vintage,vignette=PI/4,noise=alls=8:allf=t"
    if i == "lumiere":
        return filtre_lumiere(_p(effet, "direction"), _p(effet, "couleur"), f("force"))
    if i == "noir_blanc":
        return "hue=s=0,eq=contrast=1.15"
    if i == "y2k":
        return "eq=saturation=1.5:brightness=0.04:contrast=1.05,rgbashift=rh=2:bh=-2"
    if i == "cosy":
        return "eq=contrast=0.92:saturation=1.05:brightness=0.03,colorbalance=rs=0.06:gs=0.02:bs=-0.04"
    if i == "epure":
        return "eq=brightness=0.05:contrast=1.02:saturation=0.95,curves=lighter"
    if i == "glow":
        r, a = f("rayon"), f("intensite")
        n = _etiquette()           # mélange « écran » en RVB : en YUV il teintait les noirs en violet (corrigé en 0.9.35)
        return (f"format=gbrp,split[{n}a][{n}b];[{n}b]gblur=sigma={r:.1f}[{n}c];[{n}a][{n}c]blend=all_mode=screen:all_opacity={a:.2f},"
                f"format=yuv420p")
    if i == "glitch":
        s = f("force")
        return f"rgbashift=rh={int(6 * s)}:bh={int(-6 * s)}:gv={int(2 * s)},noise=alls={int(18 * s)}:allf=t+u,tblend=all_mode=lighten:all_opacity=0.25"
    if i == "separation_rvb":
        s = f("force")
        return f"rgbashift=rh={int(10 * s)}:bh={int(-10 * s)}"
    if i == "flou_mouvement":
        n = int(_p(effet, "images"))
        return f"tmix=frames={n}"
    if i == "ralenti_fluide":
        return f"minterpolate=fps={int(ctx.get('cadence') or 30)}:mi_mode=mci:mc_mode=aobmc:vsbmc=1"
    if i == "hyperlapse":
        n = int(_p(effet, "facteur"))
        return f"setpts=PTS/{n},deshake"
    if i == "stabiliser":
        return f"deshake=rx=32:ry=32:blocksize=8"
    if i == "debruiter":
        s = f("force")
        return f"hqdn3d={4 * s:.1f}:{3 * s:.1f}:{6 * s:.1f}:{4 * s:.1f}"
    if i == "eclaircir":
        s = f("force")
        return f"eq=gamma={1 + 0.35 * s:.3f}:brightness={0.04 * s:.3f}"
    if i == "nettete":
        s = f("force")
        m = _p(effet, "methode") or "adaptative"
        from .moteur import filtre_disponible
        if m == "adaptative" and filtre_disponible("cas"):   # 1.4.78 : CAS (AMD) accentue selon le contraste local : pas de halo
            return f"cas=strength={min(1.0, 0.35 + 0.4 * s):.2f}"
        if m == "fine":
            return f"unsharp=3:3:{0.9 * s:.2f}:3:3:0"
        return f"unsharp=5:5:{0.8 * s:.2f}:5:5:0"
    if i == "anti_scintillement":
        s = f("force")
        from .moteur import filtre_disponible
        if _p(effet, "genre") == "bandes":                    # bandes qui défilent : moyenne de quelques images voisines
            n = 3 if s < 1.2 else 5
            return f"tmix=frames={n}:weights='{' '.join(['1'] * n)}'"
        if filtre_disponible("deflicker"):
            return f"deflicker=size={max(3, min(25, int(round(7 * s)) | 1))}:mode=pm"
        return "tmix=frames=3:weights='1 2 1'"
    if i == "video360":
        import math
        L, H = int(ctx.get("largeur") or 1920), int(ctx.get("hauteur") or 1080)
        ch = max(50.0, min(150.0, f("champ")))
        cv = math.degrees(2 * math.atan(math.tan(math.radians(ch) / 2) * H / L))
        entree = "dfisheye:ih_fov=190:iv_fov=190" if _p(effet, "source") == "deux_yeux" else "e"
        return (f"v360={entree}:flat:yaw={f('lacet'):.1f}:pitch={f('tangage'):.1f}:roll={f('roulis'):.1f}:h_fov={ch:.1f}:v_fov={cv:.1f}"
                f":w={L // 2 * 2}:h={H // 2 * 2}:interp=cubic")
    if i == "horizon":
        a = f("angle")
        return f"rotate={a}*PI/180:ow=iw:oh=ih:c=black@0,crop=iw*0.94:ih*0.94,scale={int(ctx.get('largeur') or 1920)}:{int(ctx.get('hauteur') or 1080)}"
    if i == "matrix_vert":
        return "colorchannelmixer=.2:.6:.2:0:.3:.7:.3:0:.1:.4:.1,eq=contrast=1.25:brightness=-0.03"
    if i == "t_fondu_noir":
        d = f("duree")
        return f"fade=t=in:st=0:d={d:.2f}"
    if i == "t_fondu_blanc":
        d = f("duree")
        return f"fade=t=in:st=0:d={d:.2f}:c=white"
    if i == "t_zoom":
        d = max(0.1, f("duree"))
        L, H = int(ctx.get("largeur") or 1920), int(ctx.get("hauteur") or 1080)
        cad = int(ctx.get("cadence") or 30)
        n = max(1, int(d * cad))
        return (f"zoompan=z='if(lt(on,{n}),1.4-0.4*on/{n},1)':d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={L}x{H}:fps={cad}")
    if i == "bullet_time":
        return "tmix=frames=6,eq=contrast=1.15:saturation=0.85"
    if i == "zoom_lent":
        L, H = int(ctx.get("largeur") or 1920), int(ctx.get("hauteur") or 1080)
        cad = int(ctx.get("cadence") or 30)
        n = max(1, int(float(ctx.get("duree") or 5) * cad))
        k = f("force")
        z = f"1+{k:.3f}*on/{n}" if _p(effet, "sens") != "arriere" else f"{1 + k:.3f}-{k:.3f}*on/{n}"
        return f"scale={L * 2}:{H * 2},zoompan=z='{z}':d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={L}x{H}:fps={cad}"
    if i == "masque_couleur":
        return filtre_masque_couleur(_p(effet, "couleur"), _p(effet, "mode"), f("tolerance"), f("teinte"))
    if i == "peau":
        return None                                           # graphe à part (export._peau)
    if i == "camera":
        return filtre_camera(_p(effet, "geste"), f("amplitude"), _p(effet, "courbe"), ctx)
    if i == "orbite":
        L, H = int(ctx.get("largeur") or 1920), int(ctx.get("hauteur") or 1080)
        cad = int(ctx.get("cadence") or 30)
        a = 0.09 * f("amplitude")
        w = 1.1 * f("vitesse") / cad
        s_ = f"sin(on*{w:.5f})"
        hg = f"H*{a:.3f}*max(0,{s_})"                    # côté gauche qui recule
        hd = f"H*{a:.3f}*max(0,-{s_})"                   # côté droit qui recule
        return (f"scale={int(L * 1.14) // 2 * 2}:{int(H * 1.14) // 2 * 2},crop={L}:{H},"
                f"perspective=x0=0:y0='{hg}':x1=W:y1='{hd}':x2=0:y2='H-{hg}':x3=W:y3='H-{hd}':eval=frame:sense=destination")
    if i == "tremblement":
        k = 0.012 + 0.02 * f("force")                   # part de l'image qui sert de marge à la secousse
        v = f("vitesse")
        amort = "*exp(-t*2.2)" if _p(effet, "amorti") else ""
        L, H = int(ctx.get("largeur") or 1920), int(ctx.get("hauteur") or 1080)
        return (f"crop=w=iw*{1 - 2 * k:.4f}:h=ih*{1 - 2 * k:.4f}:x='iw*{k:.4f}*(1+sin(t*{23 * v:.2f})*sin(t*{7.3 * v:.2f}+1)){amort}':"
                f"y='ih*{k:.4f}*(1+cos(t*{19 * v:.2f})*sin(t*{5.1 * v:.2f}+2)){amort}',scale={L}:{H}")
    if i == "lut":
        chemin = str(_p(effet, "fichier") or "")
        if not chemin:
            return None
        import os as _os
        if not _os.path.exists(chemin):
            return None
        echappe = chemin.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
        force = f("force")
        if force >= 0.99:
            return f"lut3d=file='{echappe}'"
        n = _etiquette()
        return (f"split[{n}a][{n}b];[{n}b]lut3d=file='{echappe}'[{n}c];[{n}a][{n}c]blend=all_mode=normal:all_opacity={force:.2f}")
    if i == "cadre_photo":
        L, H = int(ctx.get("largeur") or 1920), int(ctx.get("hauteur") or 1080)
        tl = max(0.3, min(0.97, f("taille")))
        w, h = int(L * tl) // 2 * 2, int(H * tl) // 2 * 2
        bord = max(6, int(min(L, H) * 0.025)) // 2 * 2
        ang = f("inclinaison")
        n = _etiquette()
        return (f"split[{n}a][{n}b];[{n}b]gblur=sigma=25,eq=brightness=-0.12:saturation=0.7[{n}f];"
                f"[{n}a]scale={w}:{h},pad={w + 2 * bord}:{h + 2 * bord + bord * 3}:{bord}:{bord}:color=white,format=rgba,"
                f"rotate={ang}*PI/180:c=none:ow=rotw({ang}*PI/180):oh=roth({ang}*PI/180)[{n}p];"
                f"[{n}f][{n}p]overlay=(W-w)/2:(H-h)/2:format=auto,format=yuv420p")
    if i == "t_choc":
        d = max(0.1, f("duree"))
        L, H = int(ctx.get("largeur") or 1920), int(ctx.get("hauteur") or 1080)
        return (f"fade=t=in:st=0:d={min(0.15, d / 2):.2f}:c=white,"
                f"crop=w=iw*0.94:h=ih*0.94:x='iw*0.03*(1+if(lt(t,{d:.2f}),sin(t*95)*exp(-t*{6 / d:.2f}),0))':"
                f"y='ih*0.03*(1+if(lt(t,{d:.2f}),cos(t*83)*exp(-t*{6 / d:.2f}),0))',scale={L}:{H}")
    if i == "t_rotation":
        d = max(0.1, f("duree"))
        return (f"rotate='if(lt(t,{d:.2f}),PI*pow(1-t/{d:.2f},2),0)':c=black,"
                f"fade=t=in:st=0:d={d / 2:.2f}")
    return None


_N_ETIQ = [0]


def _etiquette():
    """Préfixe d'étiquettes unique pour les sous-graphes de filtres (plusieurs effets du même genre dans un export)."""
    _N_ETIQ[0] += 1
    return f"fx{_N_ETIQ[0]}_"


XFADE = {"t_fondu_enchaine": "fade", "t_dissolution": "dissolve", "t_glisse": "slideleft", "t_cercle": "circleopen",
         "t_pixels": "pixelize", "t_flou_fondu": "hblur", "t_diagonale": "diagbr", "t_file": "slideleft",
         "t_zoom_avant": "zoomin", "t_lisse": "smoothleft", "t_file_vertical": "slideup", "t_radial": "radial", "t_vent": "hrwind",
         "t_tranches": "hlslice", "t_couverture": "coverleft", "t_gris": "fadegrays", "t_flou": "fade"}
FLOU_DOUX = {"t_flou": 0.014}            # 1.4.168 : flou qui monte puis redescend pendant la fusion (part de la largeur)
FLOU_FUSION = {"t_file": 0.06, "t_file_vertical": -0.06, "t_zoom_avant": 0.012}   # < 0 : flou vertical          # transition fusion suivie d'un flou de mouvement horizontal (part de la largeur)


def fusion(effet):
    """(nom xfade, durée) pour une transition « fusion », sinon None."""
    if not effet or effet.get("id") not in XFADE:
        return None
    return XFADE[effet["id"]], max(0.1, float(_p(effet, "duree")))


def filtre_sortie_transition(effet):
    """Pour le clip PRECEDENT : la sortie au noir / au blanc qui precede l'entree."""
    i = effet["id"]
    d = float(_p(effet, "duree"))
    if i == "t_fondu_noir":                 # {st} : instant (nombre) où commence la sortie, calculé par l'export
        return f"fade=t=out:st={{st}}:d={d:.2f}"
    if i == "t_fondu_blanc":
        return f"fade=t=out:st={{st}}:d={d:.2f}:c=white"
    return None


def filtre_audio(effet, ctx=None):
    i = effet["id"]
    d = float(_p(effet, "duree")) if "duree" in defauts(i) else 0.0
    if i in ("t_fondu_noir",):
        return f"afade=t=in:st=0:d={d:.2f}"
    return None


# ------------------------------------------------------------------ catalogue en ligne
URL_CATALOGUE = "https://raw.githubusercontent.com/PhilouElChapo/PhilCut/main/catalogue/effets.json"


def catalogue_en_ligne(delai=10, reseau=True):
    """Effets et packs ajoutés depuis la publication (catalogue/effets.json sur GitHub, copie locale sans réseau) :
    fusionnés au catalogue local. Jamais bloquant. Renvoie le nombre d'effets ajoutés."""
    from .catalogue_ligne import charger, localise
    d = charger("effets.json", reseau, delai)
    n = 0
    try:
        avant = len(GL)
        integrer_gl(reseau)
        n += len(GL) - avant
    except Exception:      # noqa: BLE001 : jamais bloquant
        pass
    familles = {k for k, _l in FAMILLES} - {"transition", "personne"}
    for k, e in (d.get("effets") or {}).items():
        if k not in CATALOGUE and isinstance(e, dict) and e.get("ffmpeg") and e.get("famille", "wahou") in familles:
            CATALOGUE[k] = (e.get("famille", "wahou"), localise(e.get("nom")) or k, localise(e.get("description")), [], e.get("pack"))
            _EN_LIGNE[k] = e["ffmpeg"]
            n += 1
    for k, p in (d.get("packs") or {}).items():
        PACKS.setdefault(k, p)
    return n


_EN_LIGNE = {}


def integrer_gl(reseau=False):
    """Effets GL (shaders communs PC / Android, catalogue/effets_gl.json) : ajoutés au catalogue comme les autres, avec
    leurs familles (Rétro, Glitch, Lentille…). Renvoie le nombre d'effets GL connus."""
    from . import moteur_gl as G
    from .catalogue_ligne import localise
    cat = G.charger(reseau)
    connues = {f for f, _n in FAMILLES}
    for f in cat.get("familles") or []:
        if f.get("id") and f["id"] not in connues:
            FAMILLES.append((f["id"], localise(f.get("nom")) or f["id"]))
            connues.add(f["id"])
    for ident, e in cat["effets"].items():
        sh = cat["shaders"].get(e["shader"], {})
        CATALOGUE[ident] = (e.get("famille", "wahou"), localise(e.get("nom")) or ident,
                            localise(e.get("description") or sh.get("description")) or "", G.parametres(ident), None)
        GL.add(ident)
    return len(cat["effets"])


GL = set()            # identifiants des effets calculés par le moteur GL


def filtre_en_ligne(ident, ctx=None):
    """Chaîne FFmpeg d'un effet du catalogue en ligne ; {largeur} et {hauteur} = taille de l'image du projet."""
    f = _EN_LIGNE.get(ident)
    if f and ctx:
        f = f.replace("{largeur}", str(int(ctx.get("largeur") or 1920))).replace("{hauteur}", str(int(ctx.get("hauteur") or 1080)))
    return f


try:                     # effets GL connus dès l'import (export sans fenêtre, tests) ; noms remis dans la langue au démarrage
    integrer_gl(False)
except Exception:        # noqa: BLE001
    pass
