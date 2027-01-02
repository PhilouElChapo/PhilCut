"""1.1.0 : fenêtre « Animation libre » : vous décrivez, l'IA construit la composition, vous regardez l'aperçu,
vous demandez des changements, puis PhilCut la fabrique en qualité et la pose dans le film.
1.1.2 : au choix, HyperFrames ou Remotion (Philippe, 21/11 20h12 : « le projet sera distribué : laisser le choix aux
utilisateurs ») ; le plan de l'IA (une ligne par étape) est montré et vérifié contre la durée."""
import copy
import os
import time

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                               QGroupBox, QScrollArea,
                               QListWidget, QPlainTextEdit, QProgressBar, QPushButton, QSplitter, QTabWidget, QVBoxLayout,
                               QWidget)
from .widgets import choisir_clair

from . import motion as M, motion_libre as ML
from .langue import _
from .widgets import choisir_element
from .taches import Tache, texte_erreur

FORMATS = (("16:9", (1920, 1080)), ("9:16", (1080, 1920)), ("1:1", (1080, 1080)))


def _prix(p):
    return f"{p:.2f}".replace(".", ",")


class DialogueMotionLibre(QDialog):
    def __init__(self, ed, anim=None):
        super().__init__(ed)
        from . import charte as CH
        from .credit_ia import LignesCredit
        from .dialogues_creatif import ApercuCreation
        self.ed, self.params = ed, ed.params
        self.tache, self.taches, self.apercu_fichier, self.resultat = None, [], "", ""
        self.setWindowTitle(_("Motion design IA (look pro) : décrivez-la, l'IA la construit"))
        exterieur = QVBoxLayout(self)
        h = QHBoxLayout()
        gauche = QVBoxLayout()
        intro = QLabel(_("Décrivez l'animation comme à un graphiste : ce qui apparaît, comment ça bouge, dans quel ordre. L'IA "
                         "écrit une vraie composition (dessins, graphiques, particules, textes) avec votre charte ; vous regardez "
                         "l'aperçu et demandez des changements, autant de fois qu'il faut."))
        intro.setWordWrap(True)
        gauche.addWidget(intro)
        self.description = QPlainTextEdit()
        self.description.setAccessibleName(_("Description"))      # 1.4.94 : nom pour l'aide qui agit
        self.description.setPlaceholderText(_("ex. : un cadeau apparaît tout petit et grandit pendant qu'un compteur monte de 0 à 40 ; un "
                                              "graphique monte en même temps ; à 40, feu d'artifice ; puis l'image part en confettis."))
        self.description.setFixedHeight(100)
        gauche.addWidget(self.description)
        hperso = QHBoxLayout()
        b_perso = QPushButton(_("+ Personnage de ma bibliothèque…"))      # 1.4.89
        b_perso.setToolTip(_("Son nom s'ajoute à la description : il sera dessiné d'après sa fiche (même visage, même tenue), "
                             "et dans un plan 3D guidé, un mannequin joue ses gestes puis sa fiche l'habille"))
        b_perso.clicked.connect(self.citer_biblio)
        hperso.addWidget(b_perso)
        b_img = QPushButton(_("+ Mon image…"))                              # 1.4.93
        b_img.setToolTip(_("Un logo, une livrée, la photo d'un objet : posée telle quelle, ou redessinée au style de "
                           "l'animation. Double-clic sur une image : change son rôle."))
        from .dialogues_images_film import menu_image
        menu_image(b_img, lambda: self.ajouter_mon_image(), lambda: self.creer_mon_image())
        hperso.addWidget(b_img)
        self.b_retirer_image = QPushButton(_("Retirer l'image"))
        self.b_retirer_image.clicked.connect(self.retirer_mon_image)
        hperso.addWidget(self.b_retirer_image)
        hperso.addStretch(1)
        # 1.4.196 (Philippe, 25/12 : « possibilité de mettre un alias… et surbrillance dans le script de la correspondance »)
        from .surbrillance import Surligneur
        self.surligneur = Surligneur(self.description)
        # 1.4.104 (Philippe, 11/12 23h03 : « le texte, manque bouton améliorer par IA ») : la description reformulée, les noms
        # gardés ; votre texte et la proposition côte à côte, vous choisissez
        from .assistant_creation import PRIX_LECTURE
        self.b_ameliorer = QPushButton(_("✨ Améliorer par l'IA (environ {p} $)", p=_prix(PRIX_LECTURE)))
        self.b_ameliorer.setToolTip(_("L'IA reformule la description pour qu'elle soit mieux comprise (ordre, gestes, durées), "
                                      "sans changer le sens ni les noms ; vous comparez avant de la prendre"))
        self.b_ameliorer.clicked.connect(self.ameliorer_description)
        ham = QHBoxLayout()
        ham.addStretch(1)
        ham.addWidget(self.b_ameliorer)
        gauche.insertLayout(gauche.indexOf(self.description) + 1, ham)
        # 1.4.192 (Philippe, 24/12 : « tu mets motion long comme un film ») : un seul texte, découpé en plans fabriqués un par un
        from .widgets import CaseLongue as _Case
        self.film_long = _Case(_("🎬 Motion long, comme un film : un seul texte, découpé en plans"))
        self.film_long.setToolTip(_("Pour une histoire avec plusieurs lieux ou plusieurs moments. L'IA découpe votre texte en plans ; vous les "
                                    "relisez, puis PhilCut les fabrique un par un, chacun repartant de la dernière image du précédent."))
        self.film_long.toggled.connect(self._film_change)
        self.film_long.toggled.connect(lambda _on: self._maj())
        gauche.addWidget(self.film_long)
        gauche.addLayout(hperso)
        # 1.4.104 (Philippe : « on n'a pas les vignettes ou image qui s'affiche si on survole pour savoir qui est déjà mis ») :
        # mes images et les personnages de la bibliothèque nommés dans la description, avec leur vignette ; survol : en grand
        self.liste_images = QListWidget()
        self.liste_images.setFixedHeight(84)
        self.liste_images.setIconSize(QSize(56, 56))
        self.liste_images.setAccessibleName(_("Images et personnages déjà mis"))
        self.liste_images.itemDoubleClicked.connect(self.changer_role_image)
        self._biblio_vue = []
        self._minuteur_biblio = QTimer(self)
        self._minuteur_biblio.setSingleShot(True)
        self._minuteur_biblio.setInterval(600)
        self._minuteur_biblio.timeout.connect(self._montrer_mes_images)
        self.description.textChanged.connect(self._minuteur_biblio.start)
        gauche.addWidget(self.liste_images)
        self.liste_images.setContextMenuPolicy(Qt.CustomContextMenu)
        self.liste_images.customContextMenuRequested.connect(self._menu_image)
        self.l_noms = QLabel("")                              # qui n'a pas d'image, qui n'est pas cité
        self.l_noms.setWordWrap(True)
        self.l_noms.setStyleSheet("color:#e0a030")
        self.l_noms.hide()
        gauche.addWidget(self.l_noms)
        ha = QHBoxLayout()
        self.b_alias = QPushButton(_("Autre nom (alias)…"))
        self.b_alias.setToolTip(_("Le mot de votre texte qui désigne l'image choisie, par exemple « la piste » pour une photo nommée « lieu_2 »"))
        self.b_alias.clicked.connect(lambda: self.changer_alias())
        self.b_ecrire_nom = QPushButton(_("Ecrire son nom dans le texte"))
        self.b_ecrire_nom.setToolTip(_("Pose le nom de l'image choisie là où est le curseur"))
        self.b_ecrire_nom.clicked.connect(lambda: self.ecrire_nom())
        ha.addWidget(self.b_alias)
        ha.addWidget(self.b_ecrire_nom)
        ha.addStretch(1)
        gauche.addLayout(ha)
        hr_ = QHBoxLayout()                                   # 1.4.180 : l'image choisie, retouchée sans sortir (module image)
        self.b_retoucher = QPushButton(_("Retoucher l'image choisie…"))
        self.b_retoucher.setToolTip(_("Ouvre l'Atelier image sur l'image choisie dans la liste : effacer des fils, un objet, "
                                      "corriger… L'image gardée remplace celle de la liste ; l'original n'est pas modifié."))
        self.b_retoucher.clicked.connect(lambda: self.retoucher_image())
        self.b_sans_fond = QPushButton(_("Retirer son fond…"))
        self.b_sans_fond.setToolTip(_("Fenêtre du retrait de fond (simple, amélioré ou par l'IA) pour l'image choisie"))
        self.b_sans_fond.clicked.connect(lambda: self.retirer_fond_image())
        hr_.addWidget(self.b_retoucher)
        hr_.addWidget(self.b_sans_fond)
        hr_.addStretch(1)
        gauche.addLayout(hr_)
        hf = QHBoxLayout()                                    # 1.4.176 : réglage du retrait du fond des images ajoutées
        etiq_fond = QLabel(_("Image avec un fond :"))
        self.choix_fond = QComboBox()
        for lib, val in ((_("Me demander"), "demander"), (_("Toujours retirer le fond"), "oui"), (_("Ne jamais retirer"), "non")):
            self.choix_fond.addItem(lib, val)
        self.choix_fond.setAccessibleName(_("Image avec un fond"))
        self.choix_fond.setToolTip(_("Une image posée « telle quelle » avec un fond bouge avec son rectangle. Le retrait du fond est "
                                     "gratuit, sur ce poste, et l'original n'est pas touché. Les décors (image de fond) restent entiers."))
        self.choix_fond.setCurrentIndex(max(0, self.choix_fond.findData(self.params.get("motion_fond_images") or "demander")))
        self.choix_fond.currentIndexChanged.connect(
            lambda _i: self.params.__setitem__("motion_fond_images", self.choix_fond.currentData()))
        etiq_fond.setBuddy(self.choix_fond)
        hf.addWidget(etiq_fond)
        hf.addWidget(self.choix_fond, 1)
        gauche.addLayout(hf)
        self._mes_images = []
        f = QFormLayout()
        self.format = QComboBox()
        L, H = ed.projet.taille
        for nom, t in FORMATS:
            self.format.addItem(nom, t)
        self.format.setCurrentIndex(1 if H > L else (2 if H == L else 0))
        f.addRow(_("Format"), self.format)
        self.duree = QDoubleSpinBox()
        self.duree.setRange(0, ML.DUREE_MAX)
        self.duree.setSingleStep(1)
        self.duree.setSuffix(" s")
        self.duree.setSpecialValueText(_("au choix de l'IA"))
        f.addRow(_("Durée"), self.duree)
        self.charte = QComboBox()
        act = CH.active(self.params)
        for ch in CH.toutes(self.params):
            self.charte.addItem(ch.get("nom") or _("Charte"), ch)
            if ch.get("nom") == (act or {}).get("nom"):
                self.charte.setCurrentIndex(self.charte.count() - 1)
        f.addRow(_("Charte"), self.charte)
        self.moteur_libre = QComboBox()
        for k in ML.MOTEURS_LIBRES:
            self.moteur_libre.addItem(ML.NOMS_MOTEURS[k].split(" (")[0], k)
            self.moteur_libre.setItemData(self.moteur_libre.count() - 1, ML.NOMS_MOTEURS[k], Qt.ToolTipRole)
        k = (anim or {}).get("moteur_libre") or self.params.get("motion_libre_moteur") or "hyperframes"
        self.moteur_libre.setCurrentIndex(max(0, self.moteur_libre.findData(k)))
        self.moteur_libre.currentIndexChanged.connect(self._moteur_change)
        f.addRow(_("Ecrite pour"), self.moteur_libre)
        # 1.4.110 (Philippe, 13/12 : « style shorts animés ») : personnages 2D en dessin animé dans un monde 3D à traits d'encre
        self.style_film = QComboBox()
        for k, lib, aide in (("", _("Standard"), _("Le motion design habituel")),
                             ("shorts_code", _("Shorts animés : gratuit (tout en code)"),
                              _("Personnages dessinés par le code, décor 3D en dessin animé (traits d'encre, couleurs vives, "
                                "lumière chaude), caméra qui glisse ; rien à payer en dessins ni en vidéo")),
                             ("shorts_riche", _("Shorts animés : enrichi (dessins, 1 ou 2 plans vidéo)"),
                              _("Le même monde, avec vos personnages et objets dessinés par l'IA (Nano Banana) et un ou deux "
                                "effets vidéo ; le prix est demandé"))):
            self.style_film.addItem(lib, k)
            self.style_film.setItemData(self.style_film.count() - 1, aide, Qt.ToolTipRole)
        self.style_film.setCurrentIndex(max(0, self.style_film.findData(self.params.get("motion_style_film") or "")))
        self.style_film.currentIndexChanged.connect(self._style_change)
        f.addRow(_("Style"), self.style_film)
        self.aide_moteur = QLabel("")
        self.aide_moteur.setWordWrap(True)
        self.aide_moteur.setStyleSheet("color:#9aa4c0")
        f.addRow("", self.aide_moteur)
        from .widgets import CaseLongue                  # 1.3.9 (Philippe, 26/11 23h57) : le texte élargissait la colonne
        self.licence = CaseLongue(_("J'ai droit à la licence gratuite de Remotion (ou j'ai une licence entreprise)"))
        self.licence.setToolTip(_("Gratuite pour un particulier, une structure de 3 personnes au plus ou une association ; au-delà, "
                                  "licence entreprise Remotion obligatoire (remotion.dev/license)"))
        self.licence.setChecked(bool(self.params.get("remotion_licence")))
        self.licence.toggled.connect(self._licence)
        f.addRow("", self.licence)
        self.transparent = QCheckBox(_("Fond transparent : posée au-dessus du film"))
        f.addRow("", self.transparent)
        self.bruitages = QCheckBox(_("Bruitages placés par l'IA"))
        self.bruitages.setToolTip(_("Bruitages : l'IA les place sur son plan (posés avec l'animation, modifiables)"))
        self.bruitages.setChecked(bool(self.params.get("motion_libre_bruitages", True)))
        self.bruitages.toggled.connect(lambda v: self.params.__setitem__("motion_libre_bruitages", bool(v)))
        f.addRow("", self.bruitages)
        self.caler = QCheckBox(_("Calée sur la musique du film"))
        self.caler.setToolTip(_("Caler les moments forts sur la musique du film (à partir de la ligne rouge)") + " — " +
                              _("Les temps forts de la musique posée dans le montage sont donnés à l'IA ; l'animation sera posée à la "
                                "ligne rouge où elle est maintenant, pour rester calée"))
        a_musique = any(True for _c in ed.projet.clips_piste("audio")) if hasattr(ed.projet, "clips_piste") else False
        self.caler.setEnabled(a_musique)
        self.caler.setChecked(a_musique and bool(self.params.get("motion_libre_caler", True)))
        self.caler.toggled.connect(lambda v: self.params.__setitem__("motion_libre_caler", bool(v)))
        f.addRow("", self.caler)
        gauche.addLayout(f)
        gauche.addWidget(self._groupe_pro())
        # 1.4.196 (Philippe, 25/12 : « comment recharger ces IA ») : chaque service que les cases cochées utilisent, avec « Recharger… »
        self.credit = LignesCredit(self.params, ["anthropic"], self)
        gauche.addWidget(self.credit)
        # 1.4.184 (Philippe, 22/12 : « c'est pas pratique pour voir le bas, à repenser ») : les boutons, la progression et l'état
        # sont dans une barre fixe en bas ; seules les colonnes défilent
        self.b_creer = QPushButton(_("✨ Construire l'animation (environ {p} $)", p=_prix(ML.PRIX_CREER)))
        self.b_creer.clicked.connect(self.creer)
        # changements
        self.remarque = QLineEdit()
        self.remarque.setAccessibleName(_("Ce qu'il faut changer"))
        self.remarque.setPlaceholderText(_("ce qu'il faut changer (ex. : le cadeau plus grand, le feu d'artifice plus long)"))
        hb = QHBoxLayout()
        hb.addWidget(self.remarque, 1)
        self.b_corriger = QPushButton(_("Changer (environ {p} $)", p=_prix(ML.PRIX_CORRIGER)))
        self.b_corriger.clicked.connect(lambda: self.corriger())
        hb.addWidget(self.b_corriger)
        gauche.addLayout(hb)
        self.erreurs = QLabel("")
        self.erreurs.setWordWrap(True)
        self.erreurs.setStyleSheet("color:#e0a030")
        gauche.addWidget(self.erreurs)
        self.b_erreurs = QPushButton(_("Faire corriger ces erreurs par l'IA (environ {p} $)", p=_prix(ML.PRIX_CORRIGER)))
        self.b_erreurs.clicked.connect(lambda: self.corriger(erreur="\n".join(self._erreurs or getattr(self, "_manquants", []))))
        self.b_erreurs.hide()
        gauche.addWidget(self.b_erreurs)
        hv = QHBoxLayout()
        self.b_avant = QPushButton(_("‹ Version d'avant"))
        self.b_avant.clicked.connect(self.version_avant)
        self.b_projet = QPushButton(_("Ouvrir le projet"))
        self.b_projet.setToolTip(_("Le dossier de l'animation (HyperFrames : index.html ; Remotion : src/LibreCode.tsx) : le studio du "
                                   "moteur ou Claude Code peuvent la retoucher"))
        self.b_projet.clicked.connect(self.ouvrir_projet)
        hv.addWidget(self.b_avant)
        hv.addWidget(self.b_projet)
        b_journal = QPushButton(_("Journal…"))
        b_journal.setToolTip(_("Tout ce qui s'est passé pendant les constructions (étapes, consignes envoyées, erreurs), avec un bouton Copier"))
        b_journal.clicked.connect(lambda: self.voir_journal())
        hv.addWidget(b_journal)
        hv.addStretch(1)
        gauche.addLayout(hv)
        hmod = QHBoxLayout()                     # 1.1.3 : mes modèles d'animation (bibliothèque, sur tous les postes)
        b_rep = QPushButton(_("Reprendre un modèle…"))
        b_rep.clicked.connect(self.reprendre_modele)
        self.b_garder_modele = QPushButton(_("☆ Garder comme modèle…"))
        self.b_garder_modele.clicked.connect(self.garder_modele)
        hmod.addWidget(b_rep)
        hmod.addWidget(self.b_garder_modele)
        hmod.addStretch(1)
        gauche.addLayout(hmod)
        self.barre = QProgressBar()
        self.barre.setRange(0, 1000)
        self.barre.hide()
        self.etat = QLabel("")
        from .widgets import marquer_etat
        marquer_etat(self.etat)
        self.etat.setWordWrap(True)
        gauche.addStretch(1)
        w_g = QWidget()
        w_g.setLayout(gauche)
        zg = QScrollArea()                       # 1.1.16 : la colonne s'est allongée (look pro) ; elle défile sur un petit écran
        zg.setWidgetResizable(True)
        zg.setFrameShape(QScrollArea.NoFrame)
        zg.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        zg.setWidget(w_g)
        # 1.3.9 (Philippe, 26/11 23h57) : jamais plus étroite que son contenu (« Recharger… » était coupé sous Windows)
        zg.setFixedWidth(max(490, w_g.minimumSizeHint().width() + zg.verticalScrollBar().sizeHint().width() + 4))
        h.addWidget(zg)
        droite = QVBoxLayout()
        self.message = QLabel(_("L'aperçu apparaîtra ici (rendu léger sur ce poste, gratuit)."))
        self.message.setWordWrap(True)
        self.message.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        zm = QScrollArea()                    # 1.1.8 : le plan entier se lit (il était coupé sous l'aperçu)
        zm.setWidgetResizable(True)
        zm.setFrameShape(QScrollArea.NoFrame)
        zm.setWidget(self.message)
        self.b_verifier = QPushButton(_("Vérifier les étapes sur l'aperçu (IA, environ {p} $)", p=_prix(ML.PRIX_VERIFIER)))
        self.b_verifier.setToolTip(_("Une image au milieu de chaque étape du plan est montrée à l'IA, qui dit lesquelles ne se voient "
                                     "pas ; vous pouvez ensuite les faire corriger"))
        self.b_verifier.clicked.connect(self.verifier_etapes)
        self.apercu = ApercuCreation(self)
        self.onglets = QTabWidget()               # 1.4.184 : sous l'aperçu, l'explication de l'IA ou les étapes, toute la hauteur
        self.onglets.setDocumentMode(True)
        self.onglets.addTab(zm, _("Ce que l'IA a fait"))
        # 1.4.107 (Philippe, 11/12 : « on ne peut pas sélectionner bloc par bloc pour améliorer ») : les étapes du plan, avec une
        # image de l'aperçu ; un clic montre l'étape, et on ne fait changer qu'elle
        self.g_etapes = QGroupBox(_("Les étapes : cliquez-en une pour la voir et ne changer qu'elle"))
        ve = QVBoxLayout(self.g_etapes)
        self.etapes = QListWidget()
        self.etapes.setAccessibleName(_("Etapes du plan"))
        self.etapes.setIconSize(QSize(96, 54))
        self.etapes.setMinimumHeight(110)        # 1.4.173 (Philippe, 21/12 : « rendre les plans plus visibles ») : la liste prend la place libre
        self.etapes.setWordWrap(True)
        self.etapes.currentRowChanged.connect(self._etape_choisie)
        ve.addWidget(self.etapes, 1)
        he = QHBoxLayout()
        self.remarque_etape = QLineEdit()
        self.remarque_etape.setAccessibleName(_("Ce qu'il faut changer dans cette étape"))
        self.remarque_etape.setPlaceholderText(_("ce qu'il faut changer dans cette étape seulement"))
        self.remarque_etape.returnPressed.connect(self.changer_etape)
        he.addWidget(self.remarque_etape, 1)
        self.b_changer_etape = QPushButton(_("Changer cette étape (environ {p} $)", p=_prix(ML.PRIX_CORRIGER)))
        self.b_changer_etape.setToolTip(_("L'IA ne reprend que l'étape choisie ; les autres gardent leur moment, leur aspect et "
                                          "leurs éléments"))
        self.b_changer_etape.clicked.connect(lambda: self.changer_etape())
        self.b_changer_etape.setEnabled(False)
        he.addWidget(self.b_changer_etape)
        self.b_retirer_etape = QPushButton(_("Retirer cette étape"))
        self.b_retirer_etape.setToolTip(_("L'IA enlève cette étape ; la suite se resserre, le reste ne change pas "
                                          "(environ {p} $)", p=_prix(ML.PRIX_CORRIGER)))
        self.b_retirer_etape.clicked.connect(self.retirer_etape)
        self.b_retirer_etape.setEnabled(False)
        he.addWidget(self.b_retirer_etape)
        ve.addLayout(he)
        self.g_etapes.hide()
        we = QWidget()
        vwe = QVBoxLayout(we)
        vwe.setContentsMargins(0, 4, 0, 0)
        vwe.addWidget(self.b_verifier, 0, Qt.AlignLeft)
        vwe.addWidget(self.g_etapes, 1)
        self.onglets.addTab(we, _("Les étapes"))
        haut = QScrollArea()                      # l'aperçu, borné : sur un petit écran il défile seul
        haut.setWidgetResizable(True)
        haut.setFrameShape(QScrollArea.NoFrame)
        haut.setWidget(self.apercu)
        # 1.4.185 : jamais de défilement en largeur : la colonne est au moins aussi large que les boutons de l'aperçu
        haut.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        haut.setMinimumWidth(self.apercu.minimumSizeHint().width() + haut.verticalScrollBar().sizeHint().width() + 4)
        self.zone_apercu = haut
        self.partage = QSplitter(Qt.Vertical)     # la limite entre aperçu et étapes se tire à la souris
        self.partage.setChildrenCollapsible(False)
        self.partage.addWidget(haut)
        self.partage.addWidget(self.onglets)
        self.partage.setSizes([400, 260])
        self.partage.setStretchFactor(1, 1)
        droite.addWidget(self.partage, 1)
        self._vignettes = None
        self.b_installer = QPushButton("")
        self.b_installer.clicked.connect(self.installer)
        droite.addWidget(self.b_installer)
        hf = QHBoxLayout()
        self.moteur = QComboBox()
        self.moteur.setAccessibleName(_("Où fabriquer"))
        self.moteur.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)      # 1.4.185 : la barre du bas tient à 1024 px
        self.moteur.setMinimumContentsLength(14)
        hf.addWidget(self.moteur, 1)
        self.b_fabriquer = QPushButton(_("Fabriquer en qualité et poser…"))
        self.b_fabriquer.clicked.connect(self.fabriquer)
        hf.addWidget(self.b_fabriquer)
        hb2 = QHBoxLayout()                    # 1.1.2 : Réduire toujours là ; fermer range la fenêtre, le travail est gardé
        b_nouvelle = QPushButton(_("Nouvelle animation"))
        b_nouvelle.setToolTip(_("Repartir d'une description vide (l'animation en cours est oubliée)"))
        b_nouvelle.clicked.connect(self.nouvelle)
        hb2.addWidget(b_nouvelle)
        hb2.addWidget(self.b_creer)
        hb2.addStretch(1)
        hb2.addLayout(hf)
        self.b_reduire = QPushButton(_("Réduire"))
        self.b_reduire.setToolTip(_("Range la fenêtre ; la barre du bas ou Fabrique IA › Animation la rouvrent, telle quelle"))
        self.b_reduire.clicked.connect(self.reduire)
        hb2.addWidget(self.b_reduire)
        b_fermer = QPushButton(_("Fermer"))
        b_fermer.setToolTip(_("Votre animation reste gardée : Fabrique IA › Animation › Animation libre la rouvre"))
        b_fermer.clicked.connect(self.close)
        hb2.addWidget(b_fermer)
        h.addLayout(droite, 1)
        exterieur.addLayout(h, 1)
        exterieur.addWidget(self.barre)
        exterieur.addWidget(self.etat)
        exterieur.addLayout(hb2)
        self._erreurs = []
        self.anim = anim or None
        if anim:
            self.description.setPlainText(anim.get("description", ""))
        self._mes_images = list((anim or {}).get("mes_images") or [])
        self._montrer_mes_images()
        ecr = self.screen().availableGeometry() if self.screen() else None
        self.resize(min(1500, int(ecr.width() * 0.9)) if ecr else 1000, min(960, int(ecr.height() * 0.88)) if ecr else 700)
        self._moteur_change()
        from . import en_cours as EC                 # 1.2.1 : gardée à chaque changement (code, dessins, vidéos déjà payés)
        EC.suivre(self, "motion_ia", self._etat_en_cours,
                  lambda: (self.anim or {}).get("titre") or self.description.toPlainText().strip()[:60])

    def _etat_en_cours(self):
        if not self.a_garder():
            return None
        a = getattr(self, "_ancienne", None) if self.anim is None and getattr(self, "_ancienne", None) else self.lire()
        return {"anim": {k: v for k, v in a.items() if k != "charte"}}

    def _groupe_pro(self):
        """1.1.16 : la méthode des outils en ligne, réglable (chaque coût est demandé avant de payer)."""
        from PySide6.QtWidgets import QGridLayout, QGroupBox, QSpinBox
        from . import motion_pro as MP
        g = QGroupBox(_("Look pro"))
        gl = QGridLayout(g)
        p = self.params
        self.pro_dessins = QCheckBox(_("Vrais dessins (Nano Banana, Gemini)"))
        self.pro_dessins.setToolTip(_("Les objets (canon, avion, cadeau…) sont dessinés par Gemini puis détourés, au lieu de dessins "
                                      "faits en code ; environ {p} $ le dessin", p=_prix(MP.PRIX_IMAGE)))
        self.pro_dessins.setChecked(bool(p.get("motion_pro_dessins", True)))
        self.pro_videos = QCheckBox(_("Effets réalistes en vidéo IA"))
        self.pro_videos.setToolTip(_("Feu, fumée, explosion, eau… filmés par votre générateur vidéo sur fond noir, posés en mode "
                                     "écran au bon instant ; le prix est demandé"))
        self.pro_videos.setChecked(bool(p.get("motion_pro_videos", True)))
        self.pro_blocs = QCheckBox(_("Blocs éprouvés (HyperFrames)"))
        self.pro_blocs.setToolTip(_("236 composants du registre officiel HyperFrames (HeyGen, Apache 2.0) : textes, particules, "
                                    "transitions, compteurs… et 124 plans tout prêts de Video ShotCraft (Apache 2.0 : mouvements "
                                    "de caméra, ouvertures, transitions) ; l'IA choisit ceux qui servent et s'en inspire"))
        self.pro_blocs.setChecked(bool(p.get("motion_pro_blocs", True)))
        self.pro_3d = QCheckBox(_("3D, physique et effets pixel"))         # 1.3.1
        self.pro_3d.setToolTip(_("Vraie 3D (Three.js : objets, lumière, ombres, caméra), physique réelle (Rapier : ça tombe, "
                                 "rebondit, s'effondre), lueur, grain, flou, et 244 effets pixel art (pixelfx) ; gratuits, "
                                 "calculés sur ce poste ; l'IA s'en sert quand la description le demande"))
        self.pro_3d.setChecked(bool(p.get("motion_pro_3d", True)))
        self.pro_guide = QCheckBox(_("Plan 3D guidé (brouillon Blender, puis IA vidéo)"))      # 1.4.88
        self.pro_guide.setToolTip(_("Pour un objet qui tourne ou s'éclate, une caméra qui traverse : un brouillon 3D gratuit fait "
                                    "par Blender, que vous regardez et corrigez, puis votre modèle vidéo le rend réel avec "
                                    "l'aspect des dessins ; le prix est demandé"))
        self.pro_guide.setChecked(bool(p.get("motion_pro_guide_actif", True)))
        # 1.3.9 (Philippe, 26/11 23h57 : « Recharger… » coupé) : une case par ligne, la colonne ne s'élargit plus
        gl.addWidget(self.pro_dessins, 0, 0, 1, 2)
        gl.addWidget(self.pro_videos, 1, 0, 1, 2)
        gl.addWidget(self.pro_blocs, 2, 0, 1, 2)
        gl.addWidget(self.pro_3d, 3, 0, 1, 2)
        gl.addWidget(self.pro_guide, 6, 0, 1, 2)
        # 1.4.93 (Philippe, 10/12 23 h 56 : « tu laisses choisir l'IA pour la vidéo aussi ») : qui filme quoi, avec le prix
        from . import generateurs_video as GV
        self.pro_video_par = QComboBox()
        self.pro_video_par.addItem(_("Le premier disponible"), "")
        for m in GV.disponibles(p):
            if not m.get("references") and not m.get("image_seule") and "360p" not in m.get("id", ""):
                self.pro_video_par.addItem(_("{n} (environ {p} $ les 5 s)", n=m["nom"], p=_prix(GV.prix(m, 5, False))), m["id"])
        self.pro_video_par.setCurrentIndex(max(0, self.pro_video_par.findData(p.get("motion_pro_video") or "")))
        self.pro_video_par.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.pro_video_par.setMinimumContentsLength(18)
        self.pro_guide_par = QComboBox()
        self.pro_guide_par.addItem(_("Le plus fidèle disponible"), "")
        for m in GV.guides(p):
            self.pro_guide_par.addItem(_("{n} (environ {p} $ les 5 s)", n=m["nom"], p=_prix(GV.prix_guide(m, 5))), m["id"])
        self.pro_guide_par.setCurrentIndex(max(0, self.pro_guide_par.findData(p.get("motion_pro_guide") or "")))
        self.pro_guide_par.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.pro_guide_par.setMinimumContentsLength(18)
        # 1.4.109 : plaquer les dessins sur le brouillon 3D devient un choix, non coché (le brouillon gris marchait mieux)
        self.pro_habiller = QCheckBox(_("Plaquer les dessins sur le brouillon 3D"))
        self.pro_habiller.setToolTip(_("Décoché (conseillé) : le brouillon reste gris, il ne donne que les mouvements, et le "
                                       "modèle vidéo prend l'aspect dans vos dessins. Coché : le dessin est collé sur les pièces "
                                       "du brouillon ; à réserver aux objets dont les pièces ont déjà la bonne forme."))
        self.pro_habiller.setChecked(bool(p.get("motion_pro_habiller", False)))
        gl.addWidget(self.pro_habiller, 9, 0, 1, 2)
        # 1.4.121 (Philippe, 13/12 20h55 : l'éclaté en formes simples « moyen » ; choix : modèle 3D créé par l'IA depuis le dessin)
        from . import pieces3d as P3
        self.pro_pieces = QCheckBox(_("Pièces 3D par l'IA d'après le dessin (OmniPart, {p} $ par sujet)", p=_prix(P3.PRIX)))
        self.pro_pieces.setToolTip(_("Le sujet dessiné (un avion, une montre…) devient un objet 3D déjà découpé en ses vraies "
                                     "pièces ; le brouillon Blender l'éclate pièce par pièce au lieu de formes simples. Payé une "
                                     "fois par dessin (repris ensuite), compris dans le prix annoncé avant."))
        self.pro_pieces.setChecked(bool(p.get("motion_pro_pieces", True)))
        gl.addWidget(self.pro_pieces, 10, 0, 1, 2)
        # 1.4.190 (Philippe, 23/12 : « dommage, la cassure de l'éclaté, qui ne reprend pas où en était l'avion »)
        self.pro_raccord = QCheckBox(_("Raccord invisible : l'éclaté part de l'image du film"))
        self.pro_raccord.setToolTip(_("Pour un éclaté d'une de vos images détourées : même décor, même place, caméra fixe ; l'objet s'ouvre là où "
                                      "il se trouve et se referme au même endroit. Décoché : la caméra tourne autour, mais le décor change "
                                      "d'un coup."))
        self.pro_raccord.setChecked(bool(p.get("motion_pro_raccord", True)))
        gl.addWidget(self.pro_raccord, 11, 0, 1, 2)
        # 1.4.251 (Philippe, 02/01/2027 : « tout doit être lié ») : l'éclaté du motion par le même moteur que l'Atelier image et la Fabrique
        from . import eclate_recette as ER
        self.pro_eclate = QComboBox()
        self.pro_eclate.addItem(_("Pièces détaillées, inventées par l'IA (Blender)"), "blender")
        self.pro_eclate.addItem(_("Comme le Piper du 23/12 (OmniPart ou volumes simples)"), "avant")
        self.pro_eclate.setToolTip(_("Un objet de votre texte s'ouvre en morceaux puis revient : l'IA écrit ses vraies pièces d'après votre image ou votre phrase, et le "
                                     "sens où chacune part. L'autre choix garde le réglage qui a réussi le Piper."))
        self.pro_details = QComboBox()
        for k_, lib, _n in ER.NIVEAUX:
            self.pro_details.addItem(f"{lib} : {_prix(ER.PRIX_ECRIRE[k_])} $", k_)
        self.pro_details.setToolTip(_("Plus il y a de pièces, plus c'est convaincant ; l'IA coûte un peu plus et Blender est un peu plus long"))
        self.pro_poussiere = QCheckBox(_("Eclaté : poussière et étincelles"))
        self.pro_poussiere.setChecked(bool(p.get("motion_pro_poussiere")))
        self.pro_noms = QCheckBox(_("Eclaté : noms des pièces affichés"))
        self.pro_noms.setChecked(bool(p.get("motion_pro_noms")))
        for r_, (lib, cb, cle) in enumerate(((_("Eclaté"), self.pro_eclate, "motion_pro_eclate"), (_("Détails"), self.pro_details, "motion_pro_details"))):
            cb.setCurrentIndex(max(0, cb.findData(p.get(cle) or {"motion_pro_eclate": "blender", "motion_pro_details": "riche"}[cle])))
            cb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            cb.setMinimumContentsLength(18)
            hx = QHBoxLayout()
            hx.addWidget(QLabel(lib))
            hx.addWidget(cb, 1)
            gl.addLayout(hx, 12 + r_, 0, 1, 2)
            cb.currentIndexChanged.connect(lambda _i, c=cle, w=cb: self.params.__setitem__(c, w.currentData()))
        for r_, (w, cle) in enumerate(((self.pro_poussiere, "motion_pro_poussiere"), (self.pro_noms, "motion_pro_noms"))):
            gl.addWidget(w, 14 + r_, 0, 1, 2)
            w.toggled.connect(lambda on, c=cle: self.params.__setitem__(c, bool(on)))
        for w in (self.pro_dessins, self.pro_videos, self.pro_guide):
            w.toggled.connect(lambda _on: self._maj())
        self.pro_video_par.currentIndexChanged.connect(lambda _i: self._maj())
        for r, (lib, cb, cle) in enumerate(((_("Effets vidéo par"), self.pro_video_par, "motion_pro_video"),
                                            (_("Plan 3D par"), self.pro_guide_par, "motion_pro_guide"))):
            hx = QHBoxLayout()
            hx.addWidget(QLabel(lib))
            hx.addWidget(cb, 1)
            gl.addLayout(hx, 7 + r, 0, 1, 2)
            cb.currentIndexChanged.connect(lambda _i, c=cle, w=cb: self.params.__setitem__(c, w.currentData() or ""))
        hr = QHBoxLayout()
        hr.addWidget(QLabel(_("Relectures")))
        self.pro_tours = QSpinBox()
        self.pro_tours.setRange(0, 3)
        self.pro_tours.setValue(int(p.get("motion_pro_tours", 2)))
        self.pro_tours.setToolTip(_("L'IA regarde une image par étape de son aperçu et corrige ce qui ne se voit pas, ce nombre de "
                                    "fois au plus (0 : jamais)"))
        hr.addWidget(self.pro_tours)
        hr.addStretch(1)
        gl.addLayout(hr, 4, 0, 1, 2)
        hm = QHBoxLayout()
        hm.addWidget(QLabel(_("Modèle qui écrit")))
        self.pro_modele = QComboBox()
        for k, lib in (("auto", _("Selon la complexité")), ("rapide", _("Rapide (moins cher)")), ("meilleur", _("Le meilleur"))):
            self.pro_modele.addItem(lib, k)
        self.pro_modele.setCurrentIndex(max(0, self.pro_modele.findData(p.get("motion_pro_modele") or "auto")))
        hm.addWidget(self.pro_modele, 1)
        gl.addLayout(hm, 5, 0, 1, 2)
        for w, cle in ((self.pro_dessins, "motion_pro_dessins"), (self.pro_videos, "motion_pro_videos"),
                       (self.pro_blocs, "motion_pro_blocs"), (self.pro_3d, "motion_pro_3d"),
                       (self.pro_guide, "motion_pro_guide_actif"), (self.pro_habiller, "motion_pro_habiller"),
                       (self.pro_pieces, "motion_pro_pieces"), (self.pro_raccord, "motion_pro_raccord")):
            w.toggled.connect(lambda v, c=cle: self.params.__setitem__(c, bool(v)))
        self.pro_tours.valueChanged.connect(lambda v: self.params.__setitem__("motion_pro_tours", int(v)))
        self.pro_modele.currentIndexChanged.connect(lambda _i: self.params.__setitem__("motion_pro_modele",
                                                                                       self.pro_modele.currentData()))
        return g

    def _pro_actif(self):
        return any(w.isChecked() for w in (self.pro_dessins, self.pro_videos, self.pro_blocs, self.pro_3d)) or self.pro_tours.value() > 0 \
            or self.pro_modele.currentData() != "rapide"

    # ------------------------------------------------------------------ état
    def _style_change(self, _i=None):
        """Les cases du look pro suivent le style : gratuit = sans dessins ni vidéos ; enrichi = dessins et vidéos ; 3D toujours."""
        k = self.style_film.currentData() or ""
        self.params["motion_style_film"] = k
        if not k:
            return
        i = self.moteur_libre.findData("hyperframes")
        if i >= 0:
            self.moteur_libre.setCurrentIndex(i)                 # le monde 3D se dessine dans HyperFrames
        riche = k == "shorts_riche"
        for w, v in ((getattr(self, "pro_3d", None), True), (getattr(self, "pro_dessins", None), riche),
                     (getattr(self, "pro_videos", None), riche), (getattr(self, "pro_guide", None), False)):
            if w is not None:
                w.setChecked(v)
        self.etat.setText(_("Style shorts animés : conseillé en 9:16, de 30 à 70 s.") if k else "")

    def services(self):
        """Les services payants que les choix de la fenêtre utilisent : Claude ou Gemini écrit, Gemini dessine, fal ou xAI filme."""
        from . import ia, generateurs_video as GV
        ms = ia.moteurs(self.params)
        out = [{"claude": "anthropic", "gemini": "google"}.get(ms[0][0]) if ms else "anthropic"]
        if self.pro_dessins.isChecked():
            out.append("google")
        if self.pro_videos.isChecked() or self.pro_guide.isChecked() or self.film_long.isChecked():
            out.append("fal")
            m = GV.modele(self.pro_video_par.currentData() or "", self.params) if self.pro_videos.isChecked() else None
            out.append((m or {}).get("fournisseur"))
        return out

    def _film_change(self, on):
        self.duree.setRange(0, 300 if on else ML.DUREE_MAX)
        from .film_motion import PRIX_DECOUPE
        self.b_creer.setText(_("🎬 Découper en plans (environ {p} $)", p=_prix(PRIX_DECOUPE)) if on else
                             _("✨ Construire l'animation (environ {p} $)", p=_prix(ML.PRIX_CREER)))

    def decouper_film(self):
        """Le texte découpé en plans, dans la fenêtre du film ; cette fenêtre garde le texte et les images."""
        from . import film_motion as F, motion_pro as MP
        texte = self.description.toPlainText().strip()
        images, duree, taille = MP.mes_images_valides(self._mes_images), self.duree.value(), list(self.format.currentData())

        def fin(film, e):
            if e or not film:
                self.etat.setText(_("✕ {e}", e=texte_erreur(e)[:400]) if e else _("Arrêté."))
                return
            self.etat.setText(_("✓ {n} plans : relisez-les dans la fenêtre du film.", n=len(film["plans"])))
            self._film_ouvert = self.ed.film_motion(film)
        self._lancer(lambda t: (t.avancer(0.2, _("L'IA lit votre texte, regarde vos images et découpe le film en plans…")),
                                F.decouper(self.params, texte, images, duree, taille))[1], _("Motion long : découpage en plans"), fin)

    def pour_film(self, anim, titre, rendre):
        """Cette fenêtre fabrique un plan d'un film : remplie d'avance, elle rend la vidéo au film au lieu de la poser."""
        self._rendre_film = rendre
        self.film_long.hide()
        self.setWindowTitle(titre)
        a = self.appliquer_anim(anim)
        self.setWindowTitle(titre)
        self.b_fabriquer.setText(_("✓ Garder ce plan dans le film"))
        if not ML.code_de(a):
            self.anim = None
        self._maj()

    def _rendre_au_film(self, chemin, a):
        rendre, self._rendre_film = self._rendre_film, None
        self._suivi_en_cours.oublier()
        self.apercu.arreter()
        QDialog.done(self, QDialog.Accepted)
        rendre(chemin, {k: v for k, v in a.items() if k != "charte"})

    def moteur_choisi(self):
        return self.moteur_libre.currentData() or "hyperframes"

    def _pret_ici(self):
        """Le moteur choisi peut rendre l'aperçu sur ce poste."""
        from . import motion_html as MH, motion_remotion as MR
        if self.moteur_choisi() == "remotion":
            return MH.local_pret() and MR.pret() and bool(self.params.get("remotion_licence"))
        return MH.local_pret()

    def _licence(self, oui):
        self.params["remotion_licence"] = bool(oui)
        if hasattr(self.params, "enregistrer"):          # 1.3.0 : gardé tout de suite (l'ancien appel n'existait pas)
            self.params.enregistrer()
        self._maj()

    def _moteur_change(self, *_a):
        k = self.moteur_choisi()
        self.aide_moteur.setText(ML.NOMS_MOTEURS[k])
        self.licence.setVisible(k == "remotion")
        self.moteur.clear()
        if k == "remotion":
            self.moteur.addItem(_("Remotion sur ce poste (gratuit)"), "remotion")
        else:
            self.moteur.addItem(_("HyperFrames sur ce poste (gratuit)"), "hyperframes_local")
            self.moteur.addItem(_("HyperFrames chez HeyGen (payant)"), "hyperframes_cloud")
        if self.anim and ML.code_de(self.anim) and ML.code_de(self.anim) != k:
            self.etat.setText(_("L'animation est écrite pour {a} : « Changer » la fera réécrire pour {b} (même allure, même "
                                "minutage).", a=ML.NOMS_MOTEURS[ML.code_de(self.anim)].split(" (")[0],
                                b=ML.NOMS_MOTEURS[k].split(" (")[0]))
        self._maj()

    def _maj(self):
        if hasattr(self, "pro_video_par") and hasattr(self, "credit"):
            self.credit.regler(self.services())
        occupe = bool(self.tache and self.tache.isRunning())
        a_code = bool(self.anim and ML.code_de(self.anim))
        a_jour = a_code and ML.code_de(self.anim) == self.moteur_choisi()
        remotion = self.moteur_choisi() == "remotion"
        self.b_creer.setEnabled(not occupe and (not remotion or self.licence.isChecked()))
        self.b_corriger.setEnabled(a_code and not occupe and (not remotion or self.licence.isChecked()))
        self.b_erreurs.setEnabled(a_code and not occupe)
        self.b_avant.setEnabled(a_code and bool((self.anim.get("libre") or {}).get("historique")) and not occupe)
        self.b_projet.setEnabled(a_jour)
        self.b_verifier.setEnabled(bool(a_jour and self.apercu_fichier and (self.anim.get("libre") or {}).get("plan")) and not occupe)
        self.b_fabriquer.setEnabled(a_jour and not occupe and not self._erreurs and (not remotion or self.licence.isChecked()))
        manque = not self._pret_ici() and (not remotion or self.licence.isChecked())
        self.b_installer.setText(_("Installer Remotion sur ce poste (environ 250 Mo, une fois)…") if remotion else
                                 _("Installer HyperFrames sur ce poste (environ 200 Mo, une fois)…"))
        self.b_installer.setVisible(manque)
        self.b_installer.setEnabled(not occupe)

    def lire(self):
        a = copy.deepcopy(self.anim) if self.anim else ML.fiche(self.description.toPlainText())
        a["description"] = self.description.toPlainText().strip()
        a["taille"] = list(self.format.currentData())
        a["charte"] = self.charte.currentData()
        a["transparent"] = self.transparent.isChecked()
        a["style_film"] = "shorts" if (self.style_film.currentData() or "").startswith("shorts") else ""
        a["moteur_libre"] = self.moteur_choisi()
        a["bruitages"] = self.bruitages.isChecked()
        a["mes_images"] = [dict(m) for m in self._mes_images]
        if self.duree.value() > 0:
            a["duree"], a["duree_imposee"] = float(self.duree.value()), True
        else:
            a.pop("duree_imposee", None)
            a["duree"] = a.get("duree") or 0.0
        return a

    def voir_journal(self):
        from . import journal
        f = self.ed.window()
        if hasattr(f, "journal_echanges"):
            f.journal_echanges(journal.chemin_motion(), _("Journal du motion design"), _("Aucune construction notée pour l'instant."))

    def _lancer(self, travail, titre, fin):
        from .journal import noter_motion
        noter_motion("── " + titre)
        vu = {"t": ""}

        def noter(txt):                          # chaque étape une fois, sans les pourcentages
            import re
            court = re.sub(r"\d+([.,]\d+)?\s*(%|/\s*\d+)", "", txt or "").strip()
            if court and court != vu["t"]:
                vu["t"] = court
                noter_motion("   " + court)
        self.tache = Tache(travail, titre)
        self.taches.append(self.tache)
        self.ed.encart.suivre(self.tache, titre)
        self.barre.setValue(0)
        self.barre.show()
        self.tache.progression.connect(lambda f, txt: (self.barre.setValue(int(f * 1000)), txt and self.etat.setText(txt), noter(txt)),
                                       Qt.QueuedConnection)

        def fini(r, e):
            noter_motion("   " + ("✕ " + texte_erreur(e) if e else "✓"))
            try:
                self.barre.hide()
                self.tache = None
                fin(r, e)
                self._maj()
            except RuntimeError:
                pass
        self.tache.fini.connect(fini, Qt.QueuedConnection)
        self.tache.start()
        self._maj()

    def _accord(self, texte, prix):
        if getattr(self, "_test_oui", False):
            return True
        return choisir_clair(self, self.windowTitle(), _("{t} : environ {p} $ (votre clef d'IA).", t=texte, p=_prix(prix)),
                             [_("Lancer (environ {p} $)", p=_prix(prix))]) == 0

    # ------------------------------------------------------------------ l'IA écrit, PhilCut vérifie et montre
    def _verifier_et_apercu(self, t, a):
        """Règles du rendu image par image, « hyperframes lint », puis aperçu léger : (anim, aperçu, erreurs)."""
        from . import motion_html as MH
        fautes = ML.fautes(a)
        if fautes:
            return a, "", [_("Règle non respectée : {f}", f=x) for x in fautes]
        if ML.code_de(a) == "remotion":
            return self._apercu_remotion(t, a)
        if not MH.local_pret():
            return a, "", []
        t.avancer(0.55, _("Vérification de la composition (sur ce poste)…"))
        d = os.path.join(M.dossier(), "projets", "libre_verification")
        import shutil
        shutil.rmtree(d, ignore_errors=True)
        MH.preparer_projet(a, d)
        erreurs = MH.verifier(d)
        if erreurs:
            return a, "", erreurs
        t.avancer(0.6, _("Aperçu léger (sur ce poste, gratuit)…"))
        sortie = os.path.join(M.dossier(), f"apercu_libre_{time.strftime('%Y%m%d_%H%M%S')}.mp4")
        leger = ML.apercu_leger(dict(a, transparent=False))
        r = MH.rendre_local(self.params, leger, sortie,
                            lambda f, x: t.avancer(0.6 + 0.4 * f, _("Aperçu léger : {x}", x=x)), t.arret_demande)
        return a, self._avec_sons(a, r), []

    def _sons_dans_le_film(self, a, video):
        if not a.get("bruitages", True) or not (a.get("libre") or {}).get("sons") or not video:
            return video
        try:
            from . import bruitages
            r = bruitages.melanger(video, a["libre"]["sons"], os.path.splitext(video)[0] + "_son.mp4")
        except Exception:      # noqa: BLE001 : sans mélange, les bruitages se posent à part comme avant
            return video
        if r != video:
            a["sons_dans_fichier"] = True
            a["film_sans_bruitages"] = video                     # 1.4.193 : pour poser l'image et les bruitages séparément
        return r

    def _avec_sons(self, a, video):
        """L'aperçu avec ses bruitages, pour les entendre ; un échec laisse l'aperçu muet."""
        if not a.get("bruitages", True) or not (a.get("libre") or {}).get("sons") or not video:
            return video
        try:
            return ML.mixer_sons(video, a["libre"]["sons"], os.path.splitext(video)[0] + "_sons.mp4")
        except Exception:      # noqa: BLE001
            return video

    def _apercu_remotion(self, t, a):
        """Remotion compile le code de l'IA en rendant l'aperçu léger : une erreur de compilation ou d'exécution revient à l'IA."""
        from . import motion_remotion as MR
        if not self._pret_ici():
            return a, "", []
        t.avancer(0.55, _("Remotion compile l'animation et rend l'aperçu léger (sur ce poste, gratuit)…"))
        sortie = os.path.join(M.dossier(), f"apercu_libre_{time.strftime('%Y%m%d_%H%M%S')}.mp4")
        leger = ML.apercu_leger(dict(a, transparent=False))
        try:
            r = MR.rendre(self.params, leger, sortie,
                          lambda f, x: t.avancer(0.55 + 0.45 * f, _("Aperçu léger : {x}", x=x)), t.arret_demande)
        except MR.ErreurRemotion as e:
            return a, "", [e.journal or str(e)]
        return a, self._avec_sons(a, r), []

    def _rendre_ancienne(self):
        """La construction n'a rien donné : l'animation d'avant est encore là, et c'est dit."""
        if self.anim is None and getattr(self, "_ancienne", None):
            self.anim, self._ancienne = self._ancienne, None
            self._montrer_etapes()
            self.message.setText(_("La nouvelle animation n'a pas été construite : c'est la précédente qui est gardée ici (« {t} »).",
                                   t=self.anim.get("titre", "")))
            self._maj()

    def _fin_ancienne(self, r, e):
        """Aperçu refait d'une animation DEJA construite (image changée, modèle repris) : le texte dit que ce n'est pas la nouvelle."""
        self._fin_ia(r, e)
        if r and not e:
            self.message.setText("⚠ " + _("Animation déjà construite, avec sa description d'alors. Si vous avez changé la description, la durée ou "
                                          "les images, cliquez « Construire l'animation ».") + "\n\n" + self.message.text())

    def _fin_ia(self, r, e):
        if e:
            self.etat.setText(_("✕ {e}", e=texte_erreur(e)[:400]))
            self._rendre_ancienne()
            return
        if not r:
            self.etat.setText(_("Arrêté."))
            self._rendre_ancienne()
            return
        a, apercu, erreurs = r
        self._ancienne = None
        for x in (a.get("pro") or {}).get("ratees") or []:
            from .journal import noter_motion
            noter_motion("   ✕ " + x)
        self.anim = a
        self._erreurs = erreurs
        self._manquants = []
        if a.get("duree") and not a.get("duree_imposee"):
            self.duree.blockSignals(True)
            self.duree.setValue(0)
            self.duree.blockSignals(False)
        lib = a.get("libre") or {}
        plan, sons = ML.plan_texte(a), ML.sons_texte(a)
        pro = a.get("pro") or {}
        resume_pro = ""
        if pro.get("modele"):
            from . import motion_pro as MP
            res = lib.get("ressources") or {}
            morceaux = [_("écrite par {m}", m=MP.nom_modele(pro["modele"]))]
            if res.get("blocs"):
                morceaux.append(_("blocs : {l}", l=", ".join(res["blocs"])))
            if res.get("images"):
                morceaux.append(_("dessins : {l}", l=", ".join(res["images"])))
            if res.get("videos"):
                morceaux.append(_("effets vidéo : {l}", l=", ".join(res["videos"])))
            if pro.get("relectures"):
                morceaux.append(_("relectures : {l}", l=" ; ".join(pro["relectures"])))
            if pro.get("ratees"):
                morceaux.append(_("pas fait : {l}", l=" ; ".join(pro["ratees"])))
            resume_pro = "\n" + _("Look pro : {l}.", l=" · ".join(morceaux))
        self.message.setText(_("« {t} », {d} s — {m}", t=a.get("titre", ""), d=f"{a.get('duree', 0):g}", m=lib.get("message", ""))
                             + resume_pro
                             + (("\n" + _("Plan :") + "\n" + plan) if plan else "")
                             + (("\n" + _("Bruitages : {s}", s=sons)) if sons and a.get("bruitages", True) else "")
                             + (("\n" + _("Calée sur la musique (posée à {t} s).", t=f"{a['pose']:g}".replace(".", ",")))
                                if a.get("musique") and a.get("pose") is not None else ""))
        if erreurs:
            self.erreurs.setText(_("La composition a {n} erreur(s) qui gâcheraient le rendu :\n{e}", n=len(erreurs),
                                   e="\n".join("• " + x[:220] for x in erreurs[:5])))
            self.b_erreurs.show()
            self.etat.setText(_("Faites-les corriger par l'IA (le prix est demandé), ou décrivez autrement."))
        else:
            self.erreurs.setText("")
            self.b_erreurs.hide()
        self._montrer_etapes(apercu)
        if apercu:
            self.apercu_fichier = apercu
            self.apercu.charger(apercu, video=True)
            self.etat.setText(_("Regardez l'aperçu (léger, en petit) ; demandez des changements, ou fabriquez en qualité."))
        elif not erreurs:
            self.etat.setText(_("Animation écrite pour Remotion. Pour la voir ici, installez Remotion sur ce poste.")
                              if ML.code_de(a) == "remotion" else
                              _("Composition écrite. Pour la voir ici, installez HyperFrames sur ce poste ; ou fabriquez-la chez "
                                "HeyGen."))
        self.credit.regler(self.services())

    # ------------------------------------------------------------------ 1.4.107 : changer une étape seulement
    def _plan(self):
        return [tuple(x) for x in ((self.anim or {}).get("libre") or {}).get("plan") or []]

    def _montrer_etapes(self, apercu=None):
        """La liste des étapes ; les images (une au milieu de chaque étape) sont prises dans l'aperçu à côté, sans bloquer."""
        plan = self._plan()
        self.etapes.blockSignals(True)
        self.etapes.clear()
        for k, (a, b, t) in enumerate(plan):
            self.etapes.addItem(f"{k + 1}. {a:g}–{b:g} s : {t}")
        self.etapes.blockSignals(False)
        self.g_etapes.setVisible(bool(plan))
        self.onglets.setCurrentIndex(1 if plan and apercu else 0)
        self.b_changer_etape.setEnabled(False)
        self.b_retirer_etape.setEnabled(False)
        if not (apercu and plan and os.path.exists(apercu)):
            return
        import tempfile
        import threading
        boite = {}
        d = tempfile.mkdtemp(prefix="etapes-")

        def prendre():
            try:
                boite["images"] = ML.images_etapes(apercu, plan, d)
            except Exception:      # noqa: BLE001 : sans images, la liste reste lisible
                boite["images"] = []
        fil = threading.Thread(target=prendre, daemon=True)
        fil.start()
        self._vignettes = (fil, boite, len(plan))
        QTimer.singleShot(200, self._poser_vignettes)

    def _montrer_etapes_vides(self):
        """Une nouvelle construction ne laisse pas à droite les étapes de la précédente."""
        self._vignettes = None
        self.etapes.clear()
        self.g_etapes.hide()
        self.apercu.hide()
        self.onglets.setCurrentIndex(0)

    def _poser_vignettes(self):
        from PySide6.QtGui import QIcon, QPixmap
        if not self._vignettes:
            return
        fil, boite, n = self._vignettes
        if fil.is_alive():
            QTimer.singleShot(200, self._poser_vignettes)
            return
        self._vignettes = None
        if n != self.etapes.count():
            return
        for k, f in enumerate(boite.get("images") or []):
            if k < self.etapes.count() and os.path.exists(f):
                self.etapes.item(k).setIcon(QIcon(QPixmap(f)))

    def _etape_choisie(self, k):
        plan = self._plan()
        self.b_changer_etape.setEnabled(0 <= k < len(plan))
        self.b_retirer_etape.setEnabled(0 <= k < len(plan))
        if 0 <= k < len(plan) and self.apercu.lecteur is not None:
            a, b, _t = plan[k]
            self.apercu.lecteur.setPosition(int((a + b) / 2 * 1000))

    def retirer_etape(self):
        return self.changer_etape(retirer=True)

    def changer_etape(self, retirer=False):
        k = self.etapes.currentRow()
        plan = self._plan()
        remarque = self.remarque_etape.text().strip()
        if not (0 <= k < len(plan)):
            self.etat.setText(_("Choisissez d'abord une étape dans la liste."))
            return None
        if not remarque and not retirer:
            self.etat.setText(_("Ecrivez d'abord ce qu'il faut changer dans cette étape."))
            self.remarque_etape.setFocus()
            return None
        a0, b0, texte = plan[k]
        garder = ("Keep every other step exactly as it is: same moments, look, texts, images and elements. This request "
                  "overrides the original description where they disagree.")
        if retirer:
            consigne = (f"REMOVE step {k + 1} ({a0:g}-{b0:g} s: {texte}) entirely: nothing of it remains; the following steps "
                        f"move earlier so there is no empty gap, and the total duration gets shorter. {garder}")
        else:
            consigne = (f"Change ONLY step {k + 1} ({a0:g}-{b0:g} s: {texte}): {remarque}. Do not touch what happens before "
                        f"{a0:g} s or after {b0:g} s unless the change needs a smooth link. {garder}")
        quoi = _("L'IA va retirer l'étape {n}", n=k + 1) if retirer else _("L'IA va reprendre l'étape {n}", n=k + 1)
        if not self._accord(quoi, ML.PRIX_CORRIGER):
            return None
        a = self.lire()
        pro = a.get("pro") or {}
        from . import motion_pro as MP
        params = MP.params_modele(self.params, pro["famille"], pro["modele"]) if pro.get("modele") else self.params

        def travail(t):
            self._caler_musique(a)
            t.avancer(0.05, _("L'IA reprend l'étape {n}…", n=k + 1))
            b = ML.corriger(params, a, consigne)
            return self._verifier_et_apercu(t, b)

        def fin(r, e):
            if not e:
                self.remarque_etape.clear()
            self._fin_ia(r, e)
            if e:                                        # 1.4.108 : l'échec se dit, en clair, sous la liste
                self.etat.setText(_("L'étape n'a pas pu être changée : {e}", e=str(e)[:200]))
            elif not retirer and k < self.etapes.count():
                self.etapes.setCurrentRow(k)
        self._lancer(travail, _("Animation libre : étape {n}", n=k + 1), fin)
        return True

    def _caler_musique(self, a):
        """Temps forts de la musique du film, en secondes de l'animation posée à la ligne rouge (calculés dans la tâche)."""
        if not self.caler.isChecked() or not self.caler.isEnabled():
            a.pop("musique", None)
            return a
        t0 = float(a["pose"]) if a.get("pose") is not None else float(self.ed.timeline.position)
        try:
            temps, forts = M.temps_musique(self.ed.projet)
        except Exception:      # noqa: BLE001 : sans calage plutôt que sans animation
            return a
        rel = [round(t - t0, 2) for t in forts if t0 <= t <= t0 + ML.DUREE_MAX]
        ecarts = [b - x for x, b in zip(temps, temps[1:])]
        bpm = round(60 / (sum(ecarts) / len(ecarts)), 1) if ecarts else 0
        tous = [round(t - t0, 2) for t in temps if t0 <= t <= t0 + ML.DUREE_MAX]      # 1.3.1 : toute la grille des temps
        if len(rel) >= 2:
            a["musique"], a["pose"] = {"forts": rel, "temps": tous, "bpm": bpm}, t0
        return a

    def verifier_etapes(self):
        """1.1.8 (Philippe, 21/11 23h02 : « il manque des animations ») : l'IA regarde une image par étape du plan."""
        if not self.apercu_fichier or not self.anim:
            return
        if not self._accord(_("L'IA va regarder l'aperçu, étape par étape"), ML.PRIX_VERIFIER):
            return
        a, video, params = copy.deepcopy(self.anim), self.apercu_fichier, self.params

        def travail(t):
            t.avancer(0.1, _("Images de chaque étape…"))
            return ML.verifier_etapes(params, a, video)

        def fin(r, e):
            if e:
                self.etat.setText(_("✕ {e}", e=texte_erreur(e)[:300]))
                return
            manquent = [x for x in r if not x.get("vue")]
            if not manquent:
                self.etat.setText(_("✓ Toutes les étapes du plan se voient dans l'aperçu."))
                return
            self._manquants = [_("Etape {n} ({a}–{b} s) : {t} — {r}", n=x["n"], a=x["a"], b=x["b"], t=x["texte"],
                                 r=x.get("remarque") or _("ne se voit pas")) for x in manquent]
            self.erreurs.setText(_("Ces étapes ne se voient pas dans l'aperçu :") + "\n" +
                                 "\n".join("• " + x[:220] for x in self._manquants))
            self.b_erreurs.show()               # « Faire corriger » ; la fabrication reste possible (ce n'est pas une erreur de code)
            self.etat.setText(_("Faites-les corriger par l'IA : elle reçoit la liste exacte de ce qui manque."))
        self._lancer(travail, _("Animation libre : vérification des étapes"), fin)

    def creer(self):
        if not self.description.toPlainText().strip():
            self.etat.setText(_("Décrivez d'abord l'animation, en quelques phrases."))
            return
        if self.film_long.isChecked():
            self.decouper_film()
            return
        pro = self._pro_actif()
        from . import motion_pro as MP
        if not self._fonds_a_retirer():
            return
        if not self._accord(_("L'IA va préparer l'animation (blocs, dessins, effets, modèle)") if pro else
                            _("L'IA va écrire l'animation"), MP.PRIX_PREPARER if pro else ML.PRIX_CREER):
            return
        a = self.lire()
        a.pop("libre", None)
        # 1.4.190 (Philippe, 23/12 : « j'ai la lecture du plan, c'est le même ») : pendant une construction, l'ancienne animation est mise de
        # côté ; elle ne revient que si la nouvelle est abandonnée
        self._ancienne, self.anim = self.anim or getattr(self, "_ancienne", None), None
        self._vider_apercu()
        self._erreurs = []
        self._montrer_etapes_vides()
        self.erreurs.setText("")
        self.b_erreurs.hide()
        self.message.setText(_("L'IA écrit l'animation ; l'aperçu de cette nouvelle animation apparaîtra ici."))
        a = ML.fiche(a["description"], a["taille"], a.get("duree") if a.get("duree_imposee") else 0, a["charte"], a["transparent"],
                     a["moteur_libre"]) \
            | ({"duree_imposee": True} if a.get("duree_imposee") else {})

        a["pose"] = float(self.ed.timeline.position) if self.caler.isChecked() else None
        a["bruitages"] = self.bruitages.isChecked()
        a["mes_images"] = [dict(m) for m in self._mes_images]
        if not pro:
            def travail(t):
                t.avancer(0.03, _("Musique du film : temps forts…") if self.caler.isChecked() else "")
                self._caler_musique(a)
                t.avancer(0.05, _("L'IA écrit l'animation (une à deux minutes)…"))
                b = ML.creer(self.params, a)
                return self._verifier_et_apercu(t, b)
            self._lancer(travail, _("Animation libre : écriture"), self._fin_ia)
            return
        dessins, videos, blocs = self.pro_dessins.isChecked(), self.pro_videos.isChecked(), self.pro_blocs.isChecked()
        from . import ia
        dessins = dessins and bool(ia.nettoyer_clef(self.params.get("clef_gemini", "")))
        videos = videos and MP.modele_video(self.params) is not None
        guide = self.pro_guide.isChecked() and MP.modele_guide(self.params) is not None
        params = self.params

        a["avec_3d"] = a["avec_pixel"] = self.pro_3d.isChecked()
        a["avec_plans"] = blocs

        def travail(t):
            t.avancer(0.1, _("Ma bibliothèque : personnages et objets nommés…"))
            biblio = MP.bibliotheque_citee(params, a.get("description", "")) if dessins else []
            biblio = [b for b in biblio if b["id"] not in {m["id"] for m in a["mes_images"]}]        # 1.4.190 : prise telle quelle
            t.avancer(0.2, _("L'IA prépare : blocs, dessins, effets, complexité…"))
            prep = MP.preparer(params, dict(a, moteur_libre=a["moteur_libre"] if blocs or a["avec_pixel"] else "remotion"),
                               dessins, videos, guide, biblio) if biblio else \
                MP.preparer(params, dict(a, moteur_libre=a["moteur_libre"] if blocs or a["avec_pixel"] else "remotion"),
                            dessins, videos, guide)
            if not blocs:
                prep["blocs"] = []
            return prep
        self._lancer(travail, _("Motion design IA : préparation"), lambda r, e: self._apres_preparation(a, r, e))

    def _apres_preparation(self, a, prep, e):
        from . import motion_pro as MP
        if e or not prep:
            self.etat.setText(_("✕ {e}", e=texte_erreur(e)[:400]) if e else _("Arrêté."))
            self._rendre_ancienne()
            return
        fam, modele = MP.modele(self.params, prep["complexite"], self.pro_modele.currentData())
        tours = self.pro_tours.value()
        self._proposer_reprise(prep)
        if not self._guide_voit_mes_images(prep):
            self.etat.setText(_("Rien n'a été fabriqué ; changez les réglages « Look pro » ou la description, puis reconstruisez."))
            self._rendre_ancienne()
            return
        prix = MP.prix(prep, modele, self.params, tours)
        lignes = [prep.get("pourquoi") or "",
                  _("Complexité {c}/3 : écrite par {m}.", c=prep["complexite"], m=MP.nom_modele(modele))]
        if prep["blocs"]:
            lignes.append(_("Blocs : {l}.", l=", ".join(prep["blocs"])))
        if self.moteur_choisi() == "remotion" and self.pro_blocs.isChecked():
            # 1.4.175 (Philippe, 22/12 : titre et confettis moins réussis qu'avec HyperFrames) : le code ne donne à Remotion ni les blocs
            # éprouvés, ni les effets pixel, ni la 3D (écrits pour HyperFrames) ; c'est dit avant de payer
            lignes.append(_("Remotion n'utilise pas les blocs éprouvés, les effets pixel ni la 3D (ils sont écrits pour HyperFrames) : "
                            "pour un titre qui s'illumine ou des confettis soignés, HyperFrames donne en général mieux."))
        if prep.get("pixel"):
            lignes.append(_("Effets pixel (gratuits) : {l}.", l=", ".join(prep["pixel"])))
        if prep.get("plans"):
            lignes.append(_("Plans tout prêts (Video ShotCraft) : {l}.", l=", ".join(prep["plans"])))
        if prep["images"]:
            lignes.append(_("Dessins ({p} $) : {l}.", p=_prix(prix["dessins"]), l=", ".join(x["id"] for x in prep["images"])))
            # 1.4.116 : chaque dessin avec sa fiche (« maxime_corps → Pilote Maxime ») : on voit qui est lié à quoi
            fiches = [f"{x['id']} → {x['nom_biblio']}" for x in prep["images"] if x.get("nom_biblio") and not x.get("modele_fourni")]
            telles = [x["id"] for x in prep["images"] if x.get("telle")]
            modeles = [x["id"] for x in prep["images"] if x.get("modele_fourni")]
            if telles:                                           # 1.4.93
                lignes.append(_("Mes images posées telles quelles (gratuit) : {l}.", l=", ".join(telles)))
            if modeles:
                lignes.append(_("Redessinées d'après mes images : {l}.", l=", ".join(modeles)))
            if fiches:                                           # 1.4.89
                lignes.append(_("Dessinés d'après leur fiche de ma bibliothèque (même visage, même tenue) : {l}.",
                                l=", ".join(fiches)))
        if prep.get("plans3d"):
            from . import blender
            g = MP.modele_guide(self.params)
            lignes.append(_("Plan 3D guidé par {m} ({p} $) : {l} ; le brouillon Blender est gratuit et vous le regardez avant.",
                            m=(g or {}).get("nom", "?"), p=_prix(prix.get("plans3d", 0)),
                            l=", ".join(f"{x['id']} ({x['duree']} s)" for x in prep["plans3d"])))
            if MP.eclate_par_blender(self.params, prep):
                from . import eclate_recette as ER
                lignes.append(_("Eclaté : l'IA écrit les pièces, {d} (compris dans le prix du plan 3D).", d=dict((k, l.lower()) for k, l, _n in ER.NIVEAUX)[
                    self.params.get("motion_pro_details") or "riche"]))
            if not blender.trouver(self.params):
                if getattr(self, "_test_oui", False) or choisir_clair(
                        self, self.windowTitle(), _("Le plan 3D guidé a besoin de Blender (logiciel libre, environ {t} Mo, "
                                                    "téléchargé une fois depuis blender.org dans le dossier de PhilCut).",
                                                    t=blender.TAILLE_MO),
                        [_("Télécharger Blender (gratuit)"), _("Faire sans plan 3D")], annuler=False) != 0:
                    prep["plans3d"] = []
                    prix = MP.prix(prep, modele, self.params, tours)
                    lignes[-1] = _("Plan 3D guidé : abandonné (sans Blender) ; ce moment sera fait en dessins.")
        if prep.get("plans3d") and self.pro_habiller.isChecked():
            # 1.4.175 (Philippe, 22/12 : l'avion éclaté prenait la forme du brouillon) : dit avant de payer
            lignes.append(_("Attention : « Plaquer les dessins sur le brouillon 3D » est coché ; le modèle vidéo risque de recopier "
                            "la forme du brouillon (conseillé : décoché, le dessin donne l'aspect)."))
        if prep["videos"]:
            m = MP.modele_video(self.params)
            lignes.append(_("Effets vidéo par {m} ({p} $) : {l}.", m=(m or {}).get("nom", "?"), p=_prix(prix["videos"]),
                            l=", ".join(x["id"] for x in prep["videos"])))
        lignes.append(_("Ecriture : {p} $ ; relectures ({n} au plus) : jusqu'à {r} $.", p=_prix(prix["ecrire"]), n=tours,
                        r=_prix(prix["relecture"])))
        texte = "\n".join(x for x in lignes if x)
        self.message.setText(texte)
        if not self._accord(texte + "\n\n" + _("Total au plus"), prix["total"]):
            self.etat.setText(_("Rien n'a été fabriqué ; changez les réglages « Look pro » ou la description, puis reconstruisez."))
            self._rendre_ancienne()
            return
        params, params_m = self.params, MP.params_modele(self.params, fam, modele)
        dossier = os.path.join(M.dossier(), "ressources", time.strftime("%Y%m%d_%H%M%S"))
        os.makedirs(dossier, exist_ok=True)
        format_ = "9:16" if a["taille"][1] > a["taille"][0] else ("1:1" if a["taille"][0] == a["taille"][1] else "16:9")
        a["pro"] = {"prep": prep, "famille": fam, "modele": modele, "relectures": []}

        if prep.get("plans3d"):                                  # 1.4.88 : en deux temps, le brouillon est montré entre les deux
            self._deux_temps(a, prep, params, params_m, dossier, format_, modele)
            return

        def travail(t):
            res = {"images": {}, "videos": dict(prep.get("plans3d_repris") or {}), "blocs": {}, "pixel": {}, "plans": {}}
            ratees = []
            n = len(prep["images"]) + len(prep["videos"]) + len(prep["blocs"]) + len(prep.get("plans") or [])
            infos = {e["id"]: e for e in MP.catalogue_pixel()}           # 1.3.1 : effets pixel, rien à télécharger
            for i in prep.get("pixel") or []:
                if i in infos:
                    res["pixel"][i] = infos[i]
            k = 0
            for img in prep["images"]:
                k += 1
                t.avancer(0.02 + 0.25 * k / max(1, n), _("Dessin « {i} » (Nano Banana)…", i=img["id"]))
                if img["id"] in (prep.get("deja") or {}).get("images", {}):     # 1.4.104 : déjà payé, repris
                    res["images"][img["id"]] = prep["deja"]["images"][img["id"]]
                    continue
                try:
                    res["images"][img["id"]] = dict(MP.dessiner(params, img, dossier, comme=MP.image_de_style(prep)), en=img["en"],
                                                     **{k: img[k] for k in ("fiche", "nom_biblio", "genre_biblio", "telle", "decor")
                                                        if k in img})
                    MP.noter_payee(dossier, "images", img["id"], res["images"][img["id"]], a.get("description", ""))
                except Exception as err:      # noqa: BLE001 : sans ce dessin plutôt que sans animation
                    ratees.append(_("dessin « {i} » : {e}", i=img["id"], e=texte_erreur(err)[:120]))
                if t.arret_demande():
                    return None
            for vid in prep["videos"]:
                k += 1
                if vid["id"] in (prep.get("deja") or {}).get("videos", {}):     # 1.4.104 : déjà payé, repris
                    res["videos"][vid["id"]] = prep["deja"]["videos"][vid["id"]]
                    continue
                t.avancer(0.02 + 0.25 * k / max(1, n), _("Effet vidéo « {i} » (une à trois minutes)…", i=vid["id"]))
                try:
                    res["videos"][vid["id"]] = dict(MP.filmer(params, vid, dossier, format_, arret=t.arret_demande,
                                                               progression=lambda f, txt="", i=vid["id"]: t.avancer(
                                                                   t.dernier[0], _("Effet vidéo « {i} » : {t}", i=i, t=txt)
                                                                   if txt else "")), en=vid["en"])
                    MP.noter_payee(dossier, "videos", vid["id"], res["videos"][vid["id"]], a.get("description", ""))
                except Exception as err:      # noqa: BLE001
                    ratees.append(_("effet « {i} » : {e}", i=vid["id"], e=texte_erreur(err)[:120]))
                if t.arret_demande():
                    return None
            for nom in prep["blocs"]:
                k += 1
                t.avancer(0.02 + 0.25 * k / max(1, n), _("Bloc « {i} » (bibliothèque HyperFrames)…", i=nom))
                try:
                    res["blocs"][nom] = MP.source_bloc(nom)
                except Exception as err:      # noqa: BLE001
                    ratees.append(_("bloc « {i} » : {e}", i=nom, e=texte_erreur(err)[:120]))
            for nom in prep.get("plans") or []:
                k += 1
                t.avancer(0.02 + 0.25 * k / max(1, n), _("Plan « {i} » (Video ShotCraft)…", i=nom))
                try:
                    res["plans"][nom] = MP.source_plan(nom, avec_demo=a.get("moteur_libre") == "remotion")
                except Exception as err:      # noqa: BLE001
                    ratees.append(_("plan « {i} » : {e}", i=nom, e=texte_erreur(err)[:120]))
            a["libre"] = {"ressources": res}
            a["pro"]["ratees"] = ratees
            self._caler_musique(a)
            t.avancer(0.3, _("{m} écrit l'animation (une à trois minutes)…", m=MP.nom_modele(modele)))
            b = ML.creer(params_m, a)
            return self._relire(t, b, params, params_m, self.pro_tours.value())
        self._lancer(travail, _("Motion design IA : fabrication"), self._fin_ia)

    def _guide_voit_mes_images(self, prep):
        """1.4.184 (Philippe, 22/12 23h04 : « catastrophique, les formes encore plus collées ») : Grok « rend le brouillon réel »
        sans recevoir aucune image ; il repeint les boules et les boîtes du brouillon, jamais mon Piper. Un plan 3D dont le sujet est
        une de mes images ne part donc plus chez lui sans que ce soit dit. Renvoie False : on arrête là."""
        from . import generateurs_video as GV, motion_pro as MP
        miennes = {i["id"] for i in prep.get("images") or []}
        if not any(miennes & set(x.get("refs") or []) for x in prep.get("plans3d") or []):
            return True
        g = MP.modele_guide(self.params)
        if g is None or g.get("max_images", 0) > 0 or MP.avec_pieces(self.params) or MP.eclate_par_blender(self.params, prep):
            return True                     # 1.4.188 : avec de vraies pièces, la fenêtre du brouillon propose Blender, sans ce modèle
        autres = [m for m in GV.guides(self.params) if m.get("max_images", 0) > 0 and not m.get("sans_video")][:3]
        duree = max(x["duree"] for x in prep["plans3d"])
        choix = getattr(self, "_test_guide", 0 if getattr(self, "_test_oui", False) else None)
        if choix is None:
            libs = [_("Sans plan 3D : mon image animée par le code (gratuit)")]
            libs += [_("Passer à {n} (environ {p} $)", n=m["nom"].split(" :")[0], p=_prix(GV.prix_guide(m, duree))) for m in autres]
            choix = choisir_clair(
                self, self.windowTitle(),
                _("« {m} » ne reçoit aucune image : il recopierait les formes simples du brouillon, pas votre objet.\nUn modèle qui "
                  "reçoit vos images est plus fidèle, mais il suit aussi le brouillon : la forme exacte n'est pas garantie.",
                  m=g["nom"]), libs)
        if choix is None:
            return False
        if 1 <= choix <= len(autres):
            autre = autres[choix - 1]
            self.params["motion_pro_guide"] = autre["id"]
            self.pro_guide_par.setCurrentIndex(max(0, self.pro_guide_par.findData(autre["id"])))
            return True
        prep["plans3d"] = []
        return True

    # ------------------------------------------------------------------ 1.4.104 : ce qui est déjà payé est repris
    def _proposer_reprise(self, prep, choix=None):
        """Philippe, 11/12 23h20 : « 20 minutes pour faire mais j'ai fermé la fenêtre et reprendre ne m'a pas retrouvé ce qui
        est fait ». Dessins, effets et plans 3D déjà fabriqués (3 jours au plus) sous le même nom : proposés, gratuits ; ils
        sortent du prix et ne sont pas refaits."""
        from . import motion_pro as MP
        trouve = MP.ressources_payees(prep)
        if not any(trouve.values()):
            return {}
        lignes = [f"• {i} ({v.get('_quand', '')})" for g in ("images", "videos") for i, v in trouve[g].items()]
        if choix is None:
            choix = getattr(self, "_test_reprise", None)
        if choix is None and getattr(self, "_test_oui", False):          # essais : jamais de question imprévue
            choix = False
        if choix is None:
            choix = choisir_clair(
                self, self.windowTitle(),
                _("Déjà fabriqués et payés, sous le même nom :\n{l}\n\nReprenez-les s'ils vous plaisaient ; refaites-les si vous avez "
                  "changé la description, une image, ou si le résultat n'allait pas.", l="\n".join(lignes)),
                [_("Reprendre ceux-là (gratuit)"), _("Tout refaire (payant)")], annuler=False) == 0
        if not choix:
            return {}
        prep["deja"] = trouve
        ids3d = [x["id"] for x in prep.get("plans3d") or [] if x["id"] in trouve["videos"]]
        prep["plans3d_repris"] = {i: trouve["videos"][i] for i in ids3d}
        prep["plans3d"] = [x for x in prep.get("plans3d") or [] if x["id"] not in ids3d]
        prep["images_reprises"] = [x for x in prep["images"] if x["id"] in trouve["images"]]
        prep["videos_reprises"] = [x for x in prep["videos"] if x["id"] in trouve["videos"]]
        self.etat.setText(_("Repris sans repayer : {l}.", l=", ".join(list(trouve["images"]) + list(trouve["videos"]))))
        return trouve

    # ------------------------------------------------------------------ 1.4.88 : plan 3D guidé, en deux temps
    def _deux_temps(self, a, prep, params, params_m, dossier, format_, modele):
        """1er temps : dessins, Blender si besoin, scène et brouillon ; on regarde et corrige le brouillon ; 2e temps : le plan
        guidé, les effets, les blocs, l'écriture et les relectures."""
        from . import blender, motion_pro as MP

        def temps1(t):
            res = {"images": {}, "videos": dict(prep.get("plans3d_repris") or {}), "blocs": {}, "pixel": {}, "plans": {}}
            ratees = []
            infos = {e["id"]: e for e in MP.catalogue_pixel()}
            for i in prep.get("pixel") or []:
                if i in infos:
                    res["pixel"][i] = infos[i]
            for k, img in enumerate(prep["images"]):
                t.avancer(0.02 + 0.3 * k / max(1, len(prep["images"])), _("Dessin « {i} » (Nano Banana)…", i=img["id"]))
                if img["id"] in (prep.get("deja") or {}).get("images", {}):     # 1.4.104 : déjà payé, repris
                    res["images"][img["id"]] = prep["deja"]["images"][img["id"]]
                    continue
                try:
                    res["images"][img["id"]] = dict(MP.dessiner(params, img, dossier, comme=MP.image_de_style(prep)), en=img["en"],
                                                     **{k: img[k] for k in ("fiche", "nom_biblio", "genre_biblio", "telle", "decor")
                                                        if k in img})
                    MP.noter_payee(dossier, "images", img["id"], res["images"][img["id"]], a.get("description", ""))
                except Exception as err:      # noqa: BLE001
                    ratees.append(_("dessin « {i} » : {e}", i=img["id"], e=texte_erreur(err)[:120]))
                if t.arret_demande():
                    return None
            if not blender.trouver(params):
                blender.installer(lambda f, txt="": t.avancer(0.35 + 0.3 * f, txt), t.arret_demande)
            brouillons = {}
            from . import jonction as J
            for plan in prep["plans3d"]:
                pieces = {}
                try:                             # 1.4.251 : n'importe quel objet, avec ou sans décor, profite du raccord
                    from . import eclate_recette as ER
                    ER.preparer_sujet(params, plan, res["images"], tuple(a["taille"]), dossier)
                except Exception as err:      # noqa: BLE001
                    ratees.append(_("raccord invisible : {e}", e=texte_erreur(err)[:160]))
                try:                             # 1.4.190 : l'image dont l'éclaté part et où il revient, décidée avant tout le reste
                    if J.possible(params, plan, res["images"]):
                        t.avancer(0.64, _("L'IA place « {i} » dans le décor (raccord invisible)…", i=J._sujet(plan, res["images"])))
                        plan["jonction"] = J.creer(params, plan, res["images"], tuple(a["taille"]), dossier)
                        plan["en"] = plan["en"] + J.DEROULE
                except InterruptedError:
                    raise
                except Exception as err:      # noqa: BLE001 : sans jonction, le plan se fait comme avant
                    plan.pop("jonction", None)
                    ratees.append(_("raccord invisible : {e}", e=texte_erreur(err)[:160]))
                if MP.avec_pieces(params) and not MP.eclate_par_blender(params, {"plans3d": [plan]}):       # 1.4.121 : le sujet dessiné devient un objet 3D en vraies pièces (OmniPart)
                    from . import pieces3d as P3
                    for i in MP.refs_objets(plan, res["images"]):
                        t.avancer(0.66, _("Objet 3D en pièces d'après le dessin « {i} » (OmniPart, {p} $)…", i=i,
                                          p=_prix(P3.PRIX)))
                        try:
                            pieces[i] = P3.creer(params, res["images"][i]["chemin"],
                                                 lambda f, txt="": t.avancer(0.66 + 0.04 * f, txt), t.arret_demande)
                        except InterruptedError:
                            raise
                        except Exception as err:      # noqa: BLE001 : sans pièces, le brouillon en formes simples reste
                            ratees.append(_("pièces 3D de « {i} » : {e} ; brouillon en formes simples", i=i, e=texte_erreur(err)[:120]))
                t.avancer(0.7, _("L'IA construit la scène du brouillon 3D « {i} »…", i=plan["id"]))
                scene = MP.scene_plan3d(params, plan, a["taille"], dossier, res["images"], pieces=pieces)
                brouillons[plan["id"]] = MP.brouillon_plan3d(params, plan, scene, dossier,
                                                             lambda f, txt="": t.avancer(0.75 + 0.24 * f, txt), t.arret_demande)
            return res, ratees, brouillons

        def fin1(r, e):
            if e or not r:
                self._fin_ia(r, e)
                return
            res, ratees, brouillons = r
            from .dialogues_brouillon3d import DialogueBrouillon3D
            for plan in list(prep["plans3d"]):
                d = DialogueBrouillon3D(self, params, brouillons[plan["id"]], plan["en"], MP.modele_guide(params),
                                        plan["duree"], dossier)
                d.regler(plan, res["images"], ratees)
                if d.exec() != QDialog.Accepted:
                    prep["plans3d"].remove(plan)
                    ratees.append(_("plan 3D « {i} » : laissé de côté, fait en dessins", i=plan["id"]))
                    continue
                brouillons[plan["id"]] = d.brouillon
                plan["en"] = d.description()
                plan["duree"] = float((d.brouillon.get("scene") or {}).get("duree") or plan["duree"])      # 1.4.188 : la vitesse choisie
            self.etat.setText(_("Brouillon validé : fabrication du plan, puis écriture de l'animation…"))
            self._lancer(lambda t: temps2(t, res, ratees, brouillons), _("Motion design IA : fabrication"), self._fin_ia)

        def temps2(t, res, ratees, brouillons):
            for k, plan in enumerate(prep["plans3d"]):
                t.avancer(0.02, _("Plan 3D « {i} » : le modèle vidéo suit le brouillon (une à cinq minutes)…", i=plan["id"]))
                try:
                    # 1.4.104 : la progression du modèle vidéo est transmise (la barre restait à 2 %)
                    res["videos"][plan["id"]] = dict(MP.filmer_plan3d(
                        params, plan, brouillons[plan["id"]], res["images"], dossier, format_,
                        lambda f, txt="", i=plan["id"]: t.avancer(0.02 + 0.25 * f, _("Plan 3D « {i} » : {t}", i=i, t=txt)
                                                                  if txt else ""),
                        arret=t.arret_demande), en=plan["en"], signature=MP.signature_refs(prep, plan))
                    MP.noter_payee(dossier, "videos", plan["id"], res["videos"][plan["id"]], a.get("description", ""))
                except Exception as err:      # noqa: BLE001 : sans ce plan, l'IA le fera en dessins
                    ratees.append(_("plan 3D « {i} » : {e}", i=plan["id"], e=texte_erreur(err)[:160]))
                if t.arret_demande():
                    return None
            for vid in prep["videos"]:
                if vid["id"] in (prep.get("deja") or {}).get("videos", {}):
                    res["videos"][vid["id"]] = prep["deja"]["videos"][vid["id"]]
                    continue
                t.avancer(0.12, _("Effet vidéo « {i} » (une à trois minutes)…", i=vid["id"]))
                try:
                    res["videos"][vid["id"]] = dict(MP.filmer(params, vid, dossier, format_, arret=t.arret_demande,
                                                               progression=lambda f, txt="", i=vid["id"]: t.avancer(
                                                                   t.dernier[0], _("Effet vidéo « {i} » : {t}", i=i, t=txt)
                                                                   if txt else "")), en=vid["en"])
                    MP.noter_payee(dossier, "videos", vid["id"], res["videos"][vid["id"]], a.get("description", ""))
                except Exception as err:      # noqa: BLE001
                    ratees.append(_("effet « {i} » : {e}", i=vid["id"], e=texte_erreur(err)[:120]))
                if t.arret_demande():
                    return None
            for nom in prep["blocs"]:
                try:
                    res["blocs"][nom] = MP.source_bloc(nom)
                except Exception as err:      # noqa: BLE001
                    ratees.append(_("bloc « {i} » : {e}", i=nom, e=texte_erreur(err)[:120]))
            for nom in prep.get("plans") or []:
                try:
                    res["plans"][nom] = MP.source_plan(nom, avec_demo=a.get("moteur_libre") == "remotion")
                except Exception as err:      # noqa: BLE001
                    ratees.append(_("plan « {i} » : {e}", i=nom, e=texte_erreur(err)[:120]))
            a["libre"] = {"ressources": res}
            a["pro"]["ratees"] = ratees
            self._caler_musique(a)
            t.avancer(0.3, _("{m} écrit l'animation (une à trois minutes)…", m=MP.nom_modele(modele)))
            b = ML.creer(params_m, a)
            return self._relire(t, b, params, params_m, self.pro_tours.value())

        self._lancer(temps1, _("Motion design IA : dessins et brouillon 3D"), fin1)

    def _relire(self, t, b, params, params_m, tours):
        """1.1.16 : l'IA regarde son rendu (une image par étape) et fait corriger ce qui ne se voit pas, `tours` fois au plus ;
        une erreur de code est aussi renvoyée à corriger. Renvoie (anim, aperçu, erreurs) comme _verifier_et_apercu."""
        b, apercu, erreurs = self._verifier_et_apercu(t, b)
        for n in range(tours):
            if t.arret_demande():
                break
            if erreurs:
                t.avancer(0.62, _("Relecture {n}/{m} : l'IA corrige une erreur de code…", n=n + 1, m=tours))
                b = ML.corriger(params_m, b, erreur="\n".join(erreurs))
                b.setdefault("pro", {}).setdefault("relectures", []).append(_("erreur de code corrigée"))
            elif apercu:
                t.avancer(0.62, _("Relecture {n}/{m} : l'IA regarde son aperçu, étape par étape…", n=n + 1, m=tours))
                from . import jonction as J, raccord3d as RC
                try:                             # 1.4.190 : le passage dessin → 3D mesuré sur l'aperçu, sur ce poste
                    raccord = J.remarque(RC.coupures(apercu, b), b)
                except Exception:      # noqa: BLE001
                    raccord = ""
                try:
                    vus = ML.verifier_etapes(params, b, apercu)
                except Exception:      # noqa: BLE001 : la relecture est un plus
                    if not raccord:
                        break
                    vus = []
                manquent = [x for x in vus if not x.get("vue")]
                if raccord and not manquent:
                    t.avancer(0.66, _("Relecture {n}/{m} : le passage vers la 3D se voit, l'IA le corrige…", n=n + 1, m=tours))
                    b = ML.corriger(params_m, b, remarque=raccord)
                    b.setdefault("pro", {}).setdefault("relectures", []).append(_("raccord 3D corrigé"))
                    b, apercu, erreurs = self._verifier_et_apercu(t, b)
                    continue
                if not manquent:
                    b.setdefault("pro", {}).setdefault("relectures", []).append(_("tout se voit"))
                    break
                remarque = "These steps are not visible in the render, fix them so each one clearly shows: " + "; ".join(
                    f"step {x['n']} ({x['a']:g}-{x['b']:g} s) {x['texte']} -> {x.get('remarque') or 'not visible'}" for x in manquent) + ("\n" + raccord if raccord else "")
                t.avancer(0.66, _("Relecture {n}/{m} : {k} étape(s) à corriger…", n=n + 1, m=tours, k=len(manquent)))
                b = ML.corriger(params_m, b, remarque=remarque)
                b.setdefault("pro", {}).setdefault("relectures", []).append(_("{k} étape(s) corrigée(s)", k=len(manquent)))
            else:
                break
            b, apercu, erreurs = self._verifier_et_apercu(t, b)
        return b, apercu, erreurs

    def corriger(self, erreur="", demande=""):
        remarque = demande or (self.remarque.text().strip() if not erreur else "")
        transposer = bool(self.anim and ML.code_de(self.anim) and ML.code_de(self.anim) != self.moteur_choisi())
        if not erreur and not remarque and not transposer:
            self.etat.setText(_("Ecrivez d'abord ce qu'il faut changer."))
            return
        if not self._accord(_("L'IA va reprendre l'animation"), ML.PRIX_CORRIGER):
            return
        a = self.lire()

        pro = a.get("pro") or {}
        from . import motion_pro as MP
        params = MP.params_modele(self.params, pro["famille"], pro["modele"]) if pro.get("modele") else self.params

        def travail(t):
            self._caler_musique(a)
            t.avancer(0.05, _("L'IA reprend l'animation…"))
            b = ML.corriger(params, a, remarque, erreur)
            return self._verifier_et_apercu(t, b)

        def fin(r, e):
            if not e:
                self.remarque.clear()
            self._fin_ia(r, e)
        self._lancer(travail, _("Animation libre : changements"), fin)

    def version_avant(self):
        if not self.anim:
            return
        a = ML.revenir(self.lire())
        self._lancer(lambda t: self._verifier_et_apercu(t, a), _("Animation libre : version d'avant"), self._fin_ia)

    def installer(self):
        from . import packs_ia, motion_remotion as MR
        remotion = self.moteur_choisi() == "remotion"

        def travail(t):
            if not packs_ia.moteur_installe("motion"):
                packs_ia.installer("motion_html", (lambda f, x: t.avancer(f * (0.5 if remotion else 1), x)), t.arret_demande)
            if remotion and not MR.pret():
                MR.installer(self.params, lambda f, x: t.avancer(0.5 + 0.5 * f, x), t.arret_demande)
            return True
        nom = "Remotion" if remotion else "HyperFrames"
        self._lancer(travail, _("Installation de {m}", m=nom),
                     lambda r, e: self.etat.setText("✕ " + texte_erreur(e) if e else _("✓ {m} est installé.", m=nom)))

    def ouvrir_projet(self):
        from . import motion_html as MH, motion_remotion as MR
        a = self.lire()
        d = os.path.join(M.dossier(), "projets", time.strftime("%Y%m%d_%H%M%S") + "_libre")
        if ML.code_de(a) == "remotion":
            MR.projet_libre(a, d + "_remotion")
            d += "_remotion"
        else:
            MH.preparer_projet(a, d, gsap_en_ligne=not MH.gsap_local())
        if not getattr(self, "_test_oui", False):
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QDesktopServices
            QDesktopServices.openUrl(QUrl.fromLocalFile(d))
        return d

    def fabriquer(self):
        from .dialogues_motion import ResultatAnimation
        a, k = self.lire(), self.moteur.currentData()
        ok, quoi = M.etat(k, self.params)
        if not ok:
            self.etat.setText(_("Moteur « {m} » : {e}.", m=M.MOTEURS[k]["nom"], e=quoi))
            return
        p = M.prix(a, k)
        if p and not getattr(self, "_test_oui", False) and choisir_clair(
                self, _("Rendu payant"), _("HeyGen va rendre l'animation : environ {p} $ sur votre crédit HeyGen.", p=_prix(p)),
                [_("Lancer (environ {p} $)", p=_prix(p))]) != 0:
            return
        sortie = M.sortie_pour(a)

        def travail(t):
            r = M.fabriquer(self.params, a, sortie, k, t.avancer, t.arret_demande)
            coupes = []
            try:                                         # 1.4.89 : raccord dessin → plan 3D : vérifié ici, gratuit
                from . import raccord3d as RC
                coupes = RC.coupures(r, a)
                if coupes:
                    t.avancer(0.97, _("Raccord visible : fondu de {d} s posé…", d="0,3"))
                    RC.fondre(r, [c["t"] for c in coupes])
            except Exception:       # noqa: BLE001 : le film reste bon sans fondu
                coupes = []
            # 1.4.116 (Philippe, 13/12 20h32 : « les bruitages créés dans le brouillon n'ont pas été gardés une fois de plus ») :
            # le film fabriqué les a dans son son, comme l'aperçu ; ils ne sont plus posés à part en plus
            r = self._sons_dans_le_film(a, r)
            return r, coupes

        def fin(rc, e):
            r, coupes = rc if isinstance(rc, tuple) else (rc, [])
            if e or not r:
                self.etat.setText("✕ " + (texte_erreur(e) if e else _("rien n'a été fabriqué")))
                return
            self.resultat = r
            self.etat.setText(_("✓ Animation fabriquée."))
            if coupes:
                self.etat.setText(_("✓ Animation fabriquée ; raccord du plan 3D adouci par un fondu de 0,3 s."))
            if coupes and self.proposer_raccord(a, r, coupes[0]):      # 1.4.190 : la question d'abord, le résultat ensuite
                return
            if getattr(self, "_rendre_film", None):                   # 1.4.192 : un plan d'un film : rendu au film
                self._rendre_au_film(r, a)
                return
            if not getattr(self, "_test_oui", False):
                ResultatAnimation(self.ed, r, a).exec()
        self._lancer(travail, _("Animation libre : {m}", m=M.MOTEURS[k]["nom"]), fin)

    # ------------------------------------------------------------------ 1.4.89 : raccord dessin → plan 3D
    def proposer_raccord(self, a, video, coupure, choix=None):
        """Le fondu est posé ; deux remèdes payants proposés, prix affiché : image de départ imposée, ou tout le passage en
        3D. choix (essais) : "depart" | "tout3d" | None."""
        from . import raccord3d as RC
        from . import motion_pro as MP
        g = MP.modele_guide(self.params)
        if g is not None and choix is None and g.get("max_images", 0) == 0:
            # 1.4.184 : sans image de référence, les deux remèdes repeindraient encore le brouillon : jamais proposés à payer
            self.etat.setText(_("Fondu de 0,3 s posé au passage du plan 3D. Les raccords payants ne sont pas proposés avec « {m} » : il ne "
                                "reçoit pas vos images et recopierait le brouillon.", m=g["nom"]))
            return None
        p2, p3 = RC.prix_remedes(self.params, a, coupure)
        if p2 is None:
            return None
        if choix is None and not getattr(self, "_test_oui", False):
            joint = bool((((a.get("libre") or {}).get("ressources") or {}).get("videos") or {}).get(coupure["id"], {}).get("jonction"))
            libs = [_("Garder ce fondu (gratuit)")]
            suites = [None]
            if joint:
                libs.append(_("Faire caler le dessin par l'IA (environ {p} $)", p=_prix(ML.PRIX_CORRIGER)))
                suites.append("caler")
            else:
                libs += [_("Refaire le plan 3D à partir de l'image du film (environ {p} $)", p=_prix(p2)),
                         _("Faire aussi en 3D les 4 secondes d'avant (environ {p} $)", p=_prix(p3))]
                suites += ["depart", "tout3d"]
            r = choisir_clair(
                self, _("Passage du dessin à la 3D"),
                _("A {t} s, l'image change d'un coup : le dessin et le plan 3D ne montrent pas l'objet à la même place.\nPhilCut a adouci ce "
                  "passage par un fondu de 0,3 s. C'est souvent suffisant ; vous pourrez toujours y revenir.",
                  t=f"{coupure['t']:.1f}".replace(".", ",")), libs)
            choix = suites[r] if r is not None and 0 <= r < len(suites) else None
        if choix == "caler":
            from . import jonction as J
            self.anim = a
            self.corriger(demande=J.remarque([coupure], a))
            return "caler"
        if choix == "depart":
            return self._raccord_depart(a, video, coupure)
        if choix == "tout3d":
            return self._raccord_tout3d(a, coupure)
        return None

    def _format(self, a):
        return "9:16" if a["taille"][1] > a["taille"][0] else ("1:1" if a["taille"][0] == a["taille"][1] else "16:9")

    def _raccord_depart(self, a, video, coupure):
        from . import raccord3d as RC
        dossier = os.path.dirname(a["libre"]["ressources"]["videos"][coupure["id"]]["chemin"])

        def travail(t):
            t.avancer(0.05, _("Plan 3D « {i} » refait avec l'image de départ (une à cinq minutes)…", i=coupure["id"]))
            RC.refaire_avec_depart(self.params, a, coupure, video, dossier, self._format(a), arret=t.arret_demande)
            return self._verifier_et_apercu(t, a)
        self._lancer(travail, _("Raccord : image de départ"), self._fin_ia)
        return "depart"

    def _raccord_tout3d(self, a, coupure):
        from . import raccord3d as RC, motion_pro as MP
        recul = min(4.0, coupure["t"])

        def temps1(t):
            t.avancer(0.1, _("L'IA agrandit la scène du brouillon 3D…"))
            return RC.scene_tout_3d(self.params, a, coupure, recul, lambda f, txt="": t.avancer(0.2 + 0.75 * f, txt),
                                    t.arret_demande)

        def fin1(brouillon, e):
            if e or not brouillon:
                self._fin_ia(None, e)
                return
            from .dialogues_brouillon3d import DialogueBrouillon3D
            r = a["libre"]["ressources"]["videos"][coupure["id"]]
            d = DialogueBrouillon3D(self, self.params, brouillon, r.get("en", ""), MP.modele_guide(self.params),
                                    float(r.get("duree") or 5) + recul, os.path.dirname(brouillon["video"]))
            d.regler(dict(r, refs=r.get("refs") or []), (((a.get("libre") or {}).get("ressources") or {}).get("images") or {}))
            if not getattr(self, "_test_oui", False) and d.exec() != QDialog.Accepted:
                self.etat.setText(_("Rien n'a changé : le fondu reste en place."))
                return
            pro = a.get("pro") or {}
            params_m = MP.params_modele(self.params, pro.get("famille", "claude"), pro.get("modele", "")) if pro.get("modele") \
                else self.params

            def temps2(t):
                t.avancer(0.05, _("Plan 3D « {i} » agrandi (une à cinq minutes)…", i=coupure["id"]))
                remarque = RC.filmer_tout_3d(self.params, a, coupure, recul, d.brouillon, d.description(), self._format(a),
                                             arret=t.arret_demande)
                t.avancer(0.6, _("L'IA retire les dessins de ce moment…"))
                return self._verifier_et_apercu(t, ML.corriger(params_m, a, remarque))
            self._lancer(temps2, _("Raccord : tout en 3D"), self._fin_ia)
        self._lancer(temps1, _("Raccord : brouillon agrandi"), fin1)
        return "tout3d"

    # ------------------------------------------------------------------ modèles (1.1.3)
    def garder_modele(self):
        from .dialogues_bibliotheque_creations import garder_rapide
        a = self.lire()
        if not ML.code_de(a) and not a.get("description"):
            self.etat.setText(_("Décrivez d'abord l'animation (ou faites-la construire) pour la garder."))
            return None
        garde = {k: a.get(k) for k in ("description", "taille", "duree", "duree_imposee", "transparent", "moteur_libre", "titre",
                                       "libre", "genre", "cadence")}
        garde["libre"] = {k: v for k, v in (a.get("libre") or {}).items() if k != "historique"}
        x = garder_rapide(self, self.params, "modele_animation", a.get("titre") or a.get("description", "")[:50] or _("Animation"),
                          a.get("description", ""), None, {"anim": garde})
        if x:
            self.etat.setText(_("✓ Modèle « {n} » gardé : « Reprendre un modèle… » le remet, sans repayer l'IA.", n=x["nom"]))
        return x

    # ------------------------------------------------------------------ 1.4.93 : mes images
    def _montrer_mes_images(self):
        """Mes images d'abord (même ordre que _mes_images), puis les personnages et objets de la bibliothèque nommés dans la
        description : vignette, et l'image en grand au survol."""
        from . import motion_pro as MP
        from PySide6.QtWidgets import QListWidgetItem
        from PySide6.QtGui import QPixmap
        from html import escape
        from .grand_apercu import avec_image
        try:
            self._biblio_vue = MP.bibliotheque_citee(self.params, self.description.toPlainText())
        except Exception:      # noqa: BLE001 : la liste ne doit jamais empêcher d'écrire
            self._biblio_vue = []
        self._biblio_vue = [b for b in self._biblio_vue if b["id"] not in {m["id"] for m in self._mes_images}]
        choisi = self.liste_images.currentRow()
        self.liste_images.clear()
        from . import surbrillance as SB
        sources = [[SB.plat(m["id"]).replace("_", " ")] + list(m.get("alias") or []) for m in self._mes_images] \
            + [list(b.get("mots") or [b["nom"]]) for b in self._biblio_vue]
        cites, sans = self.surligneur.regler(sources)
        roles = {"telle": _("telle quelle"), "modele": _("modèle à redessiner")}
        lignes = [(m["id"], roles.get(m["role"], m["role"]), m.get("chemin")) for m in self._mes_images]
        lignes += [(b["nom"], _("ma bibliothèque : dessiné d'après sa fiche"), b.get("fiche")) for b in self._biblio_vue]
        for rang, (nom, role, chemin) in enumerate(lignes):
            alias = (self._mes_images[rang].get("alias") if rang < len(self._mes_images) else
                     self._biblio_vue[rang - len(self._mes_images)].get("alias")) or []
            it = QListWidgetItem(nom + (f" = {', '.join(alias)}" if alias else "") + f"  —  {role}"
                                 + ("" if rang in cites else "  —  " + _("⚠ pas nommée dans le texte")))
            it.setIcon(SB.icone_avec_pastille(None, rang))
            if chemin and os.path.exists(chemin):
                pix = QPixmap(chemin)
                if not pix.isNull():
                    it.setIcon(SB.icone_avec_pastille(pix, rang))
                it.setToolTip(f"<b>{escape(nom)}</b><br>{escape(role)}")
                avec_image(it, chemin)                          # 1.4.195 : la bulle, puis l'image en grand
            self.liste_images.addItem(it)
        self.liste_images.setVisible(bool(lignes))
        self.b_retirer_image.setVisible(bool(lignes))
        if 0 <= choisi < len(lignes):
            self.liste_images.setCurrentRow(choisi)
        for b in (self.b_alias, self.b_ecrire_nom):
            b.setVisible(bool(lignes))
        self.l_noms.setText("⚠ " + _("Sans image ni fiche, l'IA les inventera : {l}.", l=", ".join(sans)) if sans else "")
        self.l_noms.setVisible(bool(sans))

    def ameliorer_description(self):
        from . import assistant_idee as I, motion_pro as MP
        from .cartes_assistant import choisir_proposition
        texte = self.description.toPlainText()
        if len(texte.strip()) < 3:
            self.etat.setText(_("Ecrivez d'abord quelques mots."))
            return None
        self._montrer_mes_images()                         # la liste à jour (le minuteur n'a peut-être pas encore tourné)
        noms = [m["id"] for m in self._mes_images] + [b["nom"] for b in self._biblio_vue]
        ctx = ("Noms à garder mot pour mot (images et personnages déjà fournis) : " + ", ".join(noms) + ". ") if noms else ""
        ctx += ("C'est une animation de motion design : garde l'ordre des moments, rends chaque mouvement concret (d'où à où, "
                "vitesse, durée approximative), une phrase par moment.")

        def fin(r, e):
            if e or not r:
                self.etat.setText(_("L'IA n'a pas pu améliorer le texte : {e}", e=str(e or "")[:160]))
                return
            neuf, pourquoi = r
            choisi = self._test_choix if hasattr(self, "_test_choix") else choisir_proposition(self, texte, neuf, pourquoi)
            if choisi is not None:
                self.description.setPlainText(choisi)
                self.etat.setText("✓ " + _("Texte amélioré."))
            else:
                self.etat.setText(_("Votre texte est gardé."))
        self._lancer(lambda _t: I.ameliorer_texte(self.params, texte, "la description d'une animation de motion design", ctx),
                     _("L'IA améliore le texte"), fin)
        return True

    def _role_demande(self, nom, actuel="telle", avec_style=False):
        from PySide6.QtWidgets import QInputDialog
        from . import motion_pro as MP
        choix = [("telle", _("Objet, logo, personnage à animer (le fond peut être retiré) : gratuit")),
                 ("decor", _("Décor ou image entière (on garde le fond, rien n'est retiré) : gratuit")),
                 ("modele", _("Modèle à redessiner au style de l'animation : environ {p} $", p=_prix(MP.PRIX_IMAGE)))]
        if avec_style:                                       # 1.4.95 : une partie de la photo, dans un style choisi
            choix.append(("style", _("Une partie de l'image, redessinée dans un style (cartoon, manga…) : environ {p} $",
                                     p=_prix(MP.PRIX_IMAGE))))
        if getattr(self, "_test_role", None):
            return self._test_role
        libs = [lib for _k, lib in choix]
        i = next((k for k, (c, _l) in enumerate(choix) if c == actuel), 0)
        lib, ok = choisir_element(self, _("Mon image : {n}", n=nom), _("Rôle de l'image :"), libs, i, False)
        return choix[libs.index(lib)][0] if ok else None

    def creer_mon_image(self):
        """1.4.252 : l'image créée par une phrase suit ensuite le même chemin qu'une image de ce poste (rôle, fond, nom)."""
        from .dialogues_images_film import par_phrase
        return par_phrase(self, self.params, lambda f: self.ajouter_mon_image(f), seul=True, format_="1:1")

    def ajouter_mon_image(self, chemin=None):
        from . import motion_pro as MP
        if not chemin:
            from .widgets import ouvrir_fichier
            chemin = ouvrir_fichier(self, _("Mon image"), _("Images (*.png *.jpg *.jpeg *.webp *.svg)"), "images", self.params)
        if not chemin:
            return None
        nom = MP.nom_image(os.path.splitext(os.path.basename(chemin))[0])
        role = self._role_demande(nom, avec_style=True)
        if role is None:
            return None
        decor = role == "decor"                              # 1.4.179 : décor gardé entier ; le retrait par le module image viendra
        if decor:
            role = "telle"
        if role == "style":                                  # la partie choisie, redessinée : posée ensuite telle quelle
            from .dialogues_zone_style import DialogueZoneStyle
            d = DialogueZoneStyle(self, self.params, chemin)
            if getattr(self, "_test_zone", None):
                d.resultat = self._test_zone
            elif d.exec() != QDialog.Accepted or not d.resultat:
                return None
            chemin, role = d.resultat, "telle"
            nom = MP.nom_image(nom + "_" + (d.style.currentData() or "style"))
        if role == "telle" and not decor:
            chemin = self._proposer_sans_fond(chemin, nom)
        self._mes_images.append({"id": nom, "chemin": chemin, "role": role, **({"decor": True} if decor else {})})
        self._mes_images = MP.mes_images_valides(self._mes_images)
        self._montrer_mes_images()
        self.etat.setText(_("✓ « {n} » : écrivez son nom dans la description pour dire où elle sert (sinon l'IA choisit).", n=nom))
        return self._mes_images[-1]

    def _proposer_sans_fond(self, chemin, nom):
        """1.4.175 (Philippe, 22/12 : le Piper roulait avec son rectangle de fond, les têtes tournaient en rectangles) : une image sans
        transparence posée « telle quelle » garde son fond ; PhilCut le dit et propose de le retirer (gratuit, sur ce poste, la copie
        « _sans_fond.png » à côté, l'original intact). `_test_fond` (essais) : True / False."""
        if chemin.lower().endswith(".svg"):
            return chemin
        from . import fond as F
        try:
            img = F.lire(chemin)
        except Exception:        # noqa: BLE001 : image illisible : l'ajout suit son cours
            return chemin
        if F.a_deja_transparence(img):
            return chemin
        oui = getattr(self, "_test_fond", None)
        interactif = oui is None and self.params.get("motion_fond_images") not in ("oui", "non")
        if oui is None and self.params.get("motion_fond_images") in ("oui", "non"):
            oui = self.params["motion_fond_images"] == "oui"
        if oui is None:
            oui = choisir_clair(
                self, _("Fond de l'image"),
                _("« {n} » a un fond : posée telle quelle, elle bougera avec son rectangle (le Piper roulerait avec son ciel et sa "
                  "piste). Si l'objet doit bouger seul (rouler, tourner, éclater), retirez le fond : gratuit, sur ce poste, l'original "
                  "n'est pas touché. Pour une image de fond ou un décor, gardez-la entière.", n=nom),
                [_("Retirer le fond (gratuit)"), _("Garder l'image avec son fond")], annuler=False) == 0
        if not oui:
            return chemin
        if interactif:                       # 1.4.179 : la fenêtre du module image (avant / après, méthode, tolérance) plutôt qu'un coup muet
            from .dialogues_fond import retirer_fond as fenetre_fond
            sortie = fenetre_fond(self, chemin)
            if sortie:
                self.etat.setText(_("✓ Fond retiré de « {n} » (copie : {c}).", n=nom, c=os.path.basename(sortie)))
                return sortie
            return chemin
        try:
            neuf, _methode = F.retirer_fond(img, "auto")
            neuf = F.recadrer_au_sujet(neuf)
            sortie = F.enregistrer(neuf, F.chemin_copie(chemin))
        except Exception as e:   # noqa: BLE001 : la copie est faite à côté ; sinon l'image reste telle quelle
            self.etat.setText(_("Fond non retiré : {e}", e=str(e)[:120]))
            return chemin
        self.etat.setText(_("✓ Fond retiré de « {n} » (copie : {c}).", n=nom, c=os.path.basename(sortie)))
        return sortie

    def _menu_image(self, pos):
        from PySide6.QtWidgets import QMenu
        if self.liste_images.itemAt(pos) is None:
            return
        self.liste_images.setCurrentItem(self.liste_images.itemAt(pos))
        m = QMenu(self)
        m.addAction(_("Autre nom (alias)…"), lambda: self.changer_alias())
        m.addAction(_("Ecrire son nom dans le texte"), lambda: self.ecrire_nom())
        m.addAction(_("Retirer l'image"), lambda: self.retirer_mon_image())
        m.exec(self.liste_images.mapToGlobal(pos))

    def _ligne_choisie(self):
        """(ma ligne, la fiche de la bibliothèque) de la ligne choisie ; la seule ligne si rien n'est choisi."""
        i = self.liste_images.currentRow()
        if i < 0 and self.liste_images.count() == 1:
            i = 0
        n = len(self._mes_images)
        if i < 0:
            self.etat.setText(_("Choisissez d'abord une image dans la liste."))
            return None, None
        return (self._mes_images[i], None) if i < n else (None, self._biblio_vue[i - n])

    def changer_alias(self, texte=None):
        """Les autres noms de l'image (séparés par des virgules) ; pour une fiche, ils restent dans la bibliothèque."""
        m, b = self._ligne_choisie()
        if m is None and b is None:
            return
        nom, avant = (m["id"], m.get("alias")) if m else (b["nom"], b.get("alias"))
        if texte is None:
            from PySide6.QtWidgets import QInputDialog
            texte, ok = QInputDialog.getText(self, _("Autre nom (alias)…"), _("Dans votre texte, « {n} » s'appelle aussi (séparez par des virgules) :",
                                                                             n=nom), QLineEdit.Normal, ", ".join(avant or []))
            if not ok:
                return
        alias = [" ".join(x.split())[:40] for x in texte.split(",") if x.strip()][:4]
        if m:
            m["alias"] = alias
        else:
            from . import bibliotheque_creations as BC
            e = BC.lire(self.params, b["genre"], b["entree"])
            if e:
                BC.garder(self.params, b["genre"], e["nom"], e.get("description", ""), None, {"alias": alias}, e["id"])
        self._montrer_mes_images()

    def ecrire_nom(self):
        m, b = self._ligne_choisie()
        if m is None and b is None:
            return
        c = self.description.textCursor()
        avant = self.description.toPlainText()[:c.position()]
        c.insertText(("" if not avant or avant[-1].isspace() else " ") + ((m or {}).get("alias") or [m["id"] if m else b["nom"]])[0] + " ")
        self.description.setTextCursor(c)
        self.description.setFocus()
        self._montrer_mes_images()

    def retirer_mon_image(self):
        i = self.liste_images.currentRow()
        if 0 <= i < len(self._mes_images):
            del self._mes_images[i]
            self._montrer_mes_images()
        elif 0 <= i - len(self._mes_images) < len(self._biblio_vue):      # un personnage : son nom sort de la description
            import re
            nom = self._biblio_vue[i - len(self._mes_images)]["nom"]
            texte = re.sub(r"\s*\b" + re.escape(nom) + r"\b", "", self.description.toPlainText(), flags=re.IGNORECASE)
            self.description.setPlainText(texte.strip())
            self._montrer_mes_images()
            self.etat.setText(_("« {n} » retiré de la description.", n=nom))

    def changer_role_image(self, item=None):
        i = self.liste_images.currentRow()
        if not 0 <= i < len(self._mes_images):
            return
        m = self._mes_images[i]
        role = self._role_demande(m["id"], "decor" if m.get("decor") else m["role"])
        if role:
            m["decor"] = role == "decor"
            m["role"] = "telle" if role == "decor" else role
            if not m["decor"]:
                m.pop("decor")
            self._montrer_mes_images()
            self.liste_images.setCurrentRow(i)

    def _image_choisie(self):
        i = self.liste_images.currentRow()
        b = i - len(self._mes_images)
        if 0 <= b < len(self._biblio_vue):         # 1.4.190 (Philippe, 23/12 : « c'est la première image qui vient ») : jamais une autre image
            return self._image_de_la_biblio(self._biblio_vue[b])
        if i < 0 and len(self._mes_images) == 1:
            i = 0
        if not 0 <= i < len(self._mes_images):
            self.etat.setText(_("Choisissez d'abord une image dans la liste (ou ajoutez-en une)."))
            return None, None
        return i, self._mes_images[i]

    def _image_de_la_biblio(self, b):
        """Un personnage de la bibliothèque est redessiné par l'IA, sans fond ; on peut aussi prendre son image telle quelle."""
        choix = getattr(self, "_test_biblio", None)
        if choix is None:
            choix = choisir_clair(
                self, self.windowTitle(),
                _("« {n} » vient de votre bibliothèque. A la construction, l'IA le redessine dans le style de l'animation, déjà sans fond : il "
                  "n'y a rien à retirer.\nVous pouvez aussi utiliser cette image telle quelle.", n=b["nom"]),
                [_("Laisser l'IA le redessiner"), _("Utiliser cette image telle quelle (gratuit)")])
        if choix != 1:
            return None, None
        self._mes_images.append({"id": b["id"], "chemin": b["fiche"], "role": "telle"})
        i = len(self._mes_images) - 1
        self._montrer_mes_images()
        self.liste_images.setCurrentRow(i)
        return i, self._mes_images[i]

    def _remplacer_image(self, i, chemin):
        self._mes_images[i]["chemin"] = chemin
        self._montrer_mes_images()
        self.liste_images.setCurrentRow(i)
        self.etat.setText(_("✓ « {n} » : c'est l'image retouchée qui servira ({c}).", n=self._mes_images[i]["id"],
                            c=os.path.basename(chemin)))

    def _maj_image_animation(self, ident, chemin):
        """1.4.184 (Philippe, 22/12 : « le fond du Piper n'est pas retiré ») : l'animation déjà construite garde sa propre copie des
        images ; fond retiré ou image retouchée après coup, la copie est remplacée et l'aperçu refait (gratuit, sans IA). La
        nouvelle image est posée dans un cadre transparent de la taille de l'ancienne : rien ne se déforme ni ne se déplace."""
        images = (((self.anim or {}).get("libre") or {}).get("ressources") or {}).get("images") or {}
        v = images.get(ident)
        if not v or not v.get("telle") or not chemin or not os.path.exists(chemin):
            return False
        from PySide6.QtGui import QImage, QPainter
        q = QImage(chemin)
        L, H = int(v.get("largeur") or 0), int(v.get("hauteur") or 0)
        if q.isNull() or L < 2 or H < 2:
            return False
        cadre = QImage(L, H, QImage.Format_ARGB32)
        cadre.fill(Qt.transparent)
        q = q.scaled(L, H, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        p = QPainter(cadre)
        p.drawImage((L - q.width()) // 2, H - q.height(), q)      # posé en bas : les roues restent au sol
        p.end()
        base = os.path.splitext(str(v.get("chemin") or ""))[0]
        dossier = os.path.dirname(base) if os.path.isdir(os.path.dirname(base)) else os.path.dirname(chemin)
        sortie = os.path.join(dossier, f"img_{ident}_{time.strftime('%H%M%S')}.png")
        if not cadre.save(sortie):
            return False
        v["chemin"] = sortie
        if self.description.toPlainText().strip() != str(self.anim.get("description") or "").strip():
            return True                    # 1.4.190 : la description a changé : une nouvelle animation se prépare, l'ancienne n'est pas remontrée
        a = self.lire()
        self._lancer(lambda t: self._verifier_et_apercu(t, a), _("Aperçu avec l'image corrigée (gratuit)"), self._fin_ancienne)
        return True

    def _fonds_a_retirer(self):
        """Juste avant de construire : une image à animer qui a encore son fond est signalée. False : construction annulée."""
        from . import fond as F
        reste = []
        for i, m in enumerate(self._mes_images):
            if m.get("role") != "telle" or m.get("decor") or m.get("fond_garde") or str(m["chemin"]).lower().endswith(".svg"):
                continue
            try:
                if not F.a_deja_transparence(F.lire(m["chemin"])):
                    reste.append(i)
            except Exception:      # noqa: BLE001 : image illisible : dite plus tard, à la fabrication
                continue
        if not reste or self.params.get("motion_fond_images") == "non":
            return True
        choix = getattr(self, "_test_fonds", 1 if getattr(self, "_test_oui", False) else None)
        if choix is None:
            choix = choisir_clair(
                self, _("Fond de l'image"),
                _("Ces images ont encore leur fond : {l}.\nDans l'animation, elles bougeront avec leur rectangle.",
                  l=", ".join(f"« {self._mes_images[i]['id']} »" for i in reste)),
                [_("Retirer le fond maintenant (gratuit)"), _("Les garder avec leur fond")])
        if choix is None:
            return False
        for i in reste:
            if choix == 1:
                self._mes_images[i]["fond_garde"] = True
                continue
            self.liste_images.setCurrentRow(i)
            if not self.retirer_fond_image():
                self.etat.setText(_("Construction arrêtée : le fond de « {n} » n'a pas été retiré.", n=self._mes_images[i]["id"]))
                return False
        return True

    def retoucher_image(self, ouvrir=None):
        """1.4.180 (Philippe, 22/12) : l'Atelier image ouvert sur une image de la liste (décor compris) ; ce qu'il garde la remplace."""
        i, m = self._image_choisie()
        if m is None or m["chemin"].lower().endswith(".svg"):
            return None
        from .dialogues_atelier_image import DialogueAtelierImage, Hote
        h = Hote()
        h.titre = m["id"]
        gardes = []
        h.garder = gardes.append
        d = DialogueAtelierImage(self, m["chemin"], h, self.params)
        (ouvrir or (lambda dl: dl.exec()))(d)
        if gardes:
            self._remplacer_image(i, gardes[-1])
            self._maj_image_animation(m["id"], gardes[-1])
            return gardes[-1]
        return None

    def retirer_fond_image(self, ouvrir=None):
        i, m = self._image_choisie()
        if m is None or m["chemin"].lower().endswith(".svg"):
            return None
        from .dialogues_fond import DialogueFond
        d = DialogueFond(self, m["chemin"])
        (ouvrir or (lambda dl: dl.exec()))(d)
        if d.resultat:
            m.pop("decor", None)                              # sans fond, ce n'est plus un décor entier
            self._remplacer_image(i, d.resultat)
            self._maj_image_animation(m["id"], d.resultat)
            return d.resultat
        return None

    def citer_biblio(self):
        """1.4.89 : un personnage ou un objet de la bibliothèque, ajouté par son nom à la description."""
        from .dialogues_bibliotheque_creations import choisir_entree
        from . import motion_pro as MP
        e = choisir_entree(self, self.params, MP.GENRES_BIBLIO)
        if e is None:
            return None
        # 1.4.108 (Philippe, 13/12 : « Pilote Maxime » collé en fin de texte devenait un titre à la fin du film) : le nom va où
        # se trouve le curseur ; sans curseur dans le texte, une ligne claire dit que c'est un personnage, pas un texte à montrer
        cur = self.description.textCursor()
        texte = self.description.toPlainText()
        if self.description.hasFocus() and 0 < cur.position() < len(texte):
            avant = texte[cur.position() - 1]
            self.description.insertPlainText(("" if avant in " \n" else " ") + e["nom"] + " ")
        else:
            self.description.moveCursor(cur.MoveOperation.End)
            lien = _("Personnage de ma bibliothèque") if e.get("genre") == "personnage" else _("Objet de ma bibliothèque")
            self.description.insertPlainText(("" if not texte or texte.endswith("\n") else "\n")
                                             + _("{l} : {n} (à utiliser, pas un texte à afficher).", l=lien, n=e["nom"]))
        self.etat.setText(_("✓ « {n} » : dessiné d'après sa fiche à la construction.", n=e["nom"]))
        return e

    def reprendre_modele(self):
        from .dialogues_bibliotheque_creations import choisir_entree
        e = choisir_entree(self, self.params, ("modele_animation",))
        if e is None:
            return None
        self.appliquer_anim((e.get("donnees") or {}).get("anim") or {}, e["nom"])
        return e

    def appliquer_anim(self, anim, nom=""):
        """Une animation remise telle quelle (modèle gardé, ou création en cours reprise, 1.2.1) : rien de payé n'est refait."""
        a = dict(ML.fiche(""), **(anim or {}))
        a.setdefault("libre", {}).setdefault("historique", [])
        a["charte"] = self.charte.currentData()
        self.anim = a
        self.description.setPlainText(a.get("description", ""))
        self._mes_images = list(a.get("mes_images") or [])
        self._montrer_mes_images()
        t = list(a.get("taille") or (1920, 1080))
        i = next((k for k in range(self.format.count()) if list(self.format.itemData(k)) == t), 0)
        self.format.setCurrentIndex(i)
        self.duree.setValue(float(a.get("duree") or 0) if a.get("duree_imposee") else 0)
        self.transparent.setChecked(bool(a.get("transparent")))
        self.moteur_libre.setCurrentIndex(max(0, self.moteur_libre.findData(ML.moteur_de(a))))
        self.etat.setText(_("✓ « {n} » repris.", n=nom))
        if ML.code_de(a):
            self._lancer(lambda t: self._verifier_et_apercu(t, self.lire()), _("Animation libre : modèle"), self._fin_ancienne)
        self._maj()
        return a

    # ------------------------------------------------------------------ fenêtre
    def a_garder(self):
        """Il y a un travail à ne pas perdre (description écrite ou animation construite)."""
        try:
            return bool(self.anim or self.description.toPlainText().strip())
        except RuntimeError:
            return False

    def _vider_apercu(self):
        """1.1.9 : l'aperçu d'une autre animation ne reste jamais affiché (Philippe : « ça reprend l'ancienne animation »)."""
        try:
            self.apercu.arreter()
            from PySide6.QtCore import QUrl
            if getattr(self.apercu, "lecteur", None) is not None:
                self.apercu.lecteur.setSource(QUrl())
        except Exception:      # noqa: BLE001
            pass
        self.apercu_fichier = ""

    def reduire(self):
        from .widgets import reafficher
        self.apercu.arreter() if hasattr(self.apercu, "arreter") else None
        self.hide()
        e = getattr(self.ed, "encart", None)
        if e is not None and getattr(e, "tache", None) is None:
            e.suivre_message(_("Animation libre rangée : votre travail est gardé."),
                             (_("Afficher l'animation libre"), lambda: reafficher(self)), 20000)

    def nouvelle(self):
        if self.tache and self.tache.isRunning():
            self.etat.setText(_("Attendez la fin du calcul en cours."))
            return
        if self.anim and not getattr(self, "_test_oui", False) and choisir_clair(
                self, self.windowTitle(), _("Repartir de zéro efface de cette fenêtre l'animation, ses étapes, la description et les "
                                            "images choisies (les fichiers restent sur votre disque)."),
                [_("Repartir de zéro"), _("Garder mon animation")], defaut=1, annuler=False) != 0:
            return
        self.anim, self._ancienne, self._erreurs, self.apercu_fichier, self.resultat = None, None, [], "", ""
        self._vider_apercu()
        self.description.clear()
        # 1.4.184 (Philippe, 22/12 : « nouvelle animation, il reset que la partie de gauche ») : tout, à droite aussi
        self._manquants, self._vignettes, self._mes_images = [], None, []
        self.apercu.hide()
        self._montrer_etapes()
        self.remarque_etape.clear()
        self.duree.setValue(0)
        self._montrer_mes_images()
        self.remarque.clear()
        self.erreurs.setText("")
        self.b_erreurs.hide()
        self.message.setText(_("L'aperçu apparaîtra ici (rendu léger sur ce poste, gratuit)."))
        self.apercu.arreter() if hasattr(self.apercu, "arreter") else None
        self.etat.setText("")
        self._maj()

    def done(self, r):
        from .widgets import calcul_en_cours, garder_calcul
        if garder_calcul(self, calcul_en_cours(self)):
            return
        if self.a_garder():                    # fermer ne perd jamais le travail (Philippe, 21/11 20h15)
            self.reduire()
            return
        self.apercu.arreter() if hasattr(self.apercu, "arreter") else None
        super().done(r)
