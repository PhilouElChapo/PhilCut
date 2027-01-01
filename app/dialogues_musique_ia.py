"""Fabrique musique (0.9.37) et Musique en ligne : fenêtres communes à PhilCut et PhilMusic.

Elles ne dépendent pas du montage : PhilCut leur passe un « hôte » (poser dans le film, garder dans les médias,
remplacer un morceau) ; PhilMusic passera le sien (ouvrir dans l'éditeur audio). Sans hôte, le morceau est enregistré.
"""
import html
import os
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea,
                               QMenu, QSlider, QSpinBox, QVBoxLayout, QWidget)

from . import musique_ia as MI
from .langue import _
from .taches import Tache
from .taches import texte_erreur

ALERTE = _("Le morceau reste sur ce poste : rien n'est envoyé. PhilCut n'en garde que le style (tempo, tonalité, instruments, ambiance, "
           "déroulé) ; la mélodie et les paroles ne sont jamais recopiées. Une voix de chanteur ou de personne connue n'est jamais "
           "reproduite : sa manière de chanter est seulement décrite. Pour réorchestrer le morceau lui-même, il doit être libre de droits "
           "ou à vous.")


class Hote:
    """Ce que la fenêtre peut faire du morceau créé ; chaque logiciel fournit le sien (None : enregistrer seulement)."""
    poser = None              # poser(chemin, reglages, a_la_ligne_rouge)
    garder = None             # garder(chemin) : dans les médias / la bibliothèque
    remplacer = None          # remplacer(chemin, reglages) : à la place du morceau repris
    clip = False              # le logiciel sait faire le clip vidéo d'après le morceau (PhilCut)
    bibliotheque = None       # 1.4.122 : bibliotheque() ouvre « Ma bibliothèque » (pour y ranger sa voix)


def _dossier_sorties():
    from .creations import dossier
    return dossier()


def choix_moteur_musique(params, change):
    """1.4.194 : ce poste (gratuit) ou Lyria (clef Gemini). Toujours « ce poste » au départ ; change(moteur, prix) met le prix sur le bouton.
    1.4.244 : Lyria 3.5 reste « Lyria » ; Lyria 4 est une ligne à part, prise seulement quand on la choisit."""
    from . import musique_cloud as MC, packs_ia as P
    prix = f"{MC.PRIX:.2f}".replace(".", ",")
    prix4 = f"{MC.PRIX_4:.2f}".replace(".", ",")
    c = QComboBox()
    c.setAccessibleName(_("Moteur de musique"))
    c.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    c.setMinimumContentsLength(24)
    c.setToolTip(_("Ce poste : gratuit, bon pour le rock, la pop, l'électro. Lyria (Google, votre clef Gemini) : modèle bien plus gros, conseillé pour un "
                   "orchestre ; trois minutes au plus. Aucun nom d'artiste n'est envoyé."))
    c.addItem(_("Sur ce poste (gratuit)"), "")
    if MC.disponible(params):
        c.addItem(_("Lyria, Google : orchestre (environ {p} $)", p=prix), "lyria")
        c.addItem(_("Lyria 4 : plus long, retouches, pistes (environ {p} $)", p=prix4), "lyria4")
        if not P.modele_actif("musique", params):
            c.setCurrentIndex(1)
    c.currentIndexChanged.connect(lambda _i: change(c.currentData(), prix4 if c.currentData() == "lyria4" else prix))
    change(c.currentData(), prix4 if c.currentData() == "lyria4" else prix)
    return c


class DialogueFabriqueMusique(QDialog):
    def __init__(self, parent, params, hote=None, fiche=None, duree=None):
        super().__init__(parent)
        self.params, self.hote = params, hote or Hote()
        self.tache, self.resultat, self.inspiration, self._taches = None, None, None, []
        self.setWindowTitle(_("Fabrique musique (sur ce poste)"))
        self.resize(1000, 800)
        v = QVBoxLayout(self)
        aide = QLabel(_("Décrivez la musique avec la fiche : chaque réglage rend la consigne plus précise. « Améliorer avec l'IA » la "
                        "réécrit comme un producteur. « S'inspirer d'un morceau » reprend le style d'un morceau. La musique est créée sur "
                        "ce poste, gratuitement."))
        aide.setWordWrap(True)
        v.addWidget(aide)
        hm = QHBoxLayout()                       # 1.1.3 : mes modèles (fiches gardées, synchronisées avec la bibliothèque)
        hm.addWidget(QLabel(_("Mes modèles :")))
        b_mod = QPushButton(_("Reprendre un modèle…"))
        b_mod.setToolTip(_("Une fiche gardée avant : style, paroles, voix, inspiration, durée"))
        b_mod.clicked.connect(self.reprendre_modele)
        hm.addWidget(b_mod)
        b_gm = QPushButton(_("☆ Garder cette fiche comme modèle…"))
        b_gm.setToolTip(_("Rangée dans votre bibliothèque de créations (sur tous vos postes), sans avoir besoin de créer la musique"))
        b_gm.clicked.connect(self.garder_modele)
        hm.addWidget(b_gm)
        b_gr = QPushButton(_("Mon groupe…"))          # 1.2.1 : style et voix d'un groupe gardé (choix de Philippe, 25/11)
        b_gr.setToolTip(_("Un groupe de votre bibliothèque : son style et la voix de son chanteur ou de sa chanteuse ; tout reste "
                          "modifiable, et le clip de groupe reprend ensuite ses musiciens"))
        b_gr.clicked.connect(self.choisir_groupe)
        hm.addWidget(b_gr)
        self.groupe_info = QLabel("")
        hm.addWidget(self.groupe_info)
        hm.addStretch(1)
        v.addLayout(hm)
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        corps = QWidget()
        vc = QVBoxLayout(corps)
        zone.setWidget(corps)
        v.addWidget(zone, 1)
        # --- style
        g = QGroupBox(_("2. Style et ambiance"))
        f = QFormLayout(g)
        f.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.famille = QComboBox()
        self.famille.setAccessibleName(_("Famille de style"))
        self.famille.addItem(_("Tous les styles"), "")
        self.famille.addItem(_("Mes styles"), "perso")
        for k, lib in MI.FAMILLES.items():
            self.famille.addItem(lib, k)
        self.style = QComboBox()
        self.style.setAccessibleName(_("Style"))
        self.famille.currentIndexChanged.connect(self._remplir_styles)
        self._style_choisi = False
        self.style.activated.connect(lambda _i: setattr(self, "_style_choisi", True))
        hs = QHBoxLayout()
        hs.addWidget(self.famille)
        hs.addWidget(self.style, 1)
        f.addRow(_("Style"), hs)
        self.ambiance = QComboBox()
        for k, lib in MI.AMBIANCES:
            self.ambiance.addItem(lib, k)
        f.addRow(_("Ambiance"), self.ambiance)
        self.phrase = QPlainTextEdit()
        self.phrase.setAccessibleName(_("Phrase"))
        self.phrase.setMaximumHeight(56)
        self.phrase.setPlaceholderText(_("En plus, avec vos mots : « une valse triste sous la pluie », « chanté à la manière de Sinatra »…"))
        hp = QHBoxLayout()
        hp.addWidget(self.phrase, 1)
        b = QPushButton(_("Style « à la manière de »…"))
        b.setToolTip(_("Un chanteur, un groupe, un compositeur : son style est décrit au moteur, jamais son nom ni sa voix exacte"))
        b.clicked.connect(self._choisir_style)
        hp.addWidget(b, 0, Qt.AlignTop)
        f.addRow(_("Phrase"), hp)
        self.style_info = QLabel("")
        self.style_info.setWordWrap(True)
        self.style_info.setStyleSheet("color:#9ad0ff")
        self.style_info.hide()
        f.addRow(self.style_info)
        vc.addWidget(g)
        # --- fiche
        g = QGroupBox(_("3. Fiche musicale (laisser « auto » : le moteur choisit)"))
        f = QFormLayout(g)
        f.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.tempo = QSpinBox()
        self.tempo.setRange(0, 220)
        self.tempo.setSpecialValueText(_("Auto (selon le style)"))
        self.tempo.setSuffix(_(" battements par minute"))
        f.addRow(_("Tempo"), self.tempo)
        self.tonalite = QComboBox()
        self.tonalite.setAccessibleName(_("Tonalité"))
        for t in MI.TONALITES:
            self.tonalite.addItem(MI.tonalite_fr(t) if t else _("Auto (selon le style)"), t)
        self.mesure = QComboBox()
        for m in MI.MESURES:
            self.mesure.addItem(m or _("Auto"), m)
        ht = QHBoxLayout()
        ht.addWidget(self.tonalite, 1)
        ht.addWidget(QLabel(_("Mesure")))
        ht.addWidget(self.mesure)
        f.addRow(_("Tonalité"), ht)
        # 1.4.114 (Philippe, 13/12 01h16 : musique locale « moins bonne ») : le modèle de ce poste se choisit ici et reste choisi
        # (avant : le dernier téléchargé passait en service sans que rien ne le dise)
        from . import packs_ia as P
        self.modele_local = QComboBox()
        self.modele_local.setAccessibleName(_("Modèle sur ce poste"))
        installes = [c for c in P.installes("musique") + P.installes("chanson") if not c.endswith("_test")]   # 1.4.242 : ACE Music
        for c in sorted(installes, key=lambda c: 0 if "qualite" in c else 1):
            self.modele_local.addItem((P.modeles(avec_essai=True).get(c) or {}).get("nom", c), c)
        if not installes:
            self.modele_local.addItem(_("Aucun installé (Préférences › IA locale)"), "")
            self.modele_local.setEnabled(False)
        actif = P.modele_actif("musique", self.params)
        self.modele_local.setCurrentIndex(max(0, self.modele_local.findData(actif)))
        self.modele_local.setToolTip(_("« Musique de qualité » compose mieux ; « Musique rapide » va plus vite ; « Chansons complètes ACE Music » fait des chansons "
                                         "entières (carte graphique conseillée). Le choix reste."))
        self.modele_local.currentIndexChanged.connect(self._modele_change)
        f.addRow(_("Modèle (sur ce poste)"), self.modele_local)
        self.instruments = QLineEdit()
        self.instruments.setPlaceholderText(_("ex. : violoncelle, piano, cor"))
        f.addRow(_("Instruments"), self.instruments)
        self.sans = QLineEdit()                       # 1.4.69 (Philippe, 08/12 : « rajouter des instruments ou en enlever »)
        self.sans.setPlaceholderText(_("instruments à enlever, ex. : batterie, guitare électrique"))
        f.addRow(_("Sans"), self.sans)
        self.structure = QComboBox()
        for k, lib in MI.STRUCTURES:
            self.structure.addItem(lib, k)
        f.addRow(_("Déroulé"), self.structure)
        self.epoque = QLineEdit()
        self.epoque.setPlaceholderText(_("ex. : son de gramophone des années 30, enregistrement de concert, studio moderne"))
        f.addRow(_("Epoque, son"), self.epoque)
        self.duree = QDoubleSpinBox()
        self.duree.setRange(10, 240)
        self.duree.setSuffix(" s")
        self.duree.setValue(float(duree or 60))
        f.addRow(_("Durée"), self.duree)
        self.instrumental = QCheckBox(_("Sans paroles"))
        self.instrumental.setChecked(True)
        self.voix = QComboBox()
        self.voix.setAccessibleName(_("Voix"))
        for k, (lib, _en) in MI.voix_disponibles().items():
            self.voix.addItem(lib, k)
        from . import paroles as PA
        self.langue = QComboBox()
        self.langue.setAccessibleName(_("Langue"))
        for k, lib in PA.LANGUES.items():
            self.langue.addItem(lib, k)
        from .langue import LANGUE
        self.langue.setCurrentIndex(max(0, self.langue.findData(LANGUE)))
        hv = QHBoxLayout()
        hv.addWidget(self.instrumental)
        hv.addWidget(self.voix, 1)
        hv.addWidget(self.langue)
        # 1.2.0 (choix de Philippe, 25/11) : un seul bouton « Mes voix… » : mes voix gardées et leurs variantes, le catalogue
        # « à la manière de », décrire la voix d'un morceau, voix réelle
        self.b_voix_style = QPushButton(_("Mes voix…"))
        self.b_voix_style.setToolTip(_("Vos voix gardées et leurs variantes (chaude, aiguë…), les manières de chanter du catalogue, "
                                       "une voix décrite d'après un morceau ou une voix réelle : décrites au moteur"))
        self.b_voix_style.clicked.connect(self.mes_voix)
        hv.addWidget(self.b_voix_style)
        f.addRow(_("Voix"), hv)
        # 1.4.122 (Philippe, 13/12 21h27 : « c'est lourd … il faut que ce soit intégré ») : le morceau créé est aussitôt rechanté
        # avec ma vraie voix (gardée dans la bibliothèque), sans passer par « Chanter avec ma voix… »
        hmv = QHBoxLayout()
        self.ma_voix = QComboBox()
        self.ma_voix.setToolTip(_("Après la création, la voix du morceau est refaite avec votre vrai timbre (sur ce poste, "
                                  "gratuit). Votre voix se range une fois : Ma bibliothèque › Nouveau › Voix, avec un "
                                  "enregistrement de vous et l'accord coché."))
        hmv.addWidget(self.ma_voix, 1)
        b_mv = QPushButton(_("Ranger ma voix…"))
        b_mv.setToolTip(_("Ouvre la bibliothèque pour garder un enregistrement de votre voix (une seule fois)."))
        b_mv.clicked.connect(self._ranger_ma_voix)
        hmv.addWidget(b_mv)
        f.addRow(_("Puis rechantée avec"), hmv)
        # 1.4.197 (Philippe, 25/12 : « je ne comprends pas la ligne du dessous… d'autres voix mais pas toutes ??? »)
        a_mv = QLabel(_("« Voix » décrit au moteur la manière de chanter. « Puis rechantée avec » refait ensuite le chant avec le vrai timbre "
                        "d'une voix enregistrée ; en gris, les voix qui n'ont pas ce qu'il faut."))
        a_mv.setWordWrap(True)
        a_mv.setStyleSheet("color:#9a9a9a")
        f.addRow("", a_mv)
        self._remplir_ma_voix()
        self.ma_voix.currentIndexChanged.connect(self._ma_voix_change)
        self.voix_decrite, self.voix_choisie = None, None
        self.voix_decrite_info = QLabel("")
        self.voix_decrite_info.setWordWrap(True)
        self.voix_decrite_info.setStyleSheet("color:#9ad0ff")
        self.b_sans_voix_decrite = QPushButton(_("Ne plus utiliser cette voix décrite"))
        self.b_sans_voix_decrite.clicked.connect(self._sans_voix_decrite)
        self.boite_voix_decrite = QWidget()
        bvd = QVBoxLayout(self.boite_voix_decrite)
        bvd.setContentsMargins(0, 0, 0, 0)
        bvd.addWidget(self.voix_decrite_info)
        # 1.4.200 (Philippe, 25/12 : « la VOIX EST MASCULINE ») : homme ou femme se lit et se choisit ici ; retenu avec la voix
        hge = QHBoxLayout()
        hge.addWidget(QLabel(_("C'est une voix")))
        self.genre_voix = QComboBox()
        for lib, k in ((_("non précisée"), ""), (_("de femme"), "femme"), (_("d'homme"), "homme"), (_("de duo homme / femme"), "duo")):
            self.genre_voix.addItem(lib, k)
        self.genre_voix.setAccessibleName(_("C'est une voix"))
        self.genre_voix.activated.connect(lambda _i: self._genre_choisi())
        hge.addWidget(self.genre_voix)
        hge.addStretch(1)
        bvd.addLayout(hge)
        bvd.addWidget(self.b_sans_voix_decrite, 0, Qt.AlignLeft)
        self.boite_voix_decrite.hide()
        f.addRow(self.boite_voix_decrite)
        # 0.9.66 : le clip vidéo à créer ensuite d'après ce morceau (PhilCut)
        self.clip_lieu, self.clip_anime = QComboBox(), QCheckBox(_("Dessin animé"))
        self.clip_lieu.setAccessibleName(_("Lieu du clip"))
        self.clip_lieu.addItem(_("Pas de clip"), "")
        self.clip_lieu.addItem(_("Clip : concert sur scène"), "concert")
        self.clip_lieu.addItem(_("Clip : tourné ailleurs"), "ailleurs")
        self.clip_lieu.setToolTip(_("Une fois le morceau posé, PhilCut propose le clip du groupe : il écoute le morceau, invente le "
                                    "groupe et découpe les plans sur les mesures (fabrication par le cloud, prix demandé avant)"))
        self.clip_lieu.currentIndexChanged.connect(lambda _i: self.clip_anime.setEnabled(bool(self.clip_lieu.currentData())))
        self.clip_anime.setEnabled(False)
        hcl = QHBoxLayout()
        hcl.addWidget(self.clip_lieu, 1)
        hcl.addWidget(self.clip_anime)
        self.ligne_clip = QWidget()
        self.ligne_clip.setLayout(hcl)
        hcl.setContentsMargins(0, 0, 0, 0)
        f.addRow(_("Clip vidéo"), self.ligne_clip)
        if not getattr(self.hote, "clip", False):
            self.ligne_clip.hide()
            f.labelForField(self.ligne_clip).hide()
        self.paroles = QPlainTextEdit()
        self.paroles.setMaximumHeight(110)
        self.paroles.setPlaceholderText(_("Paroles : tapez-les, ou seulement le début, puis « Écrire les paroles par l'IA ». Balises "
                                          "possibles : [verse] couplet, [chorus] refrain, [bridge], [outro]."))
        self.b_paroles = QPushButton(_("Écrire les paroles par l'IA (thème + début)"))
        self.b_paroles.clicked.connect(self._ecrire_paroles)
        self.niveau_paroles = self._choix_niveau()
        hpa = QHBoxLayout()
        hpa.addWidget(self.niveau_paroles)
        hpa.addWidget(self.b_paroles)
        hpa.addStretch(1)
        self.boite_paroles = QWidget()
        vp = QVBoxLayout(self.boite_paroles)
        vp.setContentsMargins(0, 0, 0, 0)
        vp.addWidget(self.paroles)
        vp.addLayout(hpa)
        f.addRow(self.boite_paroles)
        self.instrumental.toggled.connect(self._bascule_paroles)
        vc.addWidget(g)
        # --- s'inspirer d'un morceau (1.4.68 : remonté en tête, trois sources visibles, récents, déclaration visible)
        g = QGroupBox(_("1. S'inspirer d'un morceau (facultatif)"))
        self.g_inspiration = g
        vi = QVBoxLayout(g)
        hi = QHBoxLayout()
        for lib, bulle, f_ in ((_("Un fichier de ce poste…"), _("Un morceau de votre ordinateur"), lambda: self._choisir_inspiration()),
                               (_("Musiques libres et en ligne…"), _("Archives libres, YouTube Music, YouTube : chercher, écouter, "
                                                                     "télécharger"), self._inspiration_en_ligne),
                               (_("Ma bibliothèque…"), _("Un style musical gardé dans votre bibliothèque"), self._style_biblio)):
            b = QPushButton(lib)
            b.setToolTip(bulle)
            b.clicked.connect(f_)
            hi.addWidget(b)
        b = QPushButton(_("Récents"))
        b.setToolTip(_("Les morceaux déjà choisis ou trouvés (les 20 derniers)"))
        mrec = QMenu(b)
        from . import morceaux_recents as MR
        mrec.aboutToShow.connect(lambda: MR.menu(mrec, lambda c: self._choisir_inspiration(c, origine=None)))
        b.setMenu(mrec)
        hi.addWidget(b)
        self.b_sans_insp = QPushButton(_("Ne plus s'en inspirer"))
        self.b_sans_insp.clicked.connect(self._sans_inspiration)
        self.b_sans_insp.hide()
        hi.addWidget(self.b_sans_insp)
        hi.addStretch(1)
        vi.addLayout(hi)
        self.insp_info = QLabel(_("Aucun morceau choisi."))
        self.insp_info.setWordWrap(True)
        self.insp_info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        vi.addWidget(self.insp_info)
        alerte = QLabel(ALERTE)
        alerte.setWordWrap(True)
        alerte.setStyleSheet("color:#c98a00")
        vi.addWidget(alerte)
        self.a_moi = QCheckBox(_("Ce morceau est à moi, ou libre de droits (je le déclare)"))
        self.a_moi.setToolTip(_("Votre déclaration fait foi : elle permet de réorchestrer le morceau lui-même"))
        self.a_moi.setEnabled(False)
        self.a_moi.clicked.connect(self._case_a_moi)
        vi.addWidget(self.a_moi)
        self.partir = QCheckBox(_("Partir de ce morceau (le réorchestrer dans le style choisi) — morceau libre de droits ou à vous"))
        self.partir.setEnabled(False)
        self.partir.toggled.connect(self._maj)
        vi.addWidget(self.partir)
        hf = QHBoxLayout()
        hf.addWidget(QLabel(_("Proche du morceau")))
        self.proximite = QSlider(Qt.Horizontal)
        self.proximite.setRange(5, 100)
        self.proximite.setValue(50)
        self.proximite.valueChanged.connect(lambda _x: self._maj())
        hf.addWidget(self.proximite, 1)
        hf.addWidget(QLabel(_("Libre")))
        self.fidele = QCheckBox(_("Garder sa structure de près"))
        hf.addWidget(self.fidele)
        self.boite_partir = QWidget()
        self.boite_partir.setLayout(hf)
        self.boite_partir.setEnabled(False)
        vi.addWidget(self.boite_partir)
        # 1.4.197 (Philippe, 25/12) : le chant du morceau d'origine, dit et choisi
        self.boite_chant = QWidget()
        vch = QVBoxLayout(self.boite_chant)
        vch.setContentsMargins(0, 0, 0, 0)
        hch = QHBoxLayout()
        hch.addWidget(QLabel(_("Chant d'origine")))
        self.chant_origine = QComboBox()
        for lib, k in ((_("Automatique"), ""), (_("Retirer le chanteur (le moteur réinvente la mélodie du chant)"), "retirer"),
                       (_("Garder la mélodie chantée (la voix d'origine peut s'entendre)"), "garder")):
            self.chant_origine.addItem(lib, k)
        self.chant_origine.currentIndexChanged.connect(self._maj)
        hch.addWidget(self.chant_origine, 1)
        vch.addLayout(hch)
        self.chant_info = QLabel("")
        self.chant_info.setWordWrap(True)
        self.chant_info.setStyleSheet("color:#c98a00")
        vch.addWidget(self.chant_info)
        self.boite_chant.hide()
        vi.addWidget(self.boite_chant)
        self.b_voix_seule = QPushButton(_("Changer seulement la voix de ce morceau…"))
        self.b_voix_seule.setToolTip(_("Le morceau n'est pas recréé : même musique, même mélodie, même interprétation ; seul le timbre du chant "
                                       "change, avec une voix enregistrée (sur ce poste, gratuit). Mieux avec un soliste qu'avec un choeur."))
        self.b_voix_seule.clicked.connect(lambda: self._changer_voix_seule())
        self.b_voix_seule.setEnabled(False)
        vi.addWidget(self.b_voix_seule, 0, Qt.AlignLeft)
        vc.insertWidget(0, g)
        # --- voix de référence
        g = QGroupBox(_("4. Couleur de voix (facultatif)"))
        vr = QVBoxLayout(g)
        # 1.4.72 (Philippe, 09/12 : « c'est trompeur ») : dire d'emblée ce que fait le moteur
        t = QLabel(_("Un enregistrement de votre voix, ou de celle d'une personne d'accord. Le moteur n'en prend qu'une couleur de "
                     "timbre : la voix chantée sera proche, mais ce ne sera ni cette voix ni sa façon de chanter, et elle change à "
                     "chaque création. Jamais la voix d'un chanteur ou d'une personne connue. Pour que le morceau soit chanté "
                     "avec votre voix, une fois créé : « Chanter avec ma voix… » (sur ce poste, gratuit)."))
        t.setWordWrap(True)
        vr.addWidget(t)
        hr = QHBoxLayout()
        for lib, f_ in ((_("Voix seule : un fichier de ce poste…"), self._choisir_reference),
                        (_("Garder la voix d'un morceau de ce poste…"), lambda: self._voix_d_un_morceau(None)),
                        (_("Musiques libres et en ligne…"), self._voix_en_ligne)):
            b = QPushButton(lib)
            b.clicked.connect(f_)
            hr.addWidget(b)
        b = QPushButton(_("Récents"))
        mrv = QMenu(b)
        mrv.aboutToShow.connect(lambda: MR.menu(mrv, lambda c: self._voix_d_un_morceau(c)))
        b.setMenu(mrv)
        hr.addWidget(b)
        self.b_sans_ref = QPushButton(_("Sans voix de référence"))
        self.b_sans_ref.clicked.connect(lambda: (setattr(self, "reference", None), self._maj()))
        hr.addWidget(self.b_sans_ref)
        hr.addStretch(1)
        vr.addLayout(hr)
        self.accord_ref = QCheckBox(_("C'est ma voix, ou la personne qui chante est d'accord (je le déclare)"))
        self.accord_ref.setToolTip(_("Jamais un chanteur ou une personne connue : pour cela, décrivez sa manière de chanter"))
        vr.addWidget(self.accord_ref)
        self.ref_info = QLabel("")
        self.ref_info.setWordWrap(True)
        vr.addWidget(self.ref_info)
        self.reference = None
        vc.addWidget(g)
        # --- consigne
        g = QGroupBox(_("Consigne envoyée au moteur (en anglais)"))
        vg = QVBoxLayout(g)
        self.apercu_consigne = QLabel("")
        self.apercu_consigne.setWordWrap(True)
        self.apercu_consigne.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.apercu_consigne.setStyleSheet("color:#9aa4b2")
        vg.addWidget(self.apercu_consigne)
        ha = QHBoxLayout()
        self.niveau_ia = self._choix_niveau()
        ha.addWidget(self.niveau_ia)
        self.b_ameliorer = QPushButton(_("Améliorer avec l'IA"))
        self.b_ameliorer.setToolTip(_("L'IA réécrit la fiche en une consigne de producteur (instruments et leur rôle, rythme, harmonie, "
                                      "déroulé, son) ; vous la relisez avant de créer. Rien n'est envoyé sans ce clic."))
        self.b_ameliorer.clicked.connect(self._ameliorer)
        ha.addWidget(self.b_ameliorer)
        ha.addStretch(1)
        vg.addLayout(ha)
        self.utiliser_ia = QCheckBox(_("Utiliser la consigne améliorée (modifiable)"))
        self.utiliser_ia.hide()
        self.utiliser_ia.toggled.connect(self._maj)
        vg.addWidget(self.utiliser_ia)
        from .consigne_bilingue import ConsigneBilingue
        self.consigne_ia = ConsigneBilingue(60)                  # votre langue + l'anglais envoyé, les deux visibles
        self.consigne_ia.hide()
        self.consigne_ia.textChanged.connect(self._maj)
        vg.addWidget(self.consigne_ia)
        vc.addWidget(g)
        vc.addStretch(1)
        # --- bas : créer, avancement, écoute, actions
        self.info = QLabel("")
        self.info.setWordWrap(True)
        v.addWidget(self.info)
        self.etape = QLabel("")
        self.etape.setWordWrap(True)
        self.etape.hide()
        v.addWidget(self.etape)
        self.barre = QProgressBar()
        self.barre.setRange(0, 1000)
        self.barre.hide()
        v.addWidget(self.barre)
        from .widgets import SuiviAttente
        self.suivi = SuiviAttente()
        v.addWidget(self.suivi)
        from .dialogues_creatif import ApercuCreation
        self.apercu = ApercuCreation(self, compact=True)
        self.apercu.hide()
        v.addWidget(self.apercu)
        hb = QHBoxLayout()
        self.b_creer = QPushButton(_("Créer la musique"))
        self.b_creer.setStyleSheet("font-weight:600;padding:6px 18px")
        self.b_creer.clicked.connect(self.creer)
        self.moteur_m = choix_moteur_musique(params, lambda k, p: self.b_creer.setText(
            _("Créer la musique (environ {p} $)", p=p) if k else _("Créer la musique")))
        hb.addWidget(self.moteur_m)
        hb.addWidget(self.b_creer)
        self.b_arreter = QPushButton(_("Arrêter"))
        self.b_arreter.hide()
        self.b_arreter.clicked.connect(lambda: self.tache and self.tache.stopper())
        hb.addWidget(self.b_arreter)
        hb.addStretch(1)
        # 1.4.201 (Philippe, 25/12 : « fenêtre trop grande à cause des boutons du bas, donc les ascenseurs de côté ne sont pas visibles ») :
        # sept boutons sur une ligne élargissaient la fenêtre au-delà de l'écran ; ils vont à la ligne
        from .widgets import FluxLayout
        self.zone_actions = QWidget()
        self.actions = FluxLayout(self.zone_actions, marge=0, espace=6)
        self.zone_actions.hide()
        b = QPushButton(_("Fermer"))
        b.clicked.connect(self.reject)
        from .credit_ia import LignesCredit           # 0.9.95 : écrire et améliorer par Claude ou Gemini
        self.credits = LignesCredit(params, ["anthropic", "google"], self)
        if isinstance(getattr(self, "etat", None), QLabel):
            self.credits.surveiller(self.etat)
        vg.addWidget(self.credits)                    # avec « Améliorer avec l'IA » : c'est elle qui le dépense, le bas reste petit
        hb.addWidget(b)
        v.addWidget(self.zone_actions)
        v.addLayout(hb)
        self._horloge = QTimer(self)
        self._horloge.setInterval(1000)
        self._horloge.timeout.connect(self._tic)
        for w in (self.style, self.ambiance, self.tonalite, self.mesure, self.structure, self.voix):
            w.currentIndexChanged.connect(self._maj)
        for w in (self.tempo, self.duree):
            w.valueChanged.connect(self._maj)
        for w in (self.instruments, self.sans, self.epoque):
            w.textChanged.connect(self._maj)
        self.phrase.textChanged.connect(self._maj)
        # 1.2.0 : « à la manière d'Archangel, voix chaude » : la voix gardée (et sa variante) est prise dans la phrase
        self._minuteur_voix = QTimer(self)
        self._minuteur_voix.setSingleShot(True)
        self._minuteur_voix.setInterval(900)
        self._minuteur_voix.timeout.connect(self.voix_de_la_phrase)
        self.phrase.textChanged.connect(self._minuteur_voix.start)
        self.instrumental.toggled.connect(self._maj)
        self._remplir_styles()
        self._bascule_paroles(True)
        if fiche:
            self.appliquer_fiche(fiche)
        self._maj()
        # 1.2.1 : gardée à chaque changement, à reprendre (Fabrique IA › Reprendre une création en cours…)
        from . import en_cours as EC
        EC.suivre(self, "fabrique_musique", self._etat_en_cours,
                  lambda: self.phrase.toPlainText().strip()[:60] or self.style.currentText())

    # ---- petits outils

    def _modele_change(self, _i=None):
        k = self.modele_local.currentData()
        if k:
            choix = dict(self.params.get("ia_locale_modeles") or {})
            choix["musique"] = k
            self.params["ia_locale_modeles"] = choix
            try:
                self.params.enregistrer()
            except Exception:      # noqa: BLE001 : réglages sans fichier (essais)
                pass

    def _choix_niveau(self):
        """Pour écrire (consigne, paroles) : Claude d'abord, le meilleur pour cela ; Gemini ou l'IA locale au choix."""
        c = QComboBox()
        c.setAccessibleName(_("Ecrire avec"))
        from . import ia
        clefs = {m for m, _k in ia.moteurs(dict(self.params, ia_moteur="claude"))}
        if "claude" in clefs:
            c.addItem(_("Claude (cloud, le meilleur pour écrire)"), "claude")
        if "gemini" in clefs:
            c.addItem(_("Gemini (cloud)"), "gemini")
        c.addItem(_("IA locale (sur ce poste, gratuit)"), "locale")
        voulu = self.params.get("musique_ia_ecrire") or ("claude" if "claude" in clefs else "locale")
        c.setCurrentIndex(max(0, c.findData(voulu)))
        c.currentIndexChanged.connect(lambda _i: self.params.__setitem__("musique_ia_ecrire", c.currentData()))
        return c

    def _remplir_styles(self, *_a):
        fam = self.famille.currentData() or ""
        actuel = self.style.currentData()
        self.style.blockSignals(True)
        self.style.clear()
        if getattr(self, "inspiration", None):
            self.style.addItem(MI.ORIGINE[1], MI.ORIGINE[0])
        self._a_moi_styles = {"perso:" + p["id"]: p for p in MI.styles_a_moi(self.params)}      # 1.4.197 : les miens avec les autres
        for k, p in self._a_moi_styles.items():
            if fam in ("", "perso"):
                self.style.addItem(p["nom"] if fam else f"{p['nom']}  ·  {_('Mes styles')}", k)
        if fam == "perso" and not self._a_moi_styles:
            self.style.addItem(_("Aucun encore : « à la manière de »… › + Mon style"), "pop_aerienne")
        for s in MI.STYLES:
            if not fam or s[2] == fam:
                self.style.addItem(s[1] if fam else f"{s[1]}  ·  {MI.FAMILLES[s[2]]}", s[0])
        i = self.style.findData(actuel)
        if i < 0 and not fam:
            i = self.style.findData("pop_aerienne")
        self.style.setCurrentIndex(max(0, i))
        self.style.blockSignals(False)
        self._maj()

    # ------------------------------------------------------------------ 1.4.122 : chantée avec ma vraie voix
    def _voix_enregistrees(self):
        """Toutes les voix de la bibliothèque : [(entrée, fichier ou "", voix déjà seule ?, raison si elle ne peut pas servir)]."""
        from . import voix_familles as VF
        try:
            return VF.voix_chantees(self.params)
        except Exception:      # noqa: BLE001
            return []

    def _remplir_ma_voix(self):
        garde = self.params.get("musique_ma_voix") or ""
        self.ma_voix.blockSignals(True)
        self.ma_voix.clear()
        self.ma_voix.addItem(_("La voix créée par le moteur"), "")
        from . import voix_entrainement as VE
        for e, _ch, _s, raison in sorted(self._voix_enregistrees(), key=lambda v: bool(v[3])):     # les voix prêtes d'abord
            if raison:
                self.ma_voix.addItem(_("{n} : {r}", n=e.get("nom", ""), r=raison), "")
                self.ma_voix.model().item(self.ma_voix.count() - 1).setEnabled(False)
            else:                                                # 1.4.146 : « Archangel » plutôt que « Ma voix : Archangel »
                self.ma_voix.addItem(_("{n} (voix entraînée)", n=e.get("nom", "")) if VE.modele(e) else e.get("nom", ""), e["id"])
        i = self.ma_voix.findData(garde)
        self.ma_voix.setCurrentIndex(max(0, i))
        self.ma_voix.blockSignals(False)

    def _ma_voix_change(self, *_a):
        self.params["musique_ma_voix"] = self.ma_voix.currentData() or ""
        try:
            self.params.enregistrer()
        except AttributeError:
            pass
        if hasattr(self, "chant_origine"):
            self._maj()

    def _ranger_ma_voix(self):
        if self.hote.bibliotheque:
            self.hote.bibliotheque()
            self.info.setText(_("Dans la bibliothèque : Nouveau › Voix, donnez un enregistrement de vous, cochez l'accord, "
                                "gardez ; elle apparaît ensuite dans « Puis rechantée avec »."))
        else:
            self.info.setText(_("Ouvrez Ma bibliothèque › Nouveau › Voix, gardez un enregistrement de vous, cochez l'accord."))
        self._remplir_ma_voix()

    def changeEvent(self, e):                    # revenue de la bibliothèque : la liste des voix à jour
        super().changeEvent(e)
        from PySide6.QtCore import QEvent
        if e.type() == QEvent.ActivationChange and self.isActiveWindow():
            try:
                self._remplir_ma_voix()
            except (AttributeError, RuntimeError):
                pass

    def ref_ma_voix(self):
        """Le fichier de ma voix choisie, ou None (voix du moteur)."""
        i = self.ma_voix.currentData()
        if not i:
            return None
        return next((ch for e, ch, _s, _r in self._voix_enregistrees() if e["id"] == i and ch), None)

    def _timbre_prevu(self):
        """Avec quoi le chant sera refait après la création : la vraie voix choisie, sinon l'extrait d'une voix inventée ; "" : rien."""
        from . import voix_familles as VF
        r = self.ref_ma_voix()
        if r or not self.voix_decrite:
            return r or ""
        return VF.timbre_cree(self.params, self.voix_choisie, (self.voix_decrite or {}).get("fichier") or "")

    def _rechanter(self, chemin, ref):
        """Le morceau créé, rechanté aussitôt avec ma voix ; l'original reste écoutable."""
        from . import labo_local as LL
        manque = LL.manque("voixchant")
        if manque:
            self.info.setText(_("Musique créée avec la voix du moteur : pour votre voix, il manque : {m}", m=manque))
            return None
        params = self.params
        sortie = os.path.splitext(chemin)[0] + "_ma_voix.wav"
        self._original = chemin
        from . import voix_entrainement as VE
        from . import voix_familles as VF
        creee = ref == VF.timbre_cree(params, self.voix_choisie, (self.voix_decrite or {}).get("fichier") or "")
        seule = next((s for _e, ch, s, _r in self._voix_enregistrees() if ch == ref), not creee)      # un extrait créé a un piano derrière
        modele = VE.modele_de_reference(params, ref)
        ch = self.voix_choisie or {}
        reglee = next((e for e, c, _s, _r in self._voix_enregistrees() if c == ref and ch.get("entree") == e["id"] and ch.get("reglages")
                       and VF.son_reel(e)), None)

        def faire(tache):
            voix = ref
            if reglee is not None:                        # 1.4.213 : la variante choisie (chaude, grave…) de cette vraie voix
                tache.avancer(0.02, _("La voix est réglée sur ce poste…"))
                voix = VF.timbre_regle(params, reglee, None, ch["reglages"]) or ref
            elif not seule:                                  # un enregistrement ajouté tel quel : sa voix d'abord isolée
                from . import levres
                voix = levres.isoler_voix(ref, params, lambda f, txt="": tache.avancer(0.1 * f, txt), lambda: tache.arret)
            return LL.chanter_avec_ma_voix(chemin, voix, sortie, 0.72, "auto", 0.0, params, tache.avancer, lambda: tache.arret, pas=30,
                                           modele=modele)
        t = Tache(faire, _("Chantée avec ma voix"))
        self.tache_voix = t
        from .widgets import suivre_en_fond
        suivre_en_fond(self, t, _("Fabrique musique : le chant refait avec votre voix"))
        t.progression.connect(self._progression, Qt.QueuedConnection)
        self.b_creer.setEnabled(False)
        self.barre.setValue(0)
        self.barre.show()
        self.etape.show()
        self._t0 = time.monotonic()
        self._horloge.start()
        self.info.setText(_("Morceau créé ; le chant est refait avec votre voix (sur ce poste)…"))

        def fini(r, err):
            try:
                self._horloge.stop()
                self.barre.hide()
                self.etape.hide()
                self.b_creer.setEnabled(True)
                if err or not r:
                    self.info.setText("<span style='color:#ff6b6b;font-weight:600'>" + html.escape(
                        _("✕ Voix non changée : vous entendez encore la voix d'origine. {e}", e=texte_erreur(err)[:200] if err else "?")) + "</span>")
                    return
                self.resultat = r
                self.apercu.charger(r, video=False)
                self.info.setText(_("✓ Morceau chanté avec votre voix. Écoutez-le, puis choisissez :"))
                self._action(_("Écouter avec la voix du moteur"), lambda: self.apercu.charger(self._original, video=False))
                from . import dialogues_table_voix as DT, table_voix as TV
                if TV.possible(r):

                    def peaufiner():
                        self.apercu.arreter()
                        f = DT.ouvrir(self, self.params, r, ecarts=VF.ecarts(reglee, {"reglages": ch["reglages"]}) if reglee else None,
                                      nom_variante=ch.get("nom", ""), utiliser=lambda f: None, libelle_utiliser=_("Garder ce mélange"))
                        if f:
                            self.resultat = f
                            self.apercu.charger(f, video=False)
                    self._action(_("🎚 Peaufiner…"), peaufiner)
            except RuntimeError:
                pass
        t.fini.connect(fini, Qt.QueuedConnection)
        t.start()
        return t

    def _bascule_paroles(self, sans):
        self.boite_paroles.setVisible(not sans)
        self.voix.setEnabled(not sans and not self.voix_decrite)
        self.langue.setEnabled(not sans)
        self.b_voix_style.setEnabled(not sans)
        self.ma_voix.setEnabled(not sans)

    def fiche(self):
        f = MI.fiche_vide()
        f.update(style=self.style.currentData() or "pop_aerienne", ambiance=self.ambiance.currentData() or "", phrase=self.phrase.toPlainText().strip(),
                 tempo=self.tempo.value(), tonalite=self.tonalite.currentData() or "", mesure=self.mesure.currentData() or "",
                 instruments=self.instruments.text().strip(), sans=self.sans.text().strip(), structure=self.structure.currentData() or "", voix=self.voix.currentData() or "auto",
                 epoque=self.epoque.text().strip(), duree=self.duree.value(), instrumental=self.instrumental.isChecked(),
                 paroles=self.paroles.toPlainText(), langue=self.langue.currentData() or "fr", inspiration=self.inspiration,
                 consigne_ia=self.consigne_ia.toPlainText().strip(), utiliser_ia=self.utiliser_ia.isChecked() and self.utiliser_ia.isVisible())
        if f["style"] in getattr(self, "_a_moi_styles", {}):
            f["style_perso"] = dict(self._a_moi_styles[f["style"]])
        if self.inspiration and self.partir.isChecked():
            f["source"] = {"chemin": self.inspiration.get("chemin"), "force": (105 - self.proximite.value()) / 100,
                           "fidele": self.fidele.isChecked(), "chant": self.chant_origine.currentData() or "",
                           "rechante": not self.instrumental.isChecked() and bool(self._timbre_prevu())}       # 1.4.197 : à gauche « Proche » = 1 (était à l'envers)
        if self.reference:
            f["voix_reference"] = {"chemin": self.reference}
        if self.voix_decrite:
            f["voix_decrite"] = dict(self.voix_decrite)
        if getattr(self, "voix_choisie", None):
            f["voix_choisie"] = dict(self.voix_choisie)
        if getattr(self, "groupe_choisi", None):
            f["groupe"] = dict(self.groupe_choisi)
        if self.clip_lieu.currentData():
            f["clip"] = {"lieu": self.clip_lieu.currentData(), "anime": self.clip_anime.isChecked()}
            if getattr(self, "groupe_choisi", None):
                f["clip"]["groupe"] = self.groupe_choisi["id"]
        return f

    def appliquer_fiche(self, f):
        f = dict(MI.fiche_vide(), **(f or {}))
        st = MI._STYLE.get(f["style"]) or f["style"] in getattr(self, "_a_moi_styles", {})
        if st:
            self.famille.setCurrentIndex(0)
            self.style.setCurrentIndex(max(0, self.style.findData(f["style"])))
        for w, k in ((self.ambiance, "ambiance"), (self.tonalite, "tonalite"), (self.mesure, "mesure"), (self.structure, "structure"),
                     (self.voix, "voix"), (self.langue, "langue")):
            w.setCurrentIndex(max(0, w.findData(f.get(k) or "")))
        self.phrase.setPlainText(f.get("phrase") or "")
        self.tempo.setValue(int(f.get("tempo") or 0))
        self.instruments.setText(f.get("instruments") or "")
        self.sans.setText(f.get("sans") or "")
        self.epoque.setText(f.get("epoque") or "")
        self.duree.setValue(float(f.get("duree") or 60))
        self.instrumental.setChecked(bool(f.get("instrumental", True)))
        self.paroles.setPlainText(f.get("paroles") or "")
        if f.get("consigne_ia"):
            self.consigne_ia.setPlainText(f["consigne_ia"])
            self.consigne_ia.show()
            self.utiliser_ia.show()
            self.utiliser_ia.setChecked(bool(f.get("utiliser_ia")))
        if f.get("inspiration"):
            self._style_choisi = True
            self._montrer_inspiration(dict(f["inspiration"]))
            self.style.setCurrentIndex(max(0, self.style.findData(f["style"])))
        if f.get("voix_choisie"):                          # d'abord : la voix décrite y retrouve son genre
            self.voix_choisie = dict(f["voix_choisie"])
        if f.get("voix_decrite"):
            self._poser_voix_decrite(dict(f["voix_decrite"]))
        if f.get("groupe"):
            self.groupe_choisi = dict(f["groupe"])
            self.groupe_info.setText(_("Groupe : {n}", n=self.groupe_choisi.get("nom", "")))
        cl = f.get("clip") or {}
        self.clip_lieu.setCurrentIndex(max(0, self.clip_lieu.findData(cl.get("lieu", ""))))
        self.clip_anime.setChecked(bool(cl.get("anime")))

    def _maj(self, *_a):
        f = self.fiche()
        c = MI.consigne(f, self.params)
        reglages = [f"{c['bpm']} bpm" if c["bpm"] else "", MI.tonalite_fr(c["keyscale"]), c["mesure"]]
        texte = c["caption"] + "\n" + " · ".join(x for x in reglages if x)
        if f.get("phrase") or f.get("instruments") or f.get("sans") or f.get("epoque"):
            texte += "\n" + _("(vos mots sont traduits en anglais au moment de créer)")
        if f.get("source"):
            texte += "\n" + _("Réorchestration du morceau « {n} », proximité {p} %.", n=os.path.basename(f["source"]["chemin"] or ""),
                              p=105 - self.proximite.value())
            self._dire_chant(f)
        self.apercu_consigne.setText(texte)
        lignes = [_("🎭 « {n} » → {d}", n=n, d=d) for n, d in c["styles"]]
        if c["inconnus"]:
            lignes.append(_("❓ Style inconnu : {n}. Décrivez-le (voix, orchestre, époque) ou « Améliorer avec l'IA ».", n=", ".join(c["inconnus"])))
        if c["styles"]:
            lignes.append(_("Le nom n'est pas envoyé au moteur : seule cette description l'est."))
        self.style_info.setText("\n".join(lignes))
        self.style_info.setVisible(bool(lignes))
        self.boite_partir.setEnabled(self.partir.isChecked())
        self.boite_chant.setVisible(bool(f.get("source")))
        if self.reference:
            self.ref_info.setText(_("Couleur de voix prise de : {f}", f=os.path.basename(self.reference)))
        else:
            self.ref_info.setText(_("Aucune : le moteur choisit la voix décrite par la fiche."))
        self.b_sans_ref.setVisible(bool(self.reference))
        # 1.4.70 (Philippe, 08/12 23h31 : « quand tu mets une voix de référence, tu mets quoi dans Voix ? ») : rien à choisir ;
        # la ligne Voix le dit, et une voix de référence demande des paroles
        k = self.voix.findData("__reference__")
        if self.reference:
            if k < 0:
                self.voix.blockSignals(True)
                self.voix.insertItem(0, _("Couleur de voix (choisie plus bas, proche mais pas identique)"), "__reference__")
                self.voix.blockSignals(False)
                k = 0
            if self.voix.currentIndex() != k:
                self._voix_avant_ref = self.voix.currentIndex()
                self.voix.setCurrentIndex(k)
            if self.instrumental.isChecked():
                self.instrumental.setChecked(False)
            self.voix.setEnabled(False)
        elif k >= 0:
            self.voix.blockSignals(True)
            self.voix.removeItem(k)
            self.voix.setCurrentIndex(max(0, getattr(self, "_voix_avant_ref", 1) - 1))
            self.voix.blockSignals(False)
            self.voix.setEnabled(not self.instrumental.isChecked() and not self.voix_decrite)

    def _dire_chant(self, f):
        """Ce que devient le chant du morceau d'origine avec les choix en cours."""
        from . import separation as S
        if MI.chant_retire(f):
            m = S.manquant(self.params)
            t = _("Le chanteur d'origine sera retiré avant la création (sur ce poste, gratuit) ; la mélodie du chant sera nouvelle.")
            if (f.get("paroles") or "").strip() and not f.get("instrumental"):
                t = _("⚠ Sans le chanteur d'origine comme guide, le moteur oublie souvent les paroles : préférez « Automatique ».")
            if m:
                t = _("⚠ Le chanteur d'origine ne peut pas être retiré : {m} Sans cela, sa voix peut s'entendre.", m=m)
        elif f["source"].get("rechante") and not f.get("instrumental"):
            t = _("La mélodie chantée est gardée ; le chant est ensuite refait avec la voix choisie.")
        elif not f.get("instrumental") and MI.voix_voulue(f) and (f.get("paroles") or "").strip():
            t = _("Le chant d'origine guide la mélodie et les paroles ; le moteur chante avec la voix décrite.")
            if f["source"].get("force", 1) < MI.FORCE_CHANT:
                t += " " + _("Proximité remontée à {p} % pour garder les paroles.", p=int(MI.FORCE_CHANT * 100))
        elif f.get("instrumental") or MI.voix_voulue(f):
            t = _("⚠ La voix d'origine peut s'entendre à la place de celle que vous avez choisie.")
        else:
            t = _("Le chant d'origine sert de modèle : la voix peut lui ressembler.")
        self.chant_info.setText(t)

    def _changer_voix_seule(self):
        """1.4.197 (Philippe, 25/12 : « je ne voyais pas comment sur un morceau déjà joué avec voix on peut juste changer la voix »)."""
        ch = (self.inspiration or {}).get("chemin")
        if not ch or not os.path.exists(ch) or not MI.peut_partir_de(ch):
            return
        from .dialogues_chant import DialogueChanter
        self.apercu.arreter()

        def utiliser(chemin):
            self.resultat = chemin
            self._vider_actions()
            self.apercu.charger(chemin, video=False)
            self.apercu.show()
            self.info.setText(_("Même morceau, nouvelle voix : écoutez-le, puis choisissez :"))
            self._actions_poser()
        self._ouvrir_chant(DialogueChanter(self, self.params, ch, self.ref_ma_voix(), utiliser, _("Le mettre dans l'aperçu")))

    def _ouvrir_chant(self, d):
        """La voix choisie dans la fiche (Archangel) est déjà prise ; si elle n'a jamais chanté, on propose de la faire chanter une fois."""
        from . import voix_familles as VF
        vd = self.voix_decrite or {}
        e, va = VF.entree_de(self.params, self.voix_choisie, vd.get("fichier") or "") if vd else (None, None)
        if e is not None and not d.reference:
            timbre = VF.timbre_cree(self.params, self.voix_choisie, vd.get("fichier") or "")
            if timbre and VF.creee(e, timbre):
                d.poser_creee(VF.nom_affiche(e) + (" › " + va["nom"] if va else ""), timbre)
            elif not (e.get("donnees") or {}).get("reel"):
                d.proposer_extrait(e, va)
        d.exec() if not hasattr(self, "_test_chant") else self._test_chant(d)

    def _choisir_style(self):
        from .dialogues_creatif import choisir_style
        nom = choisir_style(self, self.params, "musique")
        if nom:
            p = self.phrase.toPlainText().rstrip(" ,")
            self.phrase.setPlainText((p + ", " if p else "") + _("à la manière de") + " " + nom)
        self._remplir_styles()                             # un style créé là apparaît aussitôt dans la liste

    # ---- 1.2.0 : « Mes voix… »
    def _etat_en_cours(self):
        f = self.fiche()
        if not (f.get("phrase") or f.get("paroles") or f.get("inspiration") or f.get("voix_decrite") or self.resultat):
            return None                                 # rien encore à garder
        return {"fiche": {k: v for k, v in f.items() if k != "source"}, "resultat": self.resultat or ""}

    def mes_voix(self):
        from .dialogues_mes_voix import choisir_voix
        c = choisir_voix(self, self.params, self.paroles.toPlainText(), self.langue.currentData() or "fr",
                         getattr(self.hote, "son_timeline", None))
        if c:
            self.poser_voix(c)
        return c

    def poser_voix(self, c):
        """Une voix de « Mes voix… » (ou trouvée dans la phrase) : sa manière décrite ; son timbre si c'est une voix réelle."""
        self.voix_choisie = {k: c.get(k) for k in ("nom", "entree", "variante", "catalogue", "reglages", "modifiee") if c.get(k)}
        self._poser_voix_decrite(dict(c["voix_decrite"], fichier=c["nom"]))
        if c.get("reference"):
            self.reference = c["reference"]
            self.ref_info.setText(_("Couleur de voix prise de : {f}", f=c["nom"]))
            self.b_sans_ref.setVisible(True)
        texte = _("✓ Voix « {n} ».", n=c["nom"])
        # 1.4.213 (Philippe, 26/12 : « comme si les fichiers ne servaient à rien ») : une vraie voix choisie refait aussi le chant
        self._remplir_ma_voix()
        i = self.ma_voix.findData(c.get("entree") or "?") if c.get("reelle") else -1
        if i > 0:
            self.ma_voix.setCurrentIndex(i)
            texte += " " + _("Le morceau créé sera ensuite rechanté avec son enregistrement.")
        elif not c.get("reelle"):
            self.ma_voix.setCurrentIndex(0)
        self.info.setText(texte)

    def voix_de_la_phrase(self):
        """Une voix gardée nommée dans la phrase passe avant le catalogue : prise, puis retirée de la phrase (elle s'affiche sur la
        ligne Voix). Mot vague (« douce » sans variante douce) : PhilCut demande (choix de Philippe, 25/11)."""
        from . import voix_familles as VF
        texte = self.phrase.toPlainText()
        try:
            t = VF.trouver(texte, self.params)
        except Exception:      # noqa: BLE001 : bibliothèque illisible : la phrase reste telle quelle
            return None
        if not t:
            return None
        e, va = t["entree"], t["variante"]
        if t["mot_inconnu"]:
            va = self._demander_variante(e, t)
            if va is False:
                return None
        self.poser_voix(VF.choix(e, va))
        reste = texte[:t["debut"]] + texte[t["fin"]:] if len(VF._net(texte)) == len(texte) else texte
        reste = " ".join(reste.replace(" ,", ",").split()).strip(" ,;")
        self.phrase.blockSignals(True)
        self.phrase.setPlainText(reste)
        self.phrase.blockSignals(False)
        self._maj()
        return t

    def _demander_variante(self, e, t):
        """Variantes existantes, le modèle principal, ou créer la variante nommée ; False si annulé."""
        from . import voix_familles as VF
        if getattr(self, "_test_variante", None) is not None:
            return self._test_variante(e, t)
        m = QMessageBox(self)
        m.setWindowTitle(_("Quelle voix ?"))
        m.setText(_("« {n} » n'a pas de variante « {m} ». Laquelle prendre ?", n=VF.nom_affiche(e), m=t["mot_inconnu"]))
        boutons = {m.addButton(_("Normale (modèle principal)"), QMessageBox.AcceptRole): None}
        for v in VF.variantes(e):
            boutons[m.addButton(v["nom"], QMessageBox.AcceptRole)] = v
        creer = m.addButton(_("Créer la variante « {m} »", m=VF.TYPES[t["type"]][0]), QMessageBox.AcceptRole)
        m.addButton(_("Annuler"), QMessageBox.RejectRole)
        m.exec()
        b = m.clickedButton()
        if b is creer:
            v = VF.variante_type(t["type"], VF.reglages_de(e), VF.genre_de(e))
            e2 = VF.ajouter_variante(self.params, e, v["nom"], v["reglages"], v["mots"])
            return next((x for x in VF.variantes(e2) if VF._net(x["nom"]) == VF._net(v["nom"])), None)
        return boutons.get(b, False)

    # ---- voix « à la manière de », voix décrite d'un morceau (0.9.63)
    def _voix_a_la_maniere(self):
        from .dialogues_creatif import choisir_style
        nom = choisir_style(self, self.params, "voix")
        if nom:
            self.instrumental.setChecked(False)
            p = self.phrase.toPlainText().rstrip(" ,")
            self.phrase.setPlainText((p + ", " if p else "") + _("chanté à la manière de") + " " + nom)

    def _decrire_voix_en_ligne(self):
        DialogueMusiqueEnLigne(self, self.params, utiliser=lambda ch: self._decrire_voix(ch),
                               libelle_utiliser=_("Décrire sa voix"),
                               aide=_("<b>Décrire la voix d'un morceau</b> : PhilCut isole la voix sur ce poste, mesure sa manière de chanter "
                                      "(registre, étendue, vibrato, timbre) et l'écrit dans la consigne. La voix n'est jamais copiée : "
                                      "le moteur chante avec une autre voix, de la même manière.")).exec()

    def _decrire_voix(self, ch=None):
        """La voix d'un morceau (même mélangée à la musique) : passage choisi, voix isolée sur ce poste, puis DÉCRITE."""
        from .widgets import ouvrir_fichier
        if not ch:
            ch = ouvrir_fichier(self, _("Morceau dont décrire la voix"), _("Sons") + " (*.mp3 *.wav *.flac *.ogg *.m4a *.aac *.opus *.mp4 *.mkv *.webm)",
                                "musique", self.params)
        if not ch:
            return
        passage = choisir_passage(self, ch, _("Passage où la voix chante"),
                                  _("Choisissez 15 à 40 secondes où l'on entend bien la voix : c'est ce passage qui est écouté."))
        if not passage:
            return
        from . import creatif
        manque = creatif.separation_manquante(self.params)
        if manque:
            QMessageBox.information(self, _("Décrire la voix"), manque)
            return
        params = self.params

        def travail(t):
            t.avancer(0.02, _("Extraction du passage…"))
            p = MI.extraire_passage(ch, *passage)
            base = os.path.splitext(os.path.basename(p))[0][:60]
            voix = creatif.extraire_voix(p, os.path.join(_dossier_sorties(), base + "_voix_mesuree.wav"), params,
                                         lambda f, x="": t.avancer(0.05 + 0.8 * f, x), lambda: t.arret)
            r = MI.decrire_voix(voix, lambda f, x="": t.avancer(0.85 + 0.15 * f, x), lambda: t.arret)
            r["fichier"] = os.path.basename(ch)
            return r

        def fin(r, err):
            if err:
                if not isinstance(err, InterruptedError):
                    self.info.setText(_("✕ Voix non décrite : {e}", e=texte_erreur(err)[:300]))
                return
            self._poser_voix_decrite(r)
            self.info.setText(_("✓ Voix décrite : relisez la description, la consigne en anglais suit.") if self.genre_voix.currentData() else
                              _("✓ Voix décrite. Dites si c'est une voix de femme, d'homme ou un duo : la hauteur seule ne le dit pas."))
        self._lancer(travail, _("Voix décrite"), _("La voix de « {n} » est isolée puis décrite sur ce poste", n=os.path.basename(ch)),
                     _("D'une à plusieurs minutes : la voix est d'abord séparée de la musique."), fin)

    def _poser_voix_decrite(self, r):
        from . import voix_familles as VF
        r = VF.completer(self.params, r, self.voix_choisie)
        self.voix_decrite = {k: r[k] for k in ("en", "fr", "fichier", "genre") if k in r}
        self.genre_voix.setCurrentIndex(max(0, self.genre_voix.findData("duo" if VF.DUO_EN in (r.get("en") or "") else VF.genre_du_texte(r.get("en")))))
        self.instrumental.setChecked(False)
        self.voix.setEnabled(False)
        self.voix_decrite_info.setText(_("🎤 Voix « {f} » : {d}. Le moteur chante de cette manière.", f=r.get("fichier", ""), d=r.get("fr", "")))
        self.boite_voix_decrite.show()
        self._maj()

    def _genre_choisi(self):
        """Homme ou femme dit par vous : la description suit, et la voix de la bibliothèque le retient pour toutes ses variantes."""
        from . import bibliotheque_creations as B, voix_familles as VF
        g = self.genre_voix.currentData()
        if not self.voix_decrite or not g:
            return
        e, va = VF.entree_de(self.params, self.voix_choisie, self.voix_decrite.get("fichier") or "")
        if e is not None:
            role = next(r for r, x in VF.GENRE_DU_ROLE.items() if x == g)
            donnees, texte = VF.choisir_genre(e, role)       # la fiche de la bibliothèque dit la même chose qu'ici
            if (e.get("donnees") or {}).get("role") in ("narration", "autre"):
                donnees.pop("role")
            e = B.garder(self.params, "voix", e["nom"], texte, None, donnees, e["id"]) or e
            va = next((x for x in VF.variantes(e) if va and x["id"] == va["id"]), va)
            vd = VF.choix(e, va)["voix_decrite"] if not (self.voix_choisie or {}).get("modifiee") else \
                dict(zip(("en", "fr"), VF.decrire(self.voix_choisie.get("reglages"), g)))
        else:
            vd = VF.avec_genre({k: self.voix_decrite.get(k) or "" for k in ("en", "fr")}, g)
        self._poser_voix_decrite(dict(vd, genre=g, fichier=self.voix_decrite.get("fichier", "")))

    def _sans_voix_decrite(self):
        self.voix_decrite = None
        self.voix_choisie = None
        self.boite_voix_decrite.hide()
        self.voix.setEnabled(not self.instrumental.isChecked())
        self._maj()

    # ---- tâches courtes (suivi d'attente)
    def _lancer(self, travail, titre, quoi, conseil, fin):
        t = Tache(travail, titre)
        self._taches.append(t)
        self.suivi.demarrer(quoi, t, conseil)
        from .widgets import suivre_en_fond
        suivre_en_fond(self, t, quoi)

        def fini(r, err):
            try:
                self.suivi.finir()
                fin(r, err)
            except RuntimeError:          # fenêtre fermée entre-temps
                pass
        t.fini.connect(fini, Qt.QueuedConnection)
        t.start()
        return t

    def _ecrire_paroles(self):
        from . import paroles as PA
        niveau = self.niveau_paroles.currentData()
        if niveau != "locale":
            from . import ia
            if not _avec_moteur(niveau, lambda: ia.confirmer_cout(self, self.params, 1500, 0, _("Paroles de chanson"))):
                return
        theme = self.phrase.toPlainText().strip() or self.style.currentText()
        args = (theme, self.paroles.toPlainText(), self.langue.currentData(), self.voix.currentData(), self.duree.value(), self.params, niveau)
        self.b_paroles.setEnabled(False)

        def fin(r, err):
            self.b_paroles.setEnabled(True)
            if err:
                self.info.setText(_("✕ Paroles non écrites : {e}", e=texte_erreur(err)[:300]))
                return
            self.paroles.setPlainText(r)
            self.info.setText(_("Paroles écrites : relisez-les, modifiez-les si besoin, puis « Créer la musique »."))
        self._lancer(lambda t: _avec_moteur(niveau, lambda: PA.ecrire(*args[:-1], "locale" if niveau == "locale" else "cloud")), _("Paroles"), _("L'IA écrit les paroles"),
                     _("IA locale : le modèle démarre d'abord, puis écrit.") if niveau == "locale" else _("IA cloud : quelques secondes."), fin)

    def _ameliorer(self):
        niveau = self.niveau_ia.currentData()
        if niveau != "locale":
            from . import ia
            if not _avec_moteur(niveau, lambda: ia.confirmer_cout(self, self.params, 900, 0, _("Améliorer la consigne musicale"))):
                return
        fiche, params = self.fiche(), self.params
        from . import traduction_recherche as TR
        traduire = lambda x: TR.phrase_en_anglais(x)[0]
        self.b_ameliorer.setEnabled(False)

        def fin(r, err):
            self.b_ameliorer.setEnabled(True)
            if err or not r or not r.get("caption"):
                self.info.setText(_("✕ Consigne non améliorée : {e}", e=str(err or _("réponse vide"))[:300]))
                return
            self.consigne_ia.setPlainText(r["caption"])
            self.consigne_ia.show()
            self.utiliser_ia.show()
            self.utiliser_ia.setChecked(True)
            if r.get("bpm") and not self.tempo.value():
                self.tempo.setValue(r["bpm"])
            if r.get("keyscale") and not self.tonalite.currentData():
                i = self.tonalite.findData(r["keyscale"])
                if i >= 0:
                    self.tonalite.setCurrentIndex(i)
            self.info.setText(_("Consigne améliorée : relisez-la (vous pouvez la modifier), puis « Créer la musique »."))
        self._lancer(lambda t: _avec_moteur(niveau, lambda: MI.ameliorer(fiche, params, "locale" if niveau == "locale" else "cloud", traduire)),
                     _("Consigne"), _("L'IA améliore la consigne"),
                     _("IA locale : le modèle démarre d'abord, puis écrit.") if niveau == "locale" else _("IA cloud : quelques secondes."), fin)

    # ---- inspiration
    def _inspiration_en_ligne(self):
        """Même recherche que « Musique en ligne » : le morceau téléchargé devient celui dont on s'inspire (0.9.44)."""
        DialogueMusiqueEnLigne(self, self.params, utiliser=lambda ch: self._choisir_inspiration(ch, origine="en_ligne"),
                               libelle_utiliser=_("S'inspirer de ce morceau"),
                               aide=_("<b>Choisissez le morceau dont la Fabrique s'inspire</b> : cherchez, écoutez, téléchargez, puis "
                                      "« S'inspirer de ce morceau ». Un morceau protégé sert seulement de modèle de style.")).exec()

    def _voix_en_ligne(self):
        DialogueMusiqueEnLigne(self, self.params, utiliser=lambda ch: self._voix_d_un_morceau(ch, origine="en_ligne"),
                               libelle_utiliser=_("Garder seulement la voix"),
                               aide=_("<b>Voix de référence</b> : seulement <b>votre voix, ou celle d'une personne qui vous a donné son "
                                      "accord</b> (votre chaîne, un ami qui a publié son enregistrement). Jamais un chanteur ou une "
                                      "personne connue : pour cela, décrivez sa manière de chanter (« à la manière de »).")).exec()

    def _voix_d_un_morceau(self, ch=None, origine="poste"):
        """La voix seule d'un morceau (séparée sur ce poste), puis la même question : de qui est cette voix ?"""
        from .widgets import ouvrir_fichier
        from . import morceaux_recents as MR
        nouveau = not ch
        if not ch:
            ch = ouvrir_fichier(self, _("Morceau dont garder la voix"), _("Sons") + " (*.mp3 *.wav *.flac *.ogg *.m4a *.aac *.opus *.mp4 *.mkv *.webm)",
                                "musique", self.params)
        if not ch:
            return
        if nouveau or origine == "en_ligne":
            MR.noter(ch, origine)
        if not self._accord_voix(ch):
            return
        from . import creatif
        manque = creatif.separation_manquante(self.params)
        if manque:
            QMessageBox.information(self, _("Voix de référence"), manque)
            return
        sortie = os.path.join(_dossier_sorties(), os.path.splitext(os.path.basename(ch))[0][:60] + "_voix.wav")
        params = self.params

        def fin(r, err):
            if err:
                if not isinstance(err, InterruptedError):
                    self.info.setText(_("✕ Séparation de la voix impossible : {e}", e=texte_erreur(err)[:300]))
                return
            MI.declarer(r, **{k: v for k, v in MI.droits(ch).items() if k in ("voix_a_moi", "voix_accord")})
            self.reference = r
            self._maj()
            self.info.setText(_("✓ Voix gardée : {f}. Ecoutez-la dans votre dossier avant de créer.", f=os.path.basename(r)))
        self._lancer(lambda t: creatif.extraire_voix(ch, sortie, params, t.avancer, lambda: t.arret), _("Voix seule"),
                     _("Séparation de la voix de « {n} » sur ce poste", n=os.path.basename(ch)),
                     _("Expérimental : de une à plusieurs minutes selon la carte graphique ; seule la voix est gardée."), fin)

    def _accord_voix(self, ch):
        """De qui est cette voix ? Seulement la vôtre, ou celle d'une personne d'accord (noté à côté du fichier). 1.1.5 : la
        déclaration de l'utilisateur fait foi (Philippe, 21/11 21h36 : l'artiste peut être lui, ceux qu'il produit, ceux qui
        sont d'accord ; un artiste doit pouvoir utiliser sa propre voix venue de YouTube)."""
        d = MI.droits(ch)
        if d.get("voix_a_moi") or d.get("voix_accord"):
            self.accord_ref.setChecked(True)
            return True
        if self.accord_ref.isChecked():                 # 1.4.68 : la case visible vaut déclaration
            MI.declarer(ch, voix_accord=True)
            return True
        m = QMessageBox(self)
        m.setWindowTitle(_("Voix de référence"))
        m.setText(_("De qui est cette voix ? PhilCut ne reproduit que votre voix, ou celle d'une personne qui vous a donné son accord. "
                    "Jamais un chanteur ou une personne connue : pour cela, décrivez sa manière de chanter (« à la manière de »)."))
        b_moi = m.addButton(_("C'est ma voix"), QMessageBox.AcceptRole)
        b_acc = m.addButton(_("Une personne d'accord"), QMessageBox.AcceptRole)
        m.addButton(_("Annuler"), QMessageBox.RejectRole)
        m.exec()
        if m.clickedButton() is b_moi:
            MI.declarer(ch, voix_a_moi=True)
        elif m.clickedButton() is b_acc:
            MI.declarer(ch, voix_accord=True)
        else:
            return False
        self.accord_ref.setChecked(True)
        return True

    def _choisir_inspiration(self, ch=None, origine="poste"):
        from .widgets import ouvrir_fichier
        from . import morceaux_recents as MR
        if not ch:
            ch = ouvrir_fichier(self, _("Morceau dont s'inspirer"), _("Sons") + " (*.mp3 *.wav *.flac *.ogg *.m4a *.aac *.opus *.mp4 *.mkv *.webm)",
                                "musique", self.params)
        if not ch:
            return
        if origine:
            MR.noter(ch, origine)
        passage = choisir_passage(self, ch, _("Passage dont s'inspirer"),
                                  _("Gardez tout le morceau, ou seulement le passage qui vous plaît (un refrain, une intro) : seul ce passage "
                                    "est analysé, et réorchestré si le morceau est libre."))
        if not passage:
            return
        params = self.params

        def fin(r, err):
            if err:
                if not isinstance(err, InterruptedError):
                    self.info.setText(_("✕ Analyse impossible : {e}", e=texte_erreur(err)[:300]))
                return
            self._montrer_inspiration(r, appliquer=True)

        def travail(t):
            p = MI.extraire_passage(ch, *passage)
            r = MI.analyser(p, params, t.avancer, lambda: t.arret)
            r["chemin"] = p
            r["fichier"] = os.path.basename(ch) + (_(" (de {a} à {b})", a=_mmss(passage[0]), b=_mmss(passage[1])) if p != ch else "")
            return r
        self._lancer(travail, _("Analyse"),
                     _("Analyse de « {n} » sur ce poste", n=os.path.basename(ch)),
                     _("Quelques secondes ; plus si le moteur de musique écoute aussi le genre et les instruments."), fin)

    def _montrer_inspiration(self, r, appliquer=False):
        self.inspiration = r
        resume = r.get("resume") or ""
        txt = _("« {n} » : {r}.", n=r.get("fichier") or os.path.basename(r.get("chemin") or ""), r=resume)
        if r.get("compris"):
            txt += "\n" + _("Le moteur de musique l'a aussi écouté : {c}", c=r.get("caption_en", "")[:300])
        txt += "\n" + _("Ce style est ajouté à la consigne ; le tempo, la tonalité et la mesure aussi, si vous les laissez sur « auto ».")
        self.insp_info.setText(txt)
        self.b_sans_insp.show()
        self._remplir_styles()
        if self.style.currentData() == "pop_aerienne" and not getattr(self, "_style_choisi", False) and r.get("caption_en"):
            self.style.setCurrentIndex(max(0, self.style.findData(MI.ORIGINE[0])))      # le style d'office s'efface devant le morceau
        ch = r.get("chemin") or ""
        libre = bool(ch and os.path.exists(ch) and MI.peut_partir_de(ch))
        self.partir.setEnabled(libre)
        self.b_voix_seule.setEnabled(libre)
        if not libre:
            self.partir.setChecked(False)
        self.a_moi.setEnabled(bool(ch and os.path.exists(ch)))
        self.a_moi.setChecked(libre)
        self._maj()

    def _sans_inspiration(self):
        self.inspiration = None
        self.partir.setChecked(False)
        self.partir.setEnabled(False)
        self.b_voix_seule.setEnabled(False)
        self.a_moi.setChecked(False)
        self.a_moi.setEnabled(False)
        self.b_sans_insp.hide()
        self._remplir_styles()
        if not getattr(self, "_style_choisi", False):
            self.style.setCurrentIndex(max(0, self.style.findData("pop_aerienne")))
        self.insp_info.setText(_("Aucun morceau choisi."))
        self._maj()

    def _case_a_moi(self, on):
        """La case visible : cochée, la déclaration (libre de droits ou à moi) ; décochée, la déclaration est retirée."""
        ch = (self.inspiration or {}).get("chemin")
        if not ch:
            self.a_moi.setChecked(False)
            return
        if on:
            if not self._declarer_libre():
                self.a_moi.setChecked(False)
        else:
            MI.declarer(ch, libre=False, a_moi=False)
            self._montrer_inspiration(self.inspiration)

    def _declarer_libre(self):
        from .musique_en_ligne import LEGAL_MUSIQUE
        ch = (self.inspiration or {}).get("chemin")
        if not ch:
            return
        d = QMessageBox(self)
        d.setWindowTitle(_("Morceau libre de droits ou à vous"))
        d.setTextFormat(Qt.RichText)
        d.setText(LEGAL_MUSIQUE + "<br><br>" + _("Ce morceau (l'œuvre <b>et</b> cet enregistrement) est-il libre de droits, ou à vous ?"))
        b_libre = d.addButton(_("Libre de droits"), QMessageBox.AcceptRole)
        b_moi = d.addButton(_("C'est le mien"), QMessageBox.AcceptRole)
        d.addButton(_("Non, m'en inspirer seulement"), QMessageBox.RejectRole)
        d.exec()
        if d.clickedButton() is b_libre:
            MI.declarer(ch, libre=True)
        elif d.clickedButton() is b_moi:
            MI.declarer(ch, a_moi=True)
        else:
            return False
        self._montrer_inspiration(self.inspiration)
        self.partir.setChecked(True)
        return True

    def _choisir_reference(self):
        from .widgets import ouvrir_fichier
        ch = ouvrir_fichier(self, _("Enregistrement de la voix"), _("Sons") + " (*.mp3 *.wav *.flac *.ogg *.m4a)", "musique", self.params)
        if not ch or not self._accord_voix(ch):
            return
        self.reference = ch
        self._maj()

    # ---- création
    def creer(self):
        if self.tache is not None and self.tache.isRunning():
            return
        fiche, params = dict(self.fiche(), moteur=self.moteur_m.currentData()), self.params
        if MI.contradiction_voix(fiche, params):           # 1.4.143 (Philippe, 15/12 : « C ») : homme ET femme demandés
            choix = self._choisir_voix_unique()
            if not choix:
                return
            fiche["voix_force"] = choix
        horo = time.strftime("%Y%m%d_%H%M%S")
        sortie = os.path.join(_dossier_sorties(), f"musique_{horo}.mp3")
        from . import traduction_recherche as TR

        def travail(t):
            def traduire(x):
                en, comment, manque = TR.phrase_en_anglais(x)
                if manque and comment != "service":
                    raise RuntimeError(_("Pas de traduction pour « {m} » (pas de réseau ?) : écrivez ces mots en anglais.",
                                         m=", ".join(dict.fromkeys(manque))))
                return en
            t.avancer(0.0, _("Préparation de la consigne…"))
            return MI.creer(fiche, sortie, params, t.avancer, lambda: t.arret, traduire)
        self.tache = Tache(travail, _("Fabrique musique"))
        from .widgets import suivre_en_fond
        suivre_en_fond(self, self.tache, _("Fabrique musique : création du morceau"))
        self.tache.progression.connect(self._progression, Qt.QueuedConnection)
        self.tache.fini.connect(lambda r, e, fiche=fiche: self._fini(fiche, r, e), Qt.QueuedConnection)
        self._vider_actions()
        self.apercu.arreter()
        self.apercu.hide()
        self.b_creer.setEnabled(False)
        self.b_arreter.show()
        self.info.setText(_("Création par Lyria… vous pouvez continuer à travailler.") if fiche["moteur"] else
                          _("Création en cours sur ce poste… vous pouvez continuer à travailler."))
        self._t0 = time.monotonic()
        self._fraction, self._texte = 0.0, _("Préparation…")
        self.etape.setText(self._texte)
        self.etape.show()
        self.barre.setValue(0)
        self.barre.show()
        self._horloge.start()
        self.tache.start()

    def _choisir_voix_unique(self):
        """La consigne parle d'une voix d'homme et d'une voix de femme (souvent : la voix décrite d'un fichier et le texte) :
        le moteur ferait un duo. On demande."""
        if getattr(self, "_test_voix_force", None):
            return self._test_voix_force
        from PySide6.QtWidgets import QMessageBox
        q = QMessageBox(self)
        q.setWindowTitle(_("Une voix ou deux ?"))
        q.setText(_("La consigne parle à la fois d'une voix d'homme et d'une voix de femme (par exemple la voix décrite d'un "
                    "fichier et « chanteuse » dans le texte). Le moteur ferait alors souvent un duo. Que voulez-vous ?"))
        bh = q.addButton(_("Voix d'homme seule"), QMessageBox.AcceptRole)
        bf = q.addButton(_("Voix de femme seule"), QMessageBox.AcceptRole)
        bd = q.addButton(_("Un duo homme / femme"), QMessageBox.AcceptRole)
        q.addButton(_("Annuler"), QMessageBox.RejectRole)
        q.exec()
        return {bh: "homme", bf: "femme", bd: "duo"}.get(q.clickedButton())

    def _progression(self, f, texte):
        self._fraction = max(0.0, min(1.0, f))
        if texte:
            self._texte = texte
        self.barre.setValue(int(self._fraction * 1000))
        self._tic()

    def _tic(self):
        e = time.monotonic() - getattr(self, "_t0", time.monotonic())
        txt = f"{self._texte} — " + _("écoulé {e}", e=_hms(e))
        if 0.05 < self._fraction < 0.995:
            txt += " · " + _("reste environ {r}", r=_hms(e / self._fraction - e))
        elif self._fraction >= 0.995:
            txt += " · " + _("la barre est pleine : le moteur termine et enregistre le morceau")
        self.etape.setText(txt)

    def _vider_actions(self):
        while self.actions.count():
            w = self.actions.takeAt(0).widget()
            if w:
                w.deleteLater()
        self.zone_actions.hide()

    def _action(self, texte, fn):
        b = QPushButton(texte)
        b.clicked.connect(fn)
        self.actions.addWidget(b)
        self.zone_actions.show()

    def _fini(self, fiche, r, err):
        self._horloge.stop()
        self.b_creer.setEnabled(True)
        self.b_arreter.hide()
        self.barre.hide()
        self.etape.hide()
        if err:
            if isinstance(err, InterruptedError) or getattr(self.tache, "arret", False):
                self.info.setText(_("Création arrêtée."))
            else:
                self.info.setText(_("✕ La création n'a pas abouti : {e}", e=texte_erreur(err)[:600]))
            return
        chemin, c = r
        self.resultat = chemin
        from . import creations
        creations.ecrire(chemin, MI.recette(fiche, c))
        self.info.setText(_("Musique créée. Écoutez-la, gardez le passage voulu, puis choisissez :"))
        if not fiche.get("moteur"):                        # 1.4.242 : la licence d'ACE Music demande son nom et son lien
            from . import packs_ia as P
            k = P.modele_actif("musique", self.params)
            if k and (P.etat().get(k) or {}).get("genre") == "chanson":
                self.info.setText(self.info.text() + " " + _("Fait avec ACE Music (acemusic.ai)."))
        self.apercu.charger(chemin, video=False)
        self.apercu.show()
        self._actions_poser()
        self._action(_("☆ Garder dans ma bibliothèque"), lambda: self._garder_biblio(fiche))
        self._action(_("Chanter avec ma voix…"), self._chanter)            # 1.4.73 : vraie conversion, sur ce poste
        self._action(_("Recréer"), self.creer)
        self._fiche_faite, self.morceau_lyria = fiche, chemin
        self._actions_lyria()
        self._proposer_timbre(fiche, c, chemin)
        ref = self._timbre_prevu()
        if c.get("sans_chant"):                            # 1.4.213 : dit tout de suite, au lieu d'un morceau muet « réussi »
            self.info.setText(_("⚠ Le moteur a fait la musique, mais n'a pas chanté les paroles. « Recréer » refait un essai ; avec un morceau "
                                "de départ, choisissez « Garder la mélodie chantée »."))
        elif ref and not fiche.get("instrumental"):        # 1.4.122 : enchaîné tout seul
            self._rechanter(chemin, ref)

    def _proposer_timbre(self, fiche, c, chemin):
        """1.4.200 : le chant refait avec l'extrait de la voix choisie (une voix créée par PhilCut) ; dit en clair si ce n'est pas la bonne."""
        if fiche.get("instrumental") or not fiche.get("voix_decrite") or self.ref_ma_voix():
            return
        from . import voix_familles as VF
        nom = (fiche["voix_decrite"].get("fichier") or _("Voix")).split(" (")[0]
        timbre = VF.timbre_cree(self.params, fiche.get("voix_choisie"), fiche["voix_decrite"].get("fichier") or "")
        faux = bool(c.get("genre_entendu")) and c["genre_entendu"] != c.get("genre_voulu")
        if timbre:
            self._action(_("Rechanter avec « {n} » (gratuit)", n=nom), lambda: self._rechanter(chemin, timbre))
        if faux:
            t = _("⚠ La voix semble être celle d'un homme, alors que vous vouliez une femme.") if c["genre_voulu"] == "femme" else \
                _("⚠ La voix semble être celle d'une femme, alors que vous vouliez un homme.")
            self.info.setText(t + " " + (_("« Rechanter avec « {n} » » garde la musique et change seulement la voix.", n=nom) if timbre else
                                         _("« Chanter avec ma voix… » peut lui donner la voix de « {n} » ; ou « Recréer » refait un essai.", n=nom)))

    # ------------------------------------------------------------------ 1.4.241 : retouches et pistes de Lyria 4
    def _actions_lyria(self):
        from . import musique_cloud as MC
        if MC.retouchable(getattr(self, "morceau_lyria", None)):
            p = f"{MC.PRIX_4:.2f}".replace(".", ",")
            self._action(_("Retoucher un instrument (Lyria, {p} $)…", p=p), lambda: self._retoucher_lyria(False))
            self._action(_("Pistes séparées (Lyria, {p} $ la piste)…", p=p), lambda: self._retoucher_lyria(True))

    def _retoucher_lyria(self, pistes):
        """Une retouche (le nouveau morceau remplace celui de l'aperçu) ou une piste par instrument coché (écoutées une à une)."""
        from . import musique_cloud as MC, traduction_recherche as TR
        from .dialogues_lyria import ChoixRetoucheLyria
        if self.tache is not None and self.tache.isRunning():
            return
        d = getattr(self, "_test_choix_lyria", None) or ChoixRetoucheLyria(self, pistes)
        if d is not getattr(self, "_test_choix_lyria", None) and d.exec() != QDialog.Accepted:
            return
        source, params = self.morceau_lyria, self.params
        horo = time.strftime("%Y%m%d_%H%M%S")

        def en_anglais(x):
            en, comment, manque = TR.phrase_en_anglais(x)
            if manque and comment != "service":
                raise RuntimeError(_("Pas de traduction pour « {m} » (pas de réseau ?) : écrivez ces mots en anglais.", m=", ".join(dict.fromkeys(manque))))
            return en

        def travail(t):
            if pistes:
                return MC.pistes(source, d.instruments, _dossier_sorties(), params, t.avancer, lambda: t.arret)
            phrase = MC.phrase_retouche(d.action, d.instrument, en_anglais(d.par) if d.par else "", en_anglais(d.phrase) if d.phrase else "")
            return MC.retoucher(source, phrase, os.path.join(_dossier_sorties(), f"musique_{horo}_retouche.mp3"), params, t.avancer,
                                lambda: t.arret)
        self.tache = Tache(travail, _("Fabrique musique"))
        from .widgets import suivre_en_fond
        suivre_en_fond(self, self.tache, _("Lyria : pistes séparées") if pistes else _("Lyria : retouche du morceau"))
        self.tache.progression.connect(self._progression, Qt.QueuedConnection)
        self.tache.fini.connect(lambda r, e: self._fini_lyria(pistes, r, e), Qt.QueuedConnection)
        self._vider_actions()
        self.apercu.arreter()
        self.b_creer.setEnabled(False)
        self.b_arreter.show()
        self.info.setText(_("Lyria travaille… vous pouvez continuer à travailler."))
        self._t0 = time.monotonic()
        self._fraction, self._texte = 0.0, _("Envoi à Lyria…")
        self.etape.setText(self._texte)
        self.etape.show()
        self.barre.setValue(0)
        self.barre.show()
        self._horloge.start()
        self.tache.start()

    def _fini_lyria(self, pistes, r, err):
        from . import musique_cloud as MC
        self._horloge.stop()
        self.b_creer.setEnabled(True)
        self.b_arreter.hide()
        self.barre.hide()
        self.etape.hide()
        if err:
            self.info.setText(_("Arrêté.") if isinstance(err, InterruptedError) or getattr(self.tache, "arret", False) else
                              _("✕ Lyria n'a pas abouti : {e}", e=texte_erreur(err)[:600]))
            self._remettre_actions()
            return
        if pistes:
            self.pistes_lyria = r
            noms = {k: n for k, n, _e in MC.INSTRUMENTS}
            self.info.setText(_("Pistes prêtes, dans le dossier des créations. Cliquez sur une piste pour l'écouter et la poser."))
            self._vider_actions()
            for k, f in r.items():
                self._action(_("Ecouter : {n}", n=noms.get(k, k)), lambda _c=False, f=f: self._charger_morceau(f))
            self._action(_("Revenir au morceau entier"), lambda: self._charger_morceau(self.morceau_lyria))
            self._actions_poser()
            self._charger_morceau(next(iter(r.values())), actions=False)
            return
        self.morceau_lyria = r
        self.info.setText(_("Morceau retouché dans l'aperçu. Vous pouvez le retoucher encore, ou le poser."))
        self._charger_morceau(r)

    def _charger_morceau(self, chemin, actions=True):
        self.apercu.arreter()
        self.resultat = chemin
        self.apercu.charger(chemin, video=False)
        self.apercu.show()
        if actions and chemin == getattr(self, "morceau_lyria", None):
            self._remettre_actions()

    def _remettre_actions(self):
        self._vider_actions()
        self._actions_poser()
        if getattr(self, "_fiche_faite", None):
            self._action(_("☆ Garder dans ma bibliothèque"), lambda: self._garder_biblio(self._fiche_faite))
        self._actions_lyria()

    def _actions_poser(self):
        """Les boutons qui se servent du morceau de l'aperçu."""
        h = self.hote
        if h.poser:
            self._action(_("Poser sous la vidéo"), lambda: self._poser(False))
            self._action(_("Poser à la ligne rouge"), lambda: self._poser(True))
        if h.garder:
            self._action(_("Garder sans poser"), lambda: (h.garder(self.resultat), self.info.setText(_("Gardée dans les médias, sans être posée."))))
        if h.remplacer:
            self._action(_("Remplacer le morceau d'origine"), lambda: (self.apercu.arreter(), h.remplacer(self.resultat, self.apercu.reglages()),
                                                                      self.info.setText(_("✓ Remplacé (Annuler pour revenir à l'ancien)."))))
        self._action(_("Enregistrer sous…"), self._enregistrer_sous)

    def _chanter(self):
        """1.4.73 : la voix du morceau créé prend le timbre de votre enregistrement (Seed-VC, sur ce poste) ; le morceau
        converti remplace celui de l'aperçu, et les boutons « Poser » le posent."""
        from .dialogues_chant import DialogueChanter
        self.apercu.arreter()

        def utiliser(chemin):
            self.resultat = chemin
            self.apercu.charger(chemin, video=False)
            self.info.setText(_("Morceau avec votre voix dans l'aperçu : écoutez-le, puis posez-le."))
        ref = getattr(self, "reference", None)
        self._ouvrir_chant(DialogueChanter(self, self.params, self.resultat, ref if ref and os.path.exists(ref) else None, utiliser,
                                           _("Le mettre dans l'aperçu")))

    def _poser(self, a_la_ligne):
        r = self.apercu.reglages()
        self.apercu.arreter()
        self.hote.poser(self.resultat, r, a_la_ligne)
        self.info.setText(_("Morceau posé ({d:.1f} s) sur la piste Musique.", d=r["src_fin"] - r["src_debut"]))

    # ------------------------------------------------------------------ bibliothèque de créations (0.9.83)
    def _voix_biblio(self):
        """Une voix gardée : sa description (le moteur chante de cette manière) ou son timbre (accord noté à la garde)."""
        from .dialogues_bibliotheque_creations import choisir_entree
        e = choisir_entree(self, self.params, ("voix",))
        if e is None:
            return
        d, f = e.get("donnees") or {}, e.get("fichiers") or {}
        if (d.get("voix_decrite") or {}).get("fr") or (d.get("voix_decrite") or {}).get("en"):
            self._poser_voix_decrite(dict(d["voix_decrite"], fichier=e["nom"]))
        elif e.get("description"):
            self._poser_voix_decrite({"fr": e["description"], "en": "", "fichier": e["nom"]})
        if f.get("voix_seule") and d.get("accord"):
            self.reference = f["voix_seule"]
            self.ref_info.setText(_("Couleur de voix prise de : {f}", f=e["nom"]))
        self.info.setText(_("✓ Voix « {n} » reprise de votre bibliothèque.", n=e["nom"]))
        self._maj()

    def _style_biblio(self):
        from .dialogues_bibliotheque_creations import choisir_entree
        e = choisir_entree(self, self.params, ("style_musical",))
        if e is not None:
            self.appliquer_style(e)

    def appliquer_style(self, e):
        """Un style musical de la bibliothèque : ce qui a été entendu, ses instruments en plus ou en moins, et le morceau
        d'origine s'il est encore sur ce poste (on peut alors en rester proche, ou le réorchestrer s'il est à vous ou libre)."""
        d = e.get("donnees") or {}
        insp = dict(d.get("inspiration") or {})
        if not insp:
            insp = {"resume": e.get("description", ""), "caption_en": ""}
        ch = insp.get("chemin") or ""
        insp.update(fichier=e["nom"], chemin=ch if ch and os.path.exists(ch) else "")
        self._montrer_inspiration(insp)
        if d.get("instruments"):
            self.instruments.setText(d["instruments"])
        if d.get("sans"):
            self.sans.setText(d["sans"])
        self._maj()
        self.info.setText(_("✓ Style « {n} » repris de votre bibliothèque.", n=e["nom"]) + (
            " " + _("Son morceau d'origine est sur ce poste : réglez « Proche du morceau ».") if insp["chemin"] else ""))

    # ------------------------------------------------------------------ groupe (1.2.1)
    def choisir_groupe(self):
        from .dialogues_bibliotheque_creations import choisir_entree
        e = choisir_entree(self, self.params, ("groupe",), _("Mon groupe"))
        if e is not None:
            self.appliquer_groupe(e)
        return e

    def appliquer_groupe(self, e):
        """Style et voix du groupe ; le groupe suit la fiche (le clip de groupe reprend ses musiciens)."""
        from . import bibliotheque_creations as B, voix_familles as VF
        d = e.get("donnees") or {}
        st = B.lire(self.params, "style_musical", d.get("style_biblio") or "") if d.get("style_biblio") else None
        if st:
            insp = dict((st.get("donnees") or {}).get("inspiration") or {}) or {"resume": st.get("description", ""), "caption_en": ""}
            insp.update(fichier=st["nom"], chemin="")
            self._montrer_inspiration(insp)
        elif e.get("description"):
            p = self.phrase.toPlainText().strip()
            if e["description"] not in p:
                self.phrase.blockSignals(True)
                self.phrase.setPlainText((p + ", " if p else "") + e["description"])
                self.phrase.blockSignals(False)
        vx = d.get("voix") or {}
        if vx.get("entree"):
            ev = B.lire(self.params, "voix", vx["entree"])
            if ev:
                va = next((v for v in VF.variantes(ev) if v.get("id") == vx.get("variante")), None)
                self.poser_voix(VF.choix(ev, va))
        elif vx.get("catalogue"):
            x = next((c for c in VF.catalogue(self.params) if c["nom"] == vx["catalogue"]), None)
            if x:
                va = next((v for v in x["variantes"] if v.get("id") == vx.get("variante")), None)
                self.poser_voix(VF.choix_catalogue(x, va))
        self.groupe_choisi = {"id": e["id"], "nom": e["nom"]}
        self.groupe_info.setText(_("Groupe : {n}", n=e["nom"]))
        self.info.setText(_("✓ Groupe « {n} » : style et voix repris ; tout reste modifiable.", n=e["nom"]))
        self._maj()

    def garder_modele(self):
        """1.1.3 : la fiche telle qu'elle est, gardée sous un nom (le morceau d'origine n'est jamais copié)."""
        from .dialogues_bibliotheque_creations import garder_rapide
        f = {k: v for k, v in self.fiche().items() if k not in ("source", "voix_reference")}
        nom = (f.get("phrase") or (MI._STYLE.get(f.get("style")) or ("", _("Ma musique")))[1])[:50]
        ident = getattr(self, "modele_biblio", None)       # 1.4.14 : ouvert depuis la bibliothèque : cette fiche-là est mise à jour
        if ident:
            from . import bibliotheque_creations as B
            ancien = B.lire(self.params, "modele_musique", ident)
            if ancien:
                x = B.garder(self.params, "modele_musique", ancien["nom"], f.get("phrase", "") or ancien.get("description", ""),
                             None, {"fiche": f}, ident)
                self.info.setText(_("✓ Modèle « {n} » mis à jour dans votre bibliothèque.", n=x["nom"]))
                return x
        x = garder_rapide(self, self.params, "modele_musique", nom, f.get("phrase", ""), None, {"fiche": f})
        if x:
            self.info.setText(_("✓ Modèle « {n} » gardé : « Reprendre un modèle… » le remet tel quel.", n=x["nom"]))
        return x

    def reprendre_modele(self):
        from .dialogues_bibliotheque_creations import choisir_entree
        e = choisir_entree(self, self.params, ("modele_musique", "musique", "style_musical"))
        if e is None:
            return None
        if e.get("genre") == "style_musical":             # 1.4.69 (Philippe, 08/12 : « reprendre un modèle ne va pas chercher les styles »)
            self.appliquer_style(e)
            return e
        f = (e.get("donnees") or {}).get("fiche")
        if not f:
            self.info.setText(_("Ce morceau n'a pas de fiche gardée."))
            return None
        self.appliquer_fiche(f)
        self._maj()
        self.info.setText(_("✓ Modèle « {n} » repris : changez ce que vous voulez, puis « Créer la musique ».", n=e["nom"]))
        return e

    def _garder_biblio(self, fiche):
        """Le morceau créé ; et, s'il y en a, le style entendu et la voix décrite, chacun sous son nom."""
        from .dialogues_bibliotheque_creations import garder_rapide
        x = garder_rapide(self, self.params, "musique", os.path.splitext(os.path.basename(self.resultat or ""))[0][:60] or _("Musique"),
                          fiche.get("phrase", ""), {"morceau": self.resultat}, {"fiche": {k: v for k, v in fiche.items() if k != "source"}})
        if not x:
            return
        gardes = [x["nom"]]
        if self.inspiration and self.inspiration.get("resume"):
            st = garder_rapide(self, self.params, "style_musical", self.inspiration.get("fichier") or _("Style"), self.inspiration.get("resume", ""),
                               None, {"inspiration": {k: self.inspiration[k] for k in ("caption_en", "resume", "bpm", "tonalite", "mesure")
                                                      if k in self.inspiration}})
            if st:
                gardes.append(st["nom"])
        if self.voix_decrite:
            vx = garder_rapide(self, self.params, "voix", self.voix_decrite.get("fichier") or _("Voix"), self.voix_decrite.get("fr", ""),
                               None, {"voix_decrite": {k: self.voix_decrite[k] for k in ("en", "fr") if k in self.voix_decrite}})
            if vx:
                gardes.append(vx["nom"])
        self.info.setText(_("✓ Gardé dans votre bibliothèque : {l}.", l=", ".join(gardes)))

    def _enregistrer_sous(self):
        from .dialogues_creatif import enregistrer_copie
        c = enregistrer_copie(self, self.resultat, self.params)
        if c:
            self.info.setText(_("✓ Copie enregistrée : {f}", f=c))

    def en_calcul(self):
        return any(t.isRunning() for t in self._taches + ([self.tache] if self.tache is not None else []))

    def done(self, r):
        """Fermer pendant un calcul range la fenêtre (0.9.64) : la création continue, la barre du bas la suit et « Voir le
        résultat » rouvre la fenêtre avec le morceau à écouter et à poser."""
        self.apercu.arreter()
        from .widgets import garder_calcul
        if garder_calcul(self, self.en_calcul()):
            return
        super().done(r)

    def closeEvent(self, ev):
        from .widgets import garder_calcul
        if garder_calcul(self, self.en_calcul()):
            ev.ignore()
            return
        super().closeEvent(ev)


def _avec_moteur(niveau, fn):
    """Le temps d'une demande, l'IA cloud choisie (Claude ou Gemini) passe avant celle des Préférences."""
    from . import ia
    ancien = ia.MOTEUR_FORCE
    ia.MOTEUR_FORCE = niveau if niveau in ("claude", "gemini") else ancien
    try:
        return fn()
    finally:
        ia.MOTEUR_FORCE = ancien


def _mmss(s):
    s = int(max(0, s))
    return f"{s // 60}:{s % 60:02d}"


def choisir_passage(parent, chemin, titre, conseil):
    """Ecouter un morceau et choisir le passage voulu (0.9.63) ; (début, fin) en secondes, ou None si annulé."""
    from .dialogues_creatif import ApercuCreation
    d = QDialog(parent)
    d.setWindowTitle(titre)
    d.resize(640, 260)
    v = QVBoxLayout(d)
    lb = QLabel(conseil)
    lb.setWordWrap(True)
    v.addWidget(lb)
    ap = ApercuCreation(d)
    ap.charger(chemin, video=False)
    ap.titre.setText(_("« {f} » : écoutez, puis « Début ici » et « Fin ici ».", f=os.path.basename(chemin)))
    ap.fondu_e.hide()
    ap.fondu_s.hide()
    v.addWidget(ap)
    h = QHBoxLayout()
    b_tout = QPushButton(_("Tout le morceau"))
    h.addWidget(b_tout)
    h.addStretch(1)
    b_ok = QPushButton(_("Garder ce passage"))
    b_ok.setDefault(True)
    h.addWidget(b_ok)
    b_ann = QPushButton(_("Annuler"))
    h.addWidget(b_ann)
    v.addLayout(h)
    r = []
    b_tout.clicked.connect(lambda: (r.append((0.0, ap.duree)), d.accept()))
    b_ok.clicked.connect(lambda: (r.append((ap.debut.value(), ap.fin.value())), d.accept()))
    b_ann.clicked.connect(d.reject)
    d._apercu, d._b_tout, d._b_ok = ap, b_tout, b_ok
    if getattr(parent, "_test_passage", None):
        parent._test_passage(d)
    else:
        d.exec()
    ap.arreter()
    return r[0] if r else None


def _hms(s):
    s = int(max(0, s))
    return f"{s // 60} min {s % 60:02d} s" if s >= 60 else f"{s} s"


# ------------------------------------------------------------------ musique en ligne
PAR_PAGE, MAX_RESULTATS = 30, 300


class DialogueMusiqueEnLigne(QDialog):
    """Chercher, écouter, télécharger un son (YouTube Music, YouTube, archives libres), avec ce qui est permis expliqué."""

    def __init__(self, parent, params, poser=None, utiliser=None, libelle_utiliser=None, aide=None, rester=False):
        super().__init__(parent)
        from . import musique_en_ligne as ML, musiques
        self.params, self.poser, self.ML = params, poser, ML
        self.utiliser = utiliser             # 0.9.44 : choisi depuis la Fabrique musique (s'inspirer, voix de référence)
        self.rester, self.ajoutes = rester, []     # 1.4.204 : la fenêtre reste ouverte, on ajoute plusieurs morceaux à la suite
        self.resultats, self._taches, self.lecteur, self.dernier = [], [], None, None
        self.telecharges, self.nombre, self._recherche = {}, PAR_PAGE, None          # 0.9.63
        self.setWindowTitle(_("Musique en ligne"))
        self.resize(940, 680)
        v = QVBoxLayout(self)
        if aide:
            lb_aide = QLabel(aide)
            lb_aide.setWordWrap(True)
            lb_aide.setTextFormat(Qt.RichText)
            v.addWidget(lb_aide)
        legal = QLabel(ML.LEGAL_MUSIQUE)
        legal.setWordWrap(True)
        legal.setTextFormat(Qt.RichText)
        legal.setStyleSheet("color:#c98a00")
        v.addWidget(legal)
        h = QHBoxLayout()
        self.source = QComboBox()
        import unicodedata
        for k, lib in sorted(ML.SOURCES, key=lambda x: unicodedata.normalize("NFD", x[1]).encode("ascii", "ignore").decode().lower()):
            self.source.addItem(lib, k)
        self.source.setCurrentIndex(max(0, self.source.findData(params.get("musique_en_ligne_source") or "ytmusic")))
        h.addWidget(self.source)
        self.texte = QLineEdit()
        self.texte.setPlaceholderText(_("ex. : Dies irae chant grégorien, Requiem Mozart 1937, valse musette"))
        self.texte.returnPressed.connect(self.chercher)
        h.addWidget(self.texte, 1)
        b = QPushButton(_("Chercher"))
        b.clicked.connect(lambda: self.chercher())
        h.addWidget(b)
        v.addLayout(h)
        self.liste = QListWidget()
        self.liste.setWordWrap(True)
        self.liste.itemDoubleClicked.connect(lambda _it: self.ecouter())
        v.addWidget(self.liste, 1)
        hp = QHBoxLayout()
        self.b_plus = QPushButton(_("Plus de résultats"))
        self.b_plus.setToolTip(_("Montre {n} résultats de plus pour la même recherche", n=PAR_PAGE))
        self.b_plus.clicked.connect(self.plus)
        self.b_plus.hide()
        hp.addWidget(self.b_plus)
        hp.addStretch(1)
        v.addLayout(hp)
        # lecture : ce qui est lu, où on en est, et choisir le passage
        self.lu = QLabel("")
        self.lu.setWordWrap(True)
        self.lu.setStyleSheet("color:#9ad0ff")
        v.addWidget(self.lu)
        hl = QHBoxLayout()
        self.position = QSlider(Qt.Horizontal)
        self.position.setRange(0, 0)
        self.position.setEnabled(False)
        self.position.sliderMoved.connect(lambda ms: self.lecteur and self.lecteur.setPosition(ms))
        hl.addWidget(self.position, 1)
        self.temps = QLabel("0:00 / 0:00")
        hl.addWidget(self.temps)
        v.addLayout(hl)
        self.avert = QLabel("")
        self.avert.setWordWrap(True)
        self.avert.setStyleSheet("color:#c98a00")
        self.avert.hide()
        v.addWidget(self.avert)
        self.libre = QCheckBox(_("Ce morceau est libre de droits (domaine public, licence libre ou accord) : je pourrai aussi le réorchestrer"))
        v.addWidget(self.libre)
        self.dossier = musiques.dossier(params)
        self.lbl_dossier = QLabel(_("Enregistré dans : {d}", d=self.dossier))
        self.lbl_dossier.setWordWrap(True)
        v.addWidget(self.lbl_dossier)
        from .widgets import SuiviAttente
        self.suivi = SuiviAttente()
        v.addWidget(self.suivi)
        self.barre = QProgressBar()
        self.barre.setRange(0, 1000)
        self.barre.hide()
        v.addWidget(self.barre)
        self.info = QLabel("")
        self.info.setWordWrap(True)
        v.addWidget(self.info)
        hb = QHBoxLayout()
        self.b_installer = QPushButton(_("Installer yt-dlp (programme officiel)…"))
        self.b_installer.clicked.connect(self.installer)
        hb.addWidget(self.b_installer)
        self.b_maj = QPushButton(_("Mettre à jour yt-dlp"))
        self.b_maj.setToolTip(_("Télécharge la dernière version de yt-dlp et de Deno (programmes officiels) : à faire quand YouTube refuse "
                                "la lecture ou le téléchargement."))
        self.b_maj.clicked.connect(self.installer)
        hb.addWidget(self.b_maj)
        self.b_ecouter = QPushButton("▶ " + _("Écouter"))
        self.b_ecouter.clicked.connect(self.ecouter)
        hb.addWidget(self.b_ecouter)
        self.b_telecharger = QPushButton(_("Télécharger"))
        self.b_telecharger.clicked.connect(lambda: self.telecharger())
        self.b_telecharger.setVisible(not rester)        # télécharger sans ajouter : le morceau n'arrivait pas dans la fiche
        hb.addWidget(self.b_telecharger)
        self.b_poser = QPushButton(_("Poser dans le film"))
        self.b_poser.clicked.connect(lambda: self._puis(self.poser))
        self.b_poser.setVisible(poser is not None)
        self.b_poser.setEnabled(False)
        hb.addWidget(self.b_poser)
        self.b_utiliser = QPushButton(libelle_utiliser or _("Utiliser ce morceau"))
        self.b_utiliser.setStyleSheet("font-weight:600")
        self.b_utiliser.clicked.connect(lambda: self._puis(self._utiliser))
        self.b_utiliser.setVisible(utiliser is not None)
        self.b_utiliser.setEnabled(False)
        hb.addWidget(self.b_utiliser)
        hb.addStretch(1)
        b = QPushButton(_("Fermer"))
        b.clicked.connect(self.reject)
        hb.addWidget(b)
        v.addLayout(hb)
        self.source.currentIndexChanged.connect(self._maj)
        self.liste.currentRowChanged.connect(self._choisi)
        self._maj()

    def _ytdlp(self):
        from . import videos_en_ligne as VL
        return VL.ytdlp_installe()

    def _maj(self, *_a):
        src = self.source.currentData()
        self.params["musique_en_ligne_source"] = src
        besoin = src not in self.ML.SANS_YTDLP and not self._ytdlp()
        self.b_installer.setVisible(besoin)
        self.b_maj.setVisible(src not in self.ML.SANS_YTDLP and not besoin)
        if besoin:
            self.info.setText(_("YouTube et YouTube Music passent par yt-dlp, le programme officiel : « Installer yt-dlp » le télécharge "
                                "depuis son dépôt GitHub (une fois)."))

    def _accord(self):
        if self.params.get("musique_en_ligne_ok"):
            return True
        r = QMessageBox.question(self, _("Musique en ligne"), self.ML.CONFIRMATION)
        if r == QMessageBox.Yes:
            self.params["musique_en_ligne_ok"] = True
            return True
        return False

    def _lancer(self, travail, titre, quoi, fin, barre=False):
        t = Tache(travail, titre)
        self._taches.append(t)
        if barre:
            self.barre.setValue(0)
            self.barre.show()
            t.progression.connect(lambda f, txt: (self.barre.setValue(int(f * 1000)), txt and self.info.setText(txt)), Qt.QueuedConnection)
        self.suivi.demarrer(quoi, t)

        def fini(r, err):
            try:
                self.suivi.finir()
                self.barre.hide()
                fin(r, err)
            except RuntimeError:
                pass
        t.fini.connect(fini, Qt.QueuedConnection)
        t.start()

    def installer(self):
        from . import videos_en_ligne as VL

        def travail(t):
            VL.installer_ytdlp(t.avancer, lambda: t.arret)
            try:
                VL.installer_deno(t.avancer, lambda: t.arret)
            except Exception:      # noqa: BLE001 : Deno n'est utile que pour certaines vidéos
                pass
        self._lancer(travail, _("yt-dlp"), _("Installation de yt-dlp"), lambda r, e: (self.info.setText(("✕ " + texte_erreur(e)) if e else
                                                                                                       _("yt-dlp est installé.")), self._maj()), True)

    def plus(self):
        if self._recherche:
            self.chercher(plus=True)

    def chercher(self, plus=False):
        texte = self.texte.text().strip() if not plus else self._recherche[0]
        if not texte:
            return
        if plus:
            self.nombre = min(MAX_RESULTATS, self.nombre + PAR_PAGE)
        else:
            self.nombre = PAR_PAGE
        n = self.nombre
        src = self.source.currentData()
        if src not in self.ML.SANS_YTDLP and not self._ytdlp():
            self._maj()
            return
        ML = self.ML

        if not plus:
            src = self.source.currentData()
        else:
            src = self._recherche[1]
        ancien = self.liste.currentRow() if plus else -1

        def fin(r, err):
            if err:
                self.info.setText(_("✕ Recherche impossible : {e}", e=texte_erreur(err)[:300]))
                return
            if plus:                                   # les premiers gardent leur place, les nouveaux suivent
                vus = {x.get("page") for x in self.resultats}
                r = self.resultats + [x for x in (r or []) if x.get("page") not in vus]
            self._recherche = (texte, src)
            self.resultats = r or []
            self.liste.clear()
            for x in self.resultats:
                self.liste.addItem(QListWidgetItem(self._texte_resultat(x)))
            if src == "ytmusic":
                self._completer_suite()
            if self.resultats:
                info = _("{n} résultat(s). Double-clic pour écouter.", n=len(self.resultats))
                if src == "audionautix":
                    info += " " + _("Licence CC BY 4.0 : utilisables même dans une vidéo monétisée, en citant « Music by audionautix.com » ; "
                                    "PhilCut l'ajoute à la description quand vous publiez.")
                if src == "archive":
                    info += " " + _("Les archives libres ne montrent que les enregistrements dont la licence est indiquée : il y en a peu pour "
                                    "un morceau récent, c'est normal.")
            else:
                info = _("Aucun résultat.")
            # « Plus de résultats » tant que la source en a donné autant que demandé
            self.b_plus.setVisible(len(self.resultats) >= n * 0.8 and n < MAX_RESULTATS)
            self.info.setText(info)
            if 0 <= ancien < self.liste.count():
                self.liste.setCurrentRow(ancien)
                self.liste.scrollToItem(self.liste.item(min(self.liste.count() - 1, ancien + 1)))
        self._lancer(lambda t: ML.chercher(texte, src, n), _("Recherche"), _("Recherche « {t} »", t=texte), fin)

    def _texte_resultat(self, x):
        d = int(x.get("duree") or 0)
        duree = f"{d // 60}:{d % 60:02d}" if d else ""
        lic = (" · " + _("licence annoncée : {l}", l=x["licence"][:60])) if x.get("licence") else ""
        details = "  ·  ".join(y for y in (x.get("artiste", ""), x.get("album", ""), x.get("annee", ""), duree) if y)
        attente = _("(artiste et durée : en cours…)") if getattr(self, "_completion", None) is not None else _("(artiste inconnu)")
        return f"{x.get('titre', '')}\n{details or attente}{lic}"

    def _completer_suite(self):
        """1.1.2 : YouTube Music ne donne que le titre dans sa liste ; les fiches (artiste, album, durée) de TOUS les résultats
        sont lues en arrière-plan, dix par dix, et la liste se complète à mesure (avant : les 12 premiers seulement)."""
        from .taches import Tache
        ML = self.ML
        manquants = [x for x in self.resultats if not x.get("artiste") or not x.get("duree")]
        if not manquants:
            return
        anc = getattr(self, "_completion", None)
        if anc is not None:
            anc.stopper()                      # une nouvelle recherche : l'ancienne complétion s'arrête

        def travail(t):
            for k in range(0, len(manquants), 10):
                if t.arret_demande():
                    break
                ML.completer(manquants[k:k + 10])
                t.avancer((k + 10) / len(manquants), "")
            return True
        tache = Tache(travail, _("Fiches des morceaux")).lier(self)
        self._completion = tache

        def rafraichir(*_a):
            try:
                for i, x in enumerate(self.resultats[:self.liste.count()]):
                    self.liste.item(i).setText(self._texte_resultat(x))
            except RuntimeError:
                pass

        def fini(_r, _e):
            if getattr(self, "_completion", None) is tache:
                self._completion = None
            rafraichir()
        tache.progression.connect(rafraichir, Qt.QueuedConnection)
        tache.fini.connect(fini, Qt.QueuedConnection)
        tache.start()
        rafraichir()

    def _choisi(self, i):
        x = self.resultats[i] if 0 <= i < len(self.resultats) else None
        # 0.9.63 : actifs dès qu'un morceau est choisi ; le clic télécharge d'abord si besoin
        self.b_utiliser.setEnabled(x is not None)
        self.b_poser.setEnabled(x is not None)
        self.libre.setChecked(bool(x and x.get("source") == "audionautix"))   # licence donnée par l'auteur lui-même ; sinon jamais d'office
        if x and x.get("source") == "audionautix":
            self.avert.setText(_("Musique de Jason Shaw sous licence Creative Commons BY 4.0, donnée par l'auteur sur son site : libre, "
                                 "même pour une vidéo monétisée, à condition de citer « Music by audionautix.com ». Le crédit est gardé "
                                 "avec le fichier et proposé dans la description à la publication."))
            self.avert.show()
        elif x and x.get("source") == "archive" and x.get("licence"):
            self.avert.setText(_("Licence annoncée par la personne qui a déposé ce fichier : {l}. Vérifiez qu'elle en avait le droit : un "
                                 "extrait ou une reprise d'un morceau connu n'est pas libre pour autant.", l=x["licence"]))
            self.avert.show()
        else:
            self.avert.hide()
        # changer de morceau arrête l'écoute en cours : le bouton dit de nouveau « Écouter »
        if self.lecteur is not None and getattr(self, "_ecoute", None) != (x or {}).get("page"):
            self.lecteur.stop()
            self.b_ecouter.setText("▶ " + _("Écouter"))

    def _courant(self):
        i = self.liste.currentRow()
        return self.resultats[i] if 0 <= i < len(self.resultats) else None

    def ecouter(self):
        x = self._courant()
        if not x:
            return
        from PySide6.QtCore import QUrl
        from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
        if self.lecteur is None:
            self.lecteur, self._sortie = QMediaPlayer(self), QAudioOutput(self)
            self.lecteur.setAudioOutput(self._sortie)
            self.lecteur.durationChanged.connect(lambda ms: (self.position.setRange(0, int(ms)), self.position.setEnabled(ms > 0)))
            self.lecteur.positionChanged.connect(self._avance)
            self.lecteur.playbackStateChanged.connect(
                lambda e: self.b_ecouter.setText(("⏸ " + _("Pause")) if e == QMediaPlayer.PlayingState else ("▶ " + _("Écouter"))))
            self.lecteur.errorOccurred.connect(self._erreur_lecture)
        if getattr(self, "_ecoute", None) == x.get("page") and self.lecteur.source().isValid():
            if self.lecteur.playbackState() == QMediaPlayer.PlayingState:
                self.lecteur.pause()
            else:
                self.lecteur.play()                # reprend où il en était
            return
        self._ecoute = x.get("page")

        def adresse(t):
            if x.get("source") == "archive":
                return self.ML._fichier_archive(x["id"])[0]
            if x.get("source") == "audionautix":
                return x["id"]
            # 1.4.71 (Philippe, 09/12 : « à la méthode SmartTube… streamer ») : lecture en continu par le relais local ;
            # si le flux ne se lit pas, copie du son pour l'écoute (1.4.69), effacée à la fermeture
            from . import videos_en_ligne as VL
            recours = getattr(self, "_recours", 0)     # 1.4.113 : 0 relais direct, 1 yt-dlp en direct, 2 copie
            if recours == 0:
                try:
                    return VL.flux(x["page"], video=False)
                except Exception:      # noqa: BLE001
                    recours = 1
            if recours == 1:
                try:
                    return VL.flux_ytdlp(x["page"])
                except Exception:      # noqa: BLE001
                    pass
            t.avancer(0.05, _("Le son est copié pour l'écoute (quelques secondes)…"))
            return VL.copie_lecture(x["page"], False, t.avancer, lambda: t.arret)

        def fin(url, err):
            if err:
                self.info.setText(_("✕ Ecoute impossible : {e}", e=texte_erreur(err)[:300]))
                return
            self.lecteur.setSource(QUrl.fromLocalFile(url) if os.path.exists(str(url)) else QUrl(url))
            self.lecteur.play()
            self.lu.setText(_("Lecture : {t} — {a}. Glissez le curseur pour aller au passage voulu.", t=x.get("titre", ""),
                              a=x.get("artiste", "") or _("artiste inconnu")))
        self._lancer(adresse, _("Ecoute"), _("Préparation de l'écoute"), fin)

    def _erreur_lecture(self, _e, txt=""):
        """Le flux continu ne se lit pas : une fois, on repasse par la copie du son pour l'écoute."""
        if str(self.lecteur.source().toString()).startswith("http://127.0.0.1") and getattr(self, "_recours", 0) < 2:
            self._recours = getattr(self, "_recours", 0) + 1
            self._ecoute = None
            self.info.setText(_("Lecture en continu refusée : nouvel essai, son relayé par yt-dlp…") if self._recours == 1 else
                              _("Lecture en continu refusée : le son est copié pour l'écoute…"))
            self.ecouter()
            return
        self.info.setText(_("✕ Ecoute impossible : {e}", e=txt or "?"))

    def _avance(self, ms):
        if not self.position.isSliderDown():
            self.position.setValue(int(ms))
        tot = self.position.maximum()
        f = lambda v: f"{int(v // 60000)}:{int(v // 1000) % 60:02d}"
        self.temps.setText(f"{f(ms)} / {f(tot)}")

    def telecharger(self, apres=None):
        x = self._courant()
        if not x or not self._accord():
            return
        libre, dossier, ML = self.libre.isChecked(), self.dossier, self.ML

        def fin(r, err):
            if err:
                if not isinstance(err, InterruptedError):
                    self.info.setText(_("✕ Téléchargement impossible : {e}", e=texte_erreur(err)[:300]))
                return
            self.dernier = r
            self.telecharges[x.get("page")] = r
            self.b_poser.setEnabled(True)
            self.b_utiliser.setEnabled(True)
            if apres:
                apres(r)
            if self.rester:
                return
            self.info.setText(_("✓ Téléchargé : {f}", f=r) + ("\n" + _("Déclaré libre : la Fabrique musique pourra le réorchestrer.") if libre else
                                                              "\n" + _("Non déclaré libre : la Fabrique musique pourra seulement s'en inspirer.")))
        self._lancer(lambda t: ML.telecharger(x, dossier, libre, t.avancer, lambda: t.arret), _("Téléchargement"),
                     _("Téléchargement de « {t} »", t=x.get("titre", "")), fin, barre=True)

    def _puis(self, action):
        """Poser ou utiliser le morceau choisi : déjà téléchargé, tout de suite ; sinon il est téléchargé d'abord."""
        if not action:
            return
        x = self._courant()
        ch = self.telecharges.get((x or {}).get("page")) if x else self.dernier
        if ch and os.path.exists(ch):
            action(ch)
            return
        if x:
            self.info.setText(_("Téléchargement de « {t} », puis la suite se fait seule…", t=x.get("titre", "")))
            self.telecharger(apres=action)

    def _utiliser(self, ch=None):
        ch = ch or self.dernier
        if ch and self.utiliser and self.rester:
            nom = os.path.basename(ch)
            if ch in self.ajoutes:
                self.info.setText(_("« {n} » est déjà ajouté.", n=nom))
                return
            self.utiliser(ch)
            self.ajoutes.append(ch)
            self.info.setText(_("✓ « {n} » ajouté ({k} depuis l'ouverture). Choisissez-en un autre, ou « Fermer ».", n=nom, k=len(self.ajoutes)))
            return
        if ch and self.utiliser:
            self.accept()
            self.utiliser(ch)

    def done(self, r):
        if self.lecteur is not None:
            self.lecteur.stop()
            from PySide6.QtCore import QUrl
            self.lecteur.setSource(QUrl())             # le fichier d'écoute est libéré (Windows) puis effacé
        for t in self._taches:
            if t.isRunning():
                t.stopper()
        from . import videos_en_ligne as VL
        VL.vider_ecoute()
        super().done(r)
