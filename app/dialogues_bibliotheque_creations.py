"""Fenêtre « Ma bibliothèque de créations » (0.9.81) : voir, créer, nommer, compléter et retirer ce qui est gardé
(personnages, musiciens, objets, lieux, voix, styles, musiques, images). Voir bibliotheque_creations.py."""
import copy
import os

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QGridLayout, QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu,
                               QMessageBox, QPushButton, QScrollArea, QSplitter, QToolButton, QVBoxLayout, QWidget)

from . import bibliotheque_creations as B
from .cartes_assistant import ChampAmeliorable, aide, choisir_proposition, vider
from .grand_apercu import avec_image
from .langue import _
from .taches import Tache, texte_erreur
from .widgets import garder_calcul, suivre_en_fond

IMAGES = _("Images") + " (*.png *.jpg *.jpeg *.webp)"
SONS = _("Sons") + " (*.mp3 *.wav *.flac *.ogg *.m4a *.aac *.opus *.mp4 *.mkv *.webm *.mov)"



CONSIGNE_DECRIRE = {
    "personnage": ("Tu écris la description d'un personnage pour une fiche de création vidéo, d'après des photos. Décris seulement "
                   "ce qu'on voit : allure générale, âge apparent, cheveux (couleur, longueur, coiffure), carrure, traits du visage "
                   "en termes généraux, tenue et style, attitude. Ne nomme jamais la personne, ne devine jamais qui elle est, ne "
                   "parle pas des photos elles-mêmes (défilé, magazine). Réponds en français, en 2 à 4 phrases, sans liste ni titre."),
    "objet": ("Tu écris la description d'un objet ou d'un véhicule pour une fiche de création vidéo, d'après des photos : forme, "
              "couleurs, matières, détails reconnaissables, état. Pas de marque ni d'immatriculation. Réponds en français, en 2 à "
              "3 phrases, sans liste."),
    "lieu": ("Tu écris la description d'un lieu pour une fiche de création vidéo, d'après des photos : type d'endroit, ambiance, "
             "lumière, matériaux, couleurs, éléments marquants. Pas de nom de lieu réel ni d'enseigne. Réponds en français, en 2 à "
             "3 phrases, sans liste."),
}

GENRES_GROS_PLAN = ("personnage", "musicien", "objet", "tenue", "lieu")


def consigne_gros_plan(genre, description=""):
    """Ce que Gemini reçoit pour dessiner un gros plan d'après la fiche et les photos (rien n'est inventé)."""
    if genre in ("personnage", "musicien"):
        t = ("Photorealistic close-up portrait of EXACTLY the person of the reference images: head and shoulders, facing the "
             "camera, neutral relaxed expression, eyes open, sharp focus on the face, soft even light, plain light grey "
             "background. Same face shape, eyes, eyebrows, nose, mouth, skin, age, hair colour, length and style; same "
             "jewellery and collar as on the references. Do not beautify, do not change anything. One person, no text.")
    elif genre == "tenue":
        t = ("Photorealistic close-up of the most distinctive details of EXACTLY this outfit (jewellery, belt, shoes, fabric), "
             "laid out side by side on a plain light grey background, sharp, even light. Same materials and colours. No text.")
    else:
        t = ("Photorealistic close-up of EXACTLY the object of the reference images, three-quarter front view, sharp, even "
             "light, plain light grey background. Same shape, proportions, colours, materials, markings. No text, no logo added.")
    return t + ((" Described as: " + description.strip()[:400]) if (description or "").strip() else "")


def consigne_angle(angle, objet=False):
    """Un autre angle tiré du PREMIER gros plan : seul l'angle change."""
    vue = {"three-quarter": "three-quarter view (head turned about 45 degrees to the side)",
           "profile": "strict side profile view (head turned 90 degrees)"}[angle]
    if objet:
        return (f"Photorealistic close-up of EXACTLY the object of the FIRST reference image, seen in {vue}. Same shape, "
                "proportions, colours, materials and markings; plain light grey background, sharp, even light. No text.")
    return (f"Photorealistic close-up portrait of EXACTLY the person of the FIRST reference image, in {vue}, head and "
            "shoulders. ONLY THE ANGLE CHANGES: same face, same age, same hair style, length and colour, same make-up, same "
            "jewellery and collar, same light, plain light grey background, sharp focus. Do not beautify. One person, no text.")


def choisir_images(parent, titre, sources, texte, maximum=4):
    """Une liste d'images à cocher et à ranger (la première compte le plus) ; renvoie les chemins cochés, ou []."""
    from PySide6.QtWidgets import QAbstractItemView, QDialogButtonBox
    d = QDialog(parent)
    d.setWindowTitle(titre)
    d.resize(560, 480)
    v = QVBoxLayout(d)
    v.addWidget(aide(texte))
    lw = QListWidget()
    lw.setIconSize(QSize(88, 66))
    lw.setDragDropMode(QAbstractItemView.InternalMove)
    for k, (lib, p) in enumerate(sources):
        it = QListWidgetItem(QIcon(p), lib)
        it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
        it.setCheckState(Qt.Checked if k < maximum else Qt.Unchecked)
        it.setData(Qt.UserRole, p)
        lw.addItem(it)
    v.addWidget(lw, 1)
    h = QHBoxLayout()
    for t, pas in (("↑", -1), ("↓", 1)):
        b = QPushButton(t)
        b.setToolTip(_("Monter") if pas < 0 else _("Descendre"))

        def bouger(_c=False, pas=pas):
            r = lw.currentRow()
            if 0 <= r + pas < lw.count() and r >= 0:
                it = lw.takeItem(r)
                lw.insertItem(r + pas, it)
                lw.setCurrentRow(r + pas)
        b.clicked.connect(bouger)
        h.addWidget(b)
    h.addStretch(1)
    v.addLayout(h)
    l_etat = QLabel("")
    v.addWidget(l_etat)
    bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    bb.button(QDialogButtonBox.Ok).setText(_("Dessiner"))
    bb.accepted.connect(d.accept)
    bb.rejected.connect(d.reject)
    v.addWidget(bb)

    def coches():
        return [lw.item(k).data(Qt.UserRole) for k in range(lw.count()) if lw.item(k).checkState() == Qt.Checked]

    def maj(*_a):
        n = len(coches())
        bb.button(QDialogButtonBox.Ok).setEnabled(0 < n <= maximum)
        l_etat.setText(_("{n} image(s) cochée(s), {m} au plus.", n=n, m=maximum))
    lw.itemChanged.connect(maj)
    maj()
    return coches() if d.exec() == QDialog.Accepted else []


def en_grille(h, colonnes=3):
    """1.4.57 (Philippe, 06/12 21h36 : « quand tu ouvres la fenêtre, la taille des boutons n'est pas bonne ») : les boutons
    d'une rangée sur une grille de largeur égale, à la ligne quand il le faut (avant : coupés au bord du volet)."""
    from PySide6.QtWidgets import QGridLayout, QSizePolicy
    g = QGridLayout()
    k = 0
    while h.count():
        it = h.takeAt(0)
        w = it.widget()
        if w is None:
            continue
        w.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        w.setMinimumWidth(0)
        g.addWidget(w, k // colonnes, k % colonnes)
        k += 1
    for c in range(colonnes):
        g.setColumnStretch(c, 1)
    return g


class _DescAilleurs:
    """La description d'une fiche qui n'est pas à l'écran, le temps d'y ranger un résultat (voir `_pour`)."""

    def __init__(self, dlg, e):
        self.dlg, self.t = dlg, e.get("description", "")

    def texte(self):
        return self.t

    def mettre(self, texte):
        self.t = texte
        self.dlg.enregistrer()


class DialogueBibliothequeCreations(QDialog):
    def __init__(self, ed):
        super().__init__(ed)
        self.ed, self.params = ed, ed.params
        self.courante, self.tache = None, None
        self.setWindowTitle(_("Ma bibliothèque de créations"))
        self.resize(1120, 660)
        v = QVBoxLayout(self)
        v.addWidget(aide(_("Ce que vous gardez ici se réutilise tel quel dans l'assistant de création (« Dans ma bibliothèque ») : la "
                           "fiche d'un personnage, une voix, un style, un lieu… Rangée avec vos réglages, elle vous suit sur vos autres "
                           "postes.")))
        sp = QSplitter()
        # 1.4.163 (Philippe, 19/12 : « une arborescence : musique, objet, et à l'intérieur des sous-classes ») : les familles
        # et leurs genres, à gauche ; un clic n'affiche qu'eux, avec le nombre de fiches de chacun
        from PySide6.QtWidgets import QTreeWidget
        self.arbre = QTreeWidget()
        self.arbre.setHeaderHidden(True)
        self.arbre.setMinimumWidth(170)
        self.arbre.currentItemChanged.connect(lambda *_a: self._arbre_choisi())
        sp.addWidget(self.arbre)
        g = QWidget()
        gv = QVBoxLayout(g)
        gv.setContentsMargins(0, 0, 0, 0)
        h = QHBoxLayout()
        self.filtre = QComboBox()
        self.filtre.setAccessibleName(_("Afficher"))
        self.filtre.addItem(_("Tout"), "")
        for k, (lib, _x) in sorted(B.GENRES.items(), key=lambda x: B._alpha(x[1][0])):
            self.filtre.addItem(lib, k)
        self.filtre.currentIndexChanged.connect(lambda _i: self.remplir())
        h.addWidget(self.filtre)
        self.cherche = QLineEdit()
        self.cherche.setPlaceholderText(_("Chercher…"))
        self.cherche.textChanged.connect(lambda _t: self.remplir())
        h.addWidget(self.cherche, 1)
        gv.addLayout(h)
        self.liste = QListWidget()
        self.liste.setIconSize(QSize(64, 48))
        self.liste.setWordWrap(True)
        self.liste.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.liste.currentRowChanged.connect(self._choisie)
        gv.addWidget(self.liste, 1)
        hb = QHBoxLayout()
        b = QPushButton(_("Nouveau…"))
        m = QMenu(b)
        for k, (lib, expl) in sorted(B.GENRES.items(), key=lambda x: B._alpha(x[1][0])):
            a = m.addAction(lib, lambda k=k: self.nouveau(k))
            a.setToolTip(expl)
        m.setToolTipsVisible(True)
        b.setMenu(m)
        hb.addWidget(b)
        bt = QPushButton(_("Toute faite…"))
        bt.setToolTip(_("La bibliothèque toute faite : tenues, lieux, véhicules, avions, personnages types ; prenez-en une, "
                        "puis modifiez-la"))
        bt.clicked.connect(self.depuis_catalogue)
        hb.addWidget(bt)
        self.b_retirer = QPushButton(_("Retirer"))
        self.b_retirer.setToolTip(_("L'entrée va dans la corbeille de la bibliothèque : rien n'est effacé"))
        self.b_retirer.clicked.connect(self.retirer)
        hb.addWidget(self.b_retirer)
        hb.addStretch(1)
        gv.addLayout(hb)
        sp.addWidget(g)
        self.droite = QWidget()
        self.v_detail = QVBoxLayout(self.droite)
        zone = QScrollArea()                           # 0.9.88 : le détail grandit (photos, mode, tenue) : il défile
        zone.setWidgetResizable(True)
        zone.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        zone.setWidget(self.droite)
        sp.addWidget(zone)
        sp.setSizes([190, 330, 560])
        v.addWidget(sp, 1)
        self.etat = QLabel("")
        from .widgets import marquer_etat
        marquer_etat(self.etat)
        self.etat.setWordWrap(True)
        he = QHBoxLayout()                             # 1.4.136 (Philippe, 14/12 22h43 : « quand une voix est lue, bouton arrêter »)
        he.addWidget(self.etat, 1)
        self.b_arreter = QPushButton("■ " + _("Arrêter"))
        self.b_arreter.setToolTip(_("Arrête l'écoute en cours"))
        self.b_arreter.clicked.connect(self.arreter_ecoute)
        self.b_arreter.hide()
        he.addWidget(self.b_arreter)
        v.addLayout(he)
        from .credit_ia import LignesCredit           # 0.9.95 : fiches et images par Gemini, textes par Claude ou Gemini
        self.credits = LignesCredit(self.params, ["google", "anthropic"], self).surveiller(self.etat)
        v.addWidget(self.credits)
        hn = QHBoxLayout()
        hn.addStretch(1)
        self.b_reduire = QPushButton(_("Réduire"))
        self.b_reduire.clicked.connect(self.hide)
        self.b_reduire.hide()
        hn.addWidget(self.b_reduire)
        bf = QPushButton(_("Fermer"))
        bf.clicked.connect(self.close)
        hn.addWidget(bf)
        v.addLayout(hn)
        self.remplir()

    # ------------------------------------------------------------------ liste
    def _remplir_arbre(self, toutes):
        """Familles et genres, avec leur nombre de fiches ; la sélection est gardée."""
        from PySide6.QtWidgets import QTreeWidgetItem
        avant = getattr(self, "_choix_arbre", ("", ""))
        compte = {}
        for e in toutes:
            compte[e["genre"]] = compte.get(e["genre"], 0) + 1
        self.arbre.blockSignals(True)
        self.arbre.clear()
        racine = QTreeWidgetItem([_("Tout") + f" ({len(toutes)})"])
        racine.setData(0, Qt.UserRole, ("", ""))
        self.arbre.addTopLevelItem(racine)
        choisi = racine
        for k, nom, genres in B.FAMILLES:
            n = sum(compte.get(x, 0) for x in genres)
            fam = QTreeWidgetItem([f"{nom} ({n})"])
            fam.setData(0, Qt.UserRole, ("famille", k))
            self.arbre.addTopLevelItem(fam)
            if avant == ("famille", k):
                choisi = fam
            for x in genres:
                it = QTreeWidgetItem([f"{B.GENRES[x][0]} ({compte.get(x, 0)})"])
                it.setData(0, Qt.UserRole, ("genre", x))
                it.setToolTip(0, B.GENRES[x][1])
                fam.addChild(it)
                if avant == ("genre", x):
                    choisi = it
            fam.setExpanded(n > 0 or avant[1] in genres or avant == ("famille", k))
        self.arbre.setCurrentItem(choisi)
        self.arbre.blockSignals(False)

    def _arbre_choisi(self):
        it = self.arbre.currentItem()
        self._choix_arbre = it.data(0, Qt.UserRole) if it is not None else ("", "")
        if self._choix_arbre[0] == "genre":        # la liste « Afficher » suit
            self.filtre.blockSignals(True)
            self.filtre.setCurrentIndex(max(0, self.filtre.findData(self._choix_arbre[1])))
            self.filtre.blockSignals(False)
        elif self._choix_arbre[0] in ("", "famille"):
            self.filtre.blockSignals(True)
            self.filtre.setCurrentIndex(0)
            self.filtre.blockSignals(False)
        self.remplir()

    def _genres_affiches(self):
        g = self.filtre.currentData()
        if g:
            return (g,)
        quoi, k = getattr(self, "_choix_arbre", ("", ""))
        if quoi == "famille":
            return tuple(next((gs for kk, _n, gs in B.FAMILLES if kk == k), ()))
        return None

    def remplir(self, choisir=None):
        ident = choisir or (self.courante or {}).get("id")
        texte = B._alpha(self.cherche.text().strip())
        g = self.filtre.currentData()
        if g and getattr(self, "_choix_arbre", ("", ""))[1] != g:
            self._choix_arbre = ("genre", g)           # la liste « Afficher » choisie à la main : l'arbre suit
        toutes = B.lister(self.params)
        if hasattr(self, "arbre"):
            self._remplir_arbre(toutes)
        genres = self._genres_affiches()
        self.entrees = [e for e in toutes if (genres is None or e["genre"] in genres)
                        and (not texte or texte in B._alpha(e["nom"] + " " + e.get("description", "") + " " + B.resume(e)))]
        self.liste.blockSignals(True)
        self.liste.clear()
        for e in self.entrees:
            it = QListWidgetItem(f"{e['nom']}\n{B.resume(e)[:90]}")
            icone = icone_entree(e)
            if icone:
                it.setIcon(icone)
            avec_image(it, B.apercu(e))
            self.liste.addItem(it)
        self.liste.blockSignals(False)
        k = next((i for i, e in enumerate(self.entrees) if e["id"] == ident), 0 if self.entrees else -1)
        if k >= 0:
            self.liste.setCurrentRow(k)
        self._choisie(k)

    def _choisie(self, r):
        self.courante = self.entrees[r] if 0 <= r < len(self.entrees) else None
        if self.courante is not None and self.courante["genre"] == "voix":      # 1.4.220 : un modèle arrivé mais pas rangé l'est ici
            from . import voix_entrainement as VE
            try:
                self.courante = self.entrees[r] = VE.adopter(self.courante, self.params)
            except OSError:
                pass
        self.b_retirer.setEnabled(self.courante is not None)
        self._detail()

    # ------------------------------------------------------------------ détail d'une entrée
    def _detail(self):
        vider(self.v_detail)
        e = self.courante
        if e is None:
            self.v_detail.addWidget(aide(_("Votre bibliothèque est vide pour l'instant : « Nouveau… », ou « ☆ Garder » sur une carte de "
                                           "l'assistant de création.")))
            self.v_detail.addStretch(1)
            return
        d = e.get("donnees") or {}
        lb = QLabel(f"<b>{B.GENRES[e['genre']][0]}</b> — " + _("créé le {c}", c=e.get("cree", "")))
        self.v_detail.addWidget(lb)
        # 1.4.154 (Philippe, 16/12 : « il n'est pas décrit dans la fiche ce qu'est le modèle ou le style ») : ce qu'est ce genre
        lg = aide(B.GENRES[e["genre"]][1])
        lg.setStyleSheet("color:#9aa0b4")
        self.v_detail.addWidget(lg)
        planche = (e.get("fichiers") or {}).get("planche")
        ap = planche or B.apercu(e)              # 1.1.10 : la fiche reste en grand ; la vignette ne sert qu'à la liste
        if ap:
            im = QLabel()
            im.setPixmap(QPixmap(ap).scaled(420, 220, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            avec_image(im, ap)
            self.v_detail.addWidget(im)
        if planche and e["genre"] in ("personnage", "musicien"):
            from .mots_fiche import a_des_mots
            if a_des_mots(planche):
                bm = QPushButton(_("Effacer les mots sous les vues (gratuit)"))
                bm.setToolTip(_("Fait sur ce poste ; la fiche avec ses mots reste à côté, cachée dans son dossier"))
                bm.clicked.connect(self.effacer_mots)
                self.v_detail.addWidget(bm, 0, Qt.AlignLeft)
        if e["genre"] in ("personnage", "musicien", "objet"):
            self.v_detail.addWidget(aide(_("✓ Fiche faite : c'est elle que les moteurs vidéo reçoivent pour garder le même visage (ou "
                                           "le même objet) d'un plan à l'autre.") if planche else
                                         _("Pas encore de fiche : « Faire sa fiche (Gemini)… » en bas (face, trois quarts, profil, "
                                           "en pied).")))
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Nom")))
        self.nom = QLineEdit(e["nom"])
        h.addWidget(self.nom, 1)
        self.v_detail.addLayout(h)
        desc0 = e.get("description", "")
        if not desc0 and e["genre"] == "voix" and (d.get("voix_decrite") or {}).get("fr"):
            desc0 = d["voix_decrite"]["fr"]          # 1.4.154 (Philippe, 16/12) : une voix gardée a aussi sa description
        self.desc = ChampAmeliorable(desc0, {"personnage": "personne", "musicien": "personne", "objet": "objet",
                                                               "voix": "voix", "style_musical": "style", "tenue": "tenue"}.get(e["genre"], "idee"),
                                     3, self._ameliorer, _("Description"))
        self.v_detail.addWidget(self.desc)
        self.extra = {}
        if e["genre"] in ("personnage", "objet", "lieu"):
            h = QHBoxLayout()
            h.addWidget(QLabel(_("Création")))
            cm = QComboBox()
            for k, lib, expl in B.MODES:
                cm.addItem(lib, k)
                cm.setItemData(cm.count() - 1, expl, Qt.ToolTipRole)
            mode = d.get("mode") or ("reel" if self._photos(e) else "invente")
            cm.setCurrentIndex(max(0, cm.findData(mode)))
            self.extra["mode"] = cm
            h.addWidget(cm, 1)
            self.v_detail.addLayout(h)
            self.l_mode = aide(dict((k, x) for k, _l, x in B.MODES).get(mode, ""))
            cm.currentIndexChanged.connect(lambda _i: self.l_mode.setText(dict((k, x) for k, _l, x in B.MODES)
                                                                         .get(cm.currentData(), "")))
            self.v_detail.addWidget(self.l_mode)
            self._bande_photos(e)
        if e["genre"] in GENRES_GROS_PLAN:
            self._bande_gros_plans(e)
        if e["genre"] == "personnage":
            from . import tenues as T
            from .dialogues_tenues import ChoixTenue           # 1.4.195 : la tenue se voit, et se crée ici
            h = QHBoxLayout()
            h.addWidget(QLabel(_("Tenue")), 0, Qt.AlignTop)
            ct = ChoixTenue(self.params, T.connaitre(d.get("tenue")), _("Celle des photos (ou de la description)"),
                            _("La fiche est dessinée avec cette tenue ; dans l'assistant, chaque scène peut en choisir une autre"))
            self.extra["tenue"] = ct
            h.addWidget(ct, 1)
            self.v_detail.addLayout(h)
        if e["genre"] == "tenue":
            from . import tenues as T
            h = QHBoxLayout()
            h.addWidget(QLabel(_("Famille")))
            cf = QComboBox()
            cf.addItem(_("Autre"), "")
            for k, lib in T.FAMILLES:
                cf.addItem(lib, k)
            cf.setCurrentIndex(max(0, cf.findData(d.get("famille", ""))))
            self.extra["famille"] = cf
            h.addWidget(cf, 1)
            self.v_detail.addLayout(h)
        if e["genre"] == "musicien":
            h = QHBoxLayout()
            h.addWidget(QLabel(_("Instrument")))
            self.extra["instrument"] = QLineEdit(d.get("instrument", ""))
            h.addWidget(self.extra["instrument"], 1)
            self.v_detail.addLayout(h)
        if e["genre"] == "groupe":                         # 1.1.12 : les musiciens du groupe, chacun par sa fiche
            self.v_detail.addWidget(QLabel(_("Musiciens du groupe")))
            lm = QListWidget()
            lm.setIconSize(QSize(48, 36))
            lm.setWordWrap(True)
            lm.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            lm.setMaximumHeight(170)
            for m in B.membres(self.params, e):
                self._ligne_groupe(lm, m)
            self.extra["membres"] = lm
            self.v_detail.addWidget(lm)
            h = QHBoxLayout()
            b = QPushButton(_("Ajouter un musicien…"))
            b.setToolTip(_("Un musicien ou un personnage de votre bibliothèque"))
            b.clicked.connect(self._ajouter_au_groupe)
            h.addWidget(b)
            b = QPushButton(_("Retirer du groupe"))
            b.clicked.connect(lambda: lm.takeItem(lm.currentRow()) if lm.currentRow() >= 0 else None)
            h.addWidget(b)
            h.addStretch(1)
            self.v_detail.addLayout(h)
            self.v_detail.addWidget(aide(_("Clip de groupe › « Prendre un groupe de ma bibliothèque… » : ces musiciens jouent avec "
                                           "leurs visages. « Enregistrer » garde la liste.")))
        if e["genre"] == "voix":
            h = QHBoxLayout()
            h.addWidget(QLabel(_("C'est une voix de")))
            cr = QComboBox()
            if not d.get("role"):                     # 1.4.216 : rien n'est choisi à votre place (« Chanteuse » l'était d'office)
                cr.addItem(_("A choisir…"), "")
            for k, lib in B.ROLES_VOIX:
                cr.addItem(lib, k)
            cr.setCurrentIndex(max(0, cr.findData(d.get("role") or "")))
            cr.setToolTip(_("Ce choix commande la description, les variantes et ce qui est demandé au moteur de musique"))
            cr.activated.connect(lambda _i: QTimer.singleShot(0, self, lambda: self.choisir_genre(cr.currentData())))
            self.extra["role"] = cr
            h.addWidget(cr)
            h.addStretch(1)
            self.v_detail.addLayout(h)
            from . import fiche_voix
            fiche_voix.dire_contradiction(self, e, self.v_detail)
            fiche_voix.construire(self, e, self.v_detail)        # 1.4.203 : ses sons, l'apprendre, l'écouter
        if e["genre"] in ("personnage", "musicien"):
            self.extra["accord"] = QCheckBox(_("Accord de la personne des photos (ou c'est moi)"))
            self.extra["accord"].setToolTip(_("Obligatoire pour « Réel » et « Inspiré de photos » : la ressemblance est gardée."))
            self.extra["accord"].setChecked(bool(d.get("accord")))
            self.v_detail.addWidget(self.extra["accord"])
        if e["genre"] == "style_musical" and (d.get("inspiration") or {}).get("resume"):
            self.v_detail.addWidget(aide(_("Entendu : {r}", r=d["inspiration"]["resume"])))
        if e["genre"] == "style_musical":
            # 1.4.115 (Philippe, 13/12 10h07 : « il faut plusieurs fichiers pour trouver le vrai style … le style pour un type
            # de compo ») : les morceaux écoutés (on en ajoute, on en retire), les points communs, et ce que reçoit le moteur
            ms = morceaux_du_style(e)
            if ms:
                self.v_detail.addWidget(QLabel(_("Morceaux écoutés ({n}) :", n=len(ms))))
                lm = QListWidget()
                lm.setMaximumHeight(96)
                for m in ms:
                    it = QListWidgetItem(f"{m.get('fichier') or '?'} — {m.get('bpm', '?')} bpm, {m.get('tonalite', '')}")
                    it.setData(Qt.UserRole, m)
                    lm.addItem(it)
                self.extra["morceaux"] = lm
                self.v_detail.addWidget(lm)
                br = QPushButton(_("Retirer ce morceau du style"))
                br.clicked.connect(self.retirer_morceau)
                hr = QHBoxLayout()
                hr.addWidget(br)
                hr.addStretch(1)
                self.v_detail.addLayout(hr)
            ecart = (d.get("inspiration") or {}).get("ecart")
            if ecart:
                l_e = aide("⚠ " + ecart)
                l_e.setStyleSheet("color:#b26a00")
                self.v_detail.addWidget(l_e)
            le = QLineEdit((d.get("inspiration") or {}).get("caption_en") or "")
            le.setPlaceholderText(_("ex. : hard rock, crunchy riffs, steady drums, 120-130 bpm"))
            le.setToolTip(_("La description que reçoit le moteur de musique (en anglais, sans nom) : relisez et corrigez si besoin"))
            self.extra["caption_en"] = le
            hc = QHBoxLayout()
            hc.addWidget(QLabel(_("Pour le moteur :")))
            hc.addWidget(le, 1)
            self.v_detail.addLayout(hc)
        if e["genre"] == "style_musical":
            # 1.4.69 (Philippe, 08/12 : « rajouter des instruments ou en enlever… quand et où vais-je l'utiliser ») : des
            # instruments en plus ou en moins, gardés avec le style ; et la réponse à « où sert-il ? »
            from PySide6.QtWidgets import QFormLayout
            fo = QFormLayout()
            for cle, lib, ex in (("instruments", _("Instruments en plus"), _("ex. : violoncelle, piano")),
                                 ("sans", _("Instruments en moins"), _("ex. : batterie"))):
                le = QLineEdit(d.get(cle) or "")
                le.setPlaceholderText(ex)
                self.extra[cle] = le
                fo.addRow(lib, le)
            self.v_detail.addLayout(fo)
            self.v_detail.addWidget(aide(_("Ce style sert dans la Fabrique musique (« Ma bibliothèque… » ou « Reprendre un modèle… ») et "
                                           "dans l'assistant (carte Style › « Dans ma bibliothèque ») : chaque nouvelle musique créée "
                                           "dans ce style. Si son morceau d'origine est sur ce poste, la Fabrique permet d'en rester "
                                           "proche.")))
        fich = e.get("fichiers") or {}
        if fich and e["genre"] != "voix":
            hf = QHBoxLayout()
            hf.addWidget(aide(_("Fichiers : {l}", l=", ".join(sorted(nom_du_fichier(e, r, x) for r, x in fich.items())))), 1)
            # 1.4.125 (Philippe : « comment reprendre proprement la fiche en supprimant des informations ») : retirer un fichier
            bf = self._menu_retirer(fich)
            hf.addWidget(bf)
            self.v_detail.addLayout(hf)
        h = QHBoxLayout()
        b = QPushButton(_("Enregistrer"))
        b.setStyleSheet("font-weight:600")
        b.clicked.connect(lambda: self.enregistrer())
        h.addWidget(b)
        sons = self._sons(e)
        essai = e["genre"] == "musicien" and self._reference_voix(e)
        # 1.4.136 (Philippe, 14/12 22h43-44 : « style musical créé, mais il faudrait l'écouter » ; idem un modèle de musique) :
        # les morceaux écoutés du style (s'ils sont sur ce poste), et un court essai joué par l'IA musique de ce poste
        if e["genre"] == "style_musical":
            for m_ in morceaux_du_style(e):
                ch = m_.get("chemin")
                if ch and os.path.exists(ch) and all(ch != x for _l, x in sons):
                    sons.append((_("Morceau du style : {f}", f=m_.get("fichier") or os.path.basename(ch)), ch))
        essai_musique = e["genre"] in ("style_musical", "modele_musique")
        if essai_musique:
            b = QPushButton("▶ " + _("Ecouter un essai (30 s, IA musique de ce poste)"))
            b.setToolTip(_("Un court morceau joué dans ce {q} par l'IA musique de ce poste (gratuit, une à quelques minutes) ; "
                           "gardé dans la fiche, il se réécoute ensuite tout de suite",
                           q=_("style") if e["genre"] == "style_musical" else _("modèle")))
            b.clicked.connect(lambda: self.essai_musique())
            self.b_essai_musique = b
            h.addWidget(b)
        if (sons or essai) and e["genre"] != "voix":     # 1.4.18 (Philippe, 01/12 : « on ne peut pas tester »)
            b = QPushButton("▶ " + _("Ecouter"))
            # 1.4.125 (Philippe, 13/12 22h05 : « tu n'écoutes pas ce qui est lié à la fiche mais les fichiers » ; choix : les
            # deux) : d'abord la voix telle que PhilCut l'utilisera, puis les fichiers de CETTE fiche, chacun nommé
            if len(sons) + (1 if essai else 0) > 1:
                m = QMenu(b)
                if essai:
                    m.addAction(_("La voix de la fiche, telle que PhilCut l'utilise (essai dit, sur ce poste)"),
                                lambda: self.essai_voix())
                    m.addAction(_("Dire une phrase de mon choix avec cette voix…"), lambda: self.phrase_essai())
                    m.addSeparator()
                for lib, ch in sons:
                    m.addAction(_("Fichier de la fiche : {l}", l=lib), lambda ch=ch: self.ecouter(ch))
                b.setMenu(m)
            elif essai:
                m = QMenu(b)
                m.addAction(_("La voix de la fiche, telle que PhilCut l'utilise (essai dit, sur ce poste)"),
                            lambda: self.essai_voix())
                m.addAction(_("Dire une phrase de mon choix avec cette voix…"), lambda: self.phrase_essai())
                b.setMenu(m)
            else:
                b.clicked.connect(lambda: self.ecouter(sons[0][1]))
            b.setToolTip(_("Ecoute ici, sans rien fabriquer"))
            h.addWidget(b)
        if e["genre"] not in ("voix", "style_musical"):      # un style : « Ajouter des morceaux… », écoutés et comptés
            b = QPushButton(_("Ajouter des fichiers…"))
            b.clicked.connect(self.ajouter_fichier)
            h.addWidget(b)
        if e["genre"] in ("personnage", "musicien", "objet"):
            b = QPushButton(_("Faire sa fiche (Gemini)…"))
            b.setToolTip(_("Face, trois quarts, profil, en pied, d'après ses photos (selon « Création »), sa description et sa "
                           "tenue ; environ 0,04 $"))
            b.clicked.connect(self.faire_fiche)
            h.addWidget(b)
        if e["genre"] == "lieu":
            b = QPushButton(_("Faire sa planche (Gemini)…"))
            b.setToolTip(_("Quatre vues du même lieu, même lumière, d'après ses photos ou sa description ; environ 0,04 $. Elle sert "
                           "de décor aux images clefs."))
            b.clicked.connect(self.faire_planche_lieu)
            h.addWidget(b)
        if e["genre"] == "tenue":
            bc = QPushButton(_("Composer…"))
            bc.setToolTip(_("Pièce par pièce : haut, bas ou robe, veste, chaussures, chapeau, accessoire, bijoux, lunettes, matière"))
            bc.clicked.connect(self.composer_tenue)
            h.addWidget(bc)
            b = QPushButton(_("Faire son image (Gemini)…"))
            b.setToolTip(_("La tenue seule, sur fond neutre, d'après sa description ; environ 0,04 $"))
            b.clicked.connect(self.faire_image_tenue)
            h.addWidget(b)
        if e["genre"] == "style_musical":
            oublies = self._fichiers_non_ecoutes(e)
            if oublies:                             # ajoutés avant par « Ajouter un fichier… » : gardés, mais jamais écoutés
                b = QPushButton(_("Compter {n} fichier(s) jamais écouté(s)", n=len(oublies)))
                b.clicked.connect(lambda: self.style_depuis_morceaux(oublies))
                h.addWidget(b)
            b = QPushButton(_("Ajouter des morceaux (sur ce poste)…"))
            b.setToolTip(_("Chaque morceau écouté précise le style : PhilCut garde les points communs (instruments, tempo de … à …, "
                           "tonalité). Mettez des morceaux du même type de compo"))
            b.clicked.connect(lambda: self.ajouter_morceaux_style())
            h.addWidget(b)
            b = QPushButton(_("Chercher en ligne…"))
            b.setToolTip(_("Archives libres, YouTube Music, YouTube : le morceau trouvé est écouté sur ce poste et son style "
                           "décrit ; il n'est jamais copié"))
            b.clicked.connect(lambda: self.chercher_en_ligne("style_musical"))
            h.addWidget(b)
        if e["genre"] == "modele_musique":          # 1.4.136 : ce que contient le modèle, en clair
            lb = QLabel(resume_modele(e))
            lb.setWordWrap(True)
            self.v_detail.addWidget(lb)
        if e["genre"] == "modele_musique":          # 1.4.14 (Philippe, 29/11) : le créer ou le changer d'ici
            b = QPushButton(_("Préparer dans la Fabrique musique…"))
            b.setToolTip(_("La Fabrique s'ouvre sur cette fiche (style, paroles, voix, inspiration, durée) ; « ☆ Garder cette "
                           "fiche comme modèle » la met à jour ici, sans créer la musique"))
            b.clicked.connect(self.preparer_modele)
            h.addWidget(b)
        if e["genre"] == "musique":                 # 1.4.13 : un morceau trouvé en ligne, gardé tel quel
            b = QPushButton(_("Chercher en ligne…"))
            b.setToolTip(_("Archives libres, YouTube Music, YouTube, avec ce qui est permis rappelé : le morceau téléchargé "
                           "est gardé dans cette fiche"))
            b.clicked.connect(lambda: self.chercher_en_ligne("musique"))
            h.addWidget(b)
        if e["genre"] in ("lieu", "image"):
            b = QPushButton(_("Image d'un extrait en ligne…"))
            b.setToolTip(_("Extraits libres (archive.org) ou YouTube, avec les règles rappelées : des images de l'extrait "
                           "téléchargé sont gardées dans cette fiche"))
            b.clicked.connect(lambda: self.chercher_en_ligne("images"))
            h.addWidget(b)
        if e["genre"] == "style_visuel":
            b = QPushButton(_("D'après une image ou une vidéo…"))
            b.setToolTip(_("Lumière, couleurs, grain, cadrages : le rendu est décrit, jamais un visage copié"))
            b.clicked.connect(lambda: self.style_visuel_depuis())
            h.addWidget(b)
            b = QPushButton(_("Chercher en ligne…"))
            b.setToolTip(_("Extraits libres (archive.org) ou YouTube, avec les règles rappelées : l'extrait téléchargé sert à "
                           "décrire le style"))
            b.clicked.connect(lambda: self.chercher_en_ligne("style_visuel"))
            h.addWidget(b)
        # 1.4.18 (Philippe, 01/12 : « Chercher en… », « Garder son timbre… » rognés) : les boutons vont à la ligne,
        # trois par ligne, au lieu de déborder de la fenêtre
        self.v_detail.addLayout(en_grille(h, 2))      # 1.4.57 : deux par ligne, largeur égale (encore rognés à trois)
        self.v_detail.addStretch(1)

    def _menu_retirer(self, fich):
        bf = QPushButton(_("Retirer un fichier ▾"))
        bf.setToolTip(_("Le fichier choisi part dans la corbeille de la bibliothèque ; la fiche reste."))
        mf = QMenu(bf)
        for role, ch in sorted(fich.items()):
            mf.addAction(nom_du_fichier(self.courante, role, ch), lambda r=role: self.retirer_fichier(r))
        bf.setMenu(mf)
        return bf

    @staticmethod
    def _ligne_groupe(lm, m):
        it = QListWidgetItem(f"{m.get('nom', '')} — {m.get('role', '')}")
        if m.get("image") and os.path.exists(m["image"]):
            it.setIcon(QIcon(QPixmap(m["image"]).scaled(48, 36, Qt.KeepAspectRatio, Qt.SmoothTransformation)))
            avec_image(it, m["image"])
        it.setData(Qt.UserRole, {k: m.get(k, "") for k in ("role", "nom", "description", "biblio", "genre")})
        lm.addItem(it)

    def _ajouter_au_groupe(self):
        x = choisir_entree(self, self.params, ("musicien", "personnage"))
        if x is None or "membres" not in self.extra:
            return
        d = x.get("donnees") or {}
        self._ligne_groupe(self.extra["membres"], {"role": d.get("instrument", ""), "nom": x["nom"], "genre": x["genre"],
                                                   "description": x.get("description", ""), "biblio": x["id"],
                                                   "image": (x.get("fichiers") or {}).get("planche") or B.apercu(x)})

    def _donnees(self):
        e = self.courante
        d = dict(e.get("donnees") or {})
        if "membres" in self.extra:
            lm = self.extra["membres"]
            d["membres"] = [lm.item(i).data(Qt.UserRole) for i in range(lm.count())]
        if "instrument" in self.extra:
            d["instrument"] = self.extra["instrument"].text().strip()
        for cle in ("instruments", "sans"):          # 1.4.69 : style musical
            if cle in self.extra:
                d[cle] = self.extra[cle].text().strip()
        if "caption_en" in self.extra:               # 1.4.115 : ce que reçoit le moteur, relu par vous
            insp = dict(d.get("inspiration") or {})
            insp["caption_en"] = " ".join(self.extra["caption_en"].text().split())
            d["inspiration"] = insp
        if "role" in self.extra:
            d["role"] = self.extra["role"].currentData()
        if "accord" in self.extra:
            d["accord"] = self.extra["accord"].isChecked()
        if "mode" in self.extra:
            d["mode"] = self.extra["mode"].currentData()
        if "famille" in self.extra:
            d["famille"] = self.extra["famille"].currentData()
        if "tenue" in self.extra:
            from . import tenues as T
            d["tenue"] = T.portee(T.trouver(self.params, self.extra["tenue"].currentData()))
        return d

    def choisir_genre(self, role):
        """1.4.216 : qui chante (chanteuse, chanteur, duo) : la description et les variantes suivent."""
        from . import voix_familles as VF
        if self.courante is None or not role:
            return
        donnees, texte = VF.choisir_genre(self.courante, role, self.desc.texte())
        self.desc.mettre(texte)
        self.enregistrer(None, donnees)

    def enregistrer(self, fichiers=None, donnees=None):
        e = self.courante
        if e is None:
            return
        if getattr(self, "_ailleurs", None) is not None:     # le résultat d'une fiche qui n'est plus celle à l'écran
            x = self.courante = self._ailleurs = B.garder(self.params, e["genre"], e["nom"], self.desc.texte(), fichiers, donnees, e["id"])
            self.etat.setText(_("✓ Rangé dans « {n} », la fiche qui l'avait demandé.", n=x["nom"]))
            return
        d = self._donnees()
        if d.get("mode") in ("reel", "inspire") and e["genre"] in ("personnage", "musicien") and self._photos(e) \
                and not d.get("accord"):
            self.etat.setText(_("✕ « Réel » et « Inspiré de photos » gardent la ressemblance : cochez d'abord l'accord de la "
                                "personne (ou que c'est vous)."))
            return
        d.update(donnees or {})
        texte = self.desc.texte()
        if e["genre"] == "voix" and d.get("genre_voix") and (d.get("voix_decrite") or {}).get("en"):
            from . import voix_familles as VF                  # une description mesurée respecte ce que vous avez choisi
            avant, d["voix_decrite"] = d["voix_decrite"], VF.avec_genre(d["voix_decrite"], d["genre_voix"])
            if texte.strip() == (avant.get("fr") or "").strip():
                texte = d["voix_decrite"].get("fr", "")
        try:
            x = B.garder(self.params, e["genre"], self.nom.text(), texte, fichiers, d, e["id"])
        except ValueError as err:
            self.etat.setText("✕ " + texte_erreur(err))
            return
        self.etat.setText(_("✓ « {n} » enregistré.", n=x["nom"]))
        self.remplir(x["id"])

    def nouveau(self, genre):
        x = B.garder(self.params, genre, _("Nouveau : {g}", g=B.GENRES[genre][0].lower()))
        self.filtre.setCurrentIndex(0)
        self.cherche.clear()
        self.remplir(x["id"])
        self.etat.setText(B.GENRES[genre][1])

        def ecrire_tout_de_suite():               # 0.9.96 : après la fermeture du menu « Nouveau… », qui reprenait le focus
            if hasattr(self, "nom"):
                self.activateWindow()
                self.nom.setFocus(Qt.OtherFocusReason)
                self.nom.selectAll()
        ecrire_tout_de_suite()
        QTimer.singleShot(120, ecrire_tout_de_suite)

    def retirer(self):
        e = self.courante
        if e is None:
            return
        if getattr(self, "_test_oui", None) is None and QMessageBox.question(
                self, _("Retirer"), _("Retirer « {n} » de la bibliothèque ? Il reste dans la corbeille de la bibliothèque.", n=e["nom"])) \
                != QMessageBox.Yes:
            return
        self._lacher_son()                             # 1.4.125 : le son écouté ne doit plus tenir son fichier ouvert
        try:
            B.retirer(self.params, e)
        except OSError as err:
            self.etat.setText(_("✕ « {n} » n'a pas pu être retiré : {e}", n=e["nom"], e=texte_erreur(err)[:200]))
            return
        self.courante = None
        self.remplir()
        self.etat.setText(_("« {n} » est dans la corbeille de la bibliothèque.", n=e["nom"]))

    def _lacher_son(self):
        from PySide6.QtCore import QUrl
        if getattr(self, "_lecteur", None) is not None:
            self._lecteur.stop()
            self._lecteur.setSource(QUrl())

    def retirer_fichier(self, role):
        """1.4.125 : un fichier de la fiche part dans la corbeille ; la fiche reste."""
        e = self.courante
        if e is None or role not in (e.get("fichiers") or {}):
            return None
        nom = nom_du_fichier(e, role, e["fichiers"][role])
        if getattr(self, "_test_oui", None) is None and QMessageBox.question(
                self, _("Retirer un fichier"), _("Retirer « {f} » de cette fiche ? Il va dans la corbeille de la bibliothèque.",
                                                 f=nom)) != QMessageBox.Yes:
            return None
        self._lacher_son()
        neuve = B.retirer_fichier(self.params, e, role)
        self.remplir(neuve["id"])
        self.etat.setText(_("« {f} » retiré de la fiche.", f=nom))
        return neuve

    # ------------------------------------------------------------------ photos, tenues, planches (0.9.88)
    @staticmethod
    def _photos(e):
        return [(r, p) for r, p in sorted((e.get("fichiers") or {}).items())
                if r not in ("planche", "image_tenue") and not r.startswith("gros_plan")
                and p.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))]

    # ------------------------------------------------------------------ 1.4.34 : les gros plans (visage, détail)
    @staticmethod
    def _gros_plans(e):
        return [(r, p) for r, p in sorted((e.get("fichiers") or {}).items())
                if r.startswith("gros_plan") and p.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))]

    @staticmethod
    def _prochain_gros(e):
        import re as _re
        nums = [int(m.group(1)) for r in (e.get("_fichiers") or e.get("fichiers") or {}) for m in [_re.match(r"gros_plan(\d+)$", r)] if m]
        return max(nums, default=0) + 1

    def _bande_gros_plans(self, e):
        """(Philippe, 02/12 : « un bouton pour le visage, ou le reprendre d'une photo, et peut-être plusieurs pour aider ») :
        les gros plans sont les images précises que les IA reçoivent en premier pour ne rien changer : le visage d'une
        personne, le détail d'un objet ou d'une tenue (collier, chaussures), le point particulier d'un lieu."""
        gp = self._gros_plans(e)
        self._ligne_harmoniser(e)
        quoi = {"personnage": _("le visage, de près"), "musicien": _("le visage, de près"), "objet": _("l'objet ou son détail, de près"),
                "tenue": _("un détail : bijou, chaussures, ceinture"), "lieu": _("un point particulier : un meuble, un arbre")}[e["genre"]]
        lb = QLabel(_("Gros plans ({n}) : {q}. Les IA les reçoivent en premier pour le garder identique.", n=len(gp), q=quoi))
        lb.setWordWrap(True)
        self.v_detail.addWidget(lb)
        if gp:
            from . import images_fiche as IF
            cote, videos = IF.de_cote(e), [r for r, _p in gp if r.startswith("gros_plan_video") and r not in IF.de_cote(e)]
            if cote:
                self.v_detail.addWidget(aide(_("Ceux qui ne sont pas cochés restent de côté : ils viennent d'une fiche d'avant, et ne partent à "
                                               "aucune IA vidéo. Cochez-les pour les faire repartir.")))
            h = QHBoxLayout()
            for role, p in sorted(gp, key=lambda x: x[0] in cote)[:8]:
                col = QVBoxLayout()
                im = QLabel()
                im.setPixmap(QPixmap(p).scaled(72, 72, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                im.setToolTip(os.path.basename(p))
                avec_image(im, p)
                im.setEnabled(role not in cote)
                col.addWidget(im)
                if e["genre"] in IF.GENS and (role in cote or role in videos or not videos):
                    c = QCheckBox(_("part"))
                    c.setAccessibleName(_("Ce gros plan part à l'IA vidéo"))
                    c.setChecked(role not in cote)
                    c.setToolTip(_("Coché : l'IA vidéo le reçoit avec la fiche. Décoché : il reste ici, rien n'est effacé."))
                    c.toggled.connect(lambda on, r=role: self.gros_plan_part(r, on))
                    col.addWidget(c, 0, Qt.AlignHCenter)
                if role.startswith("gros_plan_video"):
                    lv = QLabel(_("vidéo"))
                    lv.setStyleSheet("color:#7fd18b")
                    lv.setAlignment(Qt.AlignCenter)
                    col.addWidget(lv)
                bx = QToolButton()
                bx.setText("✕")
                bx.setToolTip(_("Retirer ce gros plan"))
                bx.clicked.connect(lambda _c=False, r=role: self.retirer_photo(r))
                col.addWidget(bx, 0, Qt.AlignHCenter)
                h.addLayout(col)
            h.addStretch(1)
            self.v_detail.addLayout(h)
        g = QGridLayout()
        sources = ([("planche", (e.get("fichiers") or {}).get("planche"))] if (e.get("fichiers") or {}).get("planche") else []) + self._photos(e)
        b = QPushButton(_("Encadrer sur la fiche ou une photo…"))
        b.setToolTip(_("Gratuit : vous encadrez le visage (ou le détail) sur la fiche ou sur une des photos ; le cadre devient un "
                       "gros plan. Depuis une photo nette, c'est le plus fidèle."))
        b.setEnabled(bool(sources))
        if len(sources) > 1:
            m = QMenu(b)
            for k, (role, p) in enumerate(sources):
                m.addAction(_("La fiche") if role == "planche" else _("Photo {k} : {n}", k=k + (0 if sources[0][0] == "planche" else 1),
                                                                    n=os.path.basename(p)),
                            lambda _c=False, p=p: self.gros_plan_depuis(p))
            b.setMenu(m)
        elif sources:
            b.clicked.connect(lambda: self.gros_plan_depuis(sources[0][1]))
        g.addWidget(b, 0, 0)
        b = QPushButton(_("Une photo de près…"))
        b.setToolTip(_("Une photo à vous, de près ; vous l'encadrez si besoin. Pour une vraie personne : seulement avec son accord."))
        b.clicked.connect(self.gros_plan_fichier)
        g.addWidget(b, 0, 1)
        b = QPushButton(_("Depuis un rush…"))
        b.setToolTip(_("Placez la ligne rouge sur une image du film où on le voit de près, puis encadrez-le"))
        b.clicked.connect(self.gros_plan_rush)
        g.addWidget(b, 1, 0)
        if e["genre"] != "lieu":
            b = QPushButton(_("Réunir plusieurs images (Gemini, {p})…", p="0,04 $"))
            b.setToolTip(_("Vous cochez les photos à réunir (fiche, photos, gros plans) et celle dont on garde la coiffure et le "
                           "maquillage ; Gemini en tire un seul gros plan net, de face, qui les résume"))
            b.setEnabled(bool(sources or gp) and bool(self.params.get("clef_gemini")))
            b.clicked.connect(self.gros_plan_dessine)
            g.addWidget(b, 1, 1)
            if e["genre"] in ("personnage", "musicien", "objet"):
                b = QPushButton(_("Trois angles (Gemini, {p})…", p="0,08 $"))
                b.setToolTip(_("Gemini dessine le trois quarts et le profil à partir du premier gros plan : même visage, même "
                               "coiffure, même maquillage, mêmes bijoux ; seul l'angle change"))
                b.setEnabled(bool(gp) and bool(self.params.get("clef_gemini")))
                b.clicked.connect(self.gros_plans_angles)
                g.addWidget(b, 2, 0)
        self.v_detail.addLayout(g)

    def _ligne_harmoniser(self, e):
        """1.4.224 (Philippe, 28/12 : « quelque chose d'efficace réunissant tout et suivant où on en est ») : les étapes, et la suivante."""
        from . import harmoniser as H
        if e["genre"] not in H.GENRES:
            return
        ou, f = H.etat(e), e.get("fichiers") or {}
        if ou == "inutile":
            return
        oui = lambda x: "✓" if x else "○"      # noqa: E731
        fiche = f.get("planche") or f.get("image_tenue")
        lb = QLabel(_("{a} Photos  ›  {b} Fiche  ›  {c} Vues pour la vidéo", a=oui(H.sources(e)), b=oui(fiche), c=oui(ou == "faite")))
        lb.setStyleSheet("font-weight:600")
        lb.setWordWrap(True)
        self.v_detail.addWidget(lb)
        dit = QLabel({"faite": _("Ces trois vues partent à la place de vos autres gros plans, qui restent ici."),
                      "ancienne": _("⚠ Les trois vues vertes « vidéo » montrent encore la fiche ou la tenue d'avant : « Harmoniser pour la vidéo… » les refait "
                                    "(0,12 $), « Reprendre mes gros plans » s'en passe (gratuit)."),
                      "a_faire": _("Vos photos viennent de jours différents ? Harmonisez-les : même coiffure, même tenue, face, trois quarts, profil.")
                      if H.sorte(e["genre"]) == "personne" else _("Harmonisez vos images : mêmes couleurs, mêmes matières, mêmes détails.")}[ou])
        dit.setWordWrap(True)
        dit.setStyleSheet("color:#e0a030" if ou == "ancienne" else "color:#9aa0b4")
        self.v_detail.addWidget(dit)
        from .images_fiche import d_avant
        vieux = d_avant(e)
        if vieux:
            la = QLabel(_("⚠ {n} gros plan(s) datent d'avant cette fiche et partent encore à la vidéo : ils montrent peut-être l'ancien visage.",
                          n=len(vieux)))
            la.setWordWrap(True)
            la.setStyleSheet("color:#e0a030")
            self.v_detail.addWidget(la)
            hv = QHBoxLayout()
            for lib, oui in ((_("Les mettre de côté"), True), (_("Ils vont bien avec"), False)):
                bv = QPushButton(lib)
                bv.clicked.connect(lambda _c=False, o=oui: self.ecarter_d_avant(o))
                hv.addWidget(bv)
            hv.addStretch(1)
            self.v_detail.addLayout(hv)
        h = QHBoxLayout()
        b = QPushButton(_("Harmoniser pour la vidéo…") if ou != "faite" else _("Revoir les vues pour la vidéo…"))
        b.setToolTip(_("Vous choisissez l'image principale et l'ordre ; Gemini dessine trois vues, environ {p} $", p="0,12"))
        b.setStyleSheet("" if ou == "faite" else "font-weight:600")
        b.clicked.connect(self.harmoniser)
        h.addWidget(b)
        if ou != "a_faire":
            b = QPushButton(_("Reprendre mes gros plans"))
            b.setToolTip(_("Les trois vues vont à la corbeille de la bibliothèque ; vos gros plans repartent"))
            b.clicked.connect(self.sans_harmonie)
            h.addWidget(b)
        h.addStretch(1)
        self.v_detail.addLayout(h)

    def harmoniser(self):
        from .dialogues_harmoniser import DialogueHarmoniser
        self.enregistrer()                                 # l'accord, la tenue et la description à l'écran comptent
        if self.courante is None:
            return
        d = DialogueHarmoniser(self, self.params, self.courante)
        self._test_harmonie(d) if hasattr(self, "_test_harmonie") else d.exec()
        if d.entree:
            self.remplir(d.entree["id"])
            self.etat.setText(_("✓ Trois vues gardées : les vidéos les recevront avec sa fiche."))

    def sans_harmonie(self):
        from . import harmoniser as H
        e = H.retirer(self.params, self.courante)
        self.remplir(e["id"])

    def gros_plan_part(self, role, part):
        from . import images_fiche as IF
        e = IF.regler(self.params, self.courante, role, part)
        QTimer.singleShot(0, lambda: self.remplir(e["id"]))       # la case cochée disparaît avec la bande : après son clic
        self.etat.setText(_("✓ Ce gros plan part de nouveau.") if part else _("✓ Ce gros plan reste de côté."))

    def ecarter_d_avant(self, oui=True):
        """Les gros plans plus vieux que la fiche (faite avant la 1.4.231) : de côté, ou gardés exprès."""
        from . import images_fiche as IF
        e = self.courante
        vieux = IF.d_avant(e)
        cle = "de_cote" if oui else "gardes_expres"
        x = B.garder(self.params, e["genre"], e["nom"], e.get("description", ""), None,
                     {cle: list(dict.fromkeys(list((e.get("donnees") or {}).get(cle) or []) + vieux))}, e["id"])
        self.remplir(x["id"])

    def _garder_gros_plan(self, image, photo=False):
        """`photo` : elle vient d'un fichier ou d'un rush. Chez un personnage inventé, elle est gardée mais ne part pas d'elle-même."""
        e = self.courante
        if e is not None and image and os.path.exists(image):
            role = f"gros_plan{self._prochain_gros(e)}"
            invente = photo and (e.get("fichiers") or {}).get("planche") and e["genre"] in ("personnage", "musicien") and self._donnees().get("mode") == "invente"
            from .images_fiche import de_cote
            self.enregistrer({role: image}, {"de_cote": de_cote(e) + [role]} if invente else None)
            self.etat.setText(_("✓ Gros plan gardé, de côté : ce personnage est inventé, une photo ne part pas d'elle-même. Cochez « part » si "
                                "vous la voulez.") if invente else _("✓ Gros plan gardé : les IA le recevront en premier."))

    def _cadrer(self, image):
        """Le cadre tracé sur l'image devient un fichier (gratuit) ; "" si annulé."""
        import tempfile
        from . import assistant_creation as A
        from .cartes_assistant import encadrer
        e = self.courante
        boite = getattr(self, "_test_boite", None) or encadrer(self, image, _("Encadrez le gros plan de « {n} »", n=e["nom"]))
        if not boite:
            return ""
        return A.decouper(image, boite, os.path.join(tempfile.mkdtemp(), "gros_plan.png"), marge=0.04, detourer=False)

    def gros_plan_depuis(self, image):
        if self.courante is not None:
            self._garder_gros_plan(self._cadrer(image), image != (self.courante.get("fichiers") or {}).get("planche"))

    def gros_plan_fichier(self):
        from .widgets import ouvrir_fichiers
        if self.courante is None:
            return
        chemins = getattr(self, "_test_fichiers", None) or ouvrir_fichiers(self, _("Gros plan"), IMAGES, "image", self.params)
        for c in chemins or []:
            cadre = self._cadrer(c) if getattr(self, "_test_boite", None) is None and len(chemins) == 1 and \
                QMessageBox.question(self, _("Gros plan"), _("Encadrer le visage (ou le détail) sur cette photo ? « Non » : la "
                                                             "photo est gardée entière.")) == QMessageBox.Yes else c
            self._garder_gros_plan(cadre or "", True)

    def gros_plan_rush(self):
        from .cartes_assistant import image_ligne_rouge
        if self.courante is None:
            return
        image = image_ligne_rouge(self.ed)
        if not image:
            self.etat.setText(_("Placez la ligne rouge sur une image d'un rush ou d'une photo, puis recommencez."))
            return
        self._garder_gros_plan(self._cadrer(image), True)

    def _sources_gros_plan(self, e):
        """Les images qu'on peut réunir pour le vrai gros plan : gros plans déjà faits, fiche, photos."""
        f = e.get("fichiers") or {}
        from . import harmoniser as H, images_fiche as IF
        cote = IF.de_cote(e)
        gp = [(_("Gros plan {k}", k=k + 1), r, p) for k, (r, p) in enumerate(self._gros_plans(e))]
        out = [(n, p) for n, r, p in gp if r not in cote]
        if f.get("planche"):
            out.insert(0 if H.fiche_d_abord(e) else len(out), (_("La fiche"), f["planche"]))
        out += [(_("{n} (d'avant)", n=n), p) for n, r, p in gp if r in cote]
        out += [(_("Photo {k} : {n}", k=k + 1, n=os.path.basename(p)), p) for k, (_r, p) in enumerate(self._photos(e))]
        return out

    def _accord_ok(self, e):
        d = self._donnees()
        if e["genre"] in ("personnage", "musicien") and (d.get("mode") in ("reel", "inspire")) and self._photos(e) and not d.get("accord"):
            self.etat.setText(_("✕ Cochez d'abord l'accord de la personne des photos (ou que c'est vous)."))
            return False
        return True

    def gros_plan_dessine(self):
        """(Philippe, 02/12 : « on a différentes photos, et on génère le vrai gros plan ») : les images cochées sont réunies
        en un seul gros plan net, de face ; la première cochée donne la coiffure et le maquillage à garder."""
        e = copy.deepcopy(self.courante)
        if not self._accord_ok(e):
            return
        sources = self._sources_gros_plan(e)
        if hasattr(self, "_test_sources"):
            choix = self._test_sources
        else:
            choix = choisir_images(self, _("Le vrai gros plan de « {n} »", n=e["nom"]), sources, _(
                "Cochez les images à réunir (4 au plus). La PREMIERE cochée donne la coiffure, le maquillage et les bijoux à "
                "garder : mettez-la en haut avec les flèches. Gemini en tire un seul gros plan net, de face (votre clef, environ "
                "0,04 $)."), 4)
        if not choix:
            return
        quoi = "person" if e["genre"] in ("personnage", "musicien") else "object"
        consigne = consigne_gros_plan(e["genre"], self._anglais_pret(e) or e.get("description", "")) + (
            " The reference images show the same " + quoi + " in different photos (light, angle" +
            (", hair, make-up" if quoi == "person" else "") + " may differ): combine them into ONE faithful close-up. "
            + ("Hair style, hair colour, make-up and jewellery exactly as on the FIRST reference image." if quoi == "person" else
               "Colours, materials and markings exactly as on the FIRST reference image.") if len(choix) > 1 else "")
        self._dessiner([consigne], choix, _("Gros plan de « {n} »", n=e["nom"]))

    def gros_plans_angles(self):
        """Trois quarts et profil dessinés à partir du premier gros plan : même visage, même coiffure, même maquillage."""
        e = copy.deepcopy(self.courante)
        if not self._accord_ok(e):
            return
        from .images_fiche import d_avant, de_cote
        cote = set(de_cote(e)) | set(d_avant(e))               # 1.4.231 : partait du plus ancien, donc de l'ancien visage
        gp = [p for r, p in self._gros_plans(e) if r not in cote]
        if not gp:
            self.etat.setText(_("Faites d'abord un gros plan de face : les autres angles partent de lui."))
            return
        if getattr(self, "_test_oui", None) is None and QMessageBox.question(
                self, _("Trois angles"), _("Le trois quarts et le profil sont dessinés par Gemini à partir du premier gros "
                                          "plan (votre clef), environ 0,08 $ pour les deux. Continuer ?")) != QMessageBox.Yes:
            return
        f = e.get("fichiers") or {}
        refs = [gp[0]] + ([f["planche"]] if f.get("planche") else []) + gp[1:]
        objet = e["genre"] == "objet"
        consignes = [consigne_angle(a, objet) for a in ("three-quarter", "profile")]
        self._dessiner(consignes, refs[:4], _("Angles de « {n} »", n=e["nom"]))

    def _dessiner(self, consignes, refs, titre):
        """Chaque consigne donne un gros plan dessiné par Gemini d'après `refs` ; tous sont gardés à la fin."""
        if getattr(self, "_test_oui", None) is None and len(consignes) == 1 and QMessageBox.question(
                self, _("Dessiner le gros plan"), _("Le gros plan est dessiné par Gemini (votre clef), environ 0,04 $. Continuer ?")) != QMessageBox.Yes:
            return
        params = self.params

        def travail(t):
            import tempfile
            from . import ia
            out = []
            for k, c in enumerate(consignes):
                t.avancer(0.1 + 0.8 * k / len(consignes), _("dessin du gros plan"))
                png = ia.generer_image_refs(params, c, refs[:4], format_="1:1")
                sortie = os.path.join(tempfile.mkdtemp(), f"gros_plan_{k + 1}.png")
                with open(sortie, "wb") as f:
                    f.write(png)
                out.append(sortie)
            return out

        def fin(r):
            for x in r or []:
                try:
                    from .credit_ia import noter_depense
                    noter_depense("gemini", 0.04)
                except Exception:      # noqa: BLE001
                    pass
                self._garder_gros_plan(x)
        self._lancer(travail, titre, fin)

    def _bande_photos(self, e):
        photos = self._photos(e)
        self.v_detail.addWidget(QLabel(_("Photos ({n}) : plusieurs angles donnent un meilleur résultat", n=len(photos))))
        h = QHBoxLayout()
        choisie = (e.get("donnees") or {}).get("vignette")
        for role, p in photos[:8]:
            col = QVBoxLayout()
            im = QLabel()
            im.setPixmap(QPixmap(p).scaled(72, 72, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            im.setToolTip(os.path.basename(p) + "\n" + _("Clic : en faire la vignette de « {n} »", n=e.get("nom", "")))
            avec_image(im, p)
            im.setCursor(Qt.PointingHandCursor)
            if role == choisie:
                im.setStyleSheet("border: 3px solid #8b7cff;")
            im.mousePressEvent = lambda _ev, r=role: self.choisir_vignette(r)
            col.addWidget(im)
            bx = QToolButton()
            bx.setText("✕")
            bx.setToolTip(_("Retirer cette photo"))
            bx.clicked.connect(lambda _c=False, r=role: self.retirer_photo(r))
            col.addWidget(bx, 0, Qt.AlignHCenter)
            h.addLayout(col)
        h.addStretch(1)
        self.v_detail.addLayout(h)
        h = QHBoxLayout()                      # 1.1.9 : les boutons sur leur propre rangée (ils sortaient de la fenêtre)
        b = QPushButton(_("Ajouter des photos…"))
        b.clicked.connect(self.ajouter_photos)
        h.addWidget(b)
        if photos:
            bd = QPushButton(_("Décrire d'après les photos…"))
            bd.setToolTip(_("L'IA écrit la description de ce qu'on voit (allure, cheveux, âge apparent, tenue, style), sans jamais "
                            "dire qui c'est ; avec « Inventé », on crée alors quelqu'un de nouveau qui en garde l'esprit"))
            bd.clicked.connect(lambda: self.decrire_photos())
            h.addWidget(bd)
        fiche = (e.get("fichiers") or {}).get("planche")
        if fiche and os.path.exists(fiche) and e.get("genre") in ("personnage", "musicien"):
            # 1.4.51 (Philippe, 05/12 22h30, l'hôtesse : sa fiche la montre brune, sa description la dit blonde, et « Décrire
            # d'après les photos » décrit la photo d'origine) : la description peut suivre la fiche, c'est elle que voient
            # les moteurs
            bf = QPushButton(_("Décrire d'après la fiche…"))
            bf.setToolTip(_("L'IA écrit la description de ce que montre la fiche (cheveux, coiffure, tenue, accessoires), pour que "
                            "le texte et l'image disent la même chose ; vous relisez avant de garder"))
            bf.clicked.connect(lambda: self.decrire_photos(fiche=True))
            h.addWidget(bf)
        br = QPushButton(_("Image d'un rush…"))
        br.setToolTip(_("Placez la ligne rouge sur un rush (ou une photo du montage) où on le voit : PhilCut prend l'image, vous "
                        "l'encadrez. Recommencez avec d'autres rushes pour d'autres angles."))
        br.clicked.connect(self.photo_ligne_rouge)
        h.addWidget(br)
        self.v_detail.addLayout(en_grille(h, 2))

    def choisir_vignette(self, role):
        """1.1.7 : la photo cliquée devient la vignette de l'entrée (liste, choix depuis les autres fenêtres)."""
        e = self.courante
        if e is None:
            return
        d = dict(e.get("donnees") or {}, vignette=role)   # seulement la vignette : rien d'autre du formulaire n'est enregistré
        nom, desc = self.nom.text(), self.desc.texte()       # ce qui est tapé et pas encore enregistré reste à l'écran
        x = B.garder(self.params, e["genre"], e["nom"], e.get("description", ""), None, d, e["id"])
        self.remplir(x["id"])
        self.nom.setText(nom)
        self.desc.mettre(desc)
        self.etat.setText(_("✓ Vignette choisie."))

    PRIX_DECRIRE = 0.01

    def decrire_photos(self, fiche=False):
        """1.1.7 (Philippe, 21/11 22h36 : « une description en fonction des photos ; ça permet de créer du non réel sur du
        réel ») : l'IA décrit ce qu'elle voit, sans identifier personne ; la description se relit et se modifie."""
        from . import ia
        e = self.courante
        images = [p for _r, p in self._photos(e)][:4] if e else []
        if fiche and e:
            f = (e.get("fichiers") or {}).get("planche")
            from .images_fiche import de_cote
            images = [f] + [p for r, p in self._gros_plans(e) if r not in de_cote(e)][:2] if f and os.path.exists(f) else []
        if not images:
            return
        if getattr(self, "_test_oui", None) is None and QMessageBox.question(
                self, _("Décrire d'après les photos"), _("Les photos sont envoyées à votre IA (Claude ou Gemini, votre clef) pour "
                                                        "écrire la description : environ {p} $. Continuer ?",
                                                        p=f"{self.PRIX_DECRIRE:.2f}".replace(".", ","))) != QMessageBox.Yes:
            return
        genre, params = e["genre"], self.params
        consigne = CONSIGNE_DECRIRE.get(genre, CONSIGNE_DECRIRE["personnage"])
        texte = self.desc.texte()

        def travail(_t):
            from .assistant_creation import _jpeg
            octets = [_jpeg(p) for p in images]           # l'IA reçoit des octets (JPEG réduit), jamais des chemins
            return ia.demander(params, consigne, _("Décrivez ce que montrent ces photos."), images=octets, max_jetons=600).strip()

        def fin(r):
            if not r:
                return
            choisi = choisir_proposition(self, texte, r, _("D'après les photos")) if texte.strip() else r
            if choisi is not None:
                self.desc.mettre(choisi)
                self.etat.setText(_("Description écrite d'après les photos : relisez-la. Pour quelqu'un de nouveau qui n'est pas la "
                                    "personne des photos, choisissez « Inventé » : les photos ne sont plus envoyées, seule cette "
                                    "description compte."))
        self._lancer(travail, _("L'IA décrit les photos"), fin)

    @staticmethod
    def _prochain(e):
        """Numéro libre pour une nouvelle photo (jamais une photo écrasée)."""
        import re as _re
        nums = [int(m.group(1)) for r in (e.get("_fichiers") or e.get("fichiers") or {}) for m in [_re.match(r"image(\d+)$", r)] if m]
        return max(nums, default=0) + 1

    def _mode_reel(self):
        """Des photos arrivent sur une entrée « Inventé » : elle devient « Réel » (on peut rechanger)."""
        cm = self.extra.get("mode")
        if cm is None or cm.currentData() != "invente":
            return
        e = self.courante or {}
        # 1.4.231 (Philippe, 30/12 : « une image de ressemblance, un prompt de personnage inventé, et il m'a refait la même chose ») : sur un
        # personnage inventé déjà dessiné, ajouter une photo le passait en « Réel » sans le dire, et toutes ses photos repartaient
        if e.get("genre") in ("personnage", "musicien") and (e.get("fichiers") or {}).get("planche"):
            QTimer.singleShot(0, lambda: self.etat.setText(_("✓ Photo gardée ici. Ce personnage reste « Inventé » : elle ne part à aucune IA. "
                                                            "Pour qu'elle serve : Création › « Inspiré de photos ».")))
            return
        cm.setCurrentIndex(max(0, cm.findData("reel")))

    def ajouter_photos(self):
        from .widgets import ouvrir_fichiers
        e = self.courante
        if e is None:
            return
        chemins = ouvrir_fichiers(self, _("Photos"), IMAGES, "image", self.params)
        if chemins:
            self._mode_reel()
            n = self._prochain(e)
            self.enregistrer({f"image{n + k}": c for k, c in enumerate(chemins)})

    def photo_ligne_rouge(self):
        """0.9.88 : une photo prise dans n'importe quel rush (ligne rouge) ; une personne ou un objet est encadré."""
        from . import assistant_creation as A
        from .cartes_assistant import encadrer, image_ligne_rouge
        e = self.courante
        if e is None:
            return
        image = image_ligne_rouge(self.ed)
        if not image:
            self.etat.setText(_("Placez la ligne rouge sur une image d'un rush ou d'une photo, puis recommencez."))
            return
        if e["genre"] in ("personnage", "musicien", "objet", "tenue"):
            boite = getattr(self, "_test_boite", None) or encadrer(self, image, _("Encadrez « {n} »", n=e["nom"]))
            if not boite:
                return
            import tempfile
            image = A.decouper(image, boite, os.path.join(tempfile.mkdtemp(), "rush.png"), detourer=False)
            if not image:
                return
            methode = getattr(self, "_test_isoler", None) or self.choisir_isolement(e, image)
            if not methode:
                return
            if methode == "local":
                A.detourer_decoupe(image)
            elif methode == "gemini":
                quoi = {"objet": "object", "tenue": "outfit"}.get(e["genre"], "person")
                cle = f"image{self._prochain(e)}"

                def fin(chemin):
                    self._mode_reel()
                    self.enregistrer({cle: chemin})
                self._lancer(lambda t: A.isoler_gemini(image, quoi, self.params), _("Gemini isole « {n} »", n=e["nom"]), fin)
                return
        if image:
            self._mode_reel()
            self.enregistrer({f"image{self._prochain(e)}": image})

    def choisir_isolement(self, e, image):
        """0.9.96 : comment garder ce qui est encadré : le cadre tel quel, détouré sur ce poste (personnes, avec le modèle de
        détourage), ou isolé par Gemini sur fond blanc (le plus propre, environ 0,04 $). "" = annulé."""
        from PySide6.QtGui import QPixmap
        from . import assistant_creation as A
        m = QMessageBox(self)
        m.setWindowTitle(_("Garder ce qui est encadré"))
        m.setText(_("Comment garder « {n} » ?", n=e["nom"]))
        m.setInformativeText(_("Le plus propre : Gemini garde seulement le sujet du cadre, entier, sur fond blanc (les voisins et "
                               "le décor disparaissent), sans le changer. Le cadre tel quel convient aussi : les IA s'y "
                               "retrouvent si le sujet le remplit bien."))
        px = QPixmap(image)
        if not px.isNull():
            m.setIconPixmap(px.scaled(200, 200, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        boutons = {}
        if self.params.get("clef_gemini"):
            boutons["gemini"] = m.addButton(_("Isoler par Gemini (environ {p})", p="0,04 $"), QMessageBox.AcceptRole)
        if e["genre"] in ("personnage", "musicien") and A.detourage_local_possible():
            boutons["local"] = m.addButton(_("Détourer sur ce poste (gratuit)"), QMessageBox.AcceptRole)
        boutons["cadre"] = m.addButton(_("Garder le cadre tel quel"), QMessageBox.AcceptRole)
        annuler = m.addButton(_("Annuler"), QMessageBox.RejectRole)
        m.setDefaultButton(boutons.get("gemini") or boutons["cadre"])
        m.exec()
        clique = m.clickedButton()
        if clique is annuler:
            return ""
        return next((k for k, b in boutons.items() if b is clique), "")

    def retirer_photo(self, role):
        e = self.courante
        if e is None:
            return
        d = e["dossier"]
        ent = B.lire(self.params, e["genre"], e["id"]) or e
        f = dict(ent.get("_fichiers") or {})
        nom = f.pop(role, None)
        ent["_fichiers"] = f
        ent["donnees"] = B._sans_role(ent.get("donnees"), role)
        B._ecrire({k: v for k, v in ent.items() if k not in ("dossier", "fichiers")}, d)
        if nom and os.path.exists(os.path.join(d, nom)):
            os.replace(os.path.join(d, nom), os.path.join(d, "." + nom + ".retire"))
        self.remplir(e["id"])

    def depuis_catalogue(self):
        from .dialogues_catalogue_prompts import DialogueCatalogue
        d = DialogueCatalogue(self, self.params)
        d.exec()
        if d.ajoutees:
            self.filtre.setCurrentIndex(0)
            self.remplir(d.ajoutees[-1]["id"])

    def composer_tenue(self):
        """1.4.227 : la même fenêtre partout ; une tenue composée se rouvre avec ses choix, un texte écrit à la main n'est jamais perdu."""
        from .dialogues_tenue_composee import DialogueComposer
        e, texte = self.courante, self.desc.texte().strip()
        do = e.get("donnees") or {}
        a_elle = bool(do.get("composition")) and texte == (do.get("fr_origine") or "").strip()
        # 1.4.232 : une tenue toute faite, rangée ici sans être changée, se complète ; elle n'est pas à refaire
        prete = not a_elle and bool(do.get("en")) and bool(texte) and bool(self._anglais_pret(e))
        depart = {"id": "biblio:" + e["id"], "nom": self.nom.text(), "description": texte, "en": do.get("en"),
                  "image": (e.get("fichiers") or {}).get("image_tenue", "")} if prete else None
        from . import tenue_composee as TC
        d = DialogueComposer(self, do["composition"] if a_elle else TC.depuis(depart) if prete else None, True, texte)
        ok = self._test_composer(d) if hasattr(self, "_test_composer") else d.exec() == QDialog.Accepted
        if not ok or not d.resultat:
            return
        r = d.resultat
        fr, neuf = r["description"], {"en": r["en"], "fr_origine": r["description"], "composition": r["composition"], "empreinte": r["empreinte"]}
        if texte and not a_elle and texte != fr and not (r["composition"] or {}).get("base"):
            quoi = self._texte_ecrit(texte)
            if quoi == "annuler":
                return
            if quoi == "ajouter":                          # le texte dit plus que les listes : la composition ne suffit plus à le refaire
                fr = texte + " ; " + fr
                neuf = {"en": "", "fr_origine": "", "composition": None, "empreinte": ""}
        self.desc.mettre(fr)
        self.enregistrer({"image_tenue": r["image"]} if r["image"] else None, neuf)
        if not r["image"] and (e.get("fichiers") or {}).get("image_tenue"):
            self.etat.setText(_("✓ Tenue composée. Son image est celle d'avant : « Faire son image (Gemini)… » pour la refaire."))

    def _texte_ecrit(self, texte):
        if hasattr(self, "_test_texte"):
            return self._test_texte
        m = QMessageBox(self)
        m.setWindowTitle(_("Composer une tenue"))
        m.setText(_("Cette fiche a déjà une description :\n« {t} »", t=texte[:300]))
        remplacer = m.addButton(_("La remplacer"), QMessageBox.AcceptRole)
        ajouter = m.addButton(_("Ajouter à la suite"), QMessageBox.AcceptRole)
        m.addButton(_("Annuler"), QMessageBox.RejectRole)
        m.exec()
        return "remplacer" if m.clickedButton() is remplacer else "ajouter" if m.clickedButton() is ajouter else "annuler"

    def ajouter_tenue_prete(self, x):
        t = B.garder(self.params, "tenue", x["nom"], x["description"], None, {"famille": x["famille"], "en": x["en"]})
        self.filtre.setCurrentIndex(0)
        self.remplir(t["id"])
        self.etat.setText(_("✓ Tenue « {n} » ajoutée : modifiez-la si vous voulez, puis mettez-la à vos personnages.", n=x["nom"]))

    def effacer_mots(self):
        import shutil
        import tempfile
        from .mots_fiche import effacer
        p = self.courante["fichiers"]["planche"]
        d, nom = os.path.split(p)
        try:
            shutil.copyfile(p, os.path.join(d, "." + nom + ".avec_mots"))
            neuve = shutil.copyfile(p, os.path.join(tempfile.mkdtemp(prefix="philcut-fiche-"), nom))
            if effacer(neuve):
                self.enregistrer({"planche": neuve})
        except OSError as x:
            self.etat.setText("✕ " + texte_erreur(x))

    def faire_planche_lieu(self):
        from . import sequence_ia as Q
        e = copy.deepcopy(self.courante)
        if getattr(self, "_test_oui", None) is None and QMessageBox.question(
                self, _("Faire sa planche"), _("La planche est dessinée par Gemini (votre clef), environ 0,04 $. Continuer ?")) != QMessageBox.Yes:
            return
        li = {"nom": self.nom.text(), "description": self.desc.texte(), "en": self._anglais_pret(e), "images": [p for _r, p in self._photos(e)],
              "mode": self.extra["mode"].currentData() if "mode" in self.extra else ""}
        seq, params = Q.nouvelle(), self.params

        def travail(t):
            t.avancer(0.1, _("dessin du lieu"))
            return Q.planche_lieu(seq, li, params)
        self._lancer(travail, _("Planche de « {n} »", n=li["nom"]), lambda r: r and self.enregistrer({"planche": r}))

    def faire_image_tenue(self):
        from . import ia, sequence_ia as Q
        e = self.courante
        if getattr(self, "_test_oui", None) is None and QMessageBox.question(
                self, _("Faire son image"), _("L'image est dessinée par Gemini (votre clef), environ 0,04 $. Continuer ?")) != QMessageBox.Yes:
            return
        do = e.get("donnees") or {}
        if do.get("composition") and self.desc.texte().strip() == (do.get("fr_origine") or "").strip():      # 1.4.227 : avec mes pièces en photo
            from . import tenue_composee as TC
            params, compo = self.params, do["composition"]
            self._lancer(lambda t: TC.dessiner(params, TC.traduire(compo)), _("Image de « {n} »", n=self.nom.text()),
                         lambda r: r and self.enregistrer({"image_tenue": r}, {"empreinte": TC.empreinte(r)}))
            return
        from .tenue_composee import SI_BIJOUX
        texte = self._anglais_pret(e) or Q._anglais(self.desc.texte(), True)
        params, dossier = self.params, e["dossier"]

        def travail(t):
            t.avancer(0.1, _("dessin de la tenue"))
            png = ia.generer_image(params, "Fashion reference image of ONE outfit, on an invisible mannequin, plain light grey "
                                           "background, front view, even studio light, photorealistic, no person, no face, no text, no "
                                           "logo: " + texte + SI_BIJOUX)
            sortie = os.path.join(dossier, "_tenue_tmp.png")
            with open(sortie, "wb") as f:
                f.write(png)
            return sortie
        self._lancer(travail, _("Image de « {n} »", n=self.nom.text()), lambda r: r and self.enregistrer({"image_tenue": r}))

    def _anglais_pret(self, e):
        """Les mots anglais du catalogue, tant que la description n'a pas été changée."""
        d = e.get("donnees") or {}
        return d.get("en", "") if d.get("en") and self.desc.texte().strip() == (d.get("fr_origine") or e.get("description", "")).strip() \
            else ""

    def ajouter_fichier(self):
        from .widgets import ouvrir_fichiers
        e = self.courante
        if e is None:
            return
        if e["genre"] == "voix":                       # 1.4.202 : plusieurs morceaux d'un coup, pour l'entraînement
            chs = ouvrir_fichiers(self, _("Morceaux ou paroles où cette personne est seule à chanter ou à parler"), SONS, "musique",
                                  self.params)
            if chs:
                self.ajouter_sons(chs)
            return
        if e["genre"] == "style_musical":
            return self.ajouter_morceaux_style()
        son = e["genre"] == "musique"
        chs = ouvrir_fichiers(self, _("Fichiers"), SONS if son else IMAGES, "musique" if son else "image", self.params)
        if chs:
            self.ajouter_fichiers(chs, "morceau" if son else "image")

    def ajouter_fichiers(self, chemins, prefixe):
        """1.4.204 (Philippe, 25/12 22h23 : « reprends dans la bibliothèque toutes ces erreurs ») : le seul chemin d'ajout ; chaque
        fichier reçoit un nom libre et garde son nom d'origine. Avant, un numéro déduit du nombre de fichiers écrasait le dernier
        après un retrait, et chaque morceau trouvé en ligne écrasait le précédent."""
        e = self.courante
        neufs = roles_libres(e, prefixe, chemins)
        noms = dict((e.get("donnees") or {}).get("noms_sons") or {}, **{r: os.path.basename(c) for r, c in neufs.items()})
        self.enregistrer(neufs, {"noms_sons": noms})
        self.etat.setText(_("✓ {n} fichier(s) ajouté(s) à « {f} ».", n=len(neufs), f=e["nom"]))
        return neufs

    def ajouter_sons(self, chemins):
        """Les sons ajoutés à la fiche voix, chacun sous un nom libre (aucun ne remplace un autre)."""
        e = self.courante
        neufs = roles_libres(e, "son", chemins)
        noms = dict((e.get("donnees") or {}).get("noms_sons") or {}, **{r: os.path.basename(c) for r, c in neufs.items()})
        self.enregistrer(neufs, {"noms_sons": noms, "vraie": True})
        e = self.courante or {}
        if (e.get("donnees") or {}).get("entrainee"):
            self.etat.setText(_("✓ {n} son(s) ajouté(s) : cliquez « Apprendre de nouveau… » pour qu'ils comptent.", n=len(neufs)))
        from . import creatif, fiche_voix, separation as SEP
        if not creatif.separation_manquante(self.params) and SEP.manquant(self.params) is None:
            fiche_voix.isoler_les_sons(self, list(neufs))     # Philippe, 25/12 21h59 : isolée dès l'ajout, comme depuis Internet
        elif not (e.get("donnees") or {}).get("entrainee") and not ((e.get("donnees") or {}).get("voix_decrite") or {}).get("fr"):
            self.decrire_auto(chemins[0])

    def decrire_auto(self, ch):
        """1.4.155 (Philippe, 16/12 23h20) : une voix sans description est décrite toute seule dès qu'un son arrive (sur ce
        poste, gratuit) : la voix est d'abord isolée de la musique si le séparateur est là, puis mesurée (hauteur, étendue,
        vibrato, timbre)."""
        from . import creatif, musique_ia as MI
        from .creations import dossier
        params = self.params
        separer = not creatif.separation_manquante(params)
        nom = os.path.splitext(os.path.basename(ch))[0][:50]

        def travail(t):
            voix = ch
            if separer:
                voix = creatif.extraire_voix(MI.extraire_passage(ch, 0.0, 60.0), os.path.join(dossier(), nom + "_voix.wav"),
                                             params, lambda f, x="": t.avancer(0.8 * f, x), t.arret_demande)
            r = MI.decrire_voix(voix, lambda f, x="": t.avancer(0.8 + 0.2 * f, x), t.arret_demande)
            return {"voix_decrite": {k: r[k] for k in ("en", "fr") if k in r}}

        def fin(r):
            fr = r["voix_decrite"].get("fr")
            if fr and not self.desc.texte().strip():
                self.desc.mettre(fr)
            self.enregistrer(None, r)
            self.etat.setText(_("✓ Voix décrite d'après « {f} » : {d}", f=os.path.basename(ch), d=fr or "?"))
        self._lancer(travail, _("Description de la voix (sur ce poste)"), fin)

    # ------------------------------------------------------------------ travaux (suivis, non bloquants)
    def _pour(self, e, fin, r):
        """1.4.231 (Philippe, 30/12 : « la fiche de Gemini s'est mise dans une autre fiche ») : le résultat va à la fiche qui l'a demandé,
        même si une autre est ouverte entre-temps ; celle-ci n'est pas touchée, ni ce qu'on est en train d'y écrire."""
        ici = self.courante
        if e is None or (ici is not None and ici["id"] == e["id"]):
            return fin(r)
        frais = B.lire(self.params, e["genre"], e["id"])
        if frais is None:
            self.etat.setText(_("« {n} » n'est plus dans la bibliothèque : le résultat n'a pas été rangé.", n=e["nom"]))
            return None
        desc = self.desc if hasattr(self, "desc") else None
        self.courante = self._ailleurs = frais
        self.desc = _DescAilleurs(self, frais)
        try:
            return fin(r)
        finally:
            fait, self._ailleurs = self._ailleurs, None
            if self.courante is not None and self.courante["id"] == e["id"] and isinstance(self.desc, _DescAilleurs):
                self.courante, self.desc = ici, desc
                for k, x in enumerate(self.entrees):
                    if x["id"] == e["id"]:
                        self.entrees[k] = fait
                        icone = icone_entree(fait)
                        if icone and self.liste.item(k) is not None:
                            self.liste.item(k).setIcon(icone)

    def _lancer(self, travail, texte, fin, echec=None):
        pour = self.courante
        t = Tache(travail, _("Ma bibliothèque de créations"))
        self.tache = t
        self._taches = [x for x in getattr(self, "_taches", []) if x.isRunning()] + [t]      # un calcul peut en suivre un autre
        suivre_en_fond(self, t, texte)
        self.etat.setText(texte + "…")
        self.b_reduire.show()
        t.progression.connect(lambda f, tx="": self.etat.setText(f"{texte} : {tx or ''} {int(f * 100)} %"), Qt.QueuedConnection)

        def fini(r, err):
            try:
                self.b_reduire.hide()
                if err:
                    if echec:
                        echec()
                    self.etat.setText("✕ " + texte_erreur(err)[:300])
                    return
                self._pour(pour, fin, r)
            except RuntimeError:
                pass
        t.fini.connect(fini, Qt.QueuedConnection)
        t.start()

    def _en_calcul(self):
        return self.tache is not None and self.tache.isRunning()

    def _ameliorer(self, champ):
        from . import assistant_idee as I
        texte, quoi = champ.texte(), champ.quoi
        if not texte.strip():                  # 1.1.7 : dit tout de suite, sans lancer de calcul (ni écrire au journal)
            self.etat.setText(_("Ecrivez d'abord quelques mots, ou « Décrire d'après les photos… »."))
            return
        niveau = self.params.get("musique_ia_ecrire") or "claude"

        def fin(r):
            choisi = choisir_proposition(self, texte, r[0], r[1])
            if choisi is not None:
                champ.mettre(choisi)
        self._lancer(lambda _t: I.ameliorer_texte(self.params, texte, quoi, "", niveau), _("L'IA améliore le texte"), fin)

    def faire_fiche(self):
        from . import sequence_ia as Q
        from .tenues import marque
        e = copy.deepcopy(self.courante)
        # 1.4.231 : la photo choisie comme vignette part la première
        images = [p for r, p in sorted(self._photos(e), key=lambda x: x[0] != (e.get("donnees") or {}).get("vignette"))]
        visage = self._quel_visage(e, len(images))
        if visage is None:
            return
        p = Q.personnage(self.nom.text(), self.desc.texte(), (e.get("donnees") or {}).get("style", ""))
        p["genre"] = "objet" if e["genre"] == "objet" else "personne"
        p["images"] = images
        p["en"] = self._anglais_pret(e)
        d = self._donnees()
        p["mode"] = d.get("mode") or ""
        if d.get("tenue"):
            p["tenue"] = d["tenue"]
        ancienne = (e.get("fichiers") or {}).get("planche") or ""
        if visage == "meme" and ancienne:
            import shutil
            import tempfile
            p["visage_de"] = shutil.copy2(ancienne, os.path.join(tempfile.mkdtemp(prefix="philcut-fiche-"), "actuelle" + os.path.splitext(ancienne)[1]))
        if p["mode"] in ("reel", "inspire") and images and e["genre"] != "objet" and not d.get("accord"):
            self.etat.setText(_("✕ Cochez d'abord l'accord de la personne des photos (ou que c'est vous)."))
            return
        seq = Q.nouvelle()
        params = self.params
        def travail(t):
            t.avancer(0.1, _("dessin de la fiche"))
            r = Q.planche_personnage(seq, p, params)
            return p.get("planche") or (r if isinstance(r, str) else "")
        from . import images_fiche as IF
        neuf = e["genre"] in IF.GENS and p["mode"] in IF.NEUFS and visage != "meme" and (p["mode"] == "invente" or bool(ancienne))

        def fin(r):
            if not r:
                return
            donnees = {"planche_tenue": marque(d.get("tenue"))}
            avant = [x for x in IF.tous_les_gros_plans(self.courante) if x not in IF.de_cote(self.courante)] if neuf else []
            if avant:
                donnees["de_cote"] = IF.de_cote(self.courante) + avant
            ailleurs = getattr(self, "_ailleurs", None) is not None
            self.enregistrer({"planche": r}, donnees)
            if avant and not ailleurs:
                self.etat.setText(_("✓ Fiche refaite. Ses {n} gros plan(s) d'avant sont de côté : rien n'est effacé.", n=len(avant)))
            if neuf and not ailleurs:
                self._proposer_vues()
        self._lancer(travail, _("Fiche de « {n} »", n=p["nom"]), fin)

    def _quel_visage(self, e, photos):
        """"neuf", "meme" (la fiche actuelle sert de modèle), ou None : annulé. Le prix est dit avant."""
        if hasattr(self, "_test_visage"):
            return self._test_visage
        if getattr(self, "_test_oui", None) is not None:
            return "neuf"
        mode = self._donnees().get("mode")
        titre, prix = _("Faire sa fiche"), _("La fiche est dessinée par Gemini (votre clef), environ 0,04 $.")
        if e["genre"] in ("personnage", "musicien") and mode == "invente" and (e.get("fichiers") or {}).get("planche"):
            m = QMessageBox(self)
            m.setWindowTitle(titre)
            m.setText(prix + "\n\n" + _("« Nouveau visage » : d'après la description seule, aucune photo ne part ; les gros plans d'avant sont mis de "
                                         "côté.\n« Même visage » : la fiche actuelle sert de modèle, pour changer la tenue ou un détail."))
            neuf = m.addButton(_("Nouveau visage"), QMessageBox.AcceptRole)
            meme = m.addButton(_("Même visage"), QMessageBox.AcceptRole)
            m.addButton(_("Annuler"), QMessageBox.RejectRole)
            m.exec()
            return "neuf" if m.clickedButton() is neuf else "meme" if m.clickedButton() is meme else None
        dit = ""
        if e["genre"] in ("personnage", "musicien") and photos:
            dit = "\n\n" + (_("Personnage inventé : ses {n} photo(s) ne partent pas, seule la description compte.", n=photos) if mode == "invente" else
                             _("Ses photos partent ({n}), celle que vous avez choisie comme vignette en premier.", n=photos))
        return "neuf" if QMessageBox.question(self, titre, prix + dit + "\n\n" + _("Continuer ?")) == QMessageBox.Yes else None

    def _proposer_vues(self):
        """1.4.231 (Philippe, 30/12 : « compliquée, l'histoire de modifier une fiche ») : la fiche refaite, ses gros plans suivent en un clic."""
        from . import harmoniser as H
        e = self.courante
        if e is None or not self.params.get("clef_gemini"):
            return
        if hasattr(self, "_test_vues"):
            oui = self._test_vues
        elif getattr(self, "_test_oui", None) is not None:
            return
        else:
            oui = QMessageBox.question(self, _("Ses gros plans"), _(
                "La fiche vous plaît ? PhilCut peut en tirer ses trois gros plans pour la vidéo (face, trois quarts, profil), d'après cette fiche "
                "seulement : environ {p} $. « Non » : vous les ferez plus tard avec « Harmoniser pour la vidéo… ».", p="0,12")) == QMessageBox.Yes
        if not oui:
            return
        params, e = self.params, copy.deepcopy(e)

        def fin(r):
            x = H.garder(params, B.lire(params, e["genre"], e["id"]) or e, r, ["planche"])
            if getattr(self, "_ailleurs", None) is None:
                self.remplir(x["id"])
            else:
                self._ailleurs = x
            self.etat.setText(_("✓ « {n} » : la fiche et ses trois gros plans vont ensemble, ce sont eux qui partent.", n=x["nom"]))
        QTimer.singleShot(0, lambda: self._lancer(
            lambda t: H.dessiner(params, e, [e["fichiers"]["planche"]], progression=t.avancer, arret=t.arret_demande),
            _("Gros plans de « {n} »", n=e["nom"]), fin))

    def variantes_voix(self, e):
        from .dialogues_mes_voix import DialogueMesVoix
        d = DialogueMesVoix(self, self.params)
        d.recherche.setText(e["nom"])
        for i in range(d.arbre.topLevelItemCount()):
            it = d.arbre.topLevelItem(i)
            x = it.data(0, Qt.UserRole) or (None, None, None)
            if x[0] == "mienne" and x[1]["id"] == e["id"]:
                d.arbre.setCurrentItem(it.child(0))
        if getattr(self, "_test_variantes", None):
            return self._test_variantes(d)
        d.b_ok.hide()
        d.exec()
        self.remplir() if hasattr(self, "remplir") else None
        return d

    SONS_EXT = (".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac", ".opus", ".mp4", ".mkv", ".webm", ".mov")
    NOMS_SONS = {"voix_seule": "La voix isolée (le timbre gardé)", "ecoute_origine": "La voix d'origine (le passage)",
                 "morceau": "Le morceau", "extrait": "L'extrait chanté (pré-écoute)"}

    def _sons(self, e):
        out = []
        for role, ch in sorted((e.get("fichiers") or {}).items()):
            if isinstance(ch, str) and ch.lower().endswith(self.SONS_EXT) and os.path.exists(ch):
                lib = ((e.get("donnees") or {}).get("noms_sons") or {}).get(role) or self.NOMS_SONS.get(
                    role.split("_")[0] if role.startswith("extrait") else role) or os.path.basename(ch)
                out.append((_(lib) + (f" ({os.path.basename(ch)})" if role.startswith("extrait_") else ""), ch))
        return out

    @staticmethod
    def _reference_voix(e):
        fi = e.get("fichiers") or {}
        ref = fi.get("voix_seule") or next((v for k, v in sorted(fi.items()) if k == "parole" or k.startswith("parole_")), None)
        if ref and os.path.exists(ref):
            return ref
        # 1.4.154 (Philippe, 16/12 : voix entraînée sur des fichiers ajoutés, sans « Garder son timbre ») : un son de la fiche
        from . import voix_entrainement as VE
        sons = [ch for _r, ch, _i in VE.extraits(e)]
        return next((c for c in sons if os.path.basename(c).startswith("ecoute_origine")), None) or (sons[0] if sons else None)

    PHRASE_ESSAI = "Bonjour, c'est ma voix dans PhilCut. Voici comment je sonne quand vous m'utilisez."

    def phrase_essai(self, e=None, texte=None):
        """1.4.154 (Philippe, 16/12 : « comment écouter cette voix entraînée et tester ce qui va être dit ») : la phrase de
        votre choix, dite avec cette voix comme PhilCut l'utilisera."""
        from PySide6.QtWidgets import QInputDialog
        if texte is None:
            texte, ok = QInputDialog.getMultiLineText(self, _("Dire une phrase avec cette voix"),
                                                      _("Ce que la voix doit dire (une ou deux phrases) :"),
                                                      getattr(self, "_derniere_phrase", "") or _(self.PHRASE_ESSAI))
            if not ok or not texte.strip():
                return None
        self._derniere_phrase = texte.strip()
        return self.essai_voix(e, texte.strip())

    def essai_voix(self, e=None, texte=None):
        """1.4.125 : quelques mots dits avec le timbre gardé de la fiche (sur ce poste, gratuit), puis écoutés.
        1.4.154 (Philippe, 16/12 : « on devrait avoir accès à ce qu'il fait et pouvoir arrêter ») : ce qui est dit, par quel
        moteur, le temps écoulé, si la voix entraînée sert ; « Arrêter » rend la main tout de suite."""
        import time
        from . import voix as VX, voix_entrainement as VE
        e = e or self.courante
        ref = self._reference_voix(e or {})
        if not ref or not os.path.exists(ref):
            self.etat.setText(_("Cette voix n'a pas encore de son : « + Ajouter des sons… » d'abord."))
            return None
        sortie = os.path.join(e["dossier"], "essai_voix.wav") if e.get("dossier") else os.path.join(B.dossier(self.params),
                                                                                                   "essai_voix.wav")
        params = self.params
        texte = texte or _(self.PHRASE_ESSAI)
        entrainee = bool(VE.modele(e))
        self._lacher_son()
        self._n_essai = getattr(self, "_n_essai", 0) + 1
        n = self._n_essai
        etat = {"x": _("chargement du modèle de voix (une minute la première fois)"), "p": 0, "t0": time.monotonic()}

        def travail(tache):
            nonlocal ref
            if e.get("genre") == "voix":             # 1.4.203 : la voix de référence est isolée des sons une fois, toute seule
                try:
                    etat["e"] = VE.assurer_reference(e, params, lambda f, x="": tache.avancer(
                        0.3 * f, x or _("voix isolée de la musique")), lambda: tache.arret)
                except Exception:      # noqa: BLE001 : séparateur absent ou son illisible : l'essai se fait avec le son tel quel
                    etat["e"] = e
                ref = self._reference_voix(etat["e"]) or ref
                if os.path.basename(ref).startswith("extrait"):      # 1.4.213 : voix inventée (Archangel) : son extrait a un piano derrière
                    try:
                        seule = VE.isoler_son(e, params, ref, lambda f, x="": tache.avancer(0.3 * f, x or _("voix isolée de la musique")),
                                              lambda: tache.arret)
                        court = os.path.join(os.path.dirname(seule), "reference_" + e["id"] + ".wav")
                        ref = court if VE.echantillon(seule, court) else ref
                    except InterruptedError:
                        raise
                    except Exception:      # noqa: BLE001 : séparateur absent : l'extrait tel quel
                        pass
            VX.lire_ma_voix(texte, sortie, params, ref, progression=tache.avancer, arret=lambda: tache.arret, convertir=False,
                            manques=etat.setdefault("manques", []))
            from . import voix_clone as VC
            if not tache.arret and VC.muet(sortie):
                raise ValueError(_("la voix dite est restée muette. Son extrait est chanté : ajoutez quelques secondes où elle parle."))
            fait = False
            if entrainee and not tache.arret:
                tache.avancer(0.96, _("passage par la voix entraînée"))
                fait = VX.passer_par_voix_entrainee(sortie, params, ref, None, lambda: tache.arret)
            return sortie, fait
        t = Tache(travail, _("Essai de la voix"))
        self._tache_essai = t
        nom = e.get("nom", "")

        def afficher():
            if n != getattr(self, "_n_essai", 0):
                return
            self.etat.setText(_("Essai de « {n} » ({s} s) : {x} — {p} %", n=nom, s=int(time.monotonic() - etat["t0"]),
                                x=etat["x"], p=etat["p"]))
        from PySide6.QtCore import QTimer
        self._minuteur_essai = QTimer(self)
        self._minuteur_essai.timeout.connect(afficher)
        self._minuteur_essai.start(1000)
        self.detail_essai = _("Phrase dite : « {t} » — sur ce poste, timbre de « {f} »{v}.", t=texte[:160],
                              f=os.path.basename(ref), v=_(", puis la voix entraînée") if entrainee else "")
        self._montrer_detail(self.detail_essai)

        def progres(fr, x):
            etat["p"], etat["x"] = int(fr * 100), (x or etat["x"])
            afficher()
        t.progression.connect(progres, Qt.QueuedConnection)
        self.b_arreter.show()
        afficher()

        def fini(r, err):
            if n != getattr(self, "_n_essai", 0):            # arrêté entre-temps
                return
            self._minuteur_essai.stop()
            try:
                if err or not r:
                    self.b_arreter.hide()
                    self.etat.setText(_("✕ Essai impossible : {e}", e=texte_erreur(err)[:250] if err else "?"))
                    return
                chemin, fait = r
                if etat.get("e") and self.courante and self.courante.get("id") == etat["e"].get("id"):
                    self.courante = etat["e"]
                self.ecouter(chemin)
                if entrainee and not fait:
                    self.etat.setText(_("▶ « {n} » : timbre de l'extrait seulement — la voix entraînée n'a pas servi (le moteur "
                                        "« voix chantée » de ce poste manque : Aide › Mises à jour des IA).", n=nom))
                else:
                    self.etat.setText(_("▶ La voix de « {n} », telle que PhilCut l'utilise{v} ({s} s).", n=nom,
                                        v=_(" (voix entraînée)") if fait else "", s=int(time.monotonic() - etat["t0"])))
                if etat.get("manques"):              # 1.4.216 : redit deux fois, toujours pas entendu : on le montre
                    self.etat.setText(self.etat.text() + " " + _("⚠ Il manque encore : « {t} ». Ecrivez ce bout autrement, ou coupez la phrase par "
                                                                "un point.", t=" … ".join(etat["manques"])[:160]))
            except RuntimeError:
                pass
        t.fini.connect(fini, Qt.QueuedConnection)
        t.start()
        return t

    def _montrer_detail(self, texte):
        lb = getattr(self, "lb_detail_essai", None)
        if lb is not None:
            try:
                lb.setText(texte)
                lb.show()
            except RuntimeError:
                pass

    def ecouter(self, ch):
        from PySide6.QtCore import QUrl
        from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
        if getattr(self, "_lecteur", None) is None:
            self._lecteur = QMediaPlayer(self)
            self._sortie_son = QAudioOutput(self)
            self._lecteur.setAudioOutput(self._sortie_son)
            self._lecteur.playbackStateChanged.connect(          # 1.4.136 : « Arrêter » visible pendant l'écoute
                lambda st: self.b_arreter.setVisible(st == QMediaPlayer.PlayingState))
        self._lecteur.stop()
        self._lecteur.setSource(QUrl.fromLocalFile(ch))
        self._lecteur.play()
        self.b_arreter.show()
        self.etat.setText(_("▶ Lecture de « {f} ».", f=os.path.basename(ch)))

    def arreter_ecoute(self):
        t = getattr(self, "_tache_essai", None)
        if t is not None and t.isRunning():                  # un essai en cours de calcul : il s'arrête
            t.arret = True
        self._n_essai = getattr(self, "_n_essai", 0) + 1     # 1.4.154 : la main est rendue tout de suite, le résultat ignoré
        if getattr(self, "_minuteur_essai", None) is not None:
            self._minuteur_essai.stop()
        if getattr(self, "_lecteur", None) is not None:
            self._lecteur.stop()
        self.b_arreter.hide()
        self.etat.setText(_("■ Ecoute arrêtée."))

    def fiche_essai(self, e):
        """La fiche de la Fabrique musique pour l'essai : le modèle tel quel (30 s), ou le style seul (instrumental)."""
        from . import musique_ia as MI, styles_ia as SI
        d = e.get("donnees") or {}
        if e["genre"] == "modele_musique":
            f = dict(MI.fiche_vide(), **(d.get("fiche") or {"phrase": e.get("description") or ""}))
        else:
            insp = d.get("inspiration") or {}
            f = dict(MI.fiche_vide(), utiliser_ia=True, consigne_ia=SI.description_biblio(e), instrumental=True,
                     tempo=int(insp.get("bpm") or 0), tonalite=insp.get("tonalite") or "", mesure=insp.get("mesure") or "")
        f["duree"] = 30.0
        return f

    def essai_musique(self, e=None):
        """1.4.136 : un court essai joué dans ce style ou ce modèle, sur ce poste ; gardé (et réécouté) tant que la fiche ne
        change pas."""
        import hashlib
        import json as _json
        from . import musique_ia as MI
        e = e or self.courante
        if e is None:
            return None
        f = self.fiche_essai(e)
        marque = hashlib.sha1(_json.dumps(f, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:10]
        dossier = e.get("dossier") or B.dossier(self.params)
        sortie = os.path.join(dossier, f"essai_musique_{marque}.mp3")
        if os.path.exists(sortie):
            self.ecouter(sortie)
            return None
        params = self.params
        self._lacher_son()
        t = Tache(lambda tache: MI.creer(f, sortie, params, progression=tache.avancer, arret=lambda: tache.arret)[0],
                  _("Essai de musique"))
        self._tache_essai = t
        self.etat.setText(_("L'IA musique de ce poste joue un essai de « {n} » (une à quelques minutes)…", n=e.get("nom", "")))
        self.b_arreter.show()
        t.progression.connect(lambda fr, x: self.etat.setText(_("Essai de « {n} » : {p} %", n=e.get("nom", ""), p=int(fr * 100))),
                              Qt.QueuedConnection)

        def fini(r, err):
            try:
                if err or not r:
                    self.b_arreter.hide()
                    self.etat.setText(_("✕ Essai impossible : {e}", e=texte_erreur(err)[:250] if err else "?"))
                    return
                if r != sortie and os.path.exists(r):
                    os.replace(r, sortie)
                self.ecouter(sortie)
                self.etat.setText(_("▶ Essai de « {n} » (30 s). « Arrêter » pour couper.", n=e.get("nom", "")))
            except RuntimeError:
                pass
        t.fini.connect(fini, Qt.QueuedConnection)
        t.start()
        return t

    def chercher_en_ligne(self, quoi):
        """1.4.9 (Philippe, 29/11) : la même recherche en ligne que pour créer une musique (ou les extraits vidéo libres et
        YouTube pour un style visuel) ; le fichier téléchargé est ensuite écouté ou regardé sur ce poste."""
        if quoi in ("style_visuel", "images"):
            from .dialogues_tampons import DialogueTampons
            d = DialogueTampons(self.ed, 2)
            d.utiliser = self.style_visuel_depuis if quoi == "style_visuel" else self.images_d_un_extrait
            d.setWindowTitle(_("Chercher en ligne : un extrait dont décrire le style") if quoi == "style_visuel" else
                             _("Chercher en ligne : un extrait dont garder des images"))
            d.show()
            d.raise_()
            return
        from .dialogues_musique_ia import DialogueMusiqueEnLigne
        if quoi == "timbre" and not self.extra["accord"].isChecked():
            self.etat.setText(_("Cochez d'abord l'accord de la personne (ou c'est vous)."))
            return
        if quoi == "musique":
            utiliser, lib = lambda ch: self.ajouter_fichiers([ch], "morceau"), _("Garder ce morceau")
            aide_ = _("<b>Un morceau à garder dans votre bibliothèque</b> : cherchez, écoutez, téléchargez, puis « Garder ce "
                      "morceau ». Ne gardez que ce que vous avez le droit d'utiliser (rappel ci-dessous).")
        elif quoi == "style_musical":
            utiliser, lib = lambda ch: self.style_depuis_morceaux([ch]), _("Ajouter ce morceau au style")
            aide_ = _("<b>Un morceau dont décrire le style</b> : cherchez, écoutez, téléchargez, puis « Ajouter ce morceau au style ». Un "
                      "morceau protégé sert seulement de modèle de style : il est décrit, jamais copié.")
        else:
            timbre = quoi == "timbre"
            utiliser = (lambda ch: self.ajouter_sons([ch])) if timbre else (lambda ch: self.voix_depuis_morceau(False, ch))
            lib = _("Ajouter à ses sons") if timbre else _("Décrire cette voix")
            aide_ = _("<b>Voix de référence</b> : seulement <b>votre voix, ou celle d'une personne qui vous a donné son accord</b>. "
                      "Jamais un chanteur ou une personne connue : pour cela, sa manière de chanter est décrite (« à la manière "
                      "de »), le timbre n'est pas gardé.") if timbre else \
                _("<b>Une manière de chanter</b> : la voix est isolée et décrite sur ce poste ; le timbre n'est pas gardé.")
        DialogueMusiqueEnLigne(self, self.params, utiliser=utiliser, libelle_utiliser=lib, aide=aide_,
                               rester=quoi in ("timbre", "musique", "style_musical")).exec()

    def preparer_modele(self):
        e = self.courante
        if e is None or not hasattr(self.ed, "fabrique_musique"):
            return
        self.enregistrer()
        fiche = (e.get("donnees") or {}).get("fiche") or {"phrase": self.desc.texte()}
        d = self.ed.fabrique_musique(fiche=fiche)
        if d is not None:
            d.modele_biblio = e["id"]
            d.info.setText(_("Modèle « {n} » : réglez la fiche, puis « ☆ Garder cette fiche comme modèle » pour le mettre à "
                             "jour dans votre bibliothèque.", n=e["nom"]))
        self.etat.setText(_("La Fabrique musique est ouverte sur ce modèle."))

    def images_d_un_extrait(self, ch):
        """1.4.13 : trois images (début, milieu, fin) d'un extrait téléchargé, gardées dans la fiche (lieu ou image)."""
        from . import assistant_creation as A
        from .creations import dossier
        e = self.courante
        if e is None or not ch:
            return
        un = e["genre"] == "image"

        def travail(_t):
            ims = A.images_du_film(ch, dossier(), "extrait_" + str(abs(hash(ch)) % 10 ** 8))
            return ims[1:2] if un and len(ims) > 1 else ims

        def fin(ims):
            self.ajouter_fichiers(ims, "image")
        self._lancer(travail, _("Images tirées de l'extrait"), fin)

    def style_visuel_depuis(self, ch=None):
        from . import assistant_creation as A, ia
        from .widgets import ouvrir_fichier
        if not ch:
            ch = ouvrir_fichier(self, _("Image ou vidéo"), _("Images et vidéos") +
                                " (*.png *.jpg *.jpeg *.webp *.mp4 *.mov *.mkv *.webm *.avi)", "videos", self.params)
        if not ch or self.courante is None:
            return
        moteurs = ia.moteurs(self.params)
        niveau = "claude" if "claude" in moteurs else "gemini" if "gemini" in moteurs else "locale"
        if niveau != "locale" and getattr(self, "_test_oui", None) is None and QMessageBox.question(
                self, _("Style visuel"), _("Trois images de « {f} » sont envoyées à {m} pour décrire leur style (environ 0,01 $). "
                                          "Continuer ?", f=os.path.basename(ch), m=niveau.capitalize())) != QMessageBox.Yes:
            return
        params = self.params

        def fin(r):
            ancienne = self.desc.texte().strip()
            if r.get("description") and (not ancienne or getattr(self, "_test_oui", None) or QMessageBox.question(
                    self, _("Description"), _("Remplacer la description actuelle ?") + "\n\n" + r["description"]) == QMessageBox.Yes):
                self.desc.mettre(r["description"])
                self.enregistrer(None, {"style_decrit": r})
        self._lancer(lambda t: A.decrire_style_visuel(params, ch, niveau), _("Description du style visuel"), fin)

    def entrainer_voix(self):
        """1.4.146 : extraits démêlés sur ce poste (voix isolée, chant et parole triés), résumé et prix, puis Modal."""
        from . import calcul_modal as CM, creatif, voix_entrainement as VE
        e = self.courante
        if e is None or self._en_calcul():
            return
        if not self.extra["accord"].isChecked():
            self.etat.setText(_("Cochez d'abord l'accord de la personne (ou c'est vous) : sa voix sera apprise."))
            return
        if not VE.extraits(e):
            self.etat.setText(_("Cette fiche n'a aucun son : « + Ajouter des sons… » (chant ou parole de la personne)."))
            return
        if not CM.jeton(self.params.get("clef_modal", "")):
            self.etat.setText(_("Il faut un jeton Modal : Préférences › IA (Modal offre 30 $ de calcul par mois)."))
            return
        if any(not iso for _r, _c, iso in VE.extraits(e)):
            manque = creatif.separation_manquante(self.params)
            if manque:
                QMessageBox.information(self, _("Voix"), manque)
                return
        from .config import dossier_donnees
        dossier = os.path.join(dossier_donnees(), "entrainement_voix", e["id"])
        import shutil
        shutil.rmtree(dossier, ignore_errors=True)
        params = self.params

        def fini(prep):
            self.prep_voix = prep
            total = prep["parole"] + prep["chant"]
            if total < VE.MINI_TOTAL:
                self.etat.setText(_("✕ Pas assez de voix ({s} s, {m} s au moins) : ajoutez des extraits à la fiche.",
                                    s=int(total), m=int(VE.MINI_TOTAL)) + " " + VE.resume(prep))
                return
            prix = VE.prix(prep)
            if prep.get("deja_modal"):                    # 1.4.215 : ces mêmes sons sont déjà appris : rien à demander, rien à payer
                self.etat.setText(_("Cette voix est déjà apprise chez Modal : PhilCut ramène son fichier, sans rien repayer."))
            elif not getattr(self, "_test_oui", False) and QMessageBox.question(
                    self, _("Entraîner cette voix"),
                    VE.resume(prep) + "\n\n" + (VE.conseil(prep) + "\n\n" if VE.conseil(prep) else "") + _("Entraînement chez Modal : environ {p} $ (pris sur les 30 $ offerts chaque mois), "
                                                 "10 à 30 minutes ; la première fois, Modal prépare aussi la machine (environ "
                                                 "10 minutes de plus). Le modèle (environ 400 Mo) revient dans la fiche. "
                                                 "Continuer ?", p=f"{prix:.2f}")) != QMessageBox.Yes:
                self.etat.setText(VE.resume(prep))
                return
            self._lancer(lambda t: VE.entrainer(e, params, prep, lambda f, x="": t.avancer(f, x)),
                         _("Entraînement de « {n} » chez Modal", n=e["nom"]),
                         lambda x: (self.remplir(x["id"]), self.etat.setText(
                             _("✓ « {n} » : voix entraînée. Elle sert maintenant à « Puis rechantée avec », à la voix off, au doublage "
                               "et aux sous-titres lus.", n=x["nom"]))),
                         lambda: (self.courante or {}).get("id") == e["id"] and self.remplir(e["id"]))      # « Récupérer la voix » apparaît

        def preparer(t):
            prep = VE.preparer(e, params, dossier, progression=lambda f, x="": t.avancer(f, x), arret=lambda: t.arret)
            total = prep["parole"] + prep["chant"]
            if total >= VE.MINI_TOTAL and not t.arret:
                t.avancer(0.95, _("PhilCut regarde si cette voix est déjà apprise chez Modal…"))
                prep["deja_modal"] = bool(CM.deja_apprise(params, prep["extraits"], CM.pas_conseilles(total))[1])
            return prep
        self._lancer(preparer, _("Préparation des extraits de « {n} »", n=e["nom"]), fini)

    def recuperer_voix(self):
        """1.4.215 (Philippe, 27/12 : « le fichier n'est pas récupéré ») : le modèle déjà appris, ramené de Modal sans rien repayer."""
        from . import calcul_modal as CM, voix_entrainement as VE
        e = self.courante
        if e is None or self._en_calcul() or not VE.attend_modal(e):
            return
        if not CM.jeton(self.params.get("clef_modal", "")):
            self.etat.setText(_("Il faut un jeton Modal : Préférences › IA (Modal offre 30 $ de calcul par mois)."))
            return
        params = self.params
        self._lancer(lambda t: VE.recuperer(e, params, lambda f, x="": t.avancer(f, x), t.arret_demande),
                     _("Retour de la voix de « {n} »", n=e["nom"]),
                     lambda x: (self.remplir(x["id"]), self.etat.setText(_("✓ « {n} » : voix récupérée et vérifiée.", n=x["nom"]))))

    def voix_depuis_morceau(self, timbre, ch=None):
        from . import creatif
        from . import musique_ia as MI
        from .dialogues_musique_ia import choisir_passage
        from .widgets import ouvrir_fichier
        if timbre and not self.extra["accord"].isChecked():
            self.etat.setText(_("Cochez d'abord l'accord de la personne (ou c'est vous)."))
            return
        manque = creatif.separation_manquante(self.params)
        if manque:
            QMessageBox.information(self, _("Voix"), manque)
            return
        ch = ch or ouvrir_fichier(self, _("Morceau"), SONS, "musique", self.params)
        if not ch:
            return
        passage = choisir_passage(self, ch, _("Passage où la voix chante"), _("15 à 40 secondes où l'on entend bien la voix."))
        if not passage:
            return
        from .creations import dossier
        params, nom = self.params, os.path.splitext(os.path.basename(ch))[0][:50]

        def travail(t):
            p = MI.extraire_passage(ch, *passage)
            voix = creatif.extraire_voix(p, os.path.join(dossier(), nom + "_voix.wav"), params, lambda f, x="": t.avancer(0.8 * f, x), t.arret_demande)
            r = MI.decrire_voix(voix, lambda f, x="": t.avancer(0.8 + 0.2 * f, x), t.arret_demande)
            if timbre:                           # 1.4.11 (Philippe, 29/11 : sa voix d'homme rendue en voix de femme) : le
                MI.declarer(voix, voix_accord=True)          # timbre gardé sert vraiment de référence, et la voix est décrite
                return {"fichiers": {"voix_seule": voix},     # (homme, grave…) pour que le modèle parte du bon côté
                        "donnees": {"reel": True, "accord": True, "voix_decrite": {k: r[k] for k in ("en", "fr") if k in r}}}
            # 1.4.9 (Philippe, 29/11 : « on n'a pas la voix ») : le passage isolé reste pour l'écouter ici ; il ne sert jamais
            # de timbre (seule « voix_seule », avec accord, est une référence)
            return {"fichiers": {"ecoute_origine": voix}, "donnees": {"voix_decrite": {k: r[k] for k in ("en", "fr") if k in r}}}
        def fin(r):
            # 1.4.155 (Philippe, 16/12 23h20 : « oui, lancer automatiquement ») : la voix décrite remplit la Description
            fr = ((r.get("donnees") or {}).get("voix_decrite") or {}).get("fr")
            if fr and not self.desc.texte().strip():
                self.desc.mettre(fr)
            self.enregistrer(r.get("fichiers"), r.get("donnees"))
        self._lancer(travail, _("La voix est isolée sur ce poste"), fin)

    @staticmethod
    def _fichiers_non_ecoutes(e):
        vus = {m.get("chemin") for m in morceaux_du_style(e)}
        return [ch for r, ch in sorted((e.get("fichiers") or {}).items()) if r.startswith("son") and ch not in vus]

    def ajouter_morceaux_style(self):
        from .widgets import ouvrir_fichiers
        chs = ouvrir_fichiers(self, _("Morceaux du même style"), SONS, "musique", self.params)
        if len(chs or ()) == 1:
            self.style_depuis_morceau(chs[0])            # un seul : on peut n'en écouter qu'un passage
        elif chs:
            self.style_depuis_morceaux(chs)

    def style_depuis_morceaux(self, chs):
        """1.4.204 : plusieurs morceaux écoutés en entier, l'un après l'autre ; ceux ajoutés pendant l'écoute passent à la suite."""
        from . import musique_ia as MI
        e = self.courante
        if e is None or not chs:
            return
        if self._en_calcul():
            self._styles_en_attente = getattr(self, "_styles_en_attente", []) + [(e["id"], c) for c in chs]
            return
        params, avant, ident = self.params, morceaux_du_style(e), e["id"]

        def travail(t):
            ms, rates = list(avant), []
            for k, ch in enumerate(chs):
                try:
                    r = MI.analyser(ch, params, lambda f, tx="", k=k: t.avancer(0.85 * (k + f) / len(chs), tx), t.arret_demande)
                except InterruptedError:
                    raise
                except Exception:      # noqa: BLE001 : un fichier illisible n'empêche pas les autres
                    rates.append(os.path.basename(ch))
                    continue
                r["fichier"] = os.path.basename(ch)
                ms = [m for m in ms if m.get("chemin") != ch] + [MI._morceau_de(r, ch)]
            if len(rates) == len(chs):
                raise ValueError(_("✕ Illisible : {l}.", l=", ".join(rates)))
            return calculer_style(ms, params, t), rates

        def suite():
            attente, self._styles_en_attente = getattr(self, "_styles_en_attente", []), []
            restants = [c for i, c in attente if i == (self.courante or {}).get("id")]
            if restants:
                self.style_depuis_morceaux(restants)

        def fin(x):
            r, rates = x
            if (self.courante or {}).get("id") != ident:     # une autre fiche est ouverte : le résultat va quand même à la bonne
                B.garder(params, e["genre"], e["nom"], r["inspiration"].get("resume", "") or e.get("description", ""), None, r, ident)
                return
            if not self.desc.texte() or len(r["morceaux"]) > 1:
                self.desc.mettre(r["inspiration"].get("resume", ""))
            self.enregistrer(None, r)
            texte = _("✓ Style fait de {n} morceau(x).", n=len(r["morceaux"]))
            if r["inspiration"].get("ecart"):
                texte = "⚠ " + r["inspiration"]["ecart"]
            self.etat.setText(texte + (" " + _("✕ Illisible : {l}.", l=", ".join(rates)) if rates else ""))
            QTimer.singleShot(300, self, suite)
        self._lancer(travail, _("Ecoute du morceau sur ce poste"), fin)

    def style_depuis_morceau(self, ch=None):
        from . import musique_ia as MI
        from .dialogues_musique_ia import choisir_passage
        from .widgets import ouvrir_fichier
        ch = ch or ouvrir_fichier(self, _("Morceau"), SONS, "musique", self.params)
        if not ch:
            return
        passage = choisir_passage(self, ch, _("Passage à écouter"), _("Tout le morceau, ou le passage qui donne le style."))
        if not passage:
            return
        params = self.params

        avant = morceaux_du_style(self.courante) if self.courante else []

        def travail(t):
            r = MI.analyser(MI.extraire_passage(ch, *passage), params, lambda f, tx="": t.avancer(0.85 * f, tx), t.arret_demande)
            r["fichier"] = os.path.basename(ch)
            ms = [m for m in avant if m.get("chemin") != ch] + [MI._morceau_de(r, ch)]
            return calculer_style(ms, params, t)

        def fin(r):
            if not self.desc.texte() or len(r["morceaux"]) > 1:
                self.desc.mettre(r["inspiration"].get("resume", ""))
            self.enregistrer(None, r)
            if r["inspiration"].get("ecart"):
                self.etat.setText("⚠ " + r["inspiration"]["ecart"])
        self._lancer(travail, _("Ecoute du morceau sur ce poste"), fin)

    def retirer_morceau(self):
        lm = self.extra.get("morceaux")
        if lm is None or lm.currentRow() < 0:
            self.etat.setText(_("Choisissez d'abord le morceau dans la liste."))
            return
        ms = [lm.item(i).data(Qt.UserRole) for i in range(lm.count()) if i != lm.currentRow()]
        r = calculer_style(ms, None, None)               # sans IA : le calcul des points communs suffit pour retirer
        self.desc.mettre(r["inspiration"].get("resume", ""))
        self.extra.pop("caption_en", None)
        self.enregistrer(None, r)

    def done(self, r):
        if garder_calcul(self, self._en_calcul()):
            return
        super().done(r)


# ------------------------------------------------------------------ style fait de plusieurs morceaux (1.4.115)
def resume_modele(e):
    """1.4.136 (Philippe, 14/12 22h44 : « différence entre modèle et style musical ? ») : ce que garde un modèle de musique."""
    from . import musique_ia as MI
    f = dict(MI.fiche_vide(), **(((e.get("donnees") or {}).get("fiche")) or {}))
    morceaux = []
    if f.get("phrase"):
        morceaux.append(_("demande : {t}", t=f["phrase"][:120]))
    if f.get("tempo"):
        morceaux.append(_("tempo {b}", b=int(f["tempo"])))
    morceaux.append(_("chanté") if not f.get("instrumental") else _("instrumental"))
    if f.get("paroles"):
        morceaux.append(_("paroles écrites"))
    morceaux.append(_("durée {d} s", d=int(float(f.get("duree") or 0))))
    return _("Un modèle garde toute la fiche de la Fabrique musique (le style, mais aussi les paroles, la voix, la durée, "
             "l'inspiration) ; un style musical ne garde que le son. Ce modèle : {l}.", l=" ; ".join(morceaux))


def roles_libres(e, prefixe, chemins):
    """{rôle libre: chemin} pour ajouter des fichiers à une fiche sans jamais en remplacer un : son1, son2… ; le premier morceau d'une
    musique s'appelle « morceau » (c'est lui qui est posé dans un film)."""
    pris = set(e.get("_fichiers") or {}) | set(e.get("fichiers") or {})
    out, k = {}, 1
    for ch in chemins:
        role = prefixe if prefixe == "morceau" and "morceau" not in pris else ""
        while not role:
            role = f"{prefixe}{k}" if f"{prefixe}{k}" not in pris and not (prefixe == "morceau" and k == 1) else ""
            k += 1
        out[role] = ch
        pris.add(role)
    return out


def nom_du_fichier(e, role, ch):
    return ((e.get("donnees") or {}).get("noms_sons") or {}).get(role) or os.path.basename(ch)


def morceaux_du_style(e):
    """Les morceaux écoutés d'un style ; un style d'avant 1.4.115 (un seul morceau) en compte un."""
    d = (e or {}).get("donnees") or {}
    if d.get("morceaux"):
        return list(d["morceaux"])
    insp = d.get("inspiration") or {}
    if insp.get("caption_en") and insp.get("bpm"):
        m = {k: insp[k] for k in ("caption_en", "resume", "bpm", "tonalite", "mesure", "chemin") if insp.get(k)}
        m["fichier"] = insp.get("fichier") or os.path.basename(insp.get("chemin") or "") or e.get("nom", "")
        return [m]
    return []


def calculer_style(ms, params=None, tache=None):
    """Morceaux → {"morceaux", "inspiration"} : les points communs ; à partir de deux morceaux, l'IA de ce poste en rédige
    la description (si elle est installée ; sinon le calcul reste). Un seul morceau : son chemin, pour en rester proche."""
    from . import musique_ia as MI
    insp = MI.fusionner(ms)
    if len(ms) == 1 and ms[0].get("chemin"):
        insp["chemin"] = ms[0]["chemin"]
    if len(ms) > 1 and params is not None:
        if tache is not None:
            tache.avancer(0.9, _("L'IA de ce poste rédige le style d'après les points communs"))
        try:
            t = MI.rediger_style(insp, ms, params)
        except Exception:      # noqa: BLE001 : sans IA locale, les points communs calculés suffisent
            t = ""
        if t:
            insp["caption_calcul"], insp["caption_en"] = insp.get("caption_en", ""), t
    insp.pop("n", None)
    return {"morceaux": ms, "inspiration": insp}


# ------------------------------------------------------------------ pour les autres fenêtres (Séquence IA, clip, Fabrique musique)
# 1.4.154 : la pastille des entrées sans image (symbole, mot, couleur)
PASTILLES = {"voix": ("🎙", _("VOIX"), "#7b5cd6"), "style_musical": ("♫", _("STYLE"), "#2f8f7a"),
             "modele_musique": ("☰", _("MODELE"), "#c27a1e"), "musique": ("♪", _("MUSIQUE"), "#3a6fd1"),
             "style_visuel": ("◐", _("STYLE"), "#a0447c"), "style_intro": ("▶", _("INTRO"), "#5b6472"),
             "modele_animation": ("✦", _("ANIMATION"), "#5b6472")}


def texte_fidelite(e, reference=None):
    """1.4.154 (Philippe, 16/12 : « tout ce qui est presque identique à l'original en gras, tout ce qui sera inventé ou refait
    par l'IA signalé ») : pour chaque usage de la voix, ce qui reste fidèle (gras) et ce que l'IA invente (✦ orange)."""
    from . import voix_entrainement as VE
    d = e.get("donnees") or {}
    entrainee = bool(VE.modele(e))
    timbre = bool(reference and os.path.exists(reference)) and bool(d.get("accord"))
    inv = lambda t: f"<span style='color:#f0a040'><i>✦ {t}</i></span>"
    fid = lambda t: f"<b>{t}</b>"
    lignes = []
    if entrainee:
        parole = fid(_("presque identique à votre voix (voix entraînée)")) + " ; " + inv(_("intonation du texte créée par l'IA"))
        chant = fid(_("timbre presque identique (voix entraînée)")) + " ; " + inv(_("mélodie, interprétation et musique créées par "
                                                                                   "l'IA"))
    elif timbre:
        parole = _("timbre proche, repris de l'extrait") + " ; " + inv(_("accent, intonation et respiration recréés par l'IA"))
        chant = _("timbre proche (conversion d'après l'extrait)") + " ; " + inv(_("mélodie, interprétation et musique créées par "
                                                                                 "l'IA"))
    else:
        parole = inv(_("voix inventée par l'IA d'après la description"))
        chant = inv(_("voix chantée inventée par l'IA d'après la description"))
    lignes.append(_("Voix off, doublage, sous-titres lus, « Continuer avec ma voix » : {t}", t=parole))
    lignes.append(_("« Puis rechantée avec » (Fabrique musique) : {t}", t=chant))
    tete = _("Fidélité à l'original — <b>en gras</b> : presque identique ; {i}", i=inv(_("inventé ou refait par l'IA")))
    return tete + "<br>" + "<br>".join("• " + x for x in lignes)


def icone_entree(e, l=64, h=48):
    """La vignette de la liste ; 1.3.13 (Philippe, 27/11) : une croche ♪ en coin quand un son est déjà généré (une croche
    seule si l'entrée n'a pas d'image)."""
    from PySide6.QtGui import QColor, QFont, QPainter
    ap = B.apercu(e)
    px = QPixmap(l, h)
    px.fill(Qt.transparent)
    p = QPainter(px)
    if ap:
        im = QPixmap(ap).scaled(l, h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        p.drawPixmap((l - im.width()) // 2, (h - im.height()) // 2, im)
    son = B.son_genere(e)
    pastille = PASTILLES.get(e.get("genre"))
    if not ap and pastille:                  # 1.4.154 (Philippe, 16/12) : voix, style, modèle, musique se distinguent
        sym, lib, coul = pastille
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(QColor(coul))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(2, 2, l - 4, h - 4, 8, 8)
        f = QFont()
        f.setPixelSize(int(h * 0.42))
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#ffffff"))
        p.drawText(px.rect().adjusted(0, 2, 0, -int(h * 0.36)), Qt.AlignCenter, sym)
        f.setPixelSize(max(8, int(h * 0.2)))
        p.setFont(f)
        p.drawText(px.rect().adjusted(0, int(h * 0.56), 0, -2), Qt.AlignCenter, lib)
        if son:
            p.setPen(QColor("#ffe27a"))
            f.setPixelSize(int(h * 0.3))
            p.setFont(f)
            p.drawText(px.rect().adjusted(l - int(h * 0.42), 0, 0, -int(h * 0.55)), Qt.AlignCenter, "♪")
        p.end()
        return QIcon(px)
    if son:
        f = QFont()
        f.setPixelSize(h // 2 if ap else int(h * 0.8))
        f.setBold(True)
        p.setFont(f)
        if ap:
            p.setBrush(QColor(20, 20, 30, 200))
            p.setPen(Qt.NoPen)
            p.drawEllipse(l - h // 2 - 2, h - h // 2 - 2, h // 2, h // 2)
        p.setPen(QColor("#b9a7ff"))
        p.drawText(px.rect().adjusted(l - h // 2 - 2, h - h // 2 - 2, 0, 0) if ap else px.rect(), Qt.AlignCenter, "♪")
    p.end()
    return QIcon(px) if (ap or son) else None


def choisir_entree(parent, params, genres, titre=None, plusieurs=False, vide=None):
    """Petite fenêtre « Depuis ma bibliothèque » : la liste des entrées des genres voulus (vignette, nom, résumé) ; renvoie
    l'entrée choisie ou None. Essais : parent._test_biblio = nom de l'entrée à prendre."""
    entrees = B.lister(params, genres)
    essai = getattr(parent, "_test_biblio", None)
    if essai is not None:
        if plusieurs:                                # 1.3.11 : plusieurs à la fois (noms séparés par « | »)
            return [e for n in str(essai).split("|") for e in entrees if e["nom"] == n]
        return next((e for e in entrees if e["nom"] == essai), None)
    if not entrees:
        QMessageBox.information(parent, titre or _("Ma bibliothèque de créations"),
                                vide or _("Rien encore de ce genre dans votre bibliothèque : « ☆ Garder » sur une création, ou "
                                          "Fabrique IA › « Ma bibliothèque de créations… » › « Nouveau… »."))
        return [] if plusieurs else None
    d = QDialog(parent)
    d.setWindowTitle(titre or _("Depuis ma bibliothèque"))
    v = QVBoxLayout(d)
    lst = QListWidget()
    lst.setIconSize(QSize(64, 48))
    lst.setWordWrap(True)
    lst.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    for e in entrees:
        it = QListWidgetItem(f"{e['nom']}\n{B.resume(e)[:110]}")
        icone = icone_entree(e)
        if icone:
            it.setIcon(icone)
        avec_image(it, B.apercu(e))
        lst.addItem(it)
    lst.setCurrentRow(0)
    if plusieurs:                                    # 1.3.11 : Ctrl-clic ou Maj-clic pour en prendre plusieurs
        from PySide6.QtWidgets import QAbstractItemView
        lst.setSelectionMode(QAbstractItemView.ExtendedSelection)
        lb = QLabel(_("Ctrl-clic pour en prendre plusieurs."))
        lb.setWordWrap(True)
        v.addWidget(lb)
    else:
        lst.itemDoubleClicked.connect(lambda _i: d.accept())
    v.addWidget(lst, 1)
    h = QHBoxLayout()
    h.addStretch(1)
    for lib, fn in ((_("Annuler"), d.reject), (_("Prendre"), d.accept)):
        b = QPushButton(lib)
        b.clicked.connect(fn)
        h.addWidget(b)
    v.addLayout(h)
    d.resize(560, 420)
    if d.exec() != QDialog.Accepted or lst.currentRow() < 0:
        return [] if plusieurs else None
    if plusieurs:
        return [entrees[lst.row(it)] for it in sorted(lst.selectedItems(), key=lst.row)]
    return entrees[lst.currentRow()]


def garder_rapide(parent, params, genre, nom, description="", fichiers=None, donnees=None):
    """« ☆ Garder » depuis une autre fenêtre : le nom est demandé (proposé), puis l'entrée est rangée. Renvoie l'entrée ou None."""
    from PySide6.QtWidgets import QInputDialog
    essai = getattr(parent, "_test_precision", None)
    if essai is not None:
        choisi, ok = (essai or nom), True
    else:
        choisi, ok = QInputDialog.getText(parent, _("Garder dans ma bibliothèque"), _("Nom sous lequel le retrouver :"), QLineEdit.Normal, nom)
    if not ok or not (choisi or "").strip():
        return None
    return B.garder(params, genre, choisi.strip(), description, fichiers, donnees)
