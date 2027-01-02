"""La page de montage d'un projet : barre d'outils en flux (personnalisable), bibliotheque a gauche, apercu au
centre, volet a droite (Proposition de l'assistant, Proprietes), timeline en bas, encart de progression."""
import os, time

from PySide6.QtCore import Qt, QTimer, Signal, QMimeData, QSize, QByteArray
from PySide6.QtGui import QPixmap, QIcon, QDrag, QAction, QColor
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QSplitter, QListWidget, QListWidgetItem, QLabel, QPushButton, QToolButton,
                               QFrame, QProgressBar, QTabWidget, QScrollArea, QCheckBox, QComboBox, QLineEdit, QSpinBox, QMenu, QMessageBox,
                               QFileDialog, QSizePolicy, QFormLayout, QPlainTextEdit, QAbstractItemView, QInputDialog, QDialog, QGroupBox)

from . import moteur, outils as O, recettes, assistant as A, suivi, theme
from .apercu import Apercu
from .icones import icone
from .grand_apercu import avec_image
from .langue import _
from .projet import fin_clip, duree_clip
from .taches import Tache, importer_media
from .timeline import Timeline, MIME_MEDIA
from .widgets import FluxLayout, _SurveilleTaille
from .timeline import _tc
from .session import dossier_systeme
from .dialogues_video import DialogueTitre, DialogueEffets, DialogueGoodie, DialogueVitesse, DialogueFiche


class Encart(QFrame):
    """Encart non bloquant : une operation longue, sa progression, son resultat, un bouton d'action."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("encart")
        self.setStyleSheet("QFrame#encart{background:%s;border-top:1px solid %s}" % (theme.COULEURS["surface"], theme.COULEURS["bord"]))
        h = QHBoxLayout(self)
        h.setContentsMargins(10, 4, 10, 4)
        self.lbl = QLabel("")
        self.lbl.setMinimumWidth(240)
        h.addWidget(self.lbl, 1)
        self.barre = QProgressBar()
        self.barre.setMaximumWidth(260)
        self.barre.setRange(0, 1000)
        sp = self.barre.sizePolicy()                 # cachée, elle garde sa place : pas de remise en page (plantait en
        sp.setRetainSizeWhenHidden(True)             # concurrence avec le dessin des vignettes d'effets, 0.9.51)
        self.barre.setSizePolicy(sp)
        h.addWidget(self.barre)
        self.bouton = QPushButton("")
        self.bouton.hide()
        h.addWidget(self.bouton)
        self.b_stop = QPushButton(_("Arrêter"))
        h.addWidget(self.b_stop)
        self.hide()
        self.tache = None
        self._minuteur = QTimer(self)            # un seul minuteur : un ancien message ne cache plus le nouveau
        self._minuteur.setSingleShot(True)
        self._minuteur.timeout.connect(self.hide)

    def suivre(self, tache, texte, action=None, pendant=None):
        """action : (libelle, fonction) proposee a la fin ; pendant : (libelle, fonction) proposé pendant la tâche
        (ex. « Afficher » une fenêtre réduite). La tâche est aussi inscrite au Centre d'activité."""
        self._minuteur.stop()
        from . import activite
        activite.centre().suivre(tache, texte, ouvrir=action, pendant=pendant)
        if hasattr(tache, "lier"):
            tache.lier(self)                         # barre du bas détruite (onglet fermé) : la tâche s'arrête sans prévenir
        self.tache = tache
        self.lbl.setText(texte)
        self.barre.setValue(0)
        self.barre.show()
        self.bouton.hide()
        self.b_stop.show()
        try:
            self.b_stop.clicked.disconnect()
        except (RuntimeError, TypeError):
            pass
        self.b_stop.clicked.connect(tache.stopper)
        if pendant:
            self.bouton.setText(pendant[0])
            self.bouton.show()
            try:
                self.bouton.clicked.disconnect()
            except (RuntimeError, TypeError):
                pass
            self.bouton.clicked.connect(pendant[1])
        tache.progression.connect(lambda f, t: (self.barre.setValue(int(f * 1000)), self.lbl.setText(texte + (" — " + t if t else ""))))
        tache.fini.connect(lambda r, e: self._fin(texte, e, action))
        self.show()

    def _fin(self, texte, erreur, action):
        self.b_stop.hide()
        self.bouton.hide()
        if erreur:
            from .taches import texte_erreur
            self.lbl.setText(_("✕ {t} : {e}", t=texte, e=texte_erreur(erreur)[:180]))
            self.lbl.setToolTip(texte_erreur(erreur))
            self.barre.hide()
            self.bouton.setText(_("Fermer"))
            self.bouton.show()
            try:
                self.bouton.clicked.disconnect()
            except (RuntimeError, TypeError):
                pass
            self.bouton.clicked.connect(self.hide)
            return
        self.barre.setValue(1000)
        self.barre.hide()
        self.lbl.setText(_("✓ {t}", t=texte))
        if action:
            self.bouton.setText(action[0])
            self.bouton.show()
            try:
                self.bouton.clicked.disconnect()
            except (RuntimeError, TypeError):
                pass
            self.bouton.clicked.connect(lambda: (action[1](), self.hide()))
            self._minuteur.start(60000)
        else:
            self._minuteur.start(4000)

    def suivre_message(self, texte, action, duree=20000):
        """Message avec un bouton d'action (ex. « Voir l'aperçu rendu »)."""
        self.message(texte, duree)
        self.bouton.setText(action[0])
        self.bouton.show()
        try:
            self.bouton.clicked.disconnect()
        except (RuntimeError, TypeError):
            pass
        self.bouton.clicked.connect(lambda: (self.hide(), action[1]()))

    def message(self, texte, duree=5000):
        self.tache = None
        self.lbl.setText(texte)
        self.barre.hide()                        # un message n'a pas de progression (barre pleine vide : trompeuse)
        self.b_stop.hide()
        self.bouton.hide()
        self.show()
        self._minuteur.start(duree)


def MT_nom(t):
    from . import modeles_titres as MT
    return (MT.MODELES.get(t.get("modele")) or {}).get("nom", "")


def placer_sur_raccord(g, coupe, placement, duree_max=4.0):
    """1.4.58 : un Goodie posé sur un raccord : avant la coupe, centré sur elle ou après (sa durée, 4 s au plus)."""
    d = max(0.5, min(duree_max, float(g["fin"]) - float(g["debut"])))
    a = {"avant": coupe - d, "centre": coupe - d / 2, "apres": coupe}.get(placement, coupe - d / 2)
    a = max(0.0, a)
    g["debut"], g["fin"] = round(a, 3), round(a + d, 3)
    return g


class Bibliotheque(QListWidget):
    """Les medias du projet : vignette, nom, resume ; glisser vers la timeline ; double-clic = ajouter a la fin."""
    ajouter = Signal(str)
    fiche = Signal(str)
    retirer = Signal(str)
    fond = Signal(str)
    importer = Signal()
    recreer = Signal(str)                  # rouvrir l'Atelier IA avec la recette du fichier (0.9.19)
    copie = Signal(str)                    # enregistrer une copie du fichier ailleurs
    vers_biblio = Signal(str)              # 1.4.110 : garder ce média dans ma bibliothèque (animation / plan fini)
    depuis_biblio = Signal()               # 1.4.110 : reprendre une animation ou un plan fini de ma bibliothèque

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setViewMode(QListWidget.IconMode)
        self.setIconSize(QSize(112, 63))                 # plus compact : on voit plus de médias
        self.setStyleSheet("QListWidget{font-size:11px}")
        self.setResizeMode(QListWidget.Adjust)
        self.setMovement(QListWidget.Static)
        self.setSpacing(6)
        self.setWordWrap(True)
        self.setDragEnabled(True)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._menu)
        self.itemDoubleClicked.connect(lambda it: self.ajouter.emit(it.data(Qt.UserRole)) if it.data(Qt.UserRole) else None)
        self.projet = None

    analyser = Signal(object)              # liste d'ids à analyser avec l'IA locale (vide = tous)
    trier = Signal(object)                 # 0.9.49 : liste d'ids à trier (doublons, flou, tremblé, son ; vide = tous)
    etiquette = Signal(str, str)           # media_id, texte lu : poser une étiquette
    multicam = Signal(object)              # 1.4.2 : 2 à 4 rushes du même moment à caler en multicaméra

    def filtrer(self, texte):
        self._filtre = texte or ""
        if self.projet:
            self.remplir(self.projet)

    def remplir(self, projet):
        from . import analyse_locale as AL, dossiers_medias as DM
        self.projet = projet
        self.clear()
        self._entetes = []
        replies = getattr(self, "_replies", set())
        visibles = [m for m in projet.medias if not getattr(self, "_filtre", "") or AL.correspond(m, self._filtre)]
        for cle, nom_d, ms in DM.ranger(visibles):
            # 1.4.63 : un en-tête de dossier sur toute la largeur ; un clic le replie ou le déplie
            ent = QListWidgetItem(("▸ " if cle in replies else "▾ ") + f"{nom_d}  ({len(ms)})")
            ent.setData(Qt.UserRole, None)
            ent.setData(Qt.UserRole + 1, cle)
            ent.setFlags(Qt.ItemIsEnabled)
            f_ = ent.font()
            f_.setBold(True)
            ent.setFont(f_)
            ent.setForeground(QColor(theme.COULEURS["texte2"]))
            ent.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            ent.setSizeHint(QSize(max(200, self.viewport().width() - 16), 24))
            ent.setToolTip(_("Clic : replier ou déplier le dossier « {d} »", d=nom_d))
            self.addItem(ent)
            self._entetes.append(ent)
            if cle in replies:
                continue
            for m in ms:
                self._ajouter_item(m, AL)

    def nb_medias(self):
        """Le nombre de médias montrés (sans les en-têtes de dossiers)."""
        return sum(1 for i in range(self.count()) if self.item(i).data(Qt.UserRole))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        for ent in getattr(self, "_entetes", []):
            ent.setSizeHint(QSize(max(200, self.viewport().width() - 16), 24))

    def mousePressEvent(self, e):
        it = self.itemAt(e.position().toPoint())
        if it is not None and it.data(Qt.UserRole + 1) and e.button() == Qt.LeftButton:
            cle = it.data(Qt.UserRole + 1)
            r = set(getattr(self, "_replies", set()))
            r.symmetric_difference_update({cle})
            self._replies = r
            if self.projet:
                self.remplir(self.projet)
            return
        super().mousePressEvent(e)

    def _ajouter_item(self, m, AL):
        if True:
            a = m.get("ia_locale") or {}
            it = QListWidgetItem(m["nom"] + (f"\n{a['nom']}" if a.get("nom") else ""))
            it.setData(Qt.UserRole, m["id"])
            from . import tri_rushes as TR
            it.setIcon(QIcon(TR.dessiner(vignette_media(m), m)))
            if m.get("genre") == "image":
                avec_image(it, m.get("chemin"))                  # 1.4.195 : la photo en grand, après la bulle
            res = a.get("resume") or (m.get("analyse") or {}).get("resume") or moteur.resume_fiche(m.get("fiche"))
            if a.get("textes"):
                res += "\n" + _("Textes lus : {t}", t=", ".join(a["textes"]))
            if TR.texte(m):
                res += "\n" + _("A revoir :") + "\n" + TR.texte(m)
            if TR.mesures_lisibles(m):
                res += "\n" + _("Mesures : {m}", m=TR.mesures_lisibles(m))
            it.setToolTip(f"{m['chemin']}\n{res}" + ("" if os.path.exists(m["chemin"]) else "\n" + _("INTROUVABLE")))
            if not os.path.exists(m["chemin"]):
                it.setForeground(QColor("#ff5c5c"))
            self.addItem(it)

    def startDrag(self, actions):
        ids = [it.data(Qt.UserRole) for it in self.selectedItems() if it.data(Qt.UserRole)]
        if not ids:
            return
        md = QMimeData()
        md.setData(MIME_MEDIA, QByteArray(";".join(ids).encode("utf-8")))
        d = QDrag(self)
        d.setMimeData(md)
        d.exec(Qt.CopyAction)

    def _menu(self, pos):
        it = self.itemAt(pos)
        if it is not None and not it.data(Qt.UserRole):         # en-tête de dossier
            it = None
        m = QMenu(self)
        m.addAction(icone("importer"), _("Importer…"), self.importer.emit)
        m.addAction(icone("dossier"), _("Depuis ma bibliothèque (animation, plan fini)…"), self.depuis_biblio.emit)
        if it:
            ident = it.data(Qt.UserRole)
            m.addAction(icone("plus"), _("Ajouter à la fin de la timeline"), lambda: self.ajouter.emit(ident))
            m.addAction(icone("info"), _("Fiche vidéo"), lambda: self.fiche.emit(ident))
            m.addSeparator()
            ids = [x.data(Qt.UserRole) for x in self.selectedItems()] or [ident]
            m.addAction(icone("ia"), _("Analyser avec l'IA locale ({n})", n=len(ids)), lambda: self.analyser.emit(ids))
            med = self.projet.media(ident) if self.projet else None
            for t in ((med or {}).get("ia_locale") or {}).get("textes") or []:
                m.addAction(_("Etiquette « {t} » (texte lu)", t=t), lambda t=t: self.etiquette.emit(ident, t))
            if (med or {}).get("genre") == "image":
                m.addAction(_("Retirer le fond (copie PNG transparente)…"), lambda: self.fond.emit(ident))
            from .creations import lire as _recette
            if med and _recette(med.get("chemin") or ""):
                m.addAction(icone("ia"), _("Modifier la création IA (phrase, paroles, durée)…"), lambda: self.recreer.emit(ident))
            m.addAction(_("Enregistrer une copie sous…"), lambda: self.copie.emit(ident))
            if (med or {}).get("genre") == "video":
                m.addAction(_("☆ Garder dans ma bibliothèque (pour d'autres projets)…"), lambda: self.vers_biblio.emit(ident))
            m.addSeparator()
            m.addAction(icone("supprimer"), _("Retirer du projet"), lambda: self.retirer.emit(ident))
        m.addAction(icone("ia"), _("Analyser tous les rushes avec l'IA locale"), lambda: self.analyser.emit([]))
        sel = [x.data(Qt.UserRole) for x in self.selectedItems()]
        if len(sel) > 1:
            videos = [i for i in sel if (self.projet.media(i) or {}).get("genre") == "video"] if self.projet else []
            if 2 <= len(videos) <= 4:                    # 1.4.2
                m.addAction(icone("piste_video"), _("Synchroniser en multicaméra ({n} angles)…", n=len(videos)),
                            lambda: self.multicam.emit(videos))
            m.addAction(_("Trier ces {n} rushes (doublons, flou, tremblé, son, silences)", n=len(sel)), lambda: self.trier.emit(sel))
        m.addAction(_("Trier les rushes (doublons, flou, tremblé, son, silences)"), lambda: self.trier.emit([]))
        m.exec(self.mapToGlobal(pos))


_VIGNETTES = {}


def vignette_media(m, L=224, H=126):
    """Vignette d'un média (0.9.16) : image du film ; l'image elle-même ; pour un son, sa pochette (image intégrée au
    MP3, FLAC, M4A) sinon sa forme d'onde dessinée, avec la durée et « IA » si PhilCut l'a créé."""
    from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
    cle = (m.get("chemin"), m.get("vignettes"), len(m.get("onde") or []))
    if cle in _VIGNETTES:
        return _VIGNETTES[cle]
    px = QPixmap()
    genre = m.get("genre")
    if m.get("vignettes") and os.path.exists(m["vignettes"]):
        brut = QPixmap(m["vignettes"])
        if not brut.isNull():
            px = brut.copy(0, 0, min(brut.width(), int(brut.height() * 16 / 9) if brut.height() else brut.width()), brut.height())
    elif genre == "image" and os.path.exists(m.get("chemin", "")):
        px = QPixmap(m["chemin"])
    elif genre == "audio":
        px = _pochette(m.get("chemin", ""))
    if not px.isNull():
        px = px.scaled(L, H, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        px = px.copy((px.width() - L) // 2, (px.height() - H) // 2, L, H)
    else:
        px = QPixmap(L, H)
        p = QPainter(px)
        p.setRenderHint(QPainter.Antialiasing)
        ia = os.path.basename(m.get("chemin", "")).lower().startswith(("musique_", "ia_", "atelier"))
        g = QLinearGradient(0, 0, L, H)
        g.setColorAt(0, QColor("#2a2440" if ia else "#1f3038"))
        g.setColorAt(1, QColor("#16141f" if ia else "#121a1e"))
        p.fillRect(px.rect(), g)
        onde = m.get("onde") or []
        if genre == "audio" and onde:
            coul = QColor("#a98bff" if ia else "#5fc8c8")
            p.setPen(QPen(coul, 2))
            n = len(onde)
            mx = max(onde) or 1
            for i in range(0, L, 3):
                v = float(onde[min(n - 1, int(i * n / L))]) / mx
                h = max(2, v * H * 0.36)
                p.drawLine(i, int(H * 0.55 - h), i, int(H * 0.55 + h))
        else:
            ic = icone({"audio": "musique", "image": "image"}.get(genre, "camera"), theme.COULEURS["texte2"], 56)
            p.drawPixmap((L - 56) // 2, (H - 56) // 2, ic.pixmap(56, 56))
        d = float((m.get("fiche") or {}).get("duree") or 0)
        f = QFont()
        f.setPixelSize(16)
        f.setBold(True)
        p.setFont(f)
        if d:
            p.setPen(QColor("#ffffff"))
            p.drawText(px.rect().adjusted(0, 0, -8, -6), Qt.AlignRight | Qt.AlignBottom, f"{int(d // 60)}:{int(d % 60):02d}")
        if ia:
            p.setBrush(QColor("#8b6cff"))
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(8, 8, 34, 22, 6, 6)
            p.setPen(QColor("#ffffff"))
            p.drawText(8, 8, 34, 22, Qt.AlignCenter, "IA")
        p.end()
    _VIGNETTES[cle] = px
    return px


def _pochette(chemin):
    """Image intégrée d'un fichier son (pochette d'album), extraite une fois et gardée ; QPixmap vide sinon."""
    import hashlib
    from .config import dossier_donnees
    if not chemin or not os.path.exists(chemin):
        return QPixmap()
    d = os.path.join(dossier_donnees(), "pochettes")
    os.makedirs(d, exist_ok=True)
    st = os.stat(chemin)
    f = os.path.join(d, hashlib.md5(f"{chemin}|{st.st_size}|{int(st.st_mtime)}".encode("utf-8", "replace")).hexdigest() + ".jpg")
    if not os.path.exists(f) and not os.path.exists(f + ".aucune"):
        try:
            moteur.lancer(["-y", "-i", chemin, "-an", "-map", "0:v:0?", "-frames:v", "1", "-vf", "scale=320:-2", f])
        except Exception:      # noqa: BLE001
            pass
        if not os.path.exists(f) or os.path.getsize(f) < 200:
            open(f + ".aucune", "w").close()
    return QPixmap(f) if os.path.exists(f) else QPixmap()


def ia_nom(params):
    try:
        from . import ia
        return _("IA cloud : {m}", m=ia.nom_moteur(params))
    except Exception:     # noqa: BLE001
        return _("IA cloud")


def MARGE_G_TL():
    from .timeline import MARGE_G
    return MARGE_G


def E_defauts(eid):
    from . import effets as E
    return E.defauts(eid)


class VoletProposition(QWidget):
    """Le volet de l'assistant : analyser, proposer, cocher, autre idee, appliquer."""
    analyser = Signal()
    appliquer = Signal(dict, bool)      # recette filtree, remplacer
    autre_idee = Signal(str)
    commande = Signal(str)              # « Dites-le en clair »

    def __init__(self, params, parent=None):
        super().__init__(parent)
        self.params = params
        self.recette = None
        v = QVBoxLayout(self)
        v.setContentsMargins(8, 8, 8, 8)
        gd = QGroupBox(_("Dites-le en clair"))
        vd = QVBoxLayout(gd)
        self.phrase = QLineEdit()
        self.phrase.setPlaceholderText(_("« mets une musique calme et coupe-la à la fin »"))
        self.phrase.setToolTip(_("Une phrase devient des actions de montage, montrées avant d'être faites (annulables)."))
        self.phrase.returnPressed.connect(lambda: self.commande.emit(self.phrase.text()))
        vd.addWidget(self.phrase)
        bd = QPushButton(icone("assistant", theme.COULEURS["texte2"]), _("Faire ce que je demande…"))
        bd.setStyleSheet("text-align:left;padding:4px 8px")
        bd.clicked.connect(lambda: self.commande.emit(self.phrase.text()))
        hd = QHBoxLayout()
        hd.addWidget(bd)
        hd.addStretch(1)
        vd.addLayout(hd)
        v.addWidget(gd)
        f = QFormLayout()
        self.indices = QLineEdit()
        self.indices.setPlaceholderText(_("Indications : « balade en montagne », « pour Insta »…"))
        f.addRow(_("Indications"), self.indices)
        self.format = QComboBox()
        for k, lib in (("", _("Selon les rushes")), ("16:9", _("16:9 YouTube")), ("9:16", _("9:16 Insta / Shorts"))):
            self.format.addItem(lib, k)
        f.addRow(_("Format"), self.format)
        self.duree = QSpinBox()
        self.duree.setRange(0, 3600)
        self.duree.setSpecialValueText(_("auto"))
        self.duree.setSuffix(" s")
        f.addRow(_("Durée cible"), self.duree)
        self.niveau = QComboBox()
        for k, lib in (("recettes", _("Recettes sans IA (gratuit)")), ("locale", _("IA locale (sur ce poste)")), ("cloud", _("IA cloud (Claude / Gemini)"))):
            self.niveau.addItem(lib, k)
            if k == (params.get("assistant_niveau") or "recettes"):
                self.niveau.setCurrentIndex(self.niveau.count() - 1)
        f.addRow(_("Niveau"), self.niveau)
        # volet étroit : les listes et les champs rétrécissent, les libellés passent au-dessus ; rien ne déborde à droite
        f.setRowWrapPolicy(QFormLayout.WrapLongRows)
        f.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        for cb in (self.format, self.niveau):
            cb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            cb.setMinimumContentsLength(6)
        for le in (self.indices, self.phrase):
            le.setMinimumWidth(60)
        bd.setMinimumWidth(0)
        from PySide6.QtWidgets import QSizePolicy
        bd.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        v.addLayout(f)
        self.b_go = QPushButton(icone("assistant", "#ffffff"), _("Analyser et proposer"))
        self.b_go.setProperty("primaire", True)
        self.b_go.setMinimumWidth(0)
        self.b_go.clicked.connect(self.analyser.emit)
        v.addWidget(self.b_go)
        # ce que la machine fait pendant l'analyse : étape, pourcentage, temps écoulé, arrêt
        self.suivi = QFrame()
        vs = QVBoxLayout(self.suivi)
        vs.setContentsMargins(0, 4, 0, 4)
        self.suivi_lbl = QLabel("")
        self.suivi_lbl.setWordWrap(True)
        vs.addWidget(self.suivi_lbl)
        self.suivi_barre = QProgressBar()
        self.suivi_barre.setRange(0, 1000)
        vs.addWidget(self.suivi_barre)
        hs = QHBoxLayout()
        hs.addStretch(1)
        self.suivi_stop = QPushButton(_("Arrêter"))
        hs.addWidget(self.suivi_stop)
        vs.addLayout(hs)
        self.suivi.hide()
        v.addWidget(self.suivi)
        self._suivi_t0, self._suivi_f, self._suivi_tache = 0.0, 0.0, None
        from PySide6.QtCore import QTimer
        self._suivi_horloge = QTimer(self)
        self._suivi_horloge.setInterval(1000)
        self._suivi_horloge.timeout.connect(self._suivi_tic)
        self.resume = QLabel("")
        self.resume.setWordWrap(True)
        v.addWidget(self.resume)
        self.zone = QScrollArea()
        self.zone.setWidgetResizable(True)
        self.corps = QWidget()
        self.vc = QVBoxLayout(self.corps)
        self.vc.setAlignment(Qt.AlignTop)
        self.zone.setWidget(self.corps)
        v.addWidget(self.zone, 1)
        h = QVBoxLayout()                      # l'un sous l'autre : ils suivent la largeur du volet, même étroit
        self.b_remplacer = QPushButton(_("Appliquer (remplace la timeline)"))
        self.b_remplacer.setProperty("primaire", True)
        self.b_remplacer.clicked.connect(lambda: self.appliquer.emit(self.recette_filtree(), True))
        self.b_ajouter = QPushButton(_("Ajouter à la suite"))
        self.b_ajouter.clicked.connect(lambda: self.appliquer.emit(self.recette_filtree(), False))
        for b in (self.b_remplacer, self.b_ajouter):
            b.setMinimumWidth(0)
            h.addWidget(b)
        v.addLayout(h)
        self.b_remplacer.setEnabled(False)
        self.b_ajouter.setEnabled(False)
        self.cases = {}

    def suivre(self, tache, titre):
        """Montre dans le volet ce que fait l'analyse en cours (en plus de la barre du bas)."""
        import time as _t
        self._suivi_tache, self._suivi_t0, self._suivi_f, self._suivi_titre = tache, _t.monotonic(), 0.0, titre
        self.suivi_lbl.setText(titre + " — " + _("démarrage…"))
        self.suivi_barre.setValue(0)
        try:
            self.suivi_stop.clicked.disconnect()
        except (RuntimeError, TypeError):
            pass
        self.suivi_stop.clicked.connect(tache.stopper)
        self.suivi.show()
        self._suivi_tic()
        self._suivi_horloge.start()
        tache.progression.connect(self._suivi_prog, Qt.QueuedConnection)
        tache.fini.connect(lambda *_a: (self._suivi_horloge.stop(), self.suivi.hide()), Qt.QueuedConnection)

    def _suivi_prog(self, f, texte):
        self._suivi_f = f
        self.suivi_barre.setValue(int(f * 1000))
        if texte:
            self.suivi_lbl.setText(texte)
        self._suivi_tic()

    def _suivi_tic(self):
        import time as _t
        e = int(_t.monotonic() - self._suivi_t0)
        self.suivi_barre.setFormat(_("{p} % · temps écoulé {t}", p=int(self._suivi_f * 100), t=f"{e // 60}:{e % 60:02d}"))

    def montrer(self, recette):
        self.recette = recette
        self.cases = {}
        while self.vc.count():
            it = self.vc.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        if not recette:
            self.resume.setText("")
            return
        src = {"recettes": _("recette sans IA"), }.get(recette.get("source"), recette.get("source", ""))
        self.resume.setText(f"<b>{recette.get('type_nom') or recette.get('type', '')}</b> — {recette.get('resume', '')}<br><span style='color:#999'>{src}</span>"
                            + (f"<br><span style='color:#ff8c5c'>{recette['avertissement']}</span>" if recette.get("avertissement") else ""))

        def ligne(cle, titre, detail, pourquoi=""):
            w = QFrame()
            w.setStyleSheet("QFrame{border:1px solid %s;border-radius:6px;background:%s}" % (theme.COULEURS["bord_leger"], theme.COULEURS["surface"]))
            hl = QHBoxLayout(w)
            hl.setContentsMargins(6, 4, 6, 4)
            c = QCheckBox()
            c.setChecked(True)
            self.cases[cle] = c
            hl.addWidget(c)
            lb = QLabel(f"<b>{titre}</b><br>{detail}" + (f"<br><span style='color:#999'>{pourquoi}</span>" if pourquoi else ""))
            lb.setWordWrap(True)
            lb.setStyleSheet("border:none;background:transparent")
            hl.addWidget(lb, 1)
            b = QToolButton()
            b.setIcon(icone("retablir", theme.COULEURS["texte2"]))
            b.setToolTip(_("Autre idée pour cet élément"))
            b.clicked.connect(lambda _c, cle=cle: self.autre_idee.emit(cle))
            hl.addWidget(b)
            self.vc.addWidget(w)
        lg = recette.get("logo") or {}
        if lg:
            ligne("logo", _("Logo d'ouverture"), _("« {t} », animation {m}, {d} s", t=lg.get("texte", ""), m=lg.get("modele", ""), d=lg.get("duree", 2.5)), lg.get("pourquoi", ""))
        mu = recette.get("musique") or {}
        if mu:
            ligne("musique", _("Musique"), _("ambiance {a}, ≈ {b} BPM", a=mu.get("ambiance", ""), b=mu.get("bpm", "?")) + ("" if mu.get("media") else _(" — prise dans vos dossiers de musiques, sinon une musique libre est téléchargée")), mu.get("pourquoi", ""))
        if recette.get("look"):
            ligne("look", _("Look"), recette["look"])
        for i, p in enumerate(recette.get("plans") or []):
            ligne(f"plan:{i}", _("Plan {n} — {nom}", n=i + 1, nom=p.get("nom", "")),
                  _("{a} → {b} s, ×{v}{e}{t}", a=p.get("src_debut"), b=p.get("src_fin"), v=p.get("vitesse", 1),
                    e=(", " + ", ".join(e["id"] for e in p.get("effets") or [])) if p.get("effets") else "",
                    t=(", transition " + (p.get("transition") or {}).get("id", "")) if p.get("transition") else ""), p.get("pourquoi", ""))
        for i, t in enumerate(recette.get("textes") or []):
            ligne(f"texte:{i}", _("Texte « {t} »", t=t.get("texte", "")), _("{a} → {b} s, {an}{s}", a=t.get("debut"), b=t.get("fin"), an=t.get("animation", ""),
                                                                            s=_(" (étiquette accrochée)") if t.get("suivre_visage") else ""), t.get("pourquoi", ""))
        for i, g in enumerate(recette.get("goodies") or []):
            ligne(f"goodie:{i}", _("Goodie {g}", g=g.get("genre", "")), _("{a} → {b} s", a=g.get("debut"), b=g.get("fin")), g.get("pourquoi", ""))
        for i, pg in enumerate(recette.get("plans_a_generer") or []):
            lb = QLabel(_("<b>Plan à générer ({u}, {d} s)</b> : {c}<br><span style='color:#999'>Fabrique IA › Vidéo › Plan vidéo à partir d'une phrase</span>", u=pg.get("usage", ""), d=pg.get("duree", 8), c=pg.get("consigne", "")))
            lb.setWordWrap(True)
            self.vc.addWidget(lb)
        pub = recette.get("publication") or {}
        if pub:
            lb = QLabel(_("<b>Publication</b> : {t}<br>{d}<br><span style='color:#999'>{m}</span>", t=pub.get("titre", ""), d=pub.get("description", ""), m=", ".join(pub.get("mots_clefs") or [])))
            lb.setWordWrap(True)
            self.vc.addWidget(lb)
        self.b_remplacer.setEnabled(True)
        self.b_ajouter.setEnabled(True)

    def recette_filtree(self):
        return {"recette": self.recette, "choix": {k: c.isChecked() for k, c in self.cases.items()}}


class BarreContexte(QWidget):
    """Les gestes proposés pour le plan choisi : rangés de nouveau à chaque changement de largeur."""

    def __init__(self, editeur):
        super().__init__()
        self._ed = editeur

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._ed._ranger_ctx()


class Editeur(QWidget):
    titre_change = Signal()
    demande_outil = Signal(str)

    def __init__(self, fenetre, projet, params):
        super().__init__()
        self.fenetre = fenetre
        self.projet = projet
        self.params = params
        from .taches import ListeTaches
        self.taches = ListeTaches(self)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        v.addWidget(self._barre())
        self.split_v = QSplitter(Qt.Vertical)
        self.split_h = QSplitter(Qt.Horizontal)
        # ---- gauche : bibliotheque
        g = QWidget()
        vg = QVBoxLayout(g)
        vg.setContentsMargins(6, 6, 6, 6)
        hg = QHBoxLayout()
        lb = QLabel(_("<b>Médias du projet</b>"))
        lb.setToolTip(_("Vos rushes, musiques et images importés dans ce projet. Ils restent à leur place sur le disque. "
                        "Glissez-les sur la timeline, ou double-cliquez pour les ajouter à la fin."))
        hg.addWidget(lb)
        hg.addStretch(1)
        b_imp = QToolButton()
        b_imp.setIcon(icone("importer", theme.COULEURS["accent"]))
        b_imp.setToolTip(_("Importer des rushes, musiques ou images"))
        b_imp.clicked.connect(lambda: self.importer())
        hg.addWidget(b_imp)
        b_rep = QToolButton()
        b_rep.setText("◂")
        b_rep.setToolTip(_("Replier la colonne des médias (elle devient une colonne d'icônes)"))
        b_rep.setAutoRaise(True)
        b_rep.clicked.connect(lambda: self.replier_gauche(True))
        hg.addWidget(b_rep)
        vg.addLayout(hg)
        aide = QLabel(_("Vos rushes, musiques et images. Glissez-les sur la timeline."))
        aide.setWordWrap(True)
        aide.setStyleSheet("color:%s;font-size:11px" % theme.COULEURS["texte2"])
        vg.addWidget(aide)
        self.recherche_medias = QLineEdit()
        self.recherche_medias.setPlaceholderText(_("Rechercher : nom, lieu, objet, texte lu, à revoir…"))
        self.recherche_medias.setClearButtonEnabled(True)
        self.recherche_medias.setToolTip(_("Cherche dans les noms, dans ce que l'IA locale a vu dans chaque rush (clic droit › Analyser) et dans le tri "
                                                 "des rushes (« à revoir », « flou », « doublon », « son »…)"))
        vg.addWidget(self.recherche_medias)
        self.biblio = Bibliotheque()
        self.recherche_medias.textChanged.connect(self.biblio.filtrer)
        self.biblio.analyser.connect(self.analyser_rushes)
        self.biblio.trier.connect(lambda ids: self.trier_rushes(ids or None))
        self.biblio.multicam.connect(self.multicam)
        self.biblio.etiquette.connect(self._etiquette_texte_lu)
        self.biblio.ajouter.connect(lambda i: self.ajouter_a_la_timeline(i))
        self.biblio.fiche.connect(self.montrer_fiche)
        self.biblio.retirer.connect(self.retirer_media)
        self.biblio.fond.connect(lambda ident: self.retirer_fond(ident))
        self.biblio.recreer.connect(lambda ident: self.reprendre_creation(media_id=ident))
        self.biblio.copie.connect(self.copier_media)
        self.biblio.vers_biblio.connect(self.media_vers_biblio)
        self.biblio.depuis_biblio.connect(self.media_depuis_biblio)
        self.biblio.importer.connect(self.importer)
        vg.addWidget(self.biblio, 1)
        # colonne repliée : deux icônes nommées
        self.gauche_icones = QFrame()
        self.gauche_icones.setStyleSheet("QFrame{background:%s;border-right:1px solid %s}" % (theme.COULEURS["surface"], theme.COULEURS["bord_leger"]))
        vi_g = QVBoxLayout(self.gauche_icones)
        vi_g.setContentsMargins(4, 8, 4, 8)
        vi_g.setSpacing(6)
        for ic, lib, aide, f in (("dossier", _("Médias"), _("Rouvrir la colonne des médias du projet"), lambda: self.replier_gauche(False)),
                                 ("importer", _("Importer"), _("Importer des rushes, musiques ou images"), self.importer)):
            bi = QToolButton()
            bi.setIcon(icone(ic, theme.COULEURS["texte"]))
            bi.setIconSize(QSize(22, 22))
            bi.setText(lib)
            bi.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            bi.setToolTip(aide)
            bi.setAutoRaise(True)
            bi.setStyleSheet("QToolButton{font-size:10px}")
            bi.clicked.connect(f)
            vi_g.addWidget(bi)
        vi_g.addStretch(1)
        self.gauche_complet = g
        conteneur = QWidget()
        hc = QHBoxLayout(conteneur)
        hc.setContentsMargins(0, 0, 0, 0)
        hc.setSpacing(0)
        hc.addWidget(g)
        hc.addWidget(self.gauche_icones)
        self.gauche = conteneur
        self.split_h.addWidget(conteneur)
        # ---- centre : apercu + transport
        c = QWidget()
        vc = QVBoxLayout(c)
        vc.setContentsMargins(0, 0, 0, 0)
        vc.setSpacing(0)
        self.apercu = Apercu(projet, params)
        vc.addWidget(self.apercu, 1)
        vc.addWidget(self._transport())
        self._vc = vc                            # 1.4.63 : la table de mixage se place ici, sous l'aperçu
        self.mixage = None
        self.split_h.addWidget(c)
        # ---- droite : volet
        self.volet = QTabWidget()
        self.volet.setUsesScrollButtons(False)          # trois onglets toujours visibles : les noms s'abrègent si le volet est étroit
        self.volet.setElideMode(Qt.ElideRight)
        self.volet.tabBar().setStyleSheet("QTabBar::tab{padding:7px 7px}QTabBar::tab:selected{font-weight:normal}")   # noms entiers même étroit
        self.proposition = VoletProposition(params)
        self.proposition.analyser.connect(self.analyser)
        self.proposition.appliquer.connect(self.appliquer_recette)
        self.proposition.autre_idee.connect(self.autre_idee)
        self.proposition.commande.connect(self.dites_le)
        # dans une zone qui défile : le volet ne bloque plus la hauteur, la timeline peut s'agrandir
        zp = QScrollArea()
        zp.setWidgetResizable(True)
        zp.setFrameShape(QFrame.NoFrame)
        zp.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        zp.setWidget(self.proposition)
        # la zone est au moins aussi large que son contenu (sinon la droite des boutons est coupée sans prévenir, 0.9.56)
        zp.setMinimumWidth(self.proposition.minimumSizeHint().width() + zp.verticalScrollBar().sizeHint().width() + 2)
        self.volet.addTab(zp, icone("assistant", theme.COULEURS["texte2"]), _("Proposition"))
        from .inspecteur import Inspecteur
        self.inspecteur = Inspecteur(self)
        self.inspecteur.demande_effets.connect(self.effets_du_clip)
        self.inspecteur.demande_edition.connect(self.editer_element)
        self.volet.addTab(self.inspecteur, icone("liste_fichiers", theme.COULEURS["texte2"]), _("Inspecteur"))
        from .catalogue_effets import CatalogueEffets
        self.catalogue = CatalogueEffets(self)
        self.volet.addTab(self.catalogue, icone("effets", theme.COULEURS["texte2"]), _("Effets"))
        self.volet.setTabToolTip(2, _("Catalogue des effets et transitions : vignettes animées, à glisser sur la timeline"))
        # bouton « agrandir » : le volet s'ouvre dans une fenêtre à part quand il devient trop petit
        self.b_agrandir = QToolButton()
        self.b_agrandir.setIcon(icone("plein_ecran", theme.COULEURS["texte2"]))
        self.b_agrandir.setAutoRaise(True)
        self.b_agrandir.setToolTip(_("Ouvrir ce volet dans une fenêtre plus grande"))
        self.b_agrandir.clicked.connect(self.agrandir_volet)
        self.volet.setCornerWidget(self.b_agrandir)
        self.split_h.addWidget(self.volet)
        # volet réduit : une colonne d'icônes nommées ; un clic rouvre le volet sur l'onglet choisi
        self.volet_icones = QFrame()
        self.volet_icones.setStyleSheet("QFrame{background:%s;border-left:1px solid %s}" % (theme.COULEURS["surface"], theme.COULEURS["bord_leger"]))
        vi = QVBoxLayout(self.volet_icones)
        vi.setContentsMargins(4, 8, 4, 8)
        vi.setSpacing(6)
        for i, (ic, lib, aide) in enumerate(((("assistant"), _("Proposition"), _("Ouvrir la proposition de l'assistant de montage")),
                                             ("liste_fichiers", _("Inspecteur"), _("Ouvrir l'Inspecteur : réglages du plan, de l'effet, du texte ou du Goodie sélectionné")),
                                             ("effets", _("Effets"), _("Catalogue des effets et transitions : vignettes animées, à glisser sur la timeline")))):
            b = QToolButton()
            b.setIcon(icone(ic, theme.COULEURS["texte"]))
            b.setIconSize(QSize(22, 22))
            b.setText(lib)
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            b.setToolTip(aide)
            b.setAutoRaise(True)
            b.setStyleSheet("QToolButton{font-size:10px}")
            b.clicked.connect(lambda _c=False, i=i: self._ouvrir_volet(i))
            vi.addWidget(b)
        vi.addStretch(1)
        self.volet_icones.setFixedWidth(78)
        self.volet_icones.hide()
        self.split_h.addWidget(self.volet_icones)
        self.split_h.setSizes([260, 900, 340, 0])
        self.split_h.setStretchFactor(1, 1)
        self.split_v.addWidget(self.split_h)
        # ---- bas : timeline
        self.timeline = Timeline(projet)
        self.timeline.params = self.params              # 1.4.58 : bruitage et placement des transitions
        self.timeline.position_changee.connect(self._curseur)
        self.timeline.effet_depose.connect(self.poser_effet)
        self.timeline.message.connect(lambda t: self.encart.message(t))
        self.timeline.modifie.connect(self._modifie)
        self.timeline.proprietes.connect(self.editer_element)
        self.timeline.media_depose.connect(self._depose)
        self.timeline.selection_changee.connect(self._selection)
        self.timeline.demande_menu.connect(self._demande_menu)
        self.timeline.zone_changee.connect(self._zone_changee)
        self.timeline.balayage.connect(lambda on: self.apercu.regler_balayage(on))
        # préparation automatique des passages avec effets (0.3.1)
        from .preparation import Preparation
        self.preparation = Preparation(self)
        self.apercu.fournisseur = self._tranche_pour_lecture
        # 1.4.168 (Philippe, 21/12 : « pas assez de buffer de lecture ; les effets, on ne les voit jamais, même avec l'option ») :
        # pendant la lecture, PhilCut regarde devant le curseur et prépare ce qui arrive (effets, transitions)
        self._veille_lecture = QTimer(self)
        self._veille_lecture.timeout.connect(self._preparer_la_suite)
        self._veille_lecture.start(1000)
        self.timeline.etats_preparation = self.preparation.etats
        self.preparation.change.connect(self._preparation_change)
        self.timeline.element_clique.connect(self._element_clique)
        self.timeline.element_change.connect(lambda cid: self.inspecteur.rafraichir(cid))
        # petite barre au-dessus de la timeline : aller au début / à la fin, zoom, tout voir (tout à la souris)
        bas = QWidget()
        vb = QVBoxLayout(bas)
        vb.setContentsMargins(0, 0, 0, 0)
        vb.setSpacing(0)
        barre_tl = QHBoxLayout()
        barre_tl.setContentsMargins(6, 2, 6, 2)
        barre_tl.setSpacing(2)
        for texte, aide, f in (("⇤", _("Aller au début du montage"), lambda: self.timeline.aller_a(0.0)),
                               ("⇥", _("Aller à la fin du montage (et la montrer)"), self._aller_fin),
                               ("−", _("Réduire : voir plus de durée à la fois"), lambda: self.timeline.zoomer(1 / 1.6)),
                               ("+", _("Agrandir : voir plus de détail"), lambda: self.timeline.zoomer(1.6)),
                               (_("Tout voir"), _("Tout le montage dans la largeur"), self.timeline.ajuster),
                               ("↕", _("Images de la timeline plus grandes / plus petites (clic droit pour réduire)"), lambda: self.timeline.hauteur_images(1.3))):
            b = QToolButton()
            b.setText(texte)
            b.setToolTip(aide)
            b.setAutoRaise(True)
            b.setMinimumWidth(26)
            b.clicked.connect(f)
            if texte == "↕":
                b.setContextMenuPolicy(Qt.CustomContextMenu)
                b.customContextMenuRequested.connect(lambda _p: self.timeline.hauteur_images(1 / 1.3))
            barre_tl.addWidget(b)
        barre_tl.addSpacing(10)                         # 0.9.86 : image par image, à la souris
        for texte, aide, f in (("◀|", _("Image précédente (flèche gauche)"), lambda: self.timeline.pas_image(-1)),
                               ("|▶", _("Image suivante (flèche droite)"), lambda: self.timeline.pas_image(1)),
                               ("[", _("La partie jaune commence à cette image (touche I)"), lambda: self.timeline.marquer_zone(0)),
                               ("]", _("La partie jaune finit après cette image, comprise (touche O). Maj + flèches : une image de "
                                       "plus ou de moins"), lambda: self.timeline.marquer_zone(1))):
            b = QToolButton()
            b.setText(texte)
            b.setToolTip(aide)
            b.setAutoRaise(True)
            b.setMinimumWidth(26)
            b.setAutoRepeat(texte in ("◀|", "|▶"))
            b.clicked.connect(f)
            barre_tl.addWidget(b)
        self.b_suppr_images = QToolButton()
        self.b_suppr_images.setText(_("Supprimer ces images"))
        self.b_suppr_images.setToolTip(_("Retire les images de la partie jaune (sur tous les plans qu'elle traverse) et recolle la "
                                         "suite ; Ctrl+Z revient"))
        self.b_suppr_images.setAutoRaise(True)
        self.b_suppr_images.clicked.connect(lambda: self.partie(False))
        self.b_suppr_images.setEnabled(False)
        barre_tl.addWidget(self.b_suppr_images)
        self.timeline.zone_changee.connect(self._maj_images_zone)
        self.info_tl = QLabel("")
        self.info_tl.setStyleSheet(f"color:{theme.COULEURS['texte2']}")
        barre_tl.addSpacing(10)
        # 1.4.78 : barre d'outils de la timeline selon ce qui est choisi (façon CapCut, sur la ligne des outils pour ne rien prendre en hauteur) : les gestes utiles pour ce plan, sans menu
        self.barre_ctx = BarreContexte(self)
        self.barre_ctx.setObjectName("barre_ctx")
        self.barre_ctx.setStyleSheet("#barre_ctx{border-left:1px solid rgba(128,128,128,0.35)}"
                                     "#barre_ctx QToolButton{padding:3px 9px;border-radius:9px}"
                                     "#barre_ctx QToolButton:hover{background:rgba(120,140,255,0.22)}")
        self._lay_ctx = QHBoxLayout(self.barre_ctx)
        self._lay_ctx.setContentsMargins(4, 0, 4, 0)
        self.barre_ctx.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)   # ne force ni largeur ni hauteur
        self._lay_ctx.setSpacing(2)
        barre_tl.addWidget(self.barre_ctx, 3)
        self.barre_ctx.hide()
        self._minuterie_ctx = QTimer(self)                 # enfant de l'éditeur : disparaît avec lui (jamais d'appel orphelin)
        self._minuterie_ctx.setSingleShot(True)
        self._minuterie_ctx.timeout.connect(self._maj_barre_ctx_differee)
        barre_tl.addWidget(self.info_tl, 1)
        vb.addLayout(barre_tl)
        vb.addWidget(self.timeline, 1)
        self.split_v.addWidget(bas)
        self.split_v.setSizes([620, 260])
        # la part lecteur / timeline et les largeurs des volets sont mémorisées sur ce poste
        tailles = self.params.get("tailles_vue") or {}
        if tailles.get("v") and len(tailles["v"]) == 2:
            self.split_v.setSizes(tailles["v"])
        if tailles.get("h") and len(tailles["h"]) == 4:
            self.split_h.setSizes(tailles["h"])
        self._appliquer_gauche()
        self.split_v.setHandleWidth(6)
        self.split_v.setChildrenCollapsible(False)
        self.split_v.handle(1).setToolTip(_("Glissez cette barre pour agrandir la timeline ou l'aperçu"))
        self.split_v.handle(1).setCursor(Qt.SplitVCursor)
        self.split_v.splitterMoved.connect(lambda *_a: self._memoriser_tailles())
        self.split_h.splitterMoved.connect(lambda *_a: self._memoriser_tailles())
        v.addWidget(self.split_v, 1)
        self.encart = Encart(self)
        v.addWidget(self.encart)
        self.apercu.position_changee.connect(lambda t: self.timeline.aller_a(t, emettre=False) if self.apercu.en_lecture else None)
        self.apercu.position_changee.connect(self._temps)
        self.apercu.taches_hote = self.taches
        self.apercu.calque_deplace.connect(self._calque_deplace)
        self.apercu.calque_taille.connect(self._calque_taille)
        self.apercu.calque_cadre.connect(self._calque_cadre)
        self.apercu.calque_rotation.connect(self._calque_rotation)
        self.apercu.zone_tracee.connect(self._zone_tracee)
        self.apercu.segment_fini.connect(self._segment_fini)
        self.apercu.calque_clique.connect(lambda ident: (self._ouvrir_volet(1), self.inspecteur.montrer_selection([ident])))
        self.apercu.pas_image.connect(lambda n: self.aller_a(self.timeline.position + n / self.projet.cadence))
        self.apercu.viewport().setContextMenuPolicy(Qt.CustomContextMenu)
        self.apercu.viewport().customContextMenuRequested.connect(self._menu_apercu)
        self.apercu.etat_lecture.connect(self._etat_lecture)
        self.biblio.remplir(projet)
        self.rafraichir()

    # ---------------------------------------------------------------- barre d'outils en flux
    def _barre(self):
        w = QFrame()
        w.setObjectName("barre")
        w.setStyleSheet("QFrame#barre{background:%s;border-bottom:1px solid %s} QToolButton{font-size:11px}" % (theme.COULEURS["surface"], theme.COULEURS["bord_leger"]))
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 6, 0)
        h.setSpacing(0)
        zone_flux = QWidget()
        self.flux = FluxLayout(zone_flux, marge=6, espace=2)
        h.addWidget(zone_flux, 1)
        self.coin_droit = QHBoxLayout()           # le bouton Volet reste toujours à l'extrême droite
        self.coin_droit.setContentsMargins(0, 6, 0, 6)
        h.addLayout(self.coin_droit)
        self.barre_w = w
        w.setContextMenuPolicy(Qt.CustomContextMenu)
        w.customContextMenuRequested.connect(lambda p: self._menu_barre(w.mapToGlobal(p)))
        self.construire_barre()
        return w

    def _bouton(self, ic, texte, f, aide=""):
        b = QToolButton()
        b.setIcon(icone(ic, theme.COULEURS["texte"]))
        b.setText(texte)
        style = self.params.get("barre_style", "auto")
        b.setToolButtonStyle({"icone": Qt.ToolButtonIconOnly, "nom": Qt.ToolButtonTextOnly}.get(style, Qt.ToolButtonTextUnderIcon))
        taille = int(self.params.get("barre_taille", 22))
        b.setIconSize(QSize(taille, taille))
        b.setToolTip(aide or texte)
        b.clicked.connect(f)
        b.setAutoRaise(True)
        return b

    def construire_barre(self):
        fl = self.flux
        for lay in (fl, self.coin_droit):
            while lay.count():
                it = lay.takeAt(0)
                w = it.widget() if it is not None else None
                if w is not None:
                    w.setParent(None)
                    w.deleteLater()
        # 0.9.48 : le bouton IA est toujours là, à droite (il ne se retire pas de la barre)
        ia_ = self._bouton("ia", _("IA"), lambda: self.dites_le(),
                           _("Dites-le en clair : écrivez ce que vous voulez (« étalonnage auto sur toute la séquence », « range les "
                             "rushes par date », « un marqueur à chaque plan »…) ; PhilCut vous montre son plan et n'agit "
                             "qu'après votre clic."))
        ia_.setObjectName("bouton_ia")
        ia_.setStyleSheet("QToolButton#bouton_ia{font-weight:700;color:%s}" % theme.COULEURS["accent"])
        self.coin_droit.addWidget(ia_)
        for cle in self.params.get("barre") or O.BARRE_DEFAUT:
            if cle == "|":
                s = QFrame()
                s.setFrameShape(QFrame.VLine)
                s.setStyleSheet("color:%s" % theme.COULEURS["bord"])
                fl.addWidget(s)
            elif cle == "annuler":
                fl.addWidget(self._bouton_historique("annuler", _("Annuler|action"), self.annuler,
                                                     _("Annuler (Ctrl+Z) — la flèche montre la liste des actions à annuler"), True))
            elif cle == "retablir":
                fl.addWidget(self._bouton_historique("retablir", _("Rétablir"), self.refaire,
                                                     _("Rétablir (Ctrl+Y) — la flèche montre la liste des actions à rétablir"), False))
            elif cle == "lecture":
                fl.addWidget(self._bouton("lecture", _("Lecture"), lambda: self.lecture_auto(), _("Lecture / pause (Espace)")))
            elif cle == "zoom":
                z = QWidget()
                hz = QHBoxLayout(z)
                hz.setContentsMargins(0, 0, 0, 0)
                hz.setSpacing(0)
                hz.addWidget(self._bouton("zoom_moins", "", lambda: self.timeline.zoomer(1 / 1.3), _("Zoom arrière de la timeline")))
                hz.addWidget(self._bouton("zoom_plus", "", lambda: self.timeline.zoomer(1.3), _("Zoom avant de la timeline")))
                hz.addWidget(self._bouton("format", "", lambda: self.timeline.ajuster(), _("Tout voir")))
                fl.addWidget(z)
            elif cle == "aimant":
                b = self._bouton("aimant", _("Aimant"), lambda: None, _("Coller les plans entre eux et au curseur"))
                b.setCheckable(True)
                b.setChecked(getattr(getattr(self, "timeline", None), "aimant", True))
                b.toggled.connect(lambda on: setattr(self.timeline, "aimant", on))
                fl.addWidget(b)
            elif cle == "volet":
                b = self._bouton("volet_droit", _("Volet"), self.basculer_volet,
                                 _("Volet de droite (Proposition de l'assistant, Propriétés du plan) : affiché → réduit à une colonne d'icônes → masqué. Touche F4."))
                self.coin_droit.addWidget(b)
            else:
                o = O.outil(cle)
                if o:
                    fl.addWidget(self._bouton(o[2], o[3], lambda _c=False, oid=cle: self.outil(oid), o[5]))
        fl.invalidate()

    def _menu_barre(self, pos):
        m = QMenu(self)
        sm = m.addMenu(_("Boutons"))
        for lib, st in ((_("Icône et nom"), "auto"), (_("Icône seule"), "icone"), (_("Nom seul"), "nom")):
            a = sm.addAction(lib, lambda st=st: self._style_barre("barre_style", st))
            a.setCheckable(True)
            a.setChecked(self.params.get("barre_style", "auto") == st)
        st = m.addMenu(_("Taille des icônes"))
        for lib, t in ((_("Petites"), 18), (_("Moyennes"), 22), (_("Grandes"), 28)):
            a = st.addAction(lib, lambda t=t: self._style_barre("barre_taille", t))
            a.setCheckable(True)
            a.setChecked(int(self.params.get("barre_taille", 22)) == t)
        m.addSeparator()
        m.addAction(_("Personnaliser la barre…"), self.fenetre.personnaliser_barre)
        m.exec(pos)

    def _style_barre(self, cle, val):
        self.params[cle] = val
        self.params.enregistrer()
        self.fenetre.reconstruire_barres()

    def couper_son_fin(self, cid):
        """Le plan de son s'arrête avec la vidéo (fin du dernier plan vidéo)."""
        c = self.projet.clip(cid)
        fin_v = max([fin_clip(x) for x in self.projet.clips_piste("video")] or [0.0])
        if not c or fin_v <= c["debut"] or fin_clip(c) <= fin_v + 0.01:
            self.encart.message(_("Ce son s'arrête déjà avant la fin de la vidéo."))
            return
        self.couper_son_a(cid, fin_v)

    def couper_son_a(self, cid, t):
        c = self.projet.clip(cid)
        if not c or not (c["debut"] + 0.1 < t < fin_clip(c)):
            self.encart.message(_("Placez la ligne rouge sur le plan de son, à l'endroit où il doit s'arrêter."))
            return
        self.projet.marquer()
        v = float(c.get("vitesse", 1.0) or 1.0)
        c["src_fin"] = round(c["src_debut"] + (t - c["debut"]) * v, 3)
        c.setdefault("fondu_sortie", 1.5)
        self.rafraichir()
        self.encart.message(_("Son coupé à {t}, avec un fondu de sortie (réglable dans l'Inspecteur).", t=_tc(t)))

    def _maj_images_zone(self):
        n = self.timeline.images_zone()
        try:
            self.b_suppr_images.setEnabled(n > 0)
            self.b_suppr_images.setText(_("Supprimer {n} image(s)", n=n) if n else _("Supprimer ces images"))
        except (RuntimeError, AttributeError):
            pass

    def _aller_fin(self):
        fin = self.projet.duree()
        self.timeline.aller_a(fin)
        x = int(MARGE_G_TL() + fin * self.timeline.pps - self.timeline.viewport().width() * 0.8)
        self.timeline.horizontalScrollBar().setValue(max(0, x))

    def replier_gauche(self, replie=None):
        """Colonne des médias : complète, ou repliée en une colonne d'icônes (place gagnée pour l'image) ; mémorisé."""
        if replie is None:
            replie = self.params.get("colonne_gauche", "complet") != "icones"
        self.params["colonne_gauche"] = "icones" if replie else "complet"
        self.params.enregistrer()
        self._appliquer_gauche()

    def _appliquer_gauche(self):
        replie = self.params.get("colonne_gauche", "complet") == "icones"
        self.gauche_complet.setVisible(not replie)
        self.gauche_icones.setVisible(replie)
        tailles = self.split_h.sizes()
        if replie:
            self.gauche.setMaximumWidth(72)
            self.gauche.setMinimumWidth(72)
            if tailles and tailles[0] > 72:
                tailles[1] += tailles[0] - 72
                tailles[0] = 72
        else:
            self.gauche.setMinimumWidth(150)
            self.gauche.setMaximumWidth(16777215)
            if tailles and tailles[0] < 150:
                tailles[1] -= 240 - tailles[0]
                tailles[0] = 240
        if tailles:
            self.split_h.setSizes(tailles)

    def basculer_volet(self):
        mode = self.params.get("volet", "complet")
        suivant = {"complet": "icones", "icones": "masque", "masque": "complet"}[mode]
        self.params["volet"] = suivant
        self.params.enregistrer()
        self.appliquer_volet()

    def _ouvrir_volet(self, onglet):
        self.params["volet"] = "complet"
        self.params.enregistrer()
        self.appliquer_volet()
        self.volet.setCurrentIndex(onglet)

    def appliquer_volet(self):
        mode = self.params.get("volet", "complet")
        self.volet.setVisible(mode == "complet")
        self.volet_icones.setVisible(mode == "icones")
        tailles = self.split_h.sizes()
        if len(tailles) == 4:
            if mode == "complet" and tailles[2] < 120:
                tailles[1] -= 340 - tailles[2]
                tailles[2] = 340
            if mode == "icones":
                tailles[1] += tailles[3] - 78
                tailles[3] = 78
            self.split_h.setSizes(tailles)

    # ---------------------------------------------------------------- transport
    def _transport(self):
        w = QFrame()
        w.setStyleSheet("QFrame{background:%s;border-top:1px solid %s}" % (theme.COULEURS["surface"], theme.COULEURS["bord_leger"]))
        from .widgets import FluxLayout                  # 0.9.55 (garde-fou G7) : passe à la ligne sur un écran étroit
        h = FluxLayout(w, marge=8, espace=2)
        self.lbl_temps = QLabel("0:00.0")
        self.lbl_temps.setStyleSheet("font-family:Consolas,monospace;font-size:14px;font-weight:600")
        h.addWidget(self.lbl_temps)
        for ic, aide, f in (("debut", _("Début (Origine)"), lambda: self.aller_a(0)), ("image_prec", _("Image précédente (←)"), lambda: self.aller_a(self.timeline.position - 1 / self.projet.cadence))):
            h.addWidget(self._petit(ic, aide, f))
        self.b_lecture = self._petit("lecture", _("Lecture / pause (Espace)"), self.lecture_auto)
        self.b_lecture.setIconSize(QSize(30, 30))
        h.addWidget(self.b_lecture)
        self.b_lire_rendu = QToolButton()
        self.b_lire_rendu.setText("▶✦")
        self.b_lire_rendu.setAutoRaise(True)
        self.b_lire_rendu.setStyleSheet("QToolButton{font-weight:700;color:%s}" % theme.COULEURS["accent"])
        self.b_lire_rendu.setToolTip(_("Lire avec les effets : PhilCut prépare les 15 secondes à partir du curseur (effets, transitions, "
                                       "incrustations, textes, son mélangé) puis les lit ici même."))
        self.b_lire_rendu.clicked.connect(lambda: self.lire_rendu())
        h.addWidget(self.b_lire_rendu)
        for ic, aide, f in (("image_suiv", _("Image suivante (→)"), lambda: self.aller_a(self.timeline.position + 1 / self.projet.cadence)), ("fin", _("Fin"), lambda: self.aller_a(self.projet.duree()))):
            h.addWidget(self._petit(ic, aide, f))
        b_boucle = self._petit("boucle", _("Lire en boucle"), lambda: None)
        b_boucle.setCheckable(True)
        b_boucle.toggled.connect(lambda on: setattr(self.apercu, "boucle", on))
        h.addWidget(b_boucle)
        # son de l'aperçu : tout couper, ou écouter une seule piste (la voix off seule, par exemple)
        self.b_son = QToolButton()
        self.b_son.setIcon(icone("volume", theme.COULEURS["texte"]))
        self.b_son.setIconSize(QSize(22, 22))
        self.b_son.setAutoRaise(True)
        self.b_son.setToolTip(_("Son de l'aperçu : clic pour couper / remettre ; flèche pour choisir les pistes écoutées (vidéo, musique, voix)"))
        self.b_son.setPopupMode(QToolButton.MenuButtonPopup)
        self.b_son.clicked.connect(lambda: self._son(None))
        ms = QMenu(self.b_son)
        self._actions_son = {}
        for piste, lib in (("video", _("Son des plans vidéo")), ("audio", _("Musique")), ("voix", _("Voix off"))):
            a = ms.addAction(lib)
            a.setCheckable(True)
            a.setChecked(True)
            a.toggled.connect(lambda on, p=piste: self.apercu.couper_son(p, not on))
            self._actions_son[piste] = a
        ms.addSeparator()
        ms.addAction(_("Ecouter seulement la voix off"), lambda: self._seulement("voix"))
        ms.addAction(_("Ecouter seulement la musique"), lambda: self._seulement("audio"))
        ms.addAction(_("Tout réentendre"), lambda: self._seulement(None))
        self.b_son.setMenu(ms)
        h.addWidget(self.b_son)
        self.b_mix = QToolButton()               # 1.4.63 : table de mixage
        self.b_mix.setText(_("Mixage"))
        self.b_mix.setAutoRaise(True)
        self.b_mix.setCheckable(True)
        self.b_mix.setToolTip(_("Table de mixage : volume, gauche / droite, vu-mètre, muet, solo et effets de chaque piste"))
        self.b_mix.toggled.connect(self.montrer_mixage)
        h.addWidget(self.b_mix)
        self.b_fidele = QToolButton()
        self.b_fidele.setIcon(icone("effets", theme.COULEURS["texte"]))
        self.b_fidele.setIconSize(QSize(22, 22))
        self.b_fidele.setAutoRaise(True)
        self.b_fidele.setCheckable(True)
        self.b_fidele.setChecked(bool(self.params.get("apercu_fidele", True)))
        self.b_fidele.setToolTip(_("Image fidèle à l'arrêt : quand la lecture est en pause, l'image affichée est calculée avec les effets, "
                                   "transitions, textes et Goodies (moins d'une seconde). Décochez sur un poste lent."))
        self.b_fidele.toggled.connect(self.apercu.regler_fidele)
        h.addWidget(self.b_fidele)
        self.b_prepa = QToolButton()
        self.b_prepa.setIcon(icone("synchro", theme.COULEURS["texte"]))
        self.b_prepa.setIconSize(QSize(22, 22))
        self.b_prepa.setAutoRaise(True)
        self.b_prepa.setCheckable(True)
        self.b_prepa.setChecked(bool(self.params.get("preparation_auto", True)))
        self.b_prepa.setToolTip(_("Préparation automatique de la lecture (barre rouge / verte au-dessus de la timeline) : les passages avec "
                                  "effets sont rendus en arrière-plan et la lecture les montre. Décochez sur un poste lent."))
        self.b_prepa.toggled.connect(lambda on: self.preparation.regler(on))
        h.addWidget(self.b_prepa)
        h.addWidget(self._petit("image", _("Enregistrer l'image affichée (PNG, pleine définition)"), self.extraire_image))
        self.lbl_duree = QLabel("")
        self.lbl_duree.setStyleSheet("color:%s" % theme.COULEURS["texte2"])
        h.addWidget(self.lbl_duree)
        b_rendu = QPushButton(_("Aperçu rendu"))
        b_rendu.setToolTip(_("Exporte en petit les 10 secondes autour du curseur, avec tous les effets, et l'ouvre."))
        b_rendu.clicked.connect(self.apercu_rendu)
        h.addWidget(b_rendu)
        return w

    def _son(self, coupe=None):
        self.apercu.couper_son(None, coupe)
        self.b_son.setIcon(icone("muet" if self.apercu.muet_general else "volume", theme.COULEURS["texte"]))

    def _seulement(self, piste):
        for p, a in self._actions_son.items():
            a.setChecked(piste is None or p == piste)
        if self.apercu.muet_general:
            self._son(False)

    def _menu_apercu(self, pos):
        m = QMenu(self)
        m.addAction(icone("image", theme.COULEURS["texte"]), _("Enregistrer cette image (PNG, pleine définition)…"), self.extraire_image)
        m.addAction(_("Lecture / pause"), self.lecture_auto)
        a_eff = m.addAction(_("Lire avec les effets quand il y en a (petite préparation)"))
        a_eff.setCheckable(True)
        a_eff.setChecked(bool(self.params.get("lecture_effets", True)))
        a_eff.toggled.connect(lambda on: self.params.__setitem__("lecture_effets", on))
        m.addAction(_("Aperçu rendu (avec les effets)"), self.apercu_rendu)
        m.addSeparator()
        m.addAction(icone("recadrer", theme.COULEURS["texte"]), _("Tracer une zone à flouter, pixelliser ou cacher…"), self.tracer_zone)
        m.addAction(_("Figer l'image ici (cadre photo, légende)…"), self.figer_image)
        m.addAction(_("Bruitage ici…"), self.bruitage)
        m.addAction(_("Tampon vidéo à cet instant…"), self.tampons)
        m.addSeparator()
        fen = self.window()
        if hasattr(fen, "remplir_fabrique"):                  # le même menu que la barre : un seul endroit à apprendre
            fen.remplir_fabrique(m.addMenu(icone("fabrique", theme.COULEURS["texte"]), _("Fabrique IA")), self)
        m.addSeparator()
        m.addAction(icone("goodies", theme.COULEURS["texte"]), _("Goodies (instruments, carte du trajet, vent, compteurs…)…"),
                    lambda: self.outil("goodies"))
        m.exec(self.apercu.viewport().mapToGlobal(pos))

    def extraire_image(self):
        """Enregistre l'image sous le curseur, depuis le rush d'origine (pleine définition)."""
        t = self.timeline.position
        c = self.projet.clip_a(t, "video")
        m = self.projet.media(c["media"]) if c else None
        if not m:
            QMessageBox.information(self, _("Image"), _("Placez le curseur sur un plan vidéo."))
            return
        src = c["src_debut"] + (t - c["debut"]) * c.get("vitesse", 1.0)
        dossier = self.params.get("dossier_images") or dossier_systeme("images")
        nom = f"{os.path.splitext(m['nom'])[0]}_{src:.2f}s.png".replace(".", "_", 1)
        chemin, _f = QFileDialog.getSaveFileName(self, _("Enregistrer l'image"), os.path.join(dossier, nom), "PNG (*.png);;JPEG (*.jpg)")
        if not chemin:
            return
        self.params["dossier_images"] = os.path.dirname(chemin)
        self.params.enregistrer()
        largeur = int((m.get("fiche") or {}).get("largeur") or 3840)
        try:
            from . import moteur
            png = moteur.image(m["chemin"], src, largeur)
            if chemin.lower().endswith((".jpg", ".jpeg")):
                pm = QPixmap()
                pm.loadFromData(png)
                pm.save(chemin, "JPG", 95)
            else:
                with open(chemin, "wb") as f:
                    f.write(png)
            self.encart.message(_("Image enregistrée : {f}", f=chemin))
        except Exception as e:      # noqa: BLE001
            QMessageBox.warning(self, _("Image"), str(e))

    def _petit(self, ic, aide, f):
        b = QToolButton()
        b.setIcon(icone(ic, theme.COULEURS["texte"]))
        b.setIconSize(QSize(22, 22))
        b.setToolTip(aide)
        b.setAutoRaise(True)
        b.clicked.connect(f)
        return b

    def _etat_lecture(self, on):
        self.b_lecture.setIcon(icone("pause" if on else "lecture", theme.COULEURS["texte"]))
        if self.mixage is not None:
            self.mixage.suivre(on)

    def montrer_mixage(self, on=True):
        """1.4.63 : la table de mixage sous l'aperçu (repliable, détachable en fenêtre)."""
        if on and self.mixage is None:
            from .table_mixage import TableMixage
            self.mixage = TableMixage(self)
            self._vc.addWidget(self.mixage)
        if self.mixage is not None:
            if on:
                self.mixage.remplir()
                if self.mixage.isWindow():
                    self.mixage.raise_()
            elif self.mixage.isWindow():
                self.mixage.rattacher()
            self.mixage.setVisible(on)
        if self.b_mix.isChecked() != on:
            self.b_mix.blockSignals(True)
            self.b_mix.setChecked(on)
            self.b_mix.blockSignals(False)

    def _temps(self, t):
        m, s = divmod(t, 60)
        self.lbl_temps.setText(f"{int(m)}:{s:04.1f}")
        f = self.window()
        if hasattr(f, "maj_son") and self.projet.d.get("son_mesure"):      # 1.4.1 : volume à la ligne rouge
            f.maj_son(self, t)

    def _curseur(self, t):
        if not self.apercu.en_lecture:
            self.apercu.aller_a(t)
        self._temps(t)
        cib = self.inspecteur._cible
        if cib and not self.apercu.en_lecture:          # élément animé : les curseurs suivent la ligne rouge
            el = self.projet.clip(cib[1]) if cib[0] == "clip" else next((x for x in self.projet.titres + self.projet.goodies if x["id"] == cib[1]), None)
            if el is not None and el.get("cles"):
                if not hasattr(self, "_minut_insp"):
                    self._minut_insp = QTimer(self)
                    self._minut_insp.setSingleShot(True)
                    self._minut_insp.setInterval(150)
                    self._minut_insp.timeout.connect(lambda: self.inspecteur.montrer_selection([self.inspecteur._cible[1]]) if self.inspecteur._cible else None)
                self._minut_insp.start()
        if self.catalogue.isVisible():
            c = self.projet.clip_a(t, "video")
            if c and (c["media"], round(c["src_debut"], 1), round(c["src_fin"], 1)) != self.catalogue.fabrique.cle:
                self.catalogue.actualiser()

    def aller_a(self, t):
        self.apercu.pause()
        self.timeline.aller_a(max(0.0, min(t, self.projet.duree())))

    # ---------------------------------------------------------------- etat
    def _completer_medias(self):
        """1.4.33 (Philippe, 02/12 : pas d'images sur la timeline pour les plans créés) : un média posé par une création
        (assistant, séquence IA, motion, intro…) reçoit comme un fichier importé sa bande de vignettes, sa copie légère et
        sa forme d'onde, en tâche de fond."""
        en_cours = self.__dict__.setdefault("_medias_en_cours", set())
        essayes = self.__dict__.setdefault("_medias_essayes", set())
        for m in list(self.projet.medias):
            # 1.4.216 (Philippe, 27/12 : « on ne voit plus la forme d'onde » après « Garder ») : un son créé reçoit aussi son onde
            audio = m.get("genre") == "audio"
            if not (audio and not m.get("onde") or m.get("genre") == "video" and not m.get("vignettes")) \
                    or m["id"] in en_cours or m["id"] in essayes:
                continue
            chemin = m.get("chemin") or ""
            if not os.path.exists(chemin):
                continue
            en_cours.add(m["id"])
            essayes.add(m["id"])                             # un seul essai par média et par session : jamais de boucle
            if audio:
                t = Tache(lambda _t, chemin=chemin: {"onde": moteur.forme_onde(chemin)}, _("Images de la timeline"))
            else:
                t = Tache(lambda tache, chemin=chemin: importer_media(tache, chemin, self.params), _("Images de la timeline"))
            t.interruptible = True                           # un confort : jamais une raison de retenir la fermeture
            self.taches.append(t)

            def fini(r, e, m=m, t=t):
                en_cours.discard(m["id"])
                if t in self.taches:
                    self.taches.remove(t)
                if e or not r:
                    return
                for k in ("proxy", "vignettes", "niveaux"):
                    if r.get(k) and not m.get(k):
                        m[k] = r[k]
                if r.get("onde") and not m.get("onde"):
                    m["onde"] = r["onde"]
                try:
                    self.timeline.reconstruire()
                    self.biblio.remplir(self.projet)
                except RuntimeError:                         # fenêtre fermée entre-temps
                    pass
            t.fini.connect(fini)
            t.start()

    def rafraichir(self):
        if hasattr(self, "preparation"):
            self.preparation.revoir()
        self._completer_medias()
        self.timeline.reconstruire()
        self.apercu.aller_a(self.timeline.position, forcer=True)
        self.lbl_duree.setText(_("Durée : {d} · {f}", d=moteur.duree_texte(self.projet.duree()), f=self.projet.format))
        self.titre_change.emit()

    def _preparation_change(self):
        self.timeline.viewport().update()
        prets, n = self.preparation.resume()
        if hasattr(self, "b_prepa"):
            self.b_prepa.setToolTip(_("Préparation automatique de la lecture : {p} passage(s) prêt(s) sur {n}. Barre au-dessus de la "
                                      "timeline : rouge = à préparer, orange = en cours, vert = prêt (la lecture montre les effets).", p=prets, n=n))

    def _modifie(self):
        if hasattr(self, "preparation"):
            self.preparation.revoir()
        self.projet.modifie = True
        self.lbl_duree.setText(_("Durée : {d} · {f}", d=moteur.duree_texte(self.projet.duree()), f=self.projet.format))
        self.apercu.aller_a(self.timeline.position, forcer=True)
        self.titre_change.emit()

    def _bouton_historique(self, ic, texte, f, aide, annuler):
        """Annuler / Rétablir avec la liste des actions : on voit ce qui sera annulé ; un clic annule jusque-là."""
        b = self._bouton(ic, texte, f, aide)
        b.setPopupMode(QToolButton.MenuButtonPopup)
        m = QMenu(b)

        def remplir():
            m.clear()
            annul, retab = self.projet.historique()
            liste = annul if annuler else retab
            if not liste:
                m.addAction(_("Rien à annuler") if annuler else _("Rien à rétablir")).setEnabled(False)
                return
            for i, lib in enumerate(liste[:20]):
                m.addAction(f"{i + 1}. {lib}", lambda n=i + 1: self._plusieurs(annuler, n))
        m.aboutToShow.connect(remplir)
        b.setMenu(m)
        return b

    def _plusieurs(self, annuler, n):
        for _i in range(n):
            if not (self.projet.annuler() if annuler else self.projet.refaire()):
                break
        self.rafraichir()
        self.encart.message(_("{n} action(s) annulée(s).", n=n) if annuler else _("{n} action(s) rétablie(s).", n=n), 3000)

    def annuler(self):
        a = (self.projet.historique()[0] or [""])[0]
        if self.projet.annuler():
            self.rafraichir()
            self.encart.message(_("Annulé : {a}", a=a), 3000)

    def refaire(self):
        a = (self.projet.historique()[1] or [""])[0]
        if self.projet.refaire():
            self.rafraichir()
            self.encart.message(_("Rétabli : {a}", a=a), 3000)

    def _selection(self, ids):
        self.inspecteur.montrer_selection(ids)
        self._ids_ctx = list(ids or [])                    # barre des outils : refaite après coup, hors du signal en cours
        m = getattr(self, "_minuterie_ctx", None)
        if m is not None:
            m.start(0)
        # 1.4.62 : le plan vidéo choisi a son cadre dans l'aperçu (déplacer, taille, rotation)
        cs = [self.projet.clip(i) for i in ids or []]
        cs = [c for c in cs if c and c["piste"].startswith("video")]
        self.apercu.plan_choisi = cs[0]["id"] if len(cs) == 1 else None
        try:
            self.apercu._dessiner_calques()
        except Exception:      # noqa: BLE001 : l'aperçu se redessinera au prochain rendu
            pass

    def actions_contexte(self, ids):
        """1.4.78 : [(libellé, bulle, fonction)] des gestes proposés en bas pour la sélection."""
        cs = [self.projet.clip(i) for i in ids or []]
        cs = [c for c in cs if c]
        if len(cs) != 1:
            return [(_("Supprimer"), _("Retirer la sélection"), lambda: self.outil("supprimer"))] if cs else []
        c = cs[0]
        cid = c["id"]
        genre = (self.projet.media(c.get("media")) or {}).get("genre")
        com = [(_("Couper"), _("Couper au curseur (C)"), lambda: self.outil("couper"))]
        if genre == "video":
            return com + [
                (_("Vitesse"), _("Ralenti, accéléré, courbes de vitesse"), lambda: self.outil("vitesse")),
                (_("Caméra"), _("Mouvement de caméra d'un geste (travelling, panoramique, zoom cinéma)"), lambda: self.poser_effet(cid, "camera")),
                (_("Effets"), _("Les effets du plan"), lambda: self.outil("effets")),
                (_("Sur un objet…"), _("Un effet qui suit un objet (flou, pixels, lumière…)"), lambda: self.effet_sur_objet(self.projet.clip(cid))),
                (_("Mise au point…"), _("Choisir après coup ce qui est net"), lambda: self.mise_au_point(self.projet.clip(cid))),
                (_("Visages nets…"), _("Chaque visage refait net puis recollé, sur tout le plan"), lambda: self.personnages(self.projet.clip(cid), "nets")),
                (_("Effacer un objet…"), _("Un objet suivi et effacé du plan"), lambda: self.effacer_objet_video(self.projet.clip(cid))),
                (_("Cadrage"), _("Remplir, bandes, fond flou, suivre"), lambda: self.outil("recadrer")),
                (_("Stabiliser"), _("Plan filmé à la main"), lambda: self.outil("stabiliser")),
                (_("Supprimer"), _("Retirer le plan et refermer le trou"), lambda: self.outil("supprimer"))]
        if genre == "image":
            return com + [
                (_("Caméra"), _("Mouvement de caméra d'un geste (travelling, panoramique, zoom cinéma)"), lambda: self.poser_effet(cid, "camera")),
                (_("Relief 2,5D…"), _("La photo bouge comme en 3D grâce à sa carte de profondeur (Effets IA › Vidéo)"),
                 lambda: self.atelier_ia("video")),
                (_("Effets"), _("Les effets du plan"), lambda: self.outil("effets")),
                (_("Atelier image…"), _("Retoucher l'image"), lambda: self.atelier_image(cid)),
                (_("Beauté…"), _("Yeux, dents, visage, maquillage léger"), lambda: self.personnages(self.projet.clip(cid), "beaute")),
                (_("Silhouette…"), _("Affiner, allonger les jambes"), lambda: self.personnages(self.projet.clip(cid), "silhouette")),
                (_("Supprimer"), _("Retirer le plan et refermer le trou"), lambda: self.outil("supprimer"))]
        if genre == "audio":
            return com + [(_("Voix et son"), _("Embellir, débruiter, volume"), lambda: self.outil("voix")),
                          (_("Atelier son…"), _("Retoucher le son"), lambda: self.atelier_son(cid)),
                          (_("Supprimer"), _("Retirer le plan"), lambda: self.outil("supprimer"))]
        return com + [(_("Supprimer"), _("Retirer le plan"), lambda: self.outil("supprimer"))]

    def _maj_barre_ctx_differee(self):
        try:
            self._maj_barre_ctx(getattr(self, "_ids_ctx", []))
        except (RuntimeError, Exception):      # noqa: BLE001 : la barre est un raccourci, jamais bloquante
            pass

    def _maj_barre_ctx(self, ids):
        from PySide6.QtWidgets import QToolButton
        if not hasattr(self, "barre_ctx") or self.params.get("barre_contexte", True) is False:
            return
        actions = self.actions_contexte(ids)
        self._actions_ctx = [a[2] for a in actions]
        boutons = getattr(self, "_boutons_ctx", None)
        if boutons is None:                       # 12 boutons faits une fois, réutilisés (rien n'est détruit en cours de route)
            boutons = self._boutons_ctx = []
            for k in range(12):
                b = QToolButton()
                b.setAutoRaise(True)
                b.clicked.connect(lambda _c=False, k=k: self._action_ctx(k))
                self._lay_ctx.addWidget(b)
                boutons.append(b)
            # 1.4.190 (Philippe, 23/12 : « c'est sympa mais illisible, regarde les boutons ») : ceux qui n'ont pas la place vont dans « Plus »
            self._b_plus_ctx = QToolButton()
            self._b_plus_ctx.setText(_("Plus ▾"))
            self._b_plus_ctx.setAutoRaise(True)
            self._b_plus_ctx.clicked.connect(lambda _c=False: self._menu_plus_ctx())
            self._lay_ctx.addWidget(self._b_plus_ctx)
            self._lay_ctx.addStretch(1)
        for k, b in enumerate(boutons):
            if k < len(actions):
                b.setText(actions[k][0])
                b.setToolTip(actions[k][1])
        self.barre_ctx.setVisible(bool(actions))
        self._ranger_ctx()

    def _ranger_ctx(self):
        """Seulement des boutons lisibles en entier ; les autres dans le menu « Plus »."""
        boutons = getattr(self, "_boutons_ctx", None)
        if not boutons:
            return
        n, esp = len(getattr(self, "_actions_ctx", [])), self._lay_ctx.spacing()
        large = [b.sizeHint().width() + esp for b in boutons[:n]]
        place, plus = self.barre_ctx.width() - 10, self._b_plus_ctx.sizeHint().width() + esp
        montres = n
        if sum(large) > place:
            montres, total = 0, plus
            while montres < n and total + large[montres] <= place:
                total += large[montres]
                montres += 1
        self._montres_ctx = montres
        for k, b in enumerate(boutons):
            b.setVisible(k < montres)
        self._b_plus_ctx.setVisible(montres < n)

    def _menu_plus_ctx(self, ouvrir=True):
        m = QMenu(self)
        m.setToolTipsVisible(True)
        for k in range(self._montres_ctx, len(self._actions_ctx)):
            a = m.addAction(self._boutons_ctx[k].text(), lambda k=k: self._action_ctx(k))
            a.setToolTip(self._boutons_ctx[k].toolTip())
        if ouvrir:
            m.exec(self._b_plus_ctx.mapToGlobal(self._b_plus_ctx.rect().bottomLeft()))
        return m

    def _action_ctx(self, k):
        fs = getattr(self, "_actions_ctx", [])
        if k < len(fs):
            fs[k]()

    def _plan_transforme(self, c, **v):
        """1.4.62 : un plan déplacé, agrandi ou tourné dans l'aperçu."""
        self.projet.marquer()
        c.setdefault("incrust", {}).update(v)
        self._modifie()
        if self.inspecteur._cible and self.inspecteur._cible[1] == c["id"]:
            self.inspecteur.montrer_selection([c["id"]])

    def _calque_rotation(self, ident, angle):
        c = self.projet.clip(ident)
        if c:
            self._plan_transforme(c, rotation=float(angle))

    def _calque_deplace(self, ident, x, y):
        """Un texte ou un Goodie déplacé à la souris dans l'image (1.4.62 : ou un plan vidéo)."""
        c = self.projet.clip(ident)
        if c:
            import math
            from . import transfo as TF
            v = TF.valeurs(c)
            L, H = self.projet.taille
            w, h = TF.taille_sortie(v, L, H)
            a = math.radians(float(v.get("rotation") or 0))
            rw = abs(w * math.cos(a)) + abs(h * math.sin(a))
            rh = abs(w * math.sin(a)) + abs(h * math.cos(a))
            nx = 0.5 if abs(L - rw) < 1 else (x * L - rw / 2) / (L - rw)
            ny = 0.5 if abs(H - rh) < 1 else (y * H - rh / 2) / (H - rh)
            self._plan_transforme(c, x=round(max(-1.0, min(2.0, nx)), 4), y=round(max(-1.0, min(2.0, ny)), 4))
            return
        for e in self.projet.titres + self.projet.goodies:
            if e["id"] == ident:
                self.projet.marquer()
                if e.get("genre") == "zone":
                    from . import zones as Z
                    t = self.timeline.position
                    if (e.get("suivi") or {}).get("positions") and not (QApplication.keyboardModifiers() & Qt.ShiftModifier):
                        _x, _y, l, h = Z.rect_a(e, t)
                        Z.corriger_ici(e, x, y, l, h, t)      # suivie : on corrige ici, la correction s'estompe autour
                        self.encart.message(_("Suivi corrigé à {t} (la correction s'estompe sur 0,6 s autour). Avancez image par image "
                                              "(→) et corrigez de même là où elle décroche ; Maj + glisser déplace toute la trajectoire.",
                                              t=_tc(t)), 8000)
                    else:
                        Z.deplacer(e, x, y, t)
                else:
                    from . import cles as K
                    K.regler(e, self.timeline.position, x=x, y=y)        # animé : image clef à la ligne rouge
                    self.timeline.reconstruire()
                self._modifie()
                if self.inspecteur._cible and self.inspecteur._cible[1] == ident:
                    self.inspecteur.montrer_selection([ident])
                return

    def transformer_voix(self, c=None):
        """0.9.75 : voix plus grave, plus aiguë, masculine, féminine… (ce poste ou IA cloud) ; une fenêtre par plan."""
        c = c or self._clip_selectionne()
        if not c:
            self.encart.message(_("Cliquez d'abord le plan dont la voix est à transformer."), 5000)
            return None
        from .dialogues_voix_transfo import DialogueVoixTransfo
        from .widgets import non_bloquante
        return non_bloquante(self, "voix_transfo_" + c["id"], lambda: DialogueVoixTransfo(self, c))

    def autotune(self, c):
        """Vraie correction de justesse : le plan passe sur un nouveau fichier corrigé ; l'original est gardé."""
        from .dialogues_voix import DialogueAutotune
        m = self.projet.media(c["media"]) or {}
        if not m.get("chemin"):
            return
        d = DialogueAutotune(self, m["chemin"], self.params, c["src_debut"], c["src_fin"] - c["src_debut"])
        if d.exec() != QDialog.Accepted or not d.resultat:
            return
        from . import moteur
        fiche = moteur.sonder(d.resultat)
        self.projet.marquer()
        nm = self.projet.ajouter_media(d.resultat, fiche)
        nm["onde"] = m.get("onde") or []
        c.setdefault("media_origine", c["media"])
        c["media"] = nm["id"]
        c["nom"] = nm["nom"]
        self.biblio.remplir(self.projet)
        self.rafraichir()
        self.inspecteur.montrer_clip(c["id"])
        self.encart.message(_("Autotune appliqué : le plan utilise la version corrigée (l'original reste dans les médias)."), 6000)

    def annuler_autotune(self, c):
        if not c.get("media_origine"):
            return
        self.projet.marquer()
        c["media"] = c.pop("media_origine")
        c["nom"] = (self.projet.media(c["media"]) or {}).get("nom", c.get("nom"))
        self.rafraichir()
        self.inspecteur.montrer_clip(c["id"])

    def _calque_taille(self, ident, facteur):
        """Molette sur un texte ou un Goodie dans l'image : plus grand ou plus petit (1.4.62 : ou un plan vidéo)."""
        c = self.projet.clip(ident)
        if c:
            from . import transfo as TF
            self._plan_transforme(c, echelle=round(max(0.05, min(3.0, TF.valeurs(c)["echelle"] * facteur)), 4))
            return
        for e in self.projet.titres + self.projet.goodies:
            if e["id"] == ident and e.get("genre") == "zone":
                from . import zones as Z
                x, y, l, h = Z.rect_a(e, self.timeline.position)
                self.inspecteur._marquer(("taille", ident))
                Z.redimensionner(e, x, y, min(1.0, l * facteur), min(1.0, h * facteur), self.timeline.position)
                self._modifie()
                self.inspecteur.montrer_selection([ident])
                return
            if e["id"] == ident:
                self.inspecteur._marquer(("taille", ident))
                defaut = 1.0 if e in self.projet.titres else 0.22
                if e in self.projet.titres and e.get("cles"):           # texte animé : image clef à la ligne rouge
                    from . import cles as K
                    v = K.valeurs_a(e, self.timeline.position)["taille"]
                    K.regler(e, self.timeline.position, taille=round(min(4.0, max(0.2, v * facteur)), 3))
                    self.timeline.reconstruire()
                else:
                    e["taille"] = round(min(4.0 if e in self.projet.titres else 0.9, max(0.2 if e in self.projet.titres else 0.05, float(e.get("taille", defaut)) * facteur)), 3)
                self._modifie()
                if self.inspecteur._cible and self.inspecteur._cible[1] == ident:
                    self.inspecteur.montrer_selection([ident])
                return

    # ---------------------------------------------------------------- zones tracées (flou, mosaïque, cache…)
    def _zone(self, ident):
        return next((g for g in self.projet.goodies if g["id"] == ident and g.get("genre") == "zone"), None)

    def _calque_cadre(self, ident, x, y, l, h):
        """Une zone redimensionnée à la souris par un de ses coins."""
        z = self._zone(ident)
        if z:
            from . import zones as Z
            self.projet.marquer()
            if (z.get("suivi") or {}).get("positions") and not (QApplication.keyboardModifiers() & Qt.ShiftModifier):
                Z.corriger_ici(z, x, y, l, h, self.timeline.position)
            else:
                Z.redimensionner(z, x, y, l, h, self.timeline.position)
            self._modifie()
            self._ouvrir_volet(1)
            self.inspecteur.montrer_selection([ident])

    def tracer_zone(self):
        """Tracer à la souris, dans l'image, une zone à flouter, pixelliser, cacher…"""
        if not self.projet.clip_a(self.timeline.position, "video"):
            self.encart.message(_("Placez la ligne rouge sur un plan vidéo, puis tracez la zone dans l'image."))
            return
        if self.apercu.en_lecture:
            self.apercu.pause()
        self._zone_a_corriger = None
        self.apercu.tracer_zone(True)
        self.encart.message(_("Tracez la zone dans l'image : cliquez à un coin et tirez jusqu'au coin opposé (Echap : abandonner)."))

    def retracer_zone(self, z):
        t = self.timeline.position
        if not (z["debut"] <= t < z["fin"]):
            self.encart.message(_("Placez la ligne rouge pendant la zone, au moment où le suivi se trompe, puis retracez-la."))
            return
        if self.apercu.en_lecture:
            self.apercu.pause()
        self._zone_a_corriger = z["id"]
        self.apercu.tracer_zone(True)
        self.encart.message(_("Retracez la zone à sa bonne place : le suivi sera refait à partir d'ici (Echap : abandonner)."))

    def _zone_tracee(self, x, y, l, h):
        from . import zones as Z
        corr = getattr(self, "_zone_a_corriger", None)
        self._zone_a_corriger = None
        if l <= 0:
            self.encart.message(_("Tracé abandonné."))
            return
        t = self.timeline.position
        if corr:
            z = self._zone(corr)
            if z:
                self.suivre_zone(z, depuis=t, depart=(x, y, l, h))
            return
        c = self.projet.clip_a(t, "video")
        jaune = self.timeline.zone_valide()
        self.projet.marquer()
        if jaune:                       # une partie jaune : la zone couvre exactement cette partie
            z = Z.nouvelle(jaune[0], jaune[1], x, y, l, h)
            sur = _("sur la partie jaune")
        else:
            fin = fin_clip(c) if c else t + 5.0
            z = Z.nouvelle(t, max(t + 0.5, fin), x, y, l, h)
            sur = _("jusqu'à la fin du plan (astuce : faites d'abord une partie jaune pour limiter la zone)")
        z["t_trace"] = round(t, 3)      # le suivi part de l'image où elle a été tracée, en avant et en arrière
        self.projet.goodies.append(z)
        self.timeline.reconstruire()
        self._modifie()
        self._ouvrir_volet(1)
        self.inspecteur.montrer_selection([z["id"]])
        self.encart.message(_("Zone posée de {a} à {b}, {s}. Changez l'effet dans l'Inspecteur ; « Suivre ce qu'elle couvre » "
                              "la fait bouger avec le visage ou l'objet.", a=_tc(z["debut"]), b=_tc(z["fin"]), s=sur))

    def suivre_zone(self, z, depuis=None, depart=None, methode="local"):
        """Analyse de l'image : la zone suit ce qu'elle couvre (en arrière-plan, suivi dans le Centre d'activité). 0.9.85 :
        methode="cloud" = suivi précis par le cloud (SAM 3), prix demandé avant."""
        from . import zones as Z
        if methode == "cloud" and not self._accord_suivi_cloud(Z.duree_a_suivre(self.projet, z)):
            return
        self.projet.marquer()
        if depart is not None:          # correction : position retracée à l'instant `depuis`
            pos = (z.get("suivi") or {}).get("positions") or []
            gardes = [p for p in pos if p[0] < depuis - 0.02]
            z["suivi"] = {"media": (z.get("suivi") or {}).get("media"), "positions": gardes + [(round(depuis, 3),) + tuple(round(v, 4) for v in depart)]}
            if not gardes:
                z["suivi"] = None
                z["x"], z["y"], z["l"], z["h"] = (round(v, 4) for v in depart)
        projet = self.projet

        def travail(tache):
            return Z.suivre_zone(projet, z, depuis, progression=lambda f: tache.avancer(f), arret=lambda: tache.arret, methode=methode,
                                 params=self.params)
        t = Tache(travail, _("Suivi de la zone"))
        self.taches.append(t)
        self.encart.suivre(t, _("Analyse de l'image : la zone suit ce qu'elle couvre"))

        def fini(r, err, t=t):
            if t in self.taches:
                self.taches.remove(t)
            if err:
                self.encart.message(_("Suivi impossible : {e}", e=str(err)))
            else:
                n = len((z.get("suivi") or {}).get("positions") or [])
                self.encart.message(_("Zone suivie : {n} positions. Lisez le passage pour vérifier ; si elle décroche, « Corriger à la ligne "
                                      "rouge (retracer ici) ».", n=n))
            self.timeline.reconstruire()
            self._modifie()
            if self.inspecteur._cible == ("zone", z["id"]):
                self.inspecteur.montrer_selection([z["id"]])
        t.fini.connect(fini)
        t.start()

    def _accord_suivi_cloud(self, duree):
        from PySide6.QtWidgets import QMessageBox
        from . import generateurs_video as GV
        from . import suivi_cloud as SC
        if not GV.clef(self.params, "fal"):
            QMessageBox.information(self, _("Suivi précis"), _("Il faut une clef fal.ai (Préférences › Assistant et IA) pour le suivi précis "
                                                               "par le cloud."))
            return False
        if getattr(self, "_test_oui", None) is not None:
            return True
        return QMessageBox.question(self, _("Suivi précis"), _("Suivre précisément ce sujet par l'IA cloud (SAM 3, sur votre clef fal.ai) "
                                                               "pour environ {p} $ ({d:.0f} s) ?", p=SC.prix(duree), d=duree)) == QMessageBox.Yes

    def figer_zone(self, z):
        from . import zones as Z
        self.projet.marquer()
        Z.figer(z, self.timeline.position)
        self.timeline.reconstruire()
        self._modifie()
        self.inspecteur.montrer_selection([z["id"]])

    def _element_clique(self, clip_id, genre, i):
        """Clic sur une étiquette d'effet ou une transition dans la timeline : l'Inspecteur s'ouvre dessus."""
        self._ouvrir_volet(1)
        if genre == "calque":
            self.inspecteur.montrer_selection([clip_id])
        else:
            self.inspecteur.montrer_element(clip_id, genre, i)

    def agrandir_volet(self):
        """Le volet de droite dans une fenêtre à part, redimensionnable ; il revient à sa place à la fermeture."""
        w = self.volet.currentWidget()
        if w is None:
            return
        i = self.volet.currentIndex()
        titre, ic = self.volet.tabText(i), self.volet.tabIcon(i)
        d = QDialog(self)
        d.setWindowTitle(titre)
        d.setModal(False)
        d.resize(760, 640)
        lay = QVBoxLayout(d)
        lay.setContentsMargins(6, 6, 6, 6)
        self.volet.removeTab(i)
        lay.addWidget(w)
        w.show()                     # retiré d'un onglet, il restait caché : fenêtre noire

        def retour(*_a):
            w.setParent(None)
            self.volet.insertTab(i, w, ic, titre)
            self.volet.setCurrentIndex(i)
        d.finished.connect(retour)
        d.show()

    # ---------------------------------------------------------------- medias
    def importer(self, chemins=None):
        if not chemins:
            filtres = _("Vidéos, sons, images") + " (*.mp4 *.mov *.mkv *.m4v *.webm *.avi *.mts *.m2ts *.3gp *.mp3 *.wav *.m4a *.aac *.flac *.ogg *.jpg *.jpeg *.png *.webp *.heic);;" + _("Tous") + " (*)"
            from .widgets import ouvrir_fichiers
            chemins = ouvrir_fichiers(self, _("Importer des rushes, musiques ou images"), filtres, "videos", self.params)
        if not chemins:
            return
        self.params["dossier_rushes"] = os.path.dirname(chemins[0])
        self.params.enregistrer()
        self._file_import = list(chemins)
        self._importer_suivant()

    def _importer_suivant(self):
        if not self._file_import:
            self._fin_import()
            return
        chemin = self._file_import.pop(0)
        if not os.path.exists(chemin):
            self._importer_suivant()
            return
        t = Tache(lambda tache: importer_media(tache, chemin, self.params), _("Import"))
        self.taches.append(t)
        reste = len(self._file_import)
        self.encart.suivre(t, _("Import de {n}", n=os.path.basename(chemin)) + (_(" (+{r})", r=reste) if reste else ""))
        t.fini.connect(lambda r, e, chemin=chemin, t=t: self._importe(chemin, r, e, t))
        t.start()

    def _importe(self, chemin, r, e, t):
        if t in self.taches:
            self.taches.remove(t)
        if e:
            QMessageBox.warning(self, _("Import"), _("{f} : {e}", f=os.path.basename(chemin), e=e))
        else:
            self.projet.marquer()
            m = self.projet.ajouter_media(chemin, r["fiche"])
            m.update(proxy=r.get("proxy", ""), vignettes=r.get("vignettes", ""), onde=r.get("onde") or [], niveaux=r.get("niveaux"))
            if m.get("genre") in ("video", "image", "audio"):
                self.__dict__.setdefault("_importes", []).append(m["id"])
            mode = (r["fiche"] or {}).get("mode_couleur")
            if mode and self.params.get("prevenir_modes", True):          # 1.4.78 : HDR ou Log prévenus
                from .fiche import avertissement_mode
                self.encart.message(avertissement_mode(m.get("nom") or os.path.basename(chemin), mode), 12000)
            self.biblio.remplir(self.projet)
            depot = getattr(self, "_piste_depot", None)
            self._piste_depot = None
            if depot:                     # fichier déposé ou posé sur une piste précise (musique, voix off…)
                c = self.ajouter_a_la_timeline(m["id"], depot[0], depot[1])
                if c and len(depot) > 2:          # réglages du plan posé (retouches de voix…)
                    reg = dict(depot[2])
                    couper = reg.pop("_couper_fin", False)
                    c.update(reg)
                    self.rafraichir()
                    if couper:
                        self.couper_son_fin(c["id"])
                apres, self._apres_depot = getattr(self, "_apres_depot", None), None
                if c and apres:                                # 1.4.236 : « Partir d'une image » continue ici
                    apres(c)
            elif not self.projet.clips and m["genre"] in ("video", "image") and self.params.get("ajout_auto", True):
                self.ajouter_a_la_timeline(m["id"])
            self._modifie()
        self._importer_suivant()

    def _fin_import(self):
        """Fin d'un import : tri des rushes proposé (ou fait, ou rien, selon Préférences › Import) ; calculé sur ce poste."""
        ids, self._importes = list(getattr(self, "_importes", []) or []), []
        mode = self.params.get("tri_import", "proposer")
        try:                                     # 1.4.64 : un enchaînement « proposé à l'import »
            from . import enchainements as EN
            es = [e for e in EN.liste(self.params) if e.get("a_l_import")] if ids else []
        except Exception:      # noqa: BLE001
            es = []
        if es and mode != "toujours":
            n = es[0]["nom"]
            self.encart.suivre_message(_("{k} rush(es) importé(s). Lancer votre enchaînement « {n} » ? (les étapes s'affichent d'abord)",
                                         k=len(ids), n=n), (_("Lancer « {n} »", n=n), lambda: self.enchainements(n, lancer=True)), 30000)
            return
        if not ids or mode == "jamais":
            return
        if mode == "toujours":
            self.trier_rushes(ids)
            return
        self.encart.suivre_message(_("{n} rush(es) importé(s). Les trier ? PhilCut repère doublons, plans flous ou tremblés, son raté et "
                                     "silences, sur ce poste (rien n'est envoyé ni retiré).", n=len(ids)),
                                   (_("Trier les rushes"), lambda: self.trier_rushes(ids)), 30000)

    def ajouter_a_la_timeline(self, ident, piste=None, debut=None):
        m = self.projet.media(ident)
        if not m:
            return
        self.projet.marquer()
        c = self.projet.ajouter_clip(ident, piste, debut)
        if m.get("genre") == "video" and m.get("fiche", {}).get("vertical") and self.projet.format != "9:16":
            c["ajustement"] = "contenir_flou"
        self.projet.ranger(c["piste"])
        self.rafraichir()
        self.timeline.selectionner(c["id"])
        self._zoom_auto()
        if c["piste"] not in ("voix",) and not c["piste"].startswith("video"):
            fin_v = max([fin_clip(x) for x in self.projet.clips_piste("video")] or [0.0])
            if fin_v > c["debut"] + 1 and fin_clip(c) > fin_v + 2:
                self.encart.suivre_message(_("« {n} » dure plus longtemps que la vidéo ({d} de trop).", n=m["nom"], d=_tc(fin_clip(c) - fin_v)),
                                           (_("Couper à la fin de la vidéo"), lambda cid=c["id"]: self.couper_son_fin(cid)), 30000)
        return c

    def musique_auto(self, ambiance=None):
        """La musique demandée par la proposition : d'abord un morceau de mes dossiers qui colle à l'ambiance, sinon un
        morceau libre (Openverse, gratuit) téléchargé ; posé sous la vidéo et coupé à sa fin, avec un fondu."""
        from . import musiques as MU
        duree = max([fin_clip(x) for x in self.projet.clips_piste("video")] or [self.projet.duree()])
        mots = {"energique": "energ upbeat rock electro dance", "douce": "doux douce calm piano soft", "cinema": "cinema epic film orchestr",
                "chaleureuse": "acoust guitar warm folk", "mysterieuse": "myst dark ambient", "legere": "happy joy pop ukulele",
                "calme": "calm ambient piano", "joyeuse": "happy joy pop", "aventure": "adventure epic inspir"}.get(ambiance or "", "")
        liste = MU.morceaux([self.params.get("musiques_dossier") or "", MU.dossier(self.params, creer=False)], limite=1500, rapide=True, delai=3.0)
        MU.lire_en_fond(liste)

        def note(x):
            texte = " ".join(str(x.get(k) or "") for k in ("titre", "album", "artiste", "dossier", "chemin")).lower()
            return (sum(1 for w in mots.split() if w in texte) * 10) + (5 if (x.get("duree") or 0) >= duree else 0)
        if liste:
            x = max(liste, key=note)
            self._piste_depot = ("audio", 0.0, {"volume": 0.8, "_couper_fin": True})
            self.importer([x["chemin"]])
            self.encart.message(_("Musique : « {t} » de vos dossiers, ambiance {a}.", t=x.get("titre", ""), a=ambiance or "?"))
            return
        from . import packs_ia as P_
        if P_.modele_actif("musique", self.params):     # musique IA sur ce poste : gratuite, à la bonne durée
            from . import creatif as C
            style = {"energique": "electro", "douce": "piano", "cinema": "cinema", "chaleureuse": "acoustique", "mysterieuse": "ambient",
                     "legere": "pop_aerienne", "calme": "lofi", "joyeuse": "pop_aerienne", "aventure": "rock"}.get(ambiance or "", "pop_aerienne")
            from .config import dossier_donnees
            sortie = os.path.join(dossier_donnees(), "ia_creations", f"musique_{style}_{int(time.time())}.mp3")
            os.makedirs(os.path.dirname(sortie), exist_ok=True)
            t = Tache(lambda tache: C.musique(style, sortie, max(15.0, duree + 2), self.params, progression=tache.avancer, arret=tache.arret_demande),
                      _("Musique IA"))
            self.taches.append(t)
            self.encart.suivre(t, _("Musique IA sur ce poste, style « {s} »", s=style))

            def fini_ia(chemin, err):
                if err or not chemin:
                    self.encart.message(_("Musique IA impossible : {e}", e=str(err or "")[:160]))
                    return
                self._piste_depot = ("audio", 0.0, {"volume": 0.8, "fondu_entree": 1.0, "fondu_sortie": 3.0, "_couper_fin": True})
                self.importer([chemin])
            t.fini.connect(fini_ia)
            t.start()
            return
        corresp = {"chaleureuse": "acoustique", "douce": "calme", "legere": "joyeuse", "mysterieuse": "calme"}
        amb = corresp.get(ambiance, ambiance)

        def travail(tache):
            tache.avancer(0.1, _("recherche d'une musique libre"))
            res = MU.chercher("", amb if amb in dict((k, 1) for k, _l, _m in MU.AMBIANCES) else None, "long" if duree > 120 else None)
            if not res:
                raise MU.ErreurMusique(_("Aucune musique libre trouvée pour cette ambiance."))
            assez = [r for r in res if r["duree"] >= duree] or sorted(res, key=lambda r: -r["duree"])
            tache.avancer(0.3, _("téléchargement de « {t} »", t=assez[0]["titre"]))
            return MU.telecharger(assez[0], self.params, progression=lambda f: tache.avancer(0.3 + 0.7 * f))
        t = Tache(travail, _("Musique"))
        self.taches.append(t)
        self.encart.suivre(t, _("Musique libre pour l'ambiance « {a} »", a=ambiance or "?"))

        def fini(chemin, err):
            if err or not chemin:
                self.encart.suivre_message(_("Pas de musique posée : {e}", e=str(err or "")[:120]),
                                           (_("Choisir une musique…"), lambda: self.fenetre.musique()), 30000)
                return
            self._piste_depot = ("audio", 0.0, {"volume": 0.8, "_couper_fin": True})
            self.importer([chemin])
        t.fini.connect(fini)
        t.start()

    def _memoriser_tailles(self):
        if not getattr(self, "_tailles_pretes", False):       # pas avant que la vraie disposition ait été remise
            return
        self.params["tailles_vue"] = {"v": self.split_v.sizes(), "h": self.split_h.sizes()}
        self.params.enregistrer()

    def showEvent(self, e):
        """0.9.78 : les largeurs (médias, aperçu, volet) et la hauteur de la timeline sont remises une fois l'éditeur
        affiché à sa vraie taille : posées avant, Qt les redistribuait (fenêtre agrandie ensuite, volet recalculé)."""
        super().showEvent(e)
        if not getattr(self, "_tailles_pretes", False):
            QTimer.singleShot(80, self._restaurer_tailles)

    def _restaurer_tailles(self):
        t = self.params.get("tailles_vue") or {}
        try:
            if t.get("h") and len(t["h"]) == 4 and sum(t["h"]) > 0:
                total = sum(self.split_h.sizes()) or sum(t["h"])
                self.split_h.setSizes([int(x * total / sum(t["h"])) for x in t["h"]])
            if t.get("v") and len(t["v"]) == 2 and sum(t["v"]) > 0:
                total = sum(self.split_v.sizes()) or sum(t["v"])
                self.split_v.setSizes([int(x * total / sum(t["v"])) for x in t["v"]])
        except RuntimeError:
            return
        self._tailles_pretes = True

    def _zoom_auto(self):
        """Un montage court dans une grande timeline : on zoome pour qu'il remplisse la largeur (images lisibles)."""
        tl = self.timeline
        largeur = tl.viewport().width()
        if largeur > 200 and 0 < self.projet.duree() * tl.pps < 0.45 * largeur:
            tl.ajuster()

    def _depose(self, ident, piste, t):
        if ident.startswith("fichier:"):
            self._piste_depot = (piste, t)
            self.importer([ident[8:]])
            return
        self.ajouter_a_la_timeline(ident, piste, t)

    def retirer_fond(self, ident, clip_id=None):
        """Image sans transparence (JPG…) : copie PNG au fond retiré, ajoutée au projet ; ses plans (ou ce plan seulement)
        utilisent la nouvelle image. L'original reste dans le projet et sur le disque."""
        m = self.projet.media(ident)
        if not m:
            return
        from .dialogues_fond import retirer_fond
        r = retirer_fond(self, m["chemin"])
        if not r:
            return
        self.projet.marquer()
        nouveau = self.projet.ajouter_media(r, moteur.sonder(r))
        n = 0
        for c in self.projet.clips:
            if c["media"] == ident and (clip_id is None or c["id"] == clip_id):
                c["media"] = nouveau["id"]
                n += 1
        self.biblio.remplir(self.projet)
        self.rafraichir()
        self.encart.message(_("Fond retiré : « {n} » ajouté aux médias ({k} plan(s) mis à jour). L'original est gardé.",
                              n=os.path.basename(r), k=n), 8000)

    def retirer_media(self, ident):
        m = self.projet.media(ident)
        if not m:
            return
        if any(c["media"] == ident for c in self.projet.clips):
            if QMessageBox.question(self, _("Retirer"), _("« {n} » est utilisé dans la timeline. Le retirer quand même (ses plans disparaissent) ?", n=m["nom"])) != QMessageBox.Yes:
                return
        self.projet.marquer()
        self.projet.retirer_media(ident)
        self.biblio.remplir(self.projet)
        self.rafraichir()

    def montrer_fiche(self, ident):
        m = self.projet.media(ident)
        if not m:
            return
        if not m.get("analyse"):
            t = Tache(lambda tache: __import__("app.fiche", fromlist=["depuis_media"]).depuis_media(m, self.params, progression=tache.avancer), _("Fiche"))
            self.taches.append(t)
            self.encart.suivre(t, _("Analyse de {n}", n=m["nom"]), (_("Voir la fiche"), lambda: DialogueFiche(self, m).exec()))
            t.fini.connect(lambda r, e: self.biblio.remplir(self.projet))
            t.start()
            return
        DialogueFiche(self, m).exec()

    # ---------------------------------------------------------------- outils
    def outil(self, oid):
        if oid == "importer":
            self.importer()
        elif oid == "couper":
            self.timeline.couper_au_curseur()
        elif oid == "supprimer":
            self.timeline.supprimer_selection(True)
        elif oid == "vitesse":
            self.vitesse()
        elif oid == "recadrer":
            self.cadrage()
        elif oid == "stabiliser":
            self.stabiliser()
        elif oid == "assistant":
            self._ouvrir_volet(0)
        elif oid == "chercher":
            self.chercher_rushes()
        elif oid == "fiche":
            ids = self.timeline.selection()
            c = self.projet.clip(ids[0]) if ids else None
            if c:
                self.montrer_fiche(c["media"])
            elif self.biblio.currentItem() and self.biblio.currentItem().data(Qt.UserRole):
                self.montrer_fiche(self.biblio.currentItem().data(Qt.UserRole))
        elif oid == "texte":
            self.nouveau_texte()
        elif oid == "effets":
            z = self.timeline.zone_valide()
            if z:                                  # partie choisie (I / O) : on isole ce morceau du plan, puis ses effets
                c = self.projet.clip_a((z[0] + z[1]) / 2, "video")
                if c:
                    self.effets_du_clip(c["id"], partie=z)
                else:
                    self.encart.message(_("Pas de plan vidéo dans la partie choisie."))
                return
            c = self._clip_selectionne()          # le plan cliqué, sinon celui sous le curseur
            if c:
                self.effets_du_clip(c["id"])
            else:
                self.encart.message(_("Cliquez d'abord sur un plan dans la timeline, puis sur Effets."))
        elif oid == "goodies":
            self.nouveau_goodie()
        elif oid == "zone":
            self.tracer_zone()
        elif oid in ("sous_titres", "musique", "voix", "fabrique", "exporter", "partager"):
            self.demande_outil.emit(oid)

    def _clip_selectionne(self):
        ids = self.timeline.selection()
        if not ids:
            c = self.projet.clip_a(self.timeline.position, "video")
            return c
        return self.projet.clip(ids[0])

    def vitesse(self):
        c = self._clip_selectionne()
        if not c:
            return
        d = DialogueVitesse(self, c)
        if d.exec() != QDialog.Accepted:
            return
        self.projet.marquer()
        k = d.courbe.currentData()
        if k:                                    # 1.4.78 : courbe de vitesse (l'ancien « lent · rapide · lent » en est une)
            from . import courbes_vitesse as CV
            base = 1.0 if k == "lent_rapide_lent" else d.v.value()
            CV.appliquer(self.projet, c, d.valeurs_courbe(), base, d.fluide.isChecked())
        else:
            self.projet.vitesse(c["id"], d.v.value())
            c["effets"] = [e for e in c.get("effets") or [] if e["id"] != "ralenti_fluide"]
            if d.fluide.isChecked() and d.v.value() < 1:
                c["effets"].append({"id": "ralenti_fluide", "params": {}})
        self.rafraichir()

    # ---------------------------------------------------------------- multicaméra (1.4.2)
    def multicam(self, ids=None):
        """Caler 2 à 4 rushes du même moment ; sans liste : les vidéos choisies dans la colonne des médias."""
        from PySide6.QtWidgets import QMessageBox
        from .dialogues_multicam import DialogueMulticam
        from .widgets import non_bloquante
        if not ids:
            ids = [x.data(Qt.UserRole) for x in self.biblio.selectedItems()]
            ids = [i for i in ids if (self.projet.media(i) or {}).get("genre") == "video"]
        if not 2 <= len(ids) <= 4:
            QMessageBox.information(self, _("Multicaméra"), _(
                "Dans la colonne des médias, choisissez de 2 à 4 vidéos du même moment (Ctrl-clic), puis clic droit › "
                "« Synchroniser en multicaméra »."))
            return None
        return non_bloquante(self, ("multicam", tuple(ids)), lambda: DialogueMulticam(self, ids))

    def mosaique(self, mc_id=None):
        """La mosaïque d'un multicaméra (celui du plan sélectionné ou sous la ligne rouge, sans identifiant)."""
        from .dialogues_multicam import DialogueMosaique
        from .widgets import non_bloquante
        if not mc_id:
            c = self._clip_selectionne() or self.projet.clip_a(self.timeline.position)
            mc_id = (c or {}).get("multicam")
        if not mc_id or mc_id not in (self.projet.d.get("multicams") or {}):
            self.encart.message(_("Pas de plan multicaméra ici : clic droit sur 2 à 4 vidéos › « Synchroniser en multicaméra »."), 8000)
            return None
        return non_bloquante(self, ("mosaique", mc_id), lambda: DialogueMosaique(self, mc_id))

    def _demande_menu(self, ident, quoi):
        if quoi == "preparation_refaire":                       # 1.4.190 : clic droit sur la barre verte de la timeline
            self.b_prepa.setChecked(True)
            self.preparation.refaire()
            self.encart.message(_("Les passages avec effets sont préparés de nouveau, en arrière-plan."), 5000)
            return
        if quoi == "preparation_couper":
            self.b_prepa.setChecked(False)
            self.encart.message(_("Barre retirée. La lecture des passages avec effets sera moins fluide ; le bouton à deux flèches sous "
                                  "l'aperçu la remet."), 8000)
            return
        if quoi.startswith("angle:") or quoi == "mosaique":           # 1.4.2
            from . import multicam as MC
            c = self.projet.clip(ident)
            if not c:
                return
            if quoi == "mosaique":
                self.mosaique(c.get("multicam"))
                return
            self.projet.marquer()
            if MC.changer_angle(self.projet, c, int(quoi.split(":")[1])):
                self.rafraichir()
            else:
                self.projet.annuler()
                self.encart.message(_("Cet angle n'a pas d'image sur toute la durée de ce plan : coupez le plan d'abord."), 8000)
            return
        if quoi == "ou_media":
            c = self.projet.clip(ident)
            if c and (self.projet.media(c.get("media")) or {}).get("a_calculer"):      # création demandée ailleurs, à calculer ici
                from .dialogues_recettes import DialogueCreations
                DialogueCreations(self).exec()
                return
            if c:
                from .dialogues_drive import DialogueManquants
                d = DialogueManquants(self, c.get("media"))
                d.ou()
                d.exec()
            return
        if quoi == "etalonner":
            c = self.projet.clip(ident)
            if c:
                self.etalonner(c)
        elif quoi == "prolonger":
            c = self.projet.clip(ident)
            if c:
                self.prolonger_plan(c)
        elif quoi == "remplacer":                         # 1.0.5 ; 1.4.69 : dans l'Atelier image, onglet « Bibliothèque »
            if self.projet.clip(ident):
                self.atelier_image(ident, onglet=_("Bibliothèque"))
        elif quoi == "recreer_ia":
            self.reprendre_creation(clip_id=ident)
        elif quoi == "copie":
            c = self.projet.clip(ident)
            if c:
                self.copier_media(c["media"])
        elif quoi == "corriger":
            self.corriger_suivi(ident)
        elif quoi == "suivi":
            c = self.projet.clip(ident)
            if c:
                self.recadrer_suivi(c)
        elif quoi in ("accrocher", "decrocher"):
            el = next((e for e in self.projet.titres + self.projet.goodies if e["id"] == ident), None)
            if el and quoi == "accrocher":
                self.accrocher(el)
            elif el:
                self.projet.marquer()
                el["suivi"] = None
                self.rafraichir()
        elif quoi == "vignette":
            self.projet.marquer()
            self.projet.d["vignette_t"] = round(self.timeline.position, 3)
            self.rafraichir()
            self.encart.message(_("Vignette du fichier : l'image à {t}. A l'export, elle est intégrée à la vidéo (explorateur de fichiers, "
                                  "lecteurs) et enregistrée à côté en JPG pour la miniature YouTube.", t=_tc(self.timeline.position)), 9000)
        elif quoi == "fond_retirer":
            c = self.projet.clip(ident)
            if c:
                self.retirer_fond(c["media"], ident)
        elif quoi == "vignette_nouvelle":
            self.vignette_composee("vignette")
        elif quoi == "vignette_composee":
            self.vignette_composee(clip_id=ident)
        elif quoi == "vignette_retirer":
            self.projet.marquer()
            self.projet.d.pop("vignette_t", None)
            self.rafraichir()
            self.encart.message(_("Vignette retirée : le fichier montrera sa première image."))
        elif quoi == "son_fin":
            self.couper_son_fin(ident)
        elif quoi == "separer":
            self.separer_sons(self.projet.clip(ident))
        elif quoi == "instruments":
            self.separer_sons(self.projet.clip(ident), instruments=True)
        elif quoi == "liaison":
            self.plan_liaison(self.projet.clip(ident))
        elif quoi == "voix_suite":
            self.continuer_voix(self.projet.clip(ident))
        elif quoi == "effacer_objet":
            self.effacer_objet_video(self.projet.clip(ident))
        elif quoi == "effet_objet":
            self.effet_sur_objet(self.projet.clip(ident))
        elif quoi == "mise_au_point":
            self.mise_au_point(self.projet.clip(ident))
        elif quoi == "valeur":
            self.effet_sur_objet(self.projet.clip(ident), "valeur")
        elif quoi in ("pers_nets", "pers_beaute", "pers_silhouette"):
            self.personnages(self.projet.clip(ident), quoi[5:])
        elif quoi == "chanter":
            self.chanter_avec_ma_voix(self.projet.clip(ident))
        elif quoi == "assistant":
            self.assistant_creation(self.projet.clip(ident))
        elif quoi == "levres":
            self.faire_parler(self.projet.clip(ident))
        elif quoi == "clip_groupe":
            self.clip_groupe(self.projet.clip(ident))
        elif quoi == "narration":
            self.narration(self.projet.clip(ident))
        elif quoi == "whoosh":
            c = self.projet.clip(ident)
            if c:
                self.bruitage("whoosh", max(0.0, c["debut"] - 0.35))
        elif quoi == "tampon":
            self.tampons()
        elif quoi.startswith("goodie_raccord:"):          # 1.4.58 : le raccord, au choix avant / centré / après
            c = self.projet.clip(ident)
            if c:
                self.nouveau_goodie(raccord=(c["debut"], quoi.split(":", 1)[1]))
        elif quoi == "atelier_son":
            self.atelier_son(ident)
        elif quoi == "aplatir":
            self.aplatir_plan(ident)
        elif quoi == "reunir_sons":
            self.reunir_sons(ident)
        elif quoi == "atelier_image":
            self.atelier_image(ident)
        elif quoi == "magnifier":
            self.magnifier(ident)
        elif quoi == "decor":
            self.poser_decor(ident)
        elif quoi == "objet_video":
            self.changer_objet_video(ident)
        elif quoi == "son_video":
            self.son_d_apres_image(ident)
        elif quoi == "effets_faits":
            self.atelier_ia("video")
        elif quoi == "agrandir_hd":
            self.agrandir_hd(ident)
        elif quoi == "tampon_raccord":
            c = self.projet.clip(ident)
            if c:
                self.timeline.aller_a(c["debut"])
                self.tampons()
        elif quoi == "figer":
            self.figer_image()
        elif quoi == "zone_suivre_cloud":
            z = next((g for g in self.projet.goodies if g["id"] == ident), None)
            if z:
                self.suivre_zone(z, methode="cloud")
        elif quoi in ("zone_suivre", "zone_retracer", "zone_figer"):
            z = self._zone(ident)
            if z:
                {"zone_suivre": self.suivre_zone, "zone_retracer": self.retracer_zone, "zone_figer": self.figer_zone}[quoi](z)
        elif quoi == "image":
            self.extraire_image()
        elif quoi in ("partie_supprimer", "partie_garder"):
            self.partie(quoi == "partie_garder")
        elif quoi == "effets_partie":
            z = self.timeline.zone_valide()
            c = self.projet.clip_a((z[0] + z[1]) / 2, "video") if z else None
            if c:
                self.effets_du_clip(c["id"], partie=z)
        else:
            self.effets_du_clip(ident)

    def recadrer_suivi(self, clip):
        """Le plan suit une personne : on la désigne sur l'image, puis le suivi tourne en tâche de fond."""
        from .dialogues_suivi import DialogueSuivi
        m = self.projet.media(clip["media"])
        if not m or m.get("genre") != "video":
            self.encart.message(_("Le recadrage par suivi s'applique à une vidéo."))
            return
        d = DialogueSuivi(self, m, clip["src_debut"], recadrage=True, cadre=clip.get("suivi_cadre"))
        if d.exec() != QDialog.Accepted:
            return
        boite, zoom, lissage = d.resultat()
        self.projet.marquer()
        t = Tache(lambda tache: suivi.recadrer(self.projet, clip, boite, zoom, lissage, progression=lambda f: tache.avancer(f),
                                               arret=lambda: tache.arret), _("Suivi"))
        self.taches.append(t)
        self.encart.suivre(t, _("Recadrage qui suit la personne dans « {n} »", n=m["nom"]))
        t.fini.connect(lambda r, e: (self.rafraichir(), self.apercu.rafraichir() if hasattr(self.apercu, "rafraichir") else None))
        t.start()

    def caler_rythme(self, forts=False):
        """Chaque coupe vidéo tombe sur un temps (ou un début de mesure) de la musique de la piste audio."""
        from . import rythme
        musique = next(iter(self.projet.clips_piste("audio")), None)
        if not musique or len(self.projet.clips_piste("video")) < 2:
            self.encart.message(_("Il faut au moins deux plans vidéo et une musique sur la piste audio."))
            return
        m = self.projet.media(musique["media"])

        def travail(tache):
            tache.avancer(0.1, _("écoute de la musique"))
            if not m.get("rythme"):
                m["rythme"] = rythme.analyser(m["chemin"])
            return m["rythme"]

        def fin(analyse, err):
            if err or not analyse or not analyse.get("temps"):
                self.encart.message(_("Pas de rythme net dans cette musique : coupes inchangées."))
                return
            self.projet.marquer()
            n = rythme.caler(self.projet, musique, analyse, forts)
            self.rafraichir()
            self.encart.message(_("{n} coupe(s) calée(s) sur la musique ({b} BPM).", n=n, b=int(round(analyse.get("bpm") or 0))))
        t = Tache(travail, _("Rythme"))
        self.taches.append(t)
        self.encart.suivre(t, _("Coupes calées sur « {n} »", n=m["nom"]))
        t.fini.connect(fin)
        t.start()

    def corriger_suivi(self, ident):
        """Le suivi a décroché (personne cachée, sortie du cadre) : on la redésigne à la ligne rouge, le reste est refait."""
        from .dialogues_suivi import DialogueSuivi
        t = self.timeline.position
        clip = self.projet.clip(ident)
        element = None if clip else next((e for e in self.projet.titres + self.projet.goodies if e["id"] == ident), None)
        if clip:
            if not (clip["debut"] <= t < fin_clip(clip)):
                self.encart.message(_("Placez la ligne rouge sur ce plan, au moment où le suivi se trompe."))
                return
            m = self.projet.media(clip["media"])
        elif element and element.get("suivi"):
            if not (element["debut"] <= t < element["fin"]):
                self.encart.message(_("Placez la ligne rouge pendant l'élément, au moment où le suivi se trompe."))
                return
            m = self.projet.media(element["suivi"].get("media"))
            clip = next((c for c in self.projet.clips_piste("video") if c["media"] == m["id"] and c["debut"] <= t < fin_clip(c)), None) if m else None
        else:
            return
        if not m or not clip:
            return
        t_src = clip["src_debut"] + (t - clip["debut"]) * clip.get("vitesse", 1.0)
        d = DialogueSuivi(self, m, t_src, recadrage=False)
        d.setWindowTitle(_("Corriger le suivi à {t}", t=moteur.duree_texte(t)))
        if d.exec() != QDialog.Accepted:
            return
        boite, _z, _l = d.resultat()
        self.projet.marquer()
        if element is None:
            fonction = lambda tache: suivi.corriger_cadre(self.projet, clip, t, boite, progression=lambda f: tache.avancer(f), arret=lambda: tache.arret)
        else:
            fonction = lambda tache: suivi.corriger_accroche(self.projet, element, t, boite, progression=lambda f: tache.avancer(f), arret=lambda: tache.arret)
        tache = Tache(fonction, _("Suivi"))
        self.taches.append(tache)
        self.encart.suivre(tache, _("Correction du suivi à partir de {t}", t=moteur.duree_texte(t)))
        tache.fini.connect(lambda r, e: self.rafraichir())
        tache.start()

    # ---------------------------------------------------------------- 1.4.74 : projecteur (effet)
    def _t_source_plan(self, clip):
        t = self.timeline.position
        if not (clip["debut"] <= t < fin_clip(clip)):
            t = clip["debut"]
        return t, clip["src_debut"] + (t - clip["debut"]) * clip.get("vitesse", 1.0)

    def projecteur_placer(self, clip, effet):
        """Source et cible glissées sur une image du plan (celle de la ligne rouge si elle est dans le plan)."""
        from .dialogues_projecteur import DialoguePlacerProjecteur
        from . import effets as E
        m = self.projet.media(clip["media"]) or {}
        _t, t_src = self._t_source_plan(clip)
        try:
            img = suivi.image_a(m.get("proxy") or m["chemin"], t_src, largeur=960)
        except Exception as e:      # noqa: BLE001
            self.encart.message(_("Image du plan illisible : {e}", e=e))
            return
        p = dict(E.defauts("projecteur"))
        p.update(effet.get("params") or {})
        d = DialoguePlacerProjecteur(self, img, p)
        if d.exec() != QDialog.Accepted:
            return
        self.projet.marquer()
        effet.setdefault("params", {}).update(d.resultat())
        self.rafraichir()

    def ecran_placer(self, clip, effet):
        """1.4.82 : les quatre coins de « l'écran dans l'image » glissés sur une image du plan (celle de la ligne rouge)."""
        from .dialogues_ecran import DialoguePlacerEcran
        from . import ecran_image as EI, effets as E
        m = self.projet.media(clip["media"]) or {}
        _t, t_src = self._t_source_plan(clip)
        try:
            img = suivi.image_a(m.get("proxy") or m["chemin"], t_src, largeur=960)
        except Exception as e:      # noqa: BLE001
            self.encart.message(_("Image du plan illisible : {e}", e=e))
            return
        p = dict(E.defauts("ecran"))
        p.update(effet.get("params") or {})
        m2 = self.projet.media(p.get("media")) if p.get("media") else None
        apercu = None
        if m2:
            try:
                apercu = EI.LecteurMedia(m2["chemin"], m2.get("genre", "video")).a(0.5)
            except Exception:      # noqa: BLE001
                apercu = None
        d = DialoguePlacerEcran(self, img, p, apercu)
        if d.exec() != QDialog.Accepted:
            return
        self.projet.marquer()
        effet.setdefault("params", {}).update(d.resultat())
        effet["params"].pop("suivi", None)                    # coins déplacés : l'ancien suivi ne vaut plus
        self.rafraichir()

    def ecran_suivre(self, clip, effet):
        """1.4.82 : la zone de l'écran suivie dans tout le plan (flux optique et homographie, sur ce poste)."""
        from . import ecran_image as EI
        m = self.projet.media(clip["media"]) or {}
        if m.get("genre") != "video":
            self.encart.message(_("Le suivi demande un plan vidéo."))
            return
        v = float(clip.get("vitesse", 1.0) or 1.0)
        coins = EI.coins_de(effet.get("params") or {})
        chemin = m.get("chemin")

        def faire(tache):
            brut = EI.suivre(chemin, clip["src_debut"], clip["src_fin"], coins, progression=lambda f: tache.avancer(f),
                             arret=lambda: tache.arret)
            return [[round(x[0] / v, 3)] + x[1:] for x in brut]

        def fin(r, err):
            from .taches import texte_erreur
            if err:
                self.encart.message(_("Suivi impossible : {e}", e=texte_erreur(err)))
                return
            self.projet.marquer()
            effet.setdefault("params", {})["suivi"] = r
            self.rafraichir()
            self.encart.message(_("✓ L'écran suit la zone ({n} positions). Lecture pour vérifier.", n=len(r)), 7000)
        tache = Tache(faire, _("Suivi de l'écran"))
        self.taches.append(tache)
        self.encart.suivre(tache, _("Suivi de l'écran"))
        tache.fini.connect(fin)
        tache.start()

    def projecteur_suivre(self, clip, effet):
        """La cible du projecteur suit une personne ou un objet du plan (suivi OpenCV, sur ce poste)."""
        from .dialogues_suivi import DialogueSuivi
        m = self.projet.media(clip["media"]) or {}
        if m.get("genre") != "video":
            self.encart.message(_("Le suivi demande un plan vidéo."))
            return
        t_src = clip["src_debut"]
        d = DialogueSuivi(self, m, t_src, recadrage=False)
        d.setWindowTitle(_("Le projecteur suit…"))
        if getattr(d, "cloud", None) is not None:
            d.cloud.hide()
        if d.exec() != QDialog.Accepted:
            return
        boite, _z, lissage = d.resultat()
        v = float(clip.get("vitesse", 1.0) or 1.0)
        projet = self.projet

        def faire(tache):
            brut = suivi.suivre(suivi._source(projet, m), clip["src_debut"], clip["src_fin"], boite,
                                progression=lambda f: tache.avancer(f), arret=lambda: tache.arret)
            pts = suivi.alleger(suivi.lisser(brut, suivi.LISSAGES.get(lissage, 0.6)), 0.1)
            return [[round((x[0] - clip["src_debut"]) / v, 3), round(x[1], 4), round(x[2], 4)] for x in pts]

        def fin(r, err):
            from .taches import texte_erreur
            if err:
                self.encart.message(_("Suivi impossible : {e}", e=texte_erreur(err)))
                return
            self.projet.marquer()
            effet.setdefault("params", {}).update(suivi=r, mouvement="suivi")
            self.rafraichir()
            self.encart.message(_("Le projecteur suit l'objet choisi ({n} positions). Lecture pour vérifier.", n=len(r)), 7000)
        tache = Tache(faire, _("Suivi pour le projecteur"))
        self.taches.append(tache)
        self.encart.suivre(tache, _("Suivi pour le projecteur"))
        tache.fini.connect(fin)
        tache.start()

    def accrocher(self, element):
        """Texte ou Goodie qui suit une personne du plan présent à son début."""
        from .dialogues_suivi import DialogueSuivi
        clip = next((c for c in self.projet.clips_piste("video") if c["debut"] - 0.05 <= element["debut"] < fin_clip(c)), None)
        m = self.projet.media(clip["media"]) if clip else None
        if not m or m.get("genre") != "video":
            self.encart.message(_("Placez l'élément au-dessus d'un plan vidéo pour l'accrocher à une personne."))
            return
        t_src = clip["src_debut"] + (element["debut"] - clip["debut"]) * clip.get("vitesse", 1.0)
        d = DialogueSuivi(self, m, t_src, recadrage=False)
        if d.exec() != QDialog.Accepted:
            return
        boite, _zoom, lissage = d.resultat()
        methode = "cloud" if getattr(d, "cloud", None) is not None and d.cloud.isChecked() else "local"
        if methode == "cloud" and not self._accord_suivi_cloud(max(0.1, element["fin"] - element["debut"])):
            return
        self.projet.marquer()
        decalage = (0.0, -0.5) if element in self.projet.titres else (0.0, -0.6)
        if element in self.projet.titres:
            element["style"] = "etiquette"
        t = Tache(lambda tache: suivi.accrocher(self.projet, element, m, boite, decalage, lissage, progression=lambda f: tache.avancer(f),
                                                arret=lambda: tache.arret, methode=methode, params=self.params), _("Suivi"))
        self.taches.append(t)
        self.encart.suivre(t, _("Accroché à la personne dans « {n} »", n=m["nom"]))
        t.fini.connect(lambda r, e: self.rafraichir())
        t.start()

    def cadrage(self):
        c = self._clip_selectionne()
        if not c:
            return
        m = QMenu(self)
        for lib, mode in ((_("Remplir (recadrer)"), "remplir"), (_("Contenir, bandes noires"), "contenir_noir"), (_("Contenir, fond flou"), "contenir_flou")):
            a = m.addAction(lib, lambda mode=mode: (self.projet.marquer(), c.__setitem__("ajustement", mode), self.rafraichir()))
            a.setCheckable(True)
            a.setChecked(c.get("ajustement", "remplir") == mode)
        m.addSeparator()
        m.addAction(_("Suivre la personne (recadrage automatique)…"), lambda: self.recadrer_suivi(c))
        from .widgets import fenetre_choix
        fenetre_choix(self, m, _("Cadrage de « {n} »", n=c.get("nom", "")), _("Comment le plan remplit l'image quand il n'a pas le format "
                                                                            "du projet (✓ : réglage actuel)."))

    def _zone_changee(self):
        z = self.timeline.zone_valide()
        a, b = self.timeline.zone
        if z:
            self.encart.message(_("Partie en jaune : {a} → {b} ({d:.1f} s). Tirez ses bords sur la règle pour l'ajuster ; clic droit dessus : "
                                  "effets sur cette partie, la supprimer ou ne garder qu'elle ; × pour l'enlever.", a=_tc(z[0]), b=_tc(z[1]), d=z[1] - z[0]), 12000)
        elif a is not None or b is not None:
            self.encart.message(_("Début de la partie jaune à {t}. Double-cliquez sur la règle à la fin voulue (ou ] à côté de la tête rouge).",
                                  t=_tc(a)) if a is not None else
                                _("Fin de la partie jaune à {t}. Double-cliquez sur la règle au début voulu (ou [ à côté de la tête rouge).",
                                  t=_tc(b)), 10000)

    def morceau_de_partie(self, a, b):
        """Coupe le plan vidéo aux bornes de la partie choisie (I / O) et renvoie le morceau du milieu : un effet posé
        dessus ne touche que ces secondes-là."""
        c = self.projet.clip_a((a + b) / 2, "video")
        if not c:
            self.encart.message(_("Pas de plan vidéo dans la partie choisie."))
            return None
        self.projet.marquer()
        for t in (a, b):
            for x in list(self.projet.clips_piste("video")):
                if x["debut"] + 0.04 < t < fin_clip(x) - 0.04:
                    self.projet.couper(x["id"], t)
        m = self.projet.clip_a((a + b) / 2, "video")
        self.timeline.zone = [None, None]
        self.rafraichir()
        self.timeline.selectionner(m["id"])
        self.encart.message(_("Le plan est coupé à {a} et {b} : les effets ne s'appliqueront qu'à ce morceau.", a=_tc(a), b=_tc(b)), 8000)
        return m

    def partie(self, garder):
        z = self.timeline.zone_valide()
        if not z:
            QMessageBox.information(self, _("Partie de la vidéo"), _(
                "Pour choisir une partie de la vidéo, le plus simple : glissez avec la souris sur la règle des temps (au-dessus des pistes) "
                "du début à la fin voulus. La partie apparaît en jaune.\n\nOu bien : clic droit dans la timeline à l'endroit voulu › "
                "Partie de la vidéo › « La partie commence ici », puis de même « La partie finit ici ».\n\nEnsuite, clic droit sur la partie : "
                "effets sur cette partie, la supprimer, ou ne garder qu'elle."))
            return
        self.projet.marquer()
        if self.projet.partie(z[0], z[1], garder):
            self.timeline.zone = [None, None]
            self._maj_images_zone()
            self.rafraichir()
            self.timeline.aller_a(0.0 if garder else z[0])
            self.encart.message(_("Seule la partie sélectionnée est gardée (Annuler pour revenir).") if garder else
                                _("Partie supprimée, la suite s'est recollée (Annuler pour revenir)."), 6000)
        else:
            self.projet.annuler()

    def stabiliser(self):
        c = self._clip_selectionne()
        if not c:
            QMessageBox.information(self, _("Stabiliser"), _("Stabiliser enlève les tremblements d'un plan filmé à la main, en marchant ou "
                                                            "depuis un avion.\n\nCliquez d'abord sur un plan dans la timeline, puis sur Stabiliser."))
            return
        deja = any(e["id"] == "stabiliser" for e in c.get("effets") or [])
        m = QMessageBox(self)
        m.setWindowTitle(_("Stabiliser « {n} »", n=c.get("nom", "")))
        m.setText(_("<b>Stabiliser</b> enlève les tremblements d'un plan filmé à la main (marche, voiture, avion).<br><br>"
                    "PhilCut recadre très légèrement chaque image pour compenser les secousses : le bord de l'image est un peu rogné. "
                    "Le résultat se voit avec « Aperçu rendu » (sous la vidéo) et à l'export, pas pendant la lecture normale.<br><br>"
                    "Pour un horizon penché, utilisez l'effet « Redresser l'horizon » (Effets)."))
        b_ok = m.addButton(_("Retirer la stabilisation") if deja else _("Stabiliser ce plan"), QMessageBox.AcceptRole)
        m.addButton(_("Annuler"), QMessageBox.RejectRole)
        m.exec()
        if m.clickedButton() is not b_ok:
            return
        self.projet.marquer()
        if deja:
            c["effets"] = [e for e in c["effets"] if e["id"] != "stabiliser"]
            self.rafraichir()
            self.encart.message(_("Stabilisation retirée."))
        else:
            c.setdefault("effets", []).append({"id": "stabiliser", "params": {}})
            self.rafraichir()
            self.encart.message(_("Plan stabilisé : regardez le résultat avec « Aperçu rendu »."), 6000)

    def _ajouter_effet_selection(self, eid):
        c = self._clip_selectionne()
        if not c:
            return
        self.projet.marquer()
        if not any(e["id"] == eid for e in c.get("effets") or []):
            c.setdefault("effets", []).append({"id": eid, "params": {}})
        self.rafraichir()
        self.encart.message(_("Effet « {e} » posé sur « {n} » (visible à l'export et dans l'aperçu rendu).", e=eid, n=c.get("nom", "")))

    def poser_effet(self, cid, eid):
        """Effet ou transition du catalogue posé sur un plan (glissé sur la timeline, double-clic, clic droit).
        cid None : le plan sélectionné, sinon celui sous la ligne rouge."""
        from . import effets as E
        c = self.projet.clip(cid) if cid else self._clip_selectionne()
        fi = E.fiche(eid)
        if not c or not fi:
            self.encart.message(_("Cliquez d'abord sur un plan dans la timeline (ou glissez la vignette directement sur le plan)."))
            return
        if fi["pack"] and not E.pack_pret(fi["pack"], self.params):
            self.encart.message(_("« {n} » demande le pack « {p} » : cochez-le dans Edition › Préférences.", n=fi["nom"],
                                  p=E.PACKS.get(fi["pack"], {}).get("nom", fi["pack"])))
            return
        transition = fi["famille"] == "transition"
        if transition and not any(x["debut"] < c["debut"] - 0.01 for x in self.projet.clips_piste(c.get("piste", "video"))):
            self.encart.message(_("Une transition se pose sur le raccord entre deux plans : glissez-la sur le début du plan qui arrive."))
            return
        self.projet.marquer()
        if transition:
            c["transition"] = {"id": eid, "params": dict(E.defauts(eid)), "position": self.params.get("placement_transition") or "apres"}
            self.timeline.suivre_son_transition(c)
            genre, i = "transition", 0
        else:
            c.setdefault("effets", [])
            ef = {"id": eid, "params": dict(E.defauts(eid))}
            z = self.timeline.zone_valide()
            if z and z[1] > c["debut"] + 0.05 and z[0] < fin_clip(c) - 0.05:      # partie en jaune sur ce plan : l'effet s'y limite
                ef["de"] = round(max(0.0, z[0] - c["debut"]), 2)
                ef["a"] = round(min(duree_clip(c), z[1] - c["debut"]), 2)
            c["effets"].append(ef)
            genre, i = "effet", len(c["effets"]) - 1
        rec = [k for k in (self.params.get("effets_recents") or []) if k != eid]
        self.params["effets_recents"] = [eid] + rec[:19]
        self.rafraichir()
        self.timeline.selectionner(c["id"])
        self.inspecteur.montrer_element(c["id"], genre, i)
        self.encart.message(_("« {n} » posé sur « {p} » : étiquette sur le plan, réglages dans l'onglet Inspecteur ; Annuler le retire.", n=fi["nom"], p=c.get("nom", "")))

    def effets_du_clip(self, cid, partie=None):
        """Fenêtre des effets d'un plan. partie (a, b) en temps du montage : les effets AJOUTES ne couvrent que ces
        secondes-là (bande bleue sur le plan, bords tirables) ; le plan n'est pas coupé."""
        c = self.projet.clip(cid)
        if not c:
            return
        avant = [dict(e) for e in c.get("effets") or []]
        d = DialogueEffets(self, c, self.params, self.projet.medias)
        if d.exec() == QDialog.Accepted:
            self.projet.marquer()
            ancien = (c.get("transition") or {}).get("position")
            avant_ids = {e["id"] for e in c.get("effets") or []}
            c["effets"], c["transition"] = d.resultat()
            from . import enchainements as EN          # 1.4.64 : « Enregistrer mes gestes »
            EN.Enregistreur.noter([{"action": "effet", "id": e["id"], "plans": "selection"} for e in c["effets"] if e["id"] not in avant_ids]
                                  + ([{"action": "transition", "id": c["transition"]["id"], "plans": "selection"}] if c.get("transition") else []))
            if c["transition"] and ancien and not c["transition"].get("position"):
                c["transition"]["position"] = ancien
            self.timeline.suivre_son_transition(c)
            if partie:
                de = round(max(0.0, partie[0] - c["debut"]), 2)
                a = round(min(duree_clip(c), partie[1] - c["debut"]), 2)
                for e in c["effets"]:
                    if e not in avant and a - de > 0.05:
                        e["de"], e["a"] = de, a
                self.timeline.zone = [None, None]
            self.rafraichir()
            self.timeline.selectionner(cid)
            self.inspecteur.montrer_clip(cid)
            self._ouvrir_volet(1)
            n = len(c["effets"]) + (1 if c.get("transition") else 0)
            if n:
                def voir():
                    self.timeline.aller_a(c["debut"] + 5.0 - (1.0 if c.get("transition") else 0.0))
                    self.apercu_rendu()
                self.encart.suivre_message(_("{n} effet(s) sur « {p} » : étiquettes sur le plan (clic pour régler), résultat visible dans l'aperçu "
                                             "à l'arrêt ; en mouvement : « Aperçu rendu ».", n=n, p=c.get("nom", "")),
                                           (_("Voir en mouvement"), voir))

    def nouveau_texte(self):
        # 1.4.61 : d'abord les modèles prêts, avec leur aperçu animé sur l'image du film ; « Texte classique… » pour l'ancienne fenêtre
        from .dialogues_modeles_titres import DialogueModelesTitres, image_de_fond
        pos = self.timeline.position
        dm = DialogueModelesTitres(self, None, pos, fond=image_de_fond(self.projet, pos))
        if dm.exec() == QDialog.Accepted:
            t = dm.resultat()
            if t["texte"]:
                self.projet.marquer()
                from . import enchainements as EN
                EN.Enregistreur.noter([{"action": "titre_modele", "modele": t["modele"], "texte": t["texte"], "texte2": t.get("texte2", ""),
                                        "duree": round(t["fin"] - t["debut"], 2), "largeur": t["boite"]["largeur"],
                                        "aligne": t["boite"]["aligne"], "debord": t["debord"]}])
                n = self.projet.ajouter_titre(t.pop("texte"), t.pop("debut"), t.pop("fin"), **t)
                self.rafraichir()
                self.encart.message(_("Titre « {m} » posé. Double-clic dessus pour le modifier (texte, place, taille).",
                                      m=MT_nom(n)), 6000)
            return
        if not dm.classique:
            return
        d = DialogueTitre(self, None, self.timeline.position, max(10.0, self.projet.duree()), self._medias_visages())
        if d.exec() != QDialog.Accepted:
            return
        t = d.resultat()
        if not t["texte"]:
            return
        self.projet.marquer()
        modele = d.moderne.currentData()
        if modele:                               # style moderne animé : rendu par le moteur des intros, sur la piste Goodies
            L_, H_ = self.projet.taille
            self.projet.ajouter_goodie("intro_titre", t["debut"], max(t["fin"], t["debut"] + 2.0), x=0.5, y=0.5, taille=L_ / max(1, H_),
                                       options={"texte": t["texte"], "sous_texte": d.sous_moderne.text().strip(), "modele": modele})
            self.rafraichir()
            self.encart.message(_("Texte animé posé sur la piste Goodies : cliquez-le pour changer le texte ou le style."))
            return
        self.projet.ajouter_titre(**{k: v for k, v in t.items() if k != "id"})
        if t.get("suivi"):
            self._suivre(self.projet.titres[-1])
        self.rafraichir()

    def _medias_visages(self):
        out = []
        for m in self.projet.medias:
            inst = ((m.get("analyse") or {}).get("visages") or {}).get("instants") or []
            if inst:
                out.append((m, inst[0]["boite"]))
        return out

    def _suivre(self, titre):
        t = Tache(lambda tache: recettes.suivre_visage(self.projet, titre, self.params), _("Suivi"))
        self.taches.append(t)
        self.encart.suivre(t, _("Suivi de la personne pour « {t} »", t=titre["texte"]))
        t.fini.connect(lambda r, e: self.rafraichir())
        t.start()

    def nouveau_goodie(self, raccord=None):
        """Galerie des Goodies (vignettes) ; les instruments d'aviation, la carte et la manche ouvrent leur fenêtre dédiée."""
        from .dialogues_effets_plus import GalerieGoodies
        d = GalerieGoodies(self, self.params)
        if d.exec() != QDialog.Accepted or not d.choix():
            return
        gid = d.choix()
        if gid == "tableau_de_bord":
            self.tableau_de_bord()
            return
        if gid in ("carte_trajet", "mini_carte"):
            self.trajet()
            return
        if gid == "manche_air":
            self.manche_air()
            return
        recents = [x for x in (self.params.get("goodies_recents") or []) if x != gid]
        self.params["goodies_recents"] = [gid] + recents[:15]
        t = self.timeline.position
        self.projet.marquer()
        g = self.projet.ajouter_goodie(gid, t, min(max(t + 5.0, self.projet.duree()), t + 8.0))
        if gid in ("polaroid", "post_it", "fleche", "bandeau_tendance", "surligne"):
            g["taille"], g["x"], g["y"] = {"fleche": (0.26, 0.5, 0.5), "bandeau_tendance": (0.5, 0.3, 0.22),
                                           "surligne": (0.42, 0.5, 0.75)}.get(gid, (0.32, 0.5, 0.45))
        if gid == "fleche":
            g["options"].update(style="courbe", couleur="#ff3b30", contour="#ffffff", dessin=True)
        elif gid == "bandeau_tendance":
            g["options"].update(texte=_("TITRE CHOC"), style="incline", couleur="#ff8c1a", angle=-4)
        elif gid == "surligne":
            g["options"].update(texte=_("Incroyable"), couleur="#ffe14d")
        elif gid.startswith("lottie:"):                       # élément animé : au centre, sa durée naturelle s'il ne boucle pas
            from . import elements as EL
            e = EL.ELEMENTS.get(gid[7:]) or {}
            g.update(x=0.5, y=0.45, taille=0.42)
            if e.get("fin") == "tenir":
                g["fin"] = g["debut"] + max(3.0, EL.duree(gid[7:]) + 1.5)
        elif gid.startswith("vg_"):                            # au style des vignettes : le style de la dernière vignette
            from . import goodies_vignette as GV
            g["taille"], g["x"], g["y"], texte = GV.DEFAUTS[gid]
            g["options"].update(texte=texte, kit=self.params.get("goodies_vignette_kit") or "elegant")
            g["fin"] = g["debut"] + GV.duree_conseillee(g)
        elif gid == "intro_titre":
            L_, H_ = self.projet.taille
            g.update(x=0.5, y=0.5, taille=L_ / max(1, H_), fin=g["debut"] + 3.5)
            g["options"].update(texte=self.projet.d.get("chaine") or _("Votre titre"), modele="masque")
        if raccord:
            placer_sur_raccord(g, *raccord)
        self.rafraichir()
        self._ouvrir_volet(1)
        self.inspecteur.montrer_selection([g["id"]])
        self.encart.message(_("Goodie posé de {a} à {b} : glissez-le et tirez ses coins dans l'image ; réglages dans l'Inspecteur.",
                              a=_tc(g["debut"]), b=_tc(g["fin"])))

    # ---------------------------------------------------------------- IA locale sur les rushes
    def trier_rushes(self, ids=None):
        """Tri des rushes sur ce poste (0.9.49) : pastilles sur les médias (doublon, flou, tremblé, son raté, silences)."""
        from . import tri_rushes as TR
        ids = list(ids) if ids else None
        n = len([m for m in self.projet.medias if (ids is None or m["id"] in ids) and m.get("genre") in ("video", "image", "audio")])
        if not n:
            self.encart.message(_("Aucun rush à trier : importez d'abord des vidéos, des photos ou des sons."), 6000)
            return None
        projet = self.projet
        t = Tache(lambda tache: TR.trier(projet, ids, lambda f, nom="": tache.avancer(f, nom), lambda: tache.arret),
                  _("Tri des rushes"))
        self.taches.append(t)
        self.encart.suivre(t, _("Tri de {n} rush(es) sur ce poste (doublons, flou, tremblé, son, silences)", n=n))

        def fini(r, err):
            if t in self.taches:
                self.taches.remove(t)
            if err or not isinstance(r, dict):
                return
            self.projet.modifie = True
            self.biblio.remplir(self.projet)
            self.titre_change.emit()
            signales = [k for k, v in r.items() if v]
            if signales and len(signales) <= 2:            # peu de rushes : on dit tout de suite quoi et pourquoi
                lignes = []
                for k in signales:
                    m = self.projet.media(k) or {}
                    lignes.append(_("« {n} » : {r}", n=m.get("nom", ""), r=" ; ".join(r[k].values())))
                self.encart.suivre_message(_("A revoir — {l}. Pastille sur la vignette dans « Médias du projet » et ⚠ sur le plan.",
                                             l=" | ".join(lignes)),
                                           (_("Ne montrer qu'eux"), lambda: self._filtre_biblio(_("à revoir"))), 30000)
                self.timeline.reconstruire() if hasattr(self.timeline, "reconstruire") else None
            elif signales:
                comptes = {}
                for v in r.values():
                    for k in v:
                        comptes[k] = comptes.get(k, 0) + 1
                detail = ", ".join(f"{TR.PASTILLES[k][2].lower()} {c}" for k, c in sorted(comptes.items()))
                self.timeline.reconstruire() if hasattr(self.timeline, "reconstruire") else None
                self.encart.suivre_message(_("{n} rush(es) à revoir sur {t} ({d}) : pastilles sur les vignettes, détail au survol.",
                                             n=len(signales), t=len(r), d=detail),
                                           (_("Ne montrer qu'eux"), lambda: self._filtre_biblio(_("à revoir"))), 20000)
            else:
                self.encart.message(_("✓ {t} rush(es) triés : rien à signaler.", t=len(r)), 8000)
        t.fini.connect(fini)
        t.start()
        return t

    def _filtre_biblio(self, texte):
        champ = getattr(self, "recherche_medias", None)
        if champ is not None:
            champ.setText(texte)
        else:
            self.biblio.filtrer(texte)

    def analyser_rushes(self, ids):
        """Analyse des rushes par le modèle de vision local, en arrière-plan, un par un (rien n'est envoyé)."""
        from . import analyse_locale as AL
        if not AL.disponible(self.params):
            QMessageBox.information(self, _("IA locale"), _("L'analyse se fait sur ce poste, sans rien envoyer ni payer, avec un modèle de "
                                                            "vision : cochez-en un dans Edition › Préférences › IA locale (il se télécharge une fois)."))
            return
        medias = [m for m in self.projet.medias if (not ids or m["id"] in ids) and m.get("genre") in ("video", "image")]
        if not medias:
            return
        params = self.params

        def travail(tache):
            faits = 0
            for k, m in enumerate(medias):
                if tache.arret:
                    break
                tache.avancer(k / len(medias), m["nom"])
                try:
                    AL.analyser(m, params, progression=lambda f, k=k: tache.avancer((k + f) / len(medias), m["nom"]))
                    faits += 1
                except AL.ErreurAnalyse:
                    raise
                except Exception:       # noqa: BLE001 : un rush illisible n'arrête pas les autres
                    continue
            return faits
        t = Tache(travail, _("Analyse des rushes (IA locale)"))
        self.taches.append(t)
        self.encart.suivre(t, _("Analyse de {n} rush(es) par l'IA locale, sur ce poste", n=len(medias)))

        def fini(r, err):
            if t in self.taches:
                self.taches.remove(t)
            if err:
                self.encart.message(_("Analyse impossible : {e}", e=str(err)))
                return
            self.projet.modifie = True
            self.biblio.remplir(self.projet)
            self.encart.message(_("{n} rush(es) analysés : survolez un média pour lire ce que l'IA locale y a vu ; la recherche au-dessus "
                                  "des médias porte aussi dessus.", n=r or 0))
        t.fini.connect(fini)
        t.start()

    def _etiquette_texte_lu(self, ident, texte):
        """Un texte lu dans un rush (immatriculation, panneau) devient une étiquette posée sur le premier plan de ce rush."""
        c = next((x for x in self.projet.clips if x["media"] == ident), None)
        t0 = c["debut"] if c else self.timeline.position
        self.projet.marquer()
        t = self.projet.ajouter_titre(texte, t0, t0 + 4.0, style="etiquette", y=0.12)
        self.rafraichir()
        self._ouvrir_volet(1)
        self.inspecteur.montrer_selection([t["id"]])

    # ---------------------------------------------------------------- image figée, bruitages
    def figer_image(self, t=None):
        """Image figée à la ligne rouge : le plan s'arrête sur cette image pendant quelques secondes (cadre photo,
        légende, flash, déclic au choix), puis reprend. La suite du montage est décalée d'autant."""
        from .dialogues_effets_plus import DialogueFiger
        from . import bruitages as B
        t = self.timeline.position if t is None else t
        c = self.projet.clip_a(t, "video")
        m = self.projet.media(c["media"]) if c else None
        if not m or m.get("genre") != "video":
            self.encart.message(_("Placez la ligne rouge sur un plan vidéo, à l'image à figer."))
            return
        d = DialogueFiger(self)
        if d.exec() != QDialog.Accepted:
            return
        o = d.options()
        src = c["src_debut"] + (t - c["debut"]) * c.get("vitesse", 1.0)
        from .config import dossier_donnees
        dossier = os.path.join(dossier_donnees(), "images_figees")
        os.makedirs(dossier, exist_ok=True)
        png = os.path.join(dossier, f"{os.path.splitext(m['nom'])[0]}_{src:.2f}s.png".replace(" ", "_"))
        try:
            largeur = int(((m.get("fiche") or {}).get("video") or {}).get("largeur") or 1920)
            with open(png, "wb") as f:
                f.write(moteur.image(m["chemin"], src, min(3840, largeur)))
        except Exception as e:      # noqa: BLE001
            QMessageBox.warning(self, _("Image figée"), str(e))
            return
        self.projet.marquer()
        if c["debut"] + 0.04 < t < fin_clip(c) - 0.04:
            self.projet.couper(c["id"], t)
        n = o["duree"]
        for x in self.projet.clips:                 # la suite du montage est décalée de la durée de l'image figée
            if x["debut"] >= t - 1e-3:
                x["debut"] += n
        for x in self.projet.titres + self.projet.goodies:
            if x["debut"] >= t - 1e-3:
                x["debut"] += n
                x["fin"] += n
        mi = self.projet.ajouter_media(png, moteur.sonder(png))
        mi["nom"] = _("Image figée {t}", t=_tc(t))
        ci = self.projet.ajouter_clip(mi["id"], "video", t, 0.0, n)
        ci["nom"] = mi["nom"]
        if o["style"] == "cadre":
            ci["effets"].append({"id": "cadre_photo", "params": dict(E_defauts("cadre_photo"))})
        if o["zoom"]:
            ci["effets"].insert(0, {"id": "zoom_lent", "params": {"force": 0.12, "sens": "avant"}})
        if o["style"] == "bullet":
            ci["effets"].append({"id": "orbite", "params": {"amplitude": 1.0, "vitesse": 1.0}})
            ci["effets"].append({"id": "matrix_vert", "params": {}})
            o["declic"] = False
            B.poser(self.projet, "whoosh", t)
        if o["flash"]:
            ci["transition"] = {"id": "t_fondu_blanc", "params": {"duree": 0.3}}
        if o["legende"]:
            self.projet.ajouter_titre(o["legende"], t + 0.2, t + n - 0.1, style="etiquette", y=0.95, animation="fondu")
        if o["declic"]:
            B.poser(self.projet, "declic", t)
        self.rafraichir()
        self.timeline.selectionner(ci["id"])
        self._ouvrir_volet(1)
        self.inspecteur.montrer_clip(ci["id"])
        self.encart.message(_("Image figée de {n:.1f} s posée à {t} : c'est un plan comme un autre (rognez-le pour changer sa durée, "
                              "Supprimer pour l'enlever).", n=n, t=_tc(t)))

    def bruitage(self, ident=None, t=None):
        """Pose un bruitage au curseur (ou à t) ; sans ident, la fenêtre des bruitages s'ouvre pour choisir et écouter."""
        from . import bruitages as B
        if ident is None:
            from .dialogues_effets_plus import DialogueBruitages
            d = DialogueBruitages(self)
            if d.exec() != QDialog.Accepted or not d.choix():
                return
            ident = d.choix()
        t = self.timeline.position if t is None else t
        self.projet.marquer()
        try:
            c = B.poser(self.projet, ident, t)
        except Exception as e:      # noqa: BLE001
            QMessageBox.warning(self, _("Bruitage"), str(e))
            return
        self.rafraichir()
        self.timeline.selectionner(c["id"])
        self.encart.message(_("Bruitage « {n} » posé à {t} sur la piste {p} : réglez son volume dans l'Inspecteur.",
                              n=B.SONS[ident][0], t=_tc(t), p=self.timeline.libelle_piste(c["piste"])))

    # ---------------------------------------------------------------- aviation (tout réglé par l'utilisateur)
    def _etapes_projet(self):
        for g in self.projet.goodies:
            if g.get("genre") in ("carte_trajet", "mini_carte") and (g.get("options") or {}).get("etapes"):
                return g["options"]["etapes"]
        return []

    def tableau_de_bord(self, groupe=None):
        """Tableau de bord de vol : instruments et profil de vol (nouveau, ou celui d'un groupe déjà posé)."""
        from .dialogues_aviation import DialogueTableau
        from . import aviation as A
        anciens = [g for g in self.projet.goodies if groupe and (g.get("options") or {}).get("groupe") == groupe]
        debut = anciens[0]["debut"] if anciens else 0.0
        fin = anciens[0]["fin"] if anciens else max(10.0, self.projet.duree())
        reg = (anciens[0].get("options") or {}).get("profil") if anciens else None
        d = DialogueTableau(self, debut, fin, reg, [g["genre"] for g in anciens] or None, self._etapes_projet())
        if d.exec() != QDialog.Accepted or not d.instruments():
            return
        self.projet.marquer()
        gs = A.poser_tableau(self.projet, d.debut.value(), max(d.debut.value() + 1, d.fin.value()), d.instruments(), d.reglages(),
                             d.etapes_suivies(), taille=d.taille.value(), groupe=groupe)
        self.rafraichir()
        self._ouvrir_volet(1)
        self.inspecteur.montrer_selection([gs[0]["id"]])
        self.encart.message(_("Tableau de bord posé : {n} instruments. Glissez-les dans l'image ; « Profil de vol… » dans l'Inspecteur pour "
                              "changer les chiffres.", n=len(gs)))

    def trajet(self, goodie=None):
        """Carte animée du trajet et mini-carte (mêmes étapes)."""
        from .dialogues_aviation import DialogueTrajet
        cartes = [g for g in self.projet.goodies if g.get("genre") in ("carte_trajet", "mini_carte")]
        ref = goodie or (cartes[0] if cartes else None)
        debut = ref["debut"] if ref else 0.0
        fin = ref["fin"] if ref else max(10.0, self.projet.duree())
        d = DialogueTrajet(self, debut, fin, (ref or {}).get("options"), avec_mini=not cartes or any(g["genre"] == "mini_carte" for g in cartes))
        if cartes:
            d.c_carte.setChecked(any(g["genre"] == "carte_trajet" for g in cartes))
        if d.exec() != QDialog.Accepted:
            return
        self.projet.marquer()
        opts = d.options()
        voulus = {"carte_trajet": d.c_carte.isChecked(), "mini_carte": d.c_mini.isChecked()}
        for genre, oui in voulus.items():
            g = next((x for x in cartes if x["genre"] == genre), None)
            if oui and g is None:
                g = self.projet.ajouter_goodie(genre, d.debut.value(), d.fin.value(), **(
                    {"taille": 0.42, "x": 0.77, "y": 0.3} if genre == "carte_trajet" else {"taille": 0.2, "x": 0.11, "y": 0.17}))
            if not oui and g is not None:
                self.projet.retirer_element(g["id"])
                continue
            if g is not None:
                g["debut"], g["fin"] = d.debut.value(), max(d.debut.value() + 1, d.fin.value())
                g.setdefault("options", {}).update(opts)
        self.rafraichir()
        self.encart.message(_("Trajet : {n} étapes. La carte se dessine pendant la vidéo ; glissez-la ou tirez ses coins dans l'image.",
                              n=len(opts["etapes"])))

    def manche_air(self, goodie=None):
        from .dialogues_aviation import DialogueManche
        d = DialogueManche(self, goodie["debut"] if goodie else 0.0, goodie["fin"] if goodie else max(10.0, self.projet.duree()),
                           (goodie or {}).get("options"))
        if d.exec() != QDialog.Accepted:
            return
        self.projet.marquer()
        if goodie is None:
            goodie = self.projet.ajouter_goodie("manche_air", d.debut.value(), d.fin.value(), taille=0.2, x=0.9, y=0.2)
        goodie["debut"], goodie["fin"] = d.debut.value(), max(d.debut.value() + 1, d.fin.value())
        goodie.setdefault("options", {}).update(d.options())
        self.rafraichir()
        self._ouvrir_volet(1)
        self.inspecteur.montrer_selection([goodie["id"]])

    def radio(self):
        """Ecoute du son des plans dans la bande radio ; les échanges trouvés sont proposés en sous-titres « radio »."""
        from . import aviation as A, sous_titres as ST
        if not ST.disponible():
            QMessageBox.information(self, _("Echanges radio"), _("L'écoute se fait sur ce poste avec le modèle « Voix » : cochez-le dans "
                                                                  "Edition › Préférences › IA locale (il se télécharge une fois), puis recommencez."))
            return
        projet = self.projet

        def travail(tache):
            return A.detecter_radio(projet, self.params, progression=lambda f, *_a: tache.avancer(f))
        t = Tache(travail, _("Ecoute des échanges radio"))
        self.taches.append(t)
        self.encart.suivre(t, _("Ecoute des échanges radio dans le son des plans"))

        def fini(r, err):
            if t in self.taches:
                self.taches.remove(t)
            if err:
                self.encart.message(_("Ecoute impossible : {e}", e=str(err)))
                return
            if not r:
                self.encart.message(_("Aucune parole trouvée dans le son des plans."))
                return
            from .dialogues_aviation import DialogueRadio
            d = DialogueRadio(self, r)
            if d.exec() == QDialog.Accepted:
                self.projet.marquer()
                self.projet.d["sous_titres_radio"] = d.resultat()
                self.rafraichir()
                self.encart.message(_("{n} sous-titre(s) radio posés (en haut de l'image, style radio). Montage › Sous-titres › Seulement les échanges radio "
                                      "pour les revoir.", n=len(d.resultat())))
        t.fini.connect(fini)
        t.start()

    def editer_plan(self, c):
        """1.1.8 (Philippe, 21/11 23h03 : « double-cliquer doit amener à modifier ce qui est cliqué, pas un effet de
        transition ») : une animation rouvre sa fenêtre avec sa recette, une création IA son atelier, tout autre plan
        (rush, son, bruitage, image) ses réglages dans l'Inspecteur ; les effets restent au clic droit."""
        from . import creations, motion as M
        m = self.projet.media(c.get("media")) or {}
        chemin = m.get("chemin") or ""
        anim = M.recette(chemin) if chemin else None
        if anim:
            anim = {k: v for k, v in anim.items() if k != "moteur"}
            return self.animation_libre(anim) if anim.get("genre") == "libre" else self.animation(anim)
        if chemin and (creations.lire(chemin) or m.get("recette")):
            return self.reprendre_creation(c["id"])
        self.timeline.selectionner(c["id"])
        self._ouvrir_volet(1)
        self.inspecteur.montrer_selection([c["id"]])
        return None

    def editer_element(self, ident):
        if self._zone(ident):
            self._ouvrir_volet(1)
            self.inspecteur.montrer_selection([ident])
            return
        c = self.projet.clip(ident)
        if c:
            self.editer_plan(c)
            return
        for t in self.projet.titres:
            if t["id"] == ident and t.get("modele") and not t.get("cles") and not t.get("suivi"):
                from .dialogues_modeles_titres import DialogueModelesTitres, image_de_fond
                dm = DialogueModelesTitres(self, t, fond=image_de_fond(self.projet, float(t["debut"]) + 0.5))
                if dm.exec() == QDialog.Accepted:
                    self.projet.marquer()
                    t.update(dm.resultat())
                    self.rafraichir()
                return
            if t["id"] == ident:
                d = DialogueTitre(self, t, medias_visages=self._medias_visages())
                if d.exec() == QDialog.Accepted:
                    self.projet.marquer()
                    t.update(d.resultat())
                    if t.get("suivi") and not t["suivi"].get("positions"):
                        self._suivre(t)
                    self.rafraichir()
                return
        for g in self.projet.goodies:
            if g["id"] == ident and (g.get("options") or {}).get("groupe"):
                self.tableau_de_bord(g["options"]["groupe"])
                return
            if g["id"] == ident and g.get("genre") in ("carte_trajet", "mini_carte"):
                self.trajet(g)
                return
            if g["id"] == ident and g.get("genre") == "manche_air":
                self.manche_air(g)
                return
            if g["id"] == ident:
                d = DialogueGoodie(self, g, params=self.params)
                if d.exec() == QDialog.Accepted:
                    self.projet.marquer()
                    g.update(d.resultat())
                    self.rafraichir()
                return

    # ---------------------------------------------------------------- assistant
    def analyser(self):
        if not self.projet.medias:
            self.encart.message(_("Importez d'abord des rushes."))
            return
        self.params["assistant_niveau"] = self.proposition.niveau.currentData()
        self.params.enregistrer()
        indices = self.proposition.indices.text().strip()
        fmt = self.proposition.format.currentData() or None
        duree = self.proposition.duree.value() or None
        niveau = self.proposition.niveau.currentData()
        if niveau == "cloud":
            from . import ia, dialogues_ia
            if not dialogues_ia.verifier_cle(self, self.params):
                return
            if not ia.confirmer_envoi(self, indices + " " + " ".join(m["nom"] for m in self.projet.medias), ia.nom_moteur(self.params)):
                return
            videos = [m for m in self.projet.medias if m.get("genre") == "video"]
            if not ia.confirmer_cout(self, self.params, 3000 + 900 * len(self.projet.medias), min(12, 4 * len(videos))):
                return

        n_med = len(self.projet.medias)
        moteur_txt = {"recettes": _("recettes sans IA"), "locale": _("IA locale, sur ce poste")}.get(niveau) or ia_nom(self.params)

        def travail(tache):
            fiches = A.preparer(self.projet, self.params, progression=lambda f, t: tache.avancer(
                f * 0.7, _("Étape 1/2 : lecture des rushes ({n}) — {t}", n=n_med, t=t or "…")))
            if tache.arret:
                raise InterruptedError()
            tache.avancer(0.72, _("Étape 2/2 : écriture de la proposition ({m})…", m=moteur_txt))
            return A.proposer(self.projet, self.params, fiches, indices=indices, format_=fmt, duree_cible=duree, niveau_force=niveau,
                              rapporter=lambda t: tache.avancer(0.8, _("Étape 2/2 : {t}", t=t)))
        t = Tache(travail, _("Assistant"))
        self.taches.append(t)
        self.encart.suivre(t, _("Analyse des rushes et recette"))
        self.proposition.suivre(t, _("Analyse des rushes et proposition ({m})", m=moteur_txt))
        t.fini.connect(self._recette_prete)
        t.start()
        self.proposition.b_go.setEnabled(False)

    def _recette_prete(self, r, e):
        self.proposition.b_go.setEnabled(True)
        self.biblio.remplir(self.projet)
        if isinstance(e, InterruptedError):
            self.encart.message(_("Analyse arrêtée."))
            return
        if e:
            QMessageBox.warning(self, _("Assistant"), str(e))
            return
        self.proposition.montrer(r)
        self.volet.setCurrentIndex(0)
        from .journal import ecrire
        ecrire("assistant", f"recette {r.get('source')} : {r.get('resume')}")

    def appliquer_recette(self, paquet, remplacer):
        r, choix = paquet["recette"], paquet["choix"]
        if remplacer and self.projet.clips and QMessageBox.question(self, _("Appliquer la recette"), _("Remplacer la timeline actuelle par la proposition ? (Annuler possible)")) != QMessageBox.Yes:
            return
        recettes.appliquer(r, self.projet, self.params, choix, remplacer=remplacer)
        mu = r.get("musique") or {}
        if mu and choix.get("musique", True) and not (mu.get("media") and self.projet.media(mu["media"])) and not self.projet.clips_piste("audio"):
            self.musique_auto(mu.get("ambiance"))       # aucune musique importée : on en trouve une (mes dossiers, sinon libre)
        for t in self.projet.titres:
            if t.get("suivi") and len(t["suivi"].get("positions") or []) <= 2:
                self._suivre(t)
        self.apercu.changer_projet(self.projet)
        self.rafraichir()
        self.timeline.ajuster()
        self._apprendre(r, choix)

    def _apprendre(self, r, choix):
        """Memorise ce qui a ete garde ou refuse (partage entre postes) : les recettes sans IA s'ameliorent."""
        try:
            from . import apprentissage
            d = apprentissage.lire(self.params, "recettes.json") or {}
            for k, v in choix.items():
                cle = f"{r.get('type')}:{k.split(':')[0]}"
                e = d.setdefault(cle, {"garde": 0, "refuse": 0})
                e["garde" if v else "refuse"] += 1
            apprentissage.ecrire(self.params, "recettes.json", d)
        except Exception:
            pass

    def video_libre(self, texte=""):
        """1.4.233 : une phrase, une vidéo, l'IA fait le reste."""
        from .dialogues_video_libre import DialogueVideoLibre
        from .widgets import non_bloquante
        d = non_bloquante(self, "video_libre", lambda: DialogueVideoLibre(self, texte))
        if d is not None and texte and not d.t.toPlainText().strip():
            d.t.setPlainText(texte)
        return d

    def assistant_creation(self, clip=None, musique=False, intro=False):
        """0.9.79 : mode assisté (continuer un rush, scène en plusieurs plans) ; 0.9.80 : de l'idée au résultat, musique et
        chanson comprises ; une seule fenêtre."""
        from .dialogues_assistant_creation import DialogueAssistant
        from .widgets import non_bloquante
        if clip is None and not (musique or intro):
            clip = self._clip_selectionne()
            if clip is None and hasattr(self.projet, "plan_visible"):
                clip = self.projet.plan_visible(self.timeline.position)
        d = non_bloquante(self, "assistant_creation", lambda: DialogueAssistant(self, clip))
        if (musique or intro) and d is not None:
            try:
                d.choisir_genre("intro" if intro else "musique")
            except (RuntimeError, AttributeError):
                pass
        return d

    def detourer_cloud(self, clip, effet):
        """0.9.84 : lever le fond de n'importe quel sujet par le cloud (Bria, fal.ai) : prix demandé, calcul suivi dans la barre du
        bas, méthode « cloud » posée sur l'effet à la fin ; rien n'est repayé pour le même passage."""
        from PySide6.QtWidgets import QMessageBox
        from . import detourage_cloud as DC
        from . import generateurs_video as GV
        from .projet import duree_clip
        from .taches import Tache
        m = self.projet.media(clip["media"])
        if not m:
            return
        if not GV.clef(self.params, "fal"):
            QMessageBox.information(self, _("Changer le fond"), _("Il faut une clef fal.ai (Préférences › Assistant et IA) pour lever le fond "
                                                                  "par le cloud."))
            return
        p = DC.prix(duree_clip(clip))
        if getattr(self, "_test_oui", None) is None and QMessageBox.question(
                self, _("Changer le fond"), _("Lever le fond de ce plan par l'IA cloud (Bria, sur votre clef fal.ai) pour environ {p} $ ? "
                                              "Le résultat est gardé : ce passage ne sera plus jamais payé.", p=p)) != QMessageBox.Yes:
            return
        params = self.params
        t = Tache(lambda tache: DC.fabriquer(params, clip, m, tache.avancer, lambda: tache.arret), _("Changer le fond"))
        t.progression.connect(lambda *_a: None)
        self.encart.suivre(t, _("Le fond est levé par le cloud ({n})", n=m.get("nom", "")))

        def fini(r, err):
            if err or not r:
                return
            self.projet.marquer()
            effet.setdefault("params", {})["methode"] = "cloud"
            self._modifie()
            self.timeline.reconstruire()
            try:
                self.inspecteur.montrer_clip(clip["id"])
            except (AttributeError, RuntimeError):
                pass
        t.fini.connect(fini)
        self.taches.append(t)
        t.start()
        return t

    def bibliotheque_creations(self):
        """0.9.81 : « Ma bibliothèque de créations » (personnages, lieux, voix, styles…), une seule fenêtre, non bloquante."""
        from .dialogues_bibliotheque_creations import DialogueBibliothequeCreations
        from .widgets import non_bloquante
        return non_bloquante(self, "bibliotheque_creations", lambda: DialogueBibliothequeCreations(self))

    def assistant_creation_reprendre(self, seq):
        """0.9.86 : retour du réglage manuel (Séquence IA) vers le mode assisté, avec la séquence telle qu'elle a été réglée."""
        from .dialogues_assistant_creation import DialogueAssistant
        from .widgets import non_bloquante
        d = non_bloquante(self, "assistant_creation", lambda: DialogueAssistant(self, None))
        if d is not None:
            d.reprendre_sequence(seq)
        return d

    def sequence_ia(self, nouvelle=False):
        """Séquence IA : histoire en plusieurs plans (personnages constants, répliques, musique) ; reprend la dernière du projet."""
        from .dialogues_sequence import DialogueSequence
        anc = getattr(self, "_sequence", None)
        if anc is not None and not nouvelle:                 # 0.9.68 : une seule fenêtre, non bloquante
            try:
                from .widgets import reafficher, travail_garde
                if anc.isVisible() or any(t.isRunning() for t in anc.taches) or travail_garde(anc):
                    reafficher(anc)
                    return anc
            except RuntimeError:
                pass
        anciennes = self.projet.d.get("sequences_ia") or []
        d = DialogueSequence(self, None if nouvelle or not anciennes else anciennes[-1])
        d.setModal(False)
        d.finished.connect(lambda _r, d=d: getattr(d, "nouvelle_demandee", False) and self.sequence_ia(nouvelle=True))
        self._sequence = d
        from .widgets import fenetre_de_travail
        fenetre_de_travail(d, lambda: self.sequence_ia(nouvelle=True))
        d.show()
        return d

    def vignette_composee(self, usage="vignette", recette_id=None, clip_id=None):
        """Vignette YouTube ou image fixe composée à partir d'une image du film (zones de couleur, kit de style)."""
        from .dialogues_vignette import DialogueVignette
        rec = None
        if clip_id:
            c = self.projet.clip(clip_id)
            recette_id = (c or {}).get("vignette")
        if recette_id:
            rec = next((r for r in self.projet.d.get("vignettes") or [] if r.get("id") == recette_id), None)
        from .widgets import non_bloquante
        d = non_bloquante(self, "vignette", lambda: DialogueVignette(self, rec, usage))   # 0.9.72 : ne bloque plus PhilCut
        if clip_id:
            d.clip_a_remplacer = clip_id
        d.finished.connect(lambda _r: self.rafraichir())
        return d

    def etalonner(self, clip=None):
        """Étalonnage du plan (roues de couleur, avant / après, auto, accorder) ; 0.9.28."""
        clip = clip or self.projet.clip(self.timeline.selection_id() if hasattr(self.timeline, "selection_id") else None)
        if clip is None:
            t = self.timeline.position
            clip = next((c for c in self.projet.clips_piste("video") if c["debut"] <= t < c["debut"] + __import__("app.projet", fromlist=["duree_clip"]).duree_clip(c)), None)
        if clip is None:
            self.encart.message(_("Placez la ligne rouge sur un plan vidéo (ou sélectionnez-le), puis relancez l'étalonnage."), 6000)
            return None
        from .dialogues_etalonnage import DialogueEtalonnage
        d = DialogueEtalonnage(self, clip)
        d.exec()
        return d

    def presentation_photos(self, chemins=None):
        """Une série de photos devient un clip animé (lancer de cartes, explosion, puzzle, mur…) ; 0.9.27."""
        from .dialogues_presentation import DialoguePresentation
        from .widgets import non_bloquante
        return non_bloquante(self, "presentation", lambda: DialoguePresentation(self, chemins))

    def animation(self, anim=None, genre=None):
        """Animations de chiffres, graphiques et titres (0.9.99), sous-titres animés et habillage (1.0.0) : moteur maison,
        HyperFrames, HeyGen ou Remotion."""
        from .dialogues_motion import DialogueMotion
        from .widgets import non_bloquante
        dlg = non_bloquante(self, "animation", lambda: DialogueMotion(self, anim))
        if genre and dlg is not None and hasattr(dlg, "genre"):
            dlg.genre.setCurrentIndex(max(0, dlg.genre.findData(genre)))
        return dlg

    def animation_libre(self, anim=None):
        """1.1.0 : animation décrite en phrases, écrite par l'IA (composition HyperFrames)."""
        from .dialogues_motion_libre import DialogueMotionLibre
        from .widgets import non_bloquante
        cle = "animation_libre" if not anim else "animation_libre:" + str(anim.get("titre") or anim.get("description", ""))[:60]
        return non_bloquante(self, cle, lambda: DialogueMotionLibre(self, anim))

    def film_motion(self, film):
        """1.4.192 : « Motion long, comme un film » : un texte découpé en plans, fabriqués un par un."""
        from .dialogues_film_motion import DialogueFilmMotion
        from .widgets import non_bloquante
        return non_bloquante(self, "film_motion:" + str(film.get("dossier", "")), lambda: DialogueFilmMotion(self, film))

    def pantin(self, scene=None, chemin_scene=None, clip_id=None):
        """1.3.0 : personnage animé (pantin) : créé par l'IA ou depuis une photo, mouvements, bouche sur la voix."""
        from .dialogues_pantin import DialoguePantin
        from .widgets import non_bloquante
        cle = "pantin" if not chemin_scene else "pantin:" + chemin_scene
        return non_bloquante(self, cle, lambda: DialoguePantin(self, scene, chemin_scene, clip_id))

    def eclate_blender(self, photo=""):
        """1.4.250 : l'éclaté d'un objet par Blender, d'après une phrase ou une photo ; ses images et sa vidéo arrivent dans les médias."""
        from types import SimpleNamespace
        from .dialogues_eclate import DialogueEclate
        from .widgets import non_bloquante
        hote = SimpleNamespace(ajouter=lambda f: self.importer([f]))
        return non_bloquante(self, "eclate_blender:" + photo, lambda: DialogueEclate(self, self.params, hote, photo))

    def ma_charte(self):
        from .dialogues_motion import DialogueCharte
        d = DialogueCharte(self, self.params)
        d.exec()
        return d

    def modeles_montage(self):
        """Modèles de montage tout faits, avec les rushes du projet (0.9.25)."""
        from .dialogues_modeles import DialogueModeles
        from .widgets import non_bloquante
        return non_bloquante(self, "modeles", lambda: DialogueModeles(self))

    def remplacer_element(self, clip):
        """1.0.5 : remplacer un élément de l'image (un avion, une voiture…) par un élément de ma bibliothèque, par Gemini."""
        from .dialogues_remplacer import DialogueRemplacer
        from .widgets import non_bloquante
        return non_bloquante(self, ("remplacer", clip["id"]), lambda: DialogueRemplacer(self, clip))

    def prolonger_plan(self, clip):
        """Quelques secondes de plus au début ou à la fin d'un plan (image tenue, ralenti ou IA), regardées avant d'être posées."""
        from .dialogues_prolonger import DialogueProlonger
        from .widgets import non_bloquante
        return non_bloquante(self, ("prolonger", clip["id"]), lambda: DialogueProlonger(self, clip))

    def monter_par_texte(self):
        """Le texte de ce qui est dit, pour couper la vidéo en effaçant des mots (0.9.23). Fenêtre non bloquante."""
        from .dialogues_texte import DialogueMontageTexte
        d = getattr(self, "_fen_texte", None)
        if d is None:
            d = DialogueMontageTexte(self)
            self._fen_texte = d
            d.finished.connect(lambda _r: setattr(self, "_fen_texte", None))
        else:
            d.remplir()
        d.show()
        d.raise_()
        return d

    def serie_animations(self):
        """1.4.156 : la série d'animations explicatives d'après ce qui est dit (fenêtre non bloquante)."""
        from .dialogues_serie_animations import DialogueSerieAnimations
        d = DialogueSerieAnimations(self)
        self._fen_serie = d
        d.show()
        return d

    def relire_montage(self):
        """1.4.156 : la 2e transcription du film monté et les éclairs d'image (fenêtre non bloquante)."""
        from .dialogues_relecture import DialogueRelecture
        d = DialogueRelecture(self)
        self._fen_relecture = d
        d.show()
        return d

    def atelier_ia(self, famille="image"):
        """Atelier IA local : image du film retouchée, effet sur la partie en jaune, logo ; la musique a sa fabrique (0.9.37)."""
        if famille == "musique":
            return self.fabrique_musique()
        from .dialogues_creatif import DialogueAtelierIA
        self._ouvrir_atelier(DialogueAtelierIA(self, famille))

    def magnifier(self, cid):
        """1.4.187 : une animation finie, embellie par une IA vidéo sans changer ses éléments."""
        from .dialogues_magnifier import DialogueMagnifier
        c = self.projet.clip(cid)
        m = self.projet.media(c["media"]) if c else None
        if not m or m.get("genre") != "video" or not os.path.exists(m.get("chemin") or ""):
            self.encart.message(_("Choisissez une vidéo de la timeline (une animation posée, par exemple)."))
            return None
        from .widgets import non_bloquante
        return non_bloquante(self, ("magnifier", cid), lambda: DialogueMagnifier(self, c, m))

    def partir_d_une_image(self, chemin="", quoi=""):
        """1.4.236 : une image → mise en scène, mini vidéo ou transition ; l'image choisie dans la timeline est proposée d'office."""
        from .dialogues_image_depart import DialogueImageDepart
        c = self._clip_selectionne() if self.timeline.selection() else None
        m = (self.projet.media(c["media"]) or {}) if c else {}
        deja = c if m.get("genre") == "image" and (not chemin or chemin == m.get("chemin")) else None
        if not quoi:
            d = DialogueImageDepart(self, chemin or (m.get("chemin") or "" if deja else ""))
            if d.exec() != QDialog.Accepted:
                return None
            quoi, chemin = d.quoi, d.chemin
        chemin = chemin or m.get("chemin") or ""
        if deja and chemin != m.get("chemin"):
            deja = None
        if quoi == "video":
            d = self.video_libre()
            if d is not None:
                d.poser_image(chemin)
            return d
        avant = None if deja else self.projet.clip_a(self.timeline.position, "video")
        if quoi == "transition":
            if deja:                                            # l'image est déjà là : du plan d'avant vers elle
                avant = next((x for x in sorted(self.projet.clips_piste(deja["piste"]), key=lambda x: -x["debut"])
                              if fin_clip(x) <= deja["debut"] + 0.05), None)
            if avant is None:
                self.encart.message(_("Placez la ligne rouge sur le plan qui précède, puis recommencez : la transition va de ce plan à votre image."))
                return None

        def suite(c):
            self.timeline.selectionner(c["id"])
            if quoi == "transition":
                return self.plan_liaison(self.projet.clip(avant["id"]))
            self.timeline.aller_a(c["debut"] + 0.05)
            return self.atelier_ia("video")
        if deja:
            return suite(deja)
        self._apres_depot = suite
        self._piste_depot = ("video", fin_clip(avant) if avant else float(self.timeline.position))
        self.importer([chemin])
        return None

    def plan_liaison(self, clip=None):
        """Plan de liaison (0.9.56) entre un plan et le suivant ; sans plan donné : le plan sous la tête de lecture, ou le
        plan sélectionné. Fenêtre non bloquante."""
        from . import liaison as L
        from .dialogues_liaison import DialogueLiaison
        if clip is None:
            clip = self._clip_selectionne()
        if clip and not clip["piste"].startswith("video"):
            clip = None
        a, b = (L.plans_voisins(self.projet, clip) if clip else L.plans_autour(self.projet, self.timeline.position))
        if not a or not b:
            self.encart.message(_("Placez la tête de lecture sur le premier des deux plans à relier (ou dans le vide entre eux), "
                                  "puis recommencez : le plan de liaison va de ce plan au suivant."))
            return None
        from .widgets import non_bloquante
        return non_bloquante(self, ("liaison", a["id"], b["id"]), lambda: DialogueLiaison(self, a, b))

    def narration(self, clip=None):
        """Vidéo de narration d'après ce qui est dit (0.9.67) : une fenêtre par piste de voix, non bloquante."""
        from .dialogues_narration import DialogueNarration, piste_de_voix
        cle = piste_de_voix(self.projet, clip)
        ouverts = getattr(self, "_narrations", {})
        anc = ouverts.get(cle)
        if anc is not None:
            try:
                from .widgets import reafficher
                reafficher(anc)
                return anc
            except RuntimeError:
                pass
        d = DialogueNarration(self, clip)
        ouverts[cle] = d
        self._narrations = ouverts
        from .widgets import fenetre_de_travail
        fenetre_de_travail(d)
        d.show()
        return d

    def clip_groupe(self, clip=None, prefs=None):
        """Clip de groupe d'après une chanson (0.9.66) : le morceau choisi, sinon celui sous la ligne rouge sur une piste de
        son, sinon un fichier. Fenêtre non bloquante ; une seule par morceau."""
        from .dialogues_clip_groupe import DialogueClipGroupe
        from .projet import fin_clip
        if clip is None:
            c = self._clip_selectionne()
            if c is not None and not c["piste"].startswith("video"):
                clip = c
        if clip is None:
            t = self.timeline.position
            clip = next((c for p in self.projet.pistes_audio() for c in self.projet.clips_piste(p) if c["debut"] <= t < fin_clip(c)), None)
        chemin = None
        if clip is None:
            from .widgets import ouvrir_fichier
            chemin = ouvrir_fichier(self, _("Chanson du clip"), _("Sons") + " (*.mp3 *.wav *.flac *.ogg *.m4a *.aac *.opus)", "musique",
                                    self.params)
            if not chemin:
                return None
        ouverts = getattr(self, "_clips_groupe", {})
        cle = clip["id"] if clip else chemin
        anc = ouverts.get(cle)
        if anc is not None:
            try:
                from .widgets import reafficher
                reafficher(anc)
                return anc
            except RuntimeError:
                pass
        d = DialogueClipGroupe(self, clip, chemin, prefs)
        ouverts[cle] = d
        self._clips_groupe = ouverts
        from .widgets import fenetre_de_travail
        fenetre_de_travail(d)
        d.show()
        return d

    def _ouvrir_clip_apres_import(self, chemin, prefs, essais=40):
        """Après la pose d'un morceau de la Fabrique avec « Clip » choisi : la fenêtre du clip s'ouvre sur ce morceau dès
        qu'il est dans la timeline (l'import se fait en fond)."""
        from PySide6.QtCore import QTimer
        c = next((x for x in self.projet.clips if (self.projet.media(x["media"]) or {}).get("chemin") == chemin), None)
        if c is not None:
            self.clip_groupe(c, prefs)
        elif essais > 0:
            QTimer.singleShot(250, lambda: self._ouvrir_clip_apres_import(chemin, prefs, essais - 1))

    def faire_parler(self, clip=None, genre="video"):
        """Lèvres sur le son (0.9.65) : un plan vidéo dont la bouche suit le son posé dessous (genre « video »), ou une image
        du personnage qui devient une vidéo (genre « image »). Fenêtre non bloquante."""
        from .dialogues_levres import DialogueLevres
        if genre == "video":
            clip = clip or self._clip_selectionne()
            if clip is None:
                t = self.timeline.position
                clip = next((c for c in self.projet.clips_piste("video") if c["debut"] <= t < c["debut"] + (c["src_fin"] - c["src_debut"])), None)
            if clip is None or not clip["piste"].startswith("video"):
                self.encart.message(_("Cliquez d'abord le plan vidéo à faire parler (ou placez la ligne rouge dessus)."))
                return None
        from .widgets import non_bloquante
        return non_bloquante(self, ("levres", (clip or {}).get("id"), genre), lambda: DialogueLevres(self, clip, genre))

    def continuer_voix(self, clip=None, debut=None, sur_liaison=None):
        """« Continuer avec ma voix » (0.9.57) : la voix du plan donné (ou du plan sous la ligne rouge, piste Voix ou plan
        vidéo qui a du son) dit une nouvelle phrase. Fenêtre non bloquante."""
        from .dialogues_voix_suite import DialogueVoixSuite
        if clip is None:
            t = self.timeline.position
            clip = next((c for p in ["voix"] + self.projet.pistes_audio() + ["video"]
                         for c in [self.projet.clip_a(max(0.0, t - 0.05), p)] if c), None)
        from .widgets import non_bloquante
        cle = ("voix_suite", (clip or {}).get("id"), (sur_liaison or {}).get("id") if isinstance(sur_liaison, dict) else sur_liaison)
        return non_bloquante(self, cle, lambda: DialogueVoixSuite(self, clip, debut, sur_liaison))

    def effacer_objet_video(self, clip):
        """1.4.74 : un objet suivi sur le plan puis effacé (SAM 2 ; LaMa ou MiniMax-Remover), sur ce poste."""
        from .dialogues_effacer_video import DialogueEffacerVideo
        from .widgets import non_bloquante
        m = self.projet.media((clip or {}).get("media")) or {}
        if not clip or m.get("genre") != "video":
            self.encart.message(_("Effacer un objet demande un plan vidéo."))
            return None
        return non_bloquante(self, ("effacer_objet", clip["id"]), lambda: DialogueEffacerVideo(self, clip))

    def chercher_rushes(self):
        """1.4.78 : chercher un mot dit ou une chose vue dans tous les rushes du projet."""
        from .dialogues_recherche_rushes import DialogueRechercheRushes
        from .widgets import non_bloquante
        return non_bloquante(self, ("chercher_rushes",), lambda: DialogueRechercheRushes(self))

    def _plan_video(self, clip, quoi, photo=False):
        m = self.projet.media((clip or {}).get("media")) or {}
        if not clip or m.get("genre") not in (("video", "image") if photo else ("video",)):
            self.encart.message(_("{q} demande un plan vidéo.", q=quoi))
            return False
        return True

    def effet_sur_objet(self, clip=None, effet=None):
        """1.4.78 : un effet posé sur un objet suivi (ou autour), sur ce poste. 1.4.82 : aussi sur une photo."""
        from .dialogues_plan_ia import DialogueEffetObjet
        from .widgets import non_bloquante
        clip = clip or self._clip_selectionne()
        if not self._plan_video(clip, _("Effet sur un objet"), photo=True):
            return None
        return non_bloquante(self, ("effet_objet", clip["id"]), lambda: DialogueEffetObjet(self, clip, effet))

    def personnages(self, clip=None, mode="nets"):
        """1.4.82 : visages plus nets (tout un plan), retouche beauté et silhouette (photo ou passage court)."""
        from .dialogues_plan_ia import DialoguePersonnages
        from .widgets import non_bloquante
        clip = clip or self._clip_selectionne()
        if not self._plan_video(clip, _("Améliorer les personnages"), photo=True):
            return None
        return non_bloquante(self, ("personnages", mode, clip["id"]), lambda: DialoguePersonnages(self, clip, mode))

    def mise_au_point(self, clip=None):
        """1.4.78 : la netteté choisie après coup, d'après la profondeur de chaque image."""
        from .dialogues_plan_ia import DialogueMiseAuPoint
        from .widgets import non_bloquante
        clip = clip or self._clip_selectionne()
        if not self._plan_video(clip, _("La mise au point")):
            return None
        return non_bloquante(self, ("mise_au_point", clip["id"]), lambda: DialogueMiseAuPoint(self, clip))

    def chanter_avec_ma_voix(self, clip):
        """1.4.73 : la voix chantée du morceau de ce plan prend le timbre de votre enregistrement ; le plan garde sa place."""
        from .dialogues_chant import DialogueChanter
        from .widgets import non_bloquante
        if not clip:
            return None
        m = self.projet.media(clip.get("media")) or {}
        cid = clip["id"]
        return non_bloquante(self, ("chanter", cid), lambda: DialogueChanter(
            self, self.params, m.get("chemin"), None, lambda chemin: self.remplacer_media_clip(cid, chemin),
            _("Remplacer le morceau du plan")))

    def separer_sons(self, clip=None, fichier=None, instruments=False):
        """Séparer voix, musique et bruits (0.9.53), ou les 12 instruments (1.4.205), d'un plan du film ou d'un fichier ; fenêtre non
        bloquante."""
        from .dialogues_separation import DialogueInstruments, DialogueSeparation
        if clip is None and fichier is None:
            clip = self._clip_selectionne()
            if clip is None:
                from .widgets import ouvrir_fichier
                fichier = ouvrir_fichier(self, _("Son ou vidéo à séparer"),
                                         _("Sons et vidéos") + " (*.mp3 *.wav *.flac *.ogg *.m4a *.aac *.opus *.mp4 *.mov *.mkv *.webm)",
                                         "musique", self.params)
                if not fichier:
                    return None
        from .widgets import non_bloquante
        quoi = DialogueInstruments if instruments else DialogueSeparation
        d = non_bloquante(self, (quoi.__name__, (clip or {}).get("id"), fichier), lambda: quoi(self, clip, fichier))
        self._separation = d
        return d

    def _ouvrir_atelier(self, d):
        """L'Atelier IA reste ouvert à côté du film (non bloquant) : on continue à travailler pendant le calcul."""
        anc = getattr(self, "_atelier", None)
        if anc is not None:
            try:
                from .widgets import travail_garde
                fam = lambda x: getattr(getattr(x, "famille", None), "currentData", lambda: None)()  # noqa: E731
                meme = fam(anc) == fam(d)
                if anc._en_calcul() or (meme and travail_garde(anc)):   # 1.1.2 : travail gardé de la même famille
                    anc._reafficher()
                    d.deleteLater()
                    return anc
            except RuntimeError:
                pass
        self._atelier = d
        from .widgets import fenetre_de_travail
        fenetre_de_travail(d)
        d.show()
        d.raise_()
        return d

    def reprendre_en_cours(self, choix=None):
        """1.2.1 : « Fabrique IA › Reprendre une création en cours… » : les créations gardées à chaque changement (Fabrique
        musique, assistant musique, clip de groupe, motion design IA) et les séquences de l'assistant vidéo."""
        from . import en_cours as EC, sequence_ia as Q
        import time as _t
        liste = [("ec", x, EC.resume(x), x.get("modifie", "")) for x in EC.lister()]
        liste += [("seq", s, _("Assistant vidéo") + " · " + Q.resume_en_cours(s),
                   _t.strftime("%Y-%m-%d %H:%M:%S", _t.localtime(s.get("_modifiee") or s.get("cree") or 0))) for _c, s in Q.en_cours()]
        liste = [x[:3] for x in sorted(liste, key=lambda x: x[3], reverse=True)]     # 1.4.7 : la dernière modifiée en tête
        if not liste:
            self.encart.message(_("Aucune création en cours sur ce poste."), 6000)
            return None
        if choix is None:
            from PySide6.QtWidgets import QInputDialog
            noms = [x[2] for x in liste]
            from .widgets import choisir_element
            nom, ok = choisir_element(self, _("Reprendre une création en cours"), _("Création :"), noms, 0)
            if not ok:
                return None
            choix = noms.index(nom)
        quoi, x, _n = liste[choix]
        if quoi == "seq":
            d = self.assistant_creation()
            d.reprendre_sequence(x)
            return d
        e, g = x["etat"], x["genre"]
        if g == "fabrique_musique":
            d = self.fabrique_musique(fiche=e.get("fiche"))
            if e.get("resultat") and os.path.exists(e["resultat"]):
                from . import musique_ia as MI
                d._fini(d.fiche(), (e["resultat"], MI.consigne(d.fiche(), self.params)), None)
        elif g == "assistant_musique":
            d = self.assistant_creation(musique=True)
            d.reprendre_musique(e)
        elif g == "clip_groupe":
            from .dialogues_clip_groupe import DialogueClipGroupe
            from .widgets import fenetre_de_travail
            d = DialogueClipGroupe(self, None, e.get("chemin"))
            d.reprendre(e)
            fenetre_de_travail(d)
            d.show()
        elif g == "motion_ia":
            d = self.animation_libre()
            d.appliquer_anim(e.get("anim") or {}, x.get("titre", ""))
        elif g == "film_motion" and (e.get("film") or {}).get("plans"):
            d = self.film_motion(e["film"])
        elif g == "pantin":
            d = self.pantin(e.get("scene"), e.get("chemin"))
        else:
            return None
        s_ = getattr(d, "_suivi_en_cours", None)
        if s_ is not None:                               # la même entrée continue d'être tenue à jour
            s_.ident = x["id"]
        return d

    def son_pour_voix(self):
        """1.2.0 (« Mes voix… », voix réelle depuis la timeline) : le son de la partie jaune, sinon du plan sous la ligne rouge,
        en WAV (voix et musiques à leur place) ; la voix en est ensuite séparée."""
        from . import levres
        from .projet import fin_clip
        a, b = self.timeline.zone
        if a is None or b is None or b - a < 1:
            t = float(self.timeline.position)
            c = self.projet.clip_a(t, "video") or self.projet.clip_a(t, "voix") or self.projet.clip_a(t, "audio")
            if not c:
                raise RuntimeError(_("Choisissez une partie en jaune, ou placez la ligne rouge sur un plan où l'on entend la voix."))
            a, b = float(c["debut"]), float(fin_clip(c))
        from .creations import dossier
        sortie = os.path.join(dossier(), f"voix_timeline_{int(a * 10)}_{int(b * 10)}.wav")
        return levres.extraire_son(self.projet, a, min(b, a + 60), sortie)

    def fabrique_musique(self, fiche=None, remplace=None):
        """Fabrique musique (brique commune avec PhilMusic) : PhilCut lui donne de quoi poser le morceau dans le film."""
        from .dialogues_musique_ia import DialogueFabriqueMusique, Hote
        ed = self
        h = Hote()
        h.bibliotheque = self.bibliotheque_creations

        def poser(chemin, r, a_la_ligne):
            ed._piste_depot = ("audio", float(ed.timeline.position if a_la_ligne else 0.0), dict(r, volume=0.8, _couper_fin=True))
            ed.importer([chemin])
            from . import creations
            cl = ((creations.lire(chemin) or {}).get("fiche") or {}).get("clip")
            if cl and cl.get("lieu"):
                ed._ouvrir_clip_apres_import(chemin, cl)
        h.poser = poser
        h.clip = True
        h.son_timeline = self.son_pour_voix
        h.garder = lambda chemin: ed.importer([chemin])
        if remplace:
            h.remplacer = lambda chemin, r: ed.remplacer_media_clip(remplace, chemin, r)
        duree = max(10.0, min(240.0, round(self.projet.duree() or 60.0)))
        anc = getattr(self, "_fab_musique", None)
        if anc is not None and fiche is None and remplace is None:
            try:
                from .widgets import reafficher, travail_garde
                if anc.en_calcul() or (anc.resultat and anc.isHidden()) or anc.isVisible() or travail_garde(anc):
                    reafficher(anc)
                    return anc
            except RuntimeError:
                pass
        d = DialogueFabriqueMusique(self, self.params, h, fiche, duree)
        self._fab_musique = d
        from .widgets import fenetre_de_travail          # 1.1.2 : Réduire toujours là ; fermer ne perd plus la fiche
        fenetre_de_travail(d, lambda: (setattr(self, "_fab_musique", None), self.fabrique_musique()))
        d.show()                           # non bloquante (0.9.64) : on continue à monter pendant la création
        return d

    def reprendre_creation(self, clip_id=None, media_id=None):
        """Rouvre l'Atelier IA avec ce qui a servi à créer ce morceau, cette image ou ce clip (phrase, paroles, voix, durée) ;
        le nouveau résultat peut remplacer l'ancien dans le film."""
        from . import creations
        from .dialogues_creatif import DialogueAtelierIA
        c = self.projet.clip(clip_id) if clip_id else None
        m = self.projet.media(c["media"] if c else media_id) or {}
        rec = creations.lire(m.get("chemin") or "") or m.get("recette")
        if not rec:
            self.encart.message(_("Ce fichier n'a pas de recette IA : il n'a pas été créé par l'Atelier IA de PhilCut 0.9.19 ou plus."), 7000)
            return
        if c is None:
            c = next((x for x in self.projet.clips if x["media"] == m.get("id")), None)
        if rec.get("outil") == "pantin":                           # 1.3.0 : la scène du personnage animé, telle qu'elle était
            from . import pantin as PN
            try:
                sc = PN.charger_scene(rec.get("scene") or "")
            except (OSError, ValueError):
                self.encart.message(_("La scène de ce personnage animé n'est plus sur ce poste."), 7000)
                return None
            return self.pantin(sc, rec.get("scene"), c["id"] if c else None)
        if rec.get("outil") == "fabrique":                         # 0.9.40 : plan IA de la Fabrique (cloud ou Flow), réglages d'origine
            return self.window().fabrique(recette=rec)
        if (rec.get("famille") or "musique") == "musique":          # 0.9.37 : la fabrique musique, avec la fiche d'origine
            fiche = rec.get("fiche") or {"phrase": rec.get("prompt") or "", "duree": rec.get("duree") or 60,
                                         "instrumental": rec.get("instrumental", True), "paroles": rec.get("paroles") or "",
                                         "voix": rec.get("voix") or "auto", "langue": rec.get("langue") or "fr",
                                         "style": (rec.get("effet") or "m_pop_aerienne")[2:]}
            return self.fabrique_musique(fiche, c["id"] if c else None)
        d = DialogueAtelierIA(self, rec.get("famille") or "musique")
        d.reprendre(rec, c["id"] if c else None)
        self._ouvrir_atelier(d)

    def remplacer_media_clip(self, clip_id, chemin, reglages=None, marquer=True):
        """Le plan garde sa place et ses réglages ; il utilise le nouveau fichier (le morceau gardé dans l'aperçu). Annulable."""
        c = self.projet.clip(clip_id)
        if not c or not chemin:
            return False
        if marquer:
            self.projet.marquer()
        nm = self.projet.ajouter_media(chemin, moteur.sonder(chemin))
        c["media"] = nm["id"]
        c["nom"] = nm["nom"]
        if reglages:
            d, f = float(reglages.get("src_debut", 0.0)), float(reglages.get("src_fin", 0.0))
            if f > d:
                c["src_debut"], c["src_fin"] = d, f
        self.biblio.remplir(self.projet)
        self.rafraichir()
        self.encart.message(_("Le plan utilise la nouvelle version ; l'ancienne reste dans les médias."), 6000)
        return True

    # ------------------------------------------------------------------ 1.4.110 : animations et plans finis d'un projet à l'autre
    def media_vers_biblio(self, ident, nom=None):
        """Le média (vidéo) rangé dans ma bibliothèque, genre « animation », avec sa recette (.motion.json) s'il en a une."""
        from . import bibliotheque_creations as B
        m = self.projet.media(ident)
        if not m or not os.path.exists(m.get("chemin") or ""):
            return None
        if nom is None:
            nom = getattr(self, "_test_nom_biblio", None)
        if nom is None:
            from PySide6.QtWidgets import QInputDialog
            nom, ok = QInputDialog.getText(self, _("Garder dans ma bibliothèque"), _("Nom :"),
                                           text=m.get("nom") or os.path.splitext(os.path.basename(m["chemin"]))[0])
            if not ok or not nom.strip():
                return None
        fichiers = {"video": m["chemin"]}
        base, ext = os.path.splitext(m["chemin"])
        origines = [base[:-4] + e for e in (".mp4", ".mov")] if base.endswith("_son") else [m["chemin"]]
        recette = next((o + ".motion.json" for o in origines if os.path.exists(o + ".motion.json")), None)
        if recette:
            fichiers["recette"] = recette
        e = B.garder(self.params, "animation", nom.strip(), _("{d:.1f} s", d=float((m.get("fiche") or {}).get("duree") or 0)),
                     fichiers)
        self.encart.message(_("« {n} » gardé dans votre bibliothèque : Médias › clic droit › « Depuis ma bibliothèque… » dans "
                              "n'importe quel projet.", n=e["nom"]), 7000)
        return e

    def media_depuis_biblio(self):
        """Une animation ou un plan fini de ma bibliothèque, ajouté aux médias de ce projet."""
        from . import moteur
        from .dialogues_bibliotheque_creations import choisir_entree
        e = choisir_entree(self, self.params, ("animation",), _("Depuis ma bibliothèque : animation, plan fini"),
                           vide=_("Rien encore : clic droit sur une vidéo des médias › « Garder dans ma bibliothèque », ou "
                                  "« Garder dans ma bibliothèque » à la fin d'une animation."))
        if not e:
            return None
        ch = (e.get("fichiers") or {}).get("video")
        if not ch or not os.path.exists(ch):
            return None
        m = next((x for x in self.projet.medias if x.get("chemin") == ch), None) or self.projet.ajouter_media(ch, moteur.sonder(ch))
        m["nom"] = e["nom"]
        self.biblio.remplir(self.projet)
        self.rafraichir()
        return m

    def copier_media(self, media_id):
        from .dialogues_creatif import enregistrer_copie
        m = self.projet.media(media_id) or {}
        c = enregistrer_copie(self, m.get("chemin"), self.params)
        if c:
            self.encart.message(_("✓ Copie enregistrée : {f}", f=c), 7000)

    def inserer_image(self, png, t, duree=3.0, nom=""):
        """Insère une image à l'instant t (la suite du montage se décale), avec un zoom lent ; annulable."""
        self.projet.marquer()
        c = self.projet.clip_a(t, "video")
        if c and c["debut"] + 0.04 < t < fin_clip(c) - 0.04:
            self.projet.couper(c["id"], t)
        for x in self.projet.clips:
            if x["debut"] >= t - 1e-3:
                x["debut"] += duree
        for x in self.projet.titres + self.projet.goodies:
            if x["debut"] >= t - 1e-3:
                x["debut"] += duree
                x["fin"] += duree
        mi = self.projet.ajouter_media(png, moteur.sonder(png))
        mi["nom"] = nom or os.path.basename(png)
        ci = self.projet.ajouter_clip(mi["id"], "video", t, 0.0, duree)
        ci["nom"] = mi["nom"]
        ci["effets"].insert(0, {"id": "zoom_lent", "params": {"force": 0.08, "sens": "avant"}})
        self.biblio.remplir(self.projet)
        self.rafraichir()
        self.timeline.selectionner(ci["id"])
        self.encart.message(_("Image insérée à {t} ; la suite du montage est décalée de {d} s.", t=_tc(t), d=duree))
        return ci

    def inserer_tampon(self, video, t, nom="", src_fin=None, vitesse=1.0, marquer=True, message=True):
        """Insère un tampon vidéo (avec son son) à l'instant t sur la piste Vidéo 1 ; la suite du montage se décale. Annulable.
        src_fin : le couper à cette durée ; vitesse : accéléré (> 1) ou ralenti (< 1)."""
        f = moteur.sonder(video)
        duree_src = float(f.get("duree") or 2.0)
        src_fin = min(float(src_fin), duree_src) if src_fin else duree_src
        vitesse = max(0.1, min(16.0, float(vitesse or 1.0)))
        duree = src_fin / vitesse
        if marquer:
            self.projet.marquer()
        c = self.projet.clip_a(t, "video")
        if c and c["debut"] + 0.04 < t < fin_clip(c) - 0.04:
            self.projet.couper(c["id"], t)
        for x in self.projet.clips:
            if x["debut"] >= t - 1e-3:
                x["debut"] += duree
        for x in self.projet.titres + self.projet.goodies:
            if x["debut"] >= t - 1e-3:
                x["debut"] += duree
                x["fin"] += duree
        mi = self.projet.ajouter_media(video, f)
        mi["nom"] = nom or os.path.basename(video)
        ci = self.projet.ajouter_clip(mi["id"], "video", t, 0.0, src_fin, vitesse)
        ci["nom"] = mi["nom"]
        ci["ajustement"] = "contenir_flou"
        self.biblio.remplir(self.projet)
        self.rafraichir()
        self.timeline.selectionner(ci["id"])
        if message:
            self.encart.message(_("Tampon « {n} » inséré à {t} ({d:.1f} s) ; la suite du montage est décalée. Supprimer le plan le retire.",
                                  n=mi["nom"], t=_tc(t), d=duree), 8000)
        return ci

    def placer_tampon(self, video, nom, choix):
        """Pose un tampon selon la fenêtre « Où mettre ce tampon ? » : choix = {"t", "comment": inserer|dessus|remplacer,
        "zone": (a, b), "src_fin", "vitesse", "son"}. Une seule annulation remet tout comme avant."""
        comment = choix.get("comment", "inserer")
        t = float(choix.get("t") or 0.0)
        src_fin, vitesse = choix.get("src_fin"), float(choix.get("vitesse") or 1.0)
        if comment == "dessus":
            f = moteur.sonder(video)
            d_src = float(f.get("duree") or 2.0)
            fin = min(float(src_fin), d_src) if src_fin else d_src
            ci = self.poser_au_dessus(video, t, nom, fin / vitesse)
            ci["src_fin"] = fin
            ci["vitesse"] = vitesse
            ci["muet"] = not choix.get("son", True)
            self.rafraichir()
            self.encart.message(_("Tampon « {n} » posé par-dessus le film à {t} ({d:.1f} s) : rien n'est décalé. Supprimer le plan le retire.",
                                  n=nom, t=_tc(t), d=fin / vitesse), 8000)
            return ci
        if comment == "remplacer" and choix.get("zone"):
            a, b = choix["zone"]
            self.projet.marquer()
            self.projet.partie(a, b, False)
            self.timeline.zone = [None, None]
            ci = self._cadrer_tampon(self.inserer_tampon(video, a, nom, src_fin, vitesse, marquer=False, message=False), choix)
            self.encart.message(_("La partie en jaune ({a} → {b}) est remplacée par le tampon « {n} » ({d:.1f} s). Annuler pour revenir.",
                                  a=_tc(a), b=_tc(b), n=nom, d=duree_clip(ci)), 8000)
            return ci
        return self._cadrer_tampon(self.inserer_tampon(video, t, nom, src_fin, vitesse), choix)

    def _cadrer_tampon(self, ci, choix):
        """Tampon d'un autre format que le projet (16:9 dans un projet 9:16…) : fond flou, bandes noires, recadré
        (centre, gauche, droite) ou suivi de la personne, selon le choix."""
        mode = choix.get("cadrage") or "contenir_flou"
        if ci is None:
            return ci
        if mode.startswith("remplir"):
            ci["ajustement"] = "remplir"
            ci["cadre_x"] = {"remplir_g": 0.0, "remplir_d": 1.0}.get(mode, 0.5)
        elif mode == "suivi":
            ci["ajustement"] = "contenir_flou"
            self.rafraichir()
            try:
                self.recadrer_suivi(ci)
            except Exception:      # noqa: BLE001 : à défaut, il reste entier sur fond flou
                pass
            return ci
        else:
            ci["ajustement"] = mode
        self.rafraichir()
        return ci

    def poser_son(self, son, t, nom=""):
        """Pose un tampon sonore (réplique, bruit) à l'instant t sur une piste de son libre, sans décaler le film. Annulable."""
        from . import bruitages
        f = moteur.sonder(son)
        d = float(f.get("duree") or 1.0)
        self.projet.marquer()
        mi = self.projet.ajouter_media(son, f)
        mi["nom"] = nom or os.path.basename(son)
        piste = bruitages.piste_libre(self.projet, t, d)
        ci = self.projet.ajouter_clip(mi["id"], piste, t)
        ci["nom"] = mi["nom"]
        self.projet.ranger(piste)
        self.biblio.remplir(self.projet)
        self.rafraichir()
        self.timeline.selectionner(ci["id"])
        self.encart.message(_("Son « {n} » posé à {t} sur la piste {p} ({d:.1f} s) ; réglez son volume dans l'Inspecteur.",
                              n=mi["nom"], t=_tc(t), p=piste, d=d), 8000)
        return ci

    def reunir_sons(self, cid):
        """1.4.196 : le plan et les bruitages et musiques posés dessous réunis dans la piste vidéo ; Ctrl+Z les rend séparés."""
        from . import transfo as TF
        from .creations import dossier
        c = self.projet.clip(cid)
        if not c or c["piste"] != "video":
            self.encart.message(_("Choisissez un plan de la piste Vidéo 1."), 6000)
            return None
        sons = TF.sons_sous(self.projet, c)
        if not sons:
            self.encart.message(_("Aucun son ne tient sous ce plan : ceux qui dépassent (une musique de tout le film) restent à part."), 8000)
            return None
        import re as _re
        base = _re.sub(r"[^\w .-]", "", c.get("nom") or "plan")[:40].strip() or "plan"
        sortie = os.path.join(dossier(), f"{base} avec ses sons {int(time.time())}.mp4")
        t = Tache(lambda tache: TF.reunir_sons(self.projet, c, sons, sortie, lambda f: tache.avancer(f), lambda: tache.arret), _("Réunir les sons"))
        self.taches.append(t)
        self.encart.suivre(t, _("« {n} » et {k} son(s) réunis en un seul plan", n=c.get("nom") or base, k=len(sons)))

        def fini(r, e):
            if t in self.taches:
                self.taches.remove(t)
            if e or not r:
                if e:
                    QMessageBox.warning(self, _("Réunir les sons"), str(e)[-400:])
                return
            ici = {x["id"] for x in self.projet.clips}
            if c["id"] not in ici:                                # le plan a été retiré pendant le calcul
                return
            self.projet.marquer()
            m = self.projet.ajouter_media(sortie, moteur.sonder(sortie))
            m["nom"] = os.path.basename(sortie)
            TF.remplacer_par_reuni(self.projet, self.projet.clip(cid), [x for x in sons if x["id"] in ici], m)
            self.biblio.remplir(self.projet)
            self.rafraichir()
            self.encart.message(_("Sons réunis dans le plan. Ctrl+Z les rend séparés."), 8000)
        t.fini.connect(fini, Qt.QueuedConnection)
        t.start()
        return t

    def aplatir_plan(self, cid):
        """1.4.63 : secours « Aplatir ce plan » : refait en un fichier (export puis réimport, faits par PhilCut)."""
        from . import transfo as TF
        from .creations import dossier
        c = self.projet.clip(cid)
        if not c:
            return
        import re as _re
        base = _re.sub(r"[^\w .-]", "", c.get("nom") or "plan")[:40].strip() or "plan"
        sortie = os.path.join(dossier(), f"{base} aplati {int(time.time())}.mp4")
        t = Tache(lambda tache: TF.aplatir(self.projet, c, sortie, progression=lambda f: tache.avancer(f), arret=lambda: tache.arret),
                  _("Aplatir le plan"))
        self.taches.append(t)
        self.encart.suivre(t, _("Plan « {n} » refait en un seul fichier", n=c.get("nom") or base))

        def fini(r, e):
            if t in self.taches:
                self.taches.remove(t)
            if e:
                QMessageBox.warning(self, _("Aplatir le plan"), str(e)[-400:])
                return
            self.projet.marquer()
            m = self.projet.ajouter_media(sortie, moteur.sonder(sortie))
            m["nom"] = os.path.basename(sortie)
            TF.remplacer_par_aplati(self.projet, c, m)
            self.biblio.remplir(self.projet)
            self.rafraichir()
            self.encart.message(_("Plan aplati : la lecture montre maintenant les mêmes images que l'export. Ctrl+Z revient à l'original."), 8000)
        t.fini.connect(fini)
        t.start()

    def atelier_son(self, cid):
        """1.4.59 : l'Atelier son (brique commune avec PhilMusic) sur le son d'un plan. Un plan vidéo : son son est d'abord
        détaché (posé sur une piste de sons, la vidéo devient muette). Seule la partie utilisée du fichier est retouchée."""
        from .dialogues_atelier_son import DialogueAtelierSon, Hote
        from . import atelier_son as S
        from .creations import dossier
        from .projet import duree_clip
        c = self.projet.clip(cid)
        m = self.projet.media(c["media"]) if c else None
        if not m or not os.path.exists(m.get("chemin") or ""):
            self.encart.message(_("Le fichier de ce plan est introuvable."))
            return
        d_media = float((m.get("fiche") or {}).get("duree") or 0)
        entier = m["genre"] == "audio" and c["src_debut"] < 0.02 and c["src_fin"] > d_media - 0.05
        if entier:
            source = m["chemin"]
        else:                                   # la partie utilisée, en WAV : les temps de l'atelier sont ceux du plan
            import re as _re
            base = _re.sub(r"[^\w .-]", "", os.path.splitext(m.get("nom") or "son")[0])[:40].strip() or "son"
            source = os.path.join(dossier(), f"{base} {int(c['src_debut'] * 10)}-{int(c['src_fin'] * 10)}.wav")
            moteur.lancer(["-ss", f"{c['src_debut']:.3f}", "-t", f"{c['src_fin'] - c['src_debut']:.3f}", "-i", m["chemin"], "-vn",
                           "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", source])
        h = Hote()
        h.titre = c.get("nom") or m.get("nom") or ""
        ed = self

        def garder(rendu):
            ed.projet.marquer()
            nm = ed.projet.ajouter_media(rendu, moteur.sonder(rendu))
            nm["nom"] = os.path.basename(rendu)
            dr = float((nm.get("fiche") or {}).get("duree") or 0)
            if m["genre"] == "video":           # le son détaché va sur une piste de sons, la vidéo devient muette
                from . import bruitages as B
                piste = B.piste_libre(ed.projet, c["debut"], duree_clip(c))
                cs = ed.projet.ajouter_clip(nm["id"], piste, c["debut"], 0.0, dr, c.get("vitesse", 1.0))
                cs["nom"] = _("Son de « {n} »", n=c.get("nom") or m.get("nom") or "")
                cs["fondu_entree"] = cs["fondu_sortie"] = 0.0
                c["muet"] = True
                ed.projet.ranger(piste)
            else:
                c["media"], c["src_debut"], c["src_fin"] = nm["id"], 0.0, dr
            ed.biblio.remplir(ed.projet)
            ed.rafraichir()
            ed.encart.message(_("Son retouché gardé : « {n} ». Le fichier d'origine n'a pas changé ; clic droit › « Modifier le son » "
                                "pour reprendre les retouches.", n=nm["nom"]), 8000)
        h.garder = garder
        DialogueAtelierSon(self, source, h, dossier_sortie=dossier()).exec()

    def tampons(self, onglet=0):
        """Bibliothèque de tampons vidéo : les vôtres, les tampons maison, les clips libres trouvés en ligne."""
        from .dialogues_tampons import DialogueTampons
        from .widgets import non_bloquante
        d = non_bloquante(self, "tampons", lambda: DialogueTampons(self, onglet))
        if hasattr(d, "onglets"):
            d.onglets.setCurrentIndex(onglet)
        return d

    def poser_au_dessus(self, video, t, nom="", duree=None, avec_son=False):
        """Pose un clip ou une image créés (effet IA) au-dessus du film, plein cadre, sur la première piste vidéo libre :
        le film de la piste Vidéo 1 n'est ni coupé ni décalé."""
        from .projet import duree_clip
        f = moteur.sonder(video)
        d = float(duree or (f.get("duree") if f.get("genre") != "image" else 0) or 3.0)
        self.projet.marquer()
        piste = None
        for p in self.projet.pistes_video()[1:]:
            if not any(x["debut"] < t + d and fin_clip(x) > t for x in self.projet.clips_piste(p)):
                piste = p
                break
        if piste is None:
            piste = self.projet.ajouter_piste("video")
        mi = self.projet.ajouter_media(video, f)
        mi["nom"] = nom or os.path.basename(video)
        ci = self.projet.ajouter_clip(mi["id"], piste, t, 0.0, d)
        ci["nom"] = mi["nom"]
        ci["incrust"] = {"echelle": 1.0, "x": 0.5, "y": 0.5, "opacite": 1.0}
        # 1.4.175 (Philippe, 22/12 : « pourquoi le son est coupé quand posé sur la timeline ») : un clip posé au-dessus du film est
        # muet (le film garde son son) SAUF quand son fichier porte son propre son (animation avec bruitages, musique)
        ci["muet"] = not (avec_son and bool(f.get("audio")))
        self.biblio.remplir(self.projet)
        self.rafraichir()
        self.timeline.selectionner(ci["id"])
        self.encart.message(_("« {n} » posé au-dessus ({p}), {d} : supprimez-le pour revenir à l'original.", n=mi["nom"], p=piste,
                              d=_tc(duree_clip(ci))))
        return ci

    def transitions_auto(self):
        from .dialogues_transitions import DialogueTransitionsAuto
        DialogueTransitionsAuto(self).exec()

    def son_d_apres_image(self, cid):
        """1.4.245 : les bruits du plan fabriqués d'après son image ; la partie en jaune s'il y en a une, sinon tout le plan."""
        from .dialogues_son_video import DialogueSonVideo
        from .projet import fin_clip
        c = self.projet.clip(cid)
        if not c:
            return None
        z = self.timeline.zone_valide()
        d = DialogueSonVideo(self, c, *((z[0], min(z[1], fin_clip(c))) if z and c["debut"] - 0.01 <= z[0] < fin_clip(c) else (c["debut"], fin_clip(c))))
        d.show()
        return d

    def changer_objet_video(self, cid):
        """1.4.97 : un objet changé dans le plan, le reste intact. La partie en jaune s'il y en a une sur ce plan, sinon tout le
        plan (20 s au plus)."""
        from .projet import fin_clip
        from .dialogues_zone_video import DialogueZoneVideo
        c = self.projet.clip(cid)
        if not c:
            return None
        z = self.timeline.zone_valide()
        if z and c["debut"] - 0.01 <= z[0] < fin_clip(c):
            debut, fin = z[0], min(z[1], fin_clip(c))
        else:
            debut, fin = c["debut"], fin_clip(c)
        try:
            d = DialogueZoneVideo(self, c, debut, fin)
        except ValueError as e:
            QMessageBox.information(self, _("Changer un objet"), str(e))
            return None
        d.show()
        return d

    # 1.4.102 (Philippe, 11/12 22h11 : « tout ce qui est dans le clic droit doit se retrouver dans le menu ; tout ce qui
    # concerne image dans Image, idem vidéo, idem musique ») : le menu Fabrique IA agit sur le plan choisi
    GENRES_PLAN = {"image": ("video", "image"), "video": ("video",), "photo": ("image",), "son": ("audio", "video")}

    def plan_choisi(self, genre="image"):
        """Le plan visé par une entrée du menu : celui sélectionné dans la timeline, sinon celui sous la ligne rouge (pistes
        vidéo du haut vers le bas pour une image, pistes de son pour un son). None si aucun ne convient."""
        voulus = self.GENRES_PLAN.get(genre, ("video", "image"))

        def bon(c):
            med = self.projet.media(c.get("media")) if c else None
            return bool(med) and med.get("genre") in voulus
        for cid in self.timeline.selection():
            c = self.projet.clip(cid)
            if bon(c):
                return c
        t = self.timeline.position
        pistes = list(reversed(self.projet.pistes_video()))
        if genre == "son":
            pistes = ["voix"] + self.projet.pistes_audio() + pistes
        for piste in pistes:
            c = self.projet.clip_a(t, piste)
            if bon(c):
                return c
        return None

    def sur_plan_choisi(self, quoi, genre="image"):
        """Une action du clic droit d'un plan, lancée depuis le menu sur le plan choisi."""
        c = self.plan_choisi(genre)
        if c is None:
            quoi_lib = {"image": _("une image ou une vidéo"), "video": _("une vidéo"), "photo": _("une photo"),
                        "son": _("un son")}.get(genre, _("un plan"))
            QMessageBox.information(self, _("Choisir un plan"), _(
                "Cliquez d'abord un plan dans la timeline ({q}), ou mettez la ligne rouge sur lui, puis recommencez.", q=quoi_lib))
            return None
        self.timeline.selectionner(c["id"])
        return self._demande_menu(c["id"], quoi)

    def agrandir_hd(self, cid):
        """1.4.99 : agrandir le plan (ou sa partie en jaune) en haute définition chez Modal (SeedVR2)."""
        from .projet import fin_clip
        from .dialogues_agrandir_hd import DialogueAgrandirHD
        c = self.projet.clip(cid)
        if not c:
            return None
        z = self.timeline.zone_valide()
        if z and c["debut"] - 0.01 <= z[0] < fin_clip(c):
            debut, fin = z[0], min(z[1], fin_clip(c))
        else:
            debut, fin = c["debut"], fin_clip(c)
        try:
            d = DialogueAgrandirHD(self, c, debut, fin)
        except ValueError as e:
            QMessageBox.information(self, _("Agrandir en haute définition"), str(e))
            return None
        d.show()
        return d

    def atelier_image(self, cid, onglet=None):
        """1.4.67 : Atelier image (socle commun avec PhilPic) sur une photo, ou sur l'image de la ligne rouge d'une vidéo. Photo :
        le plan prend l'image retouchée. Vidéo : l'image retouchée se pose 3 s à la ligne rouge sur une piste du dessus."""
        import cv2
        from .dialogues_atelier_image import DialogueAtelierImage, Hote
        from . import generateurs as G
        from .creations import dossier
        from .projet import fin_clip
        c = self.projet.clip(cid)
        m = self.projet.media(c["media"]) if c else None
        if not m or not os.path.exists(m.get("chemin") or ""):
            self.encart.message(_("Le fichier de ce plan est introuvable."))
            return
        t = min(max(self.timeline.position, c["debut"]), fin_clip(c) - 0.05)
        if m["genre"] == "image":
            source = m["chemin"]
        else:
            v = (m.get("fiche") or {}).get("video") or {}
            ts = c["src_debut"] + (t - c["debut"]) * c.get("vitesse", 1.0)
            img = G.image_fixe(m["chemin"], ts, int(v.get("largeur") or 1920), int(v.get("hauteur") or 1080))
            source = os.path.join(dossier(), f"image de {int(ts * 100)}.png")
            cv2.imwrite(source, img)
        h = Hote()
        h.titre = c.get("nom") or m.get("nom") or ""
        ed = self

        def garder(f):
            ed.projet.marquer()
            nm = ed.projet.ajouter_media(f, moteur.sonder(f))
            nm["nom"] = os.path.basename(f)
            if m["genre"] == "image":
                c["media"] = nm["id"]
            else:
                pv = ed.projet.pistes_video()
                piste = next((p for p in pv[1:] if ed.projet.vide_a(t, p) or not any(x["debut"] <= t < fin_clip(x) for x in ed.projet.clips_piste(p))), None)
                if not piste:
                    piste = ed.projet.ajouter_piste("video")
                ci = ed.projet.ajouter_clip(nm["id"], piste, t, 0.0, min(3.0, max(0.5, fin_clip(c) - t)))
                ci["incrust"] = {"echelle": 1.0, "x": 0.5, "y": 0.5, "opacite": 1.0}
                ci["nom"] = _("Image retouchée")
                ed.projet.ranger(piste)
            ed.biblio.remplir(ed.projet)
            ed.rafraichir()
            ed.encart.message(_("Image retouchée posée. Le fichier d'origine n'a pas changé (Ctrl+Z revient)."), 8000)
        h.garder = garder
        h.garder_video = lambda ch: ed.importer([ch])       # 1.4.129 : la vidéo de l'éclaté arrive dans les médias
        DialogueAtelierImage(self, source, h, self.params, onglet=onglet).exec()

    def poser_decor(self, cid, chemin=None, debut_film=None):
        """1.4.66 (Philippe, 08/12 : « on a un fond vert, comment je mets le nouveau paysage derrière » ; 15h09 : « il faut
        pouvoir mettre un film sur la découpe du fond vert ») : le décor choisi (image ou film) se pose sous le plan, sur toute
        sa durée ; le plan monte d'une piste s'il était sur la piste 1 ; la zone verte (ou bleue) est cherchée dans toute
        l'image : tout le fond, ou seulement un écran, un panneau… Dans ce cas le décor se cale dans le cadre droit de la zone
        (au début du plan, sans suivi). Un film plus court que le plan s'arrête sur sa dernière image ; un film plus long
        commence au moment choisi. Sans zone de couleur unie : la personne est gardée (détourage IA de ce poste)."""
        from .projet import fin_clip
        from .widgets import ouvrir_fichier
        c = self.projet.clip(cid)
        if not c or not str(c.get("piste", "")).startswith("video"):
            return None
        demander = chemin is None
        chemin = chemin or ouvrir_fichier(self, _("Nouveau décor (image ou vidéo)"),
                                          _("Images et vidéos (*.png *.jpg *.jpeg *.webp *.mp4 *.mov *.mkv *.avi *.webm)"), "images", self.params)
        if not chemin:
            return None
        P = self.projet
        a, b = c["debut"], fin_clip(c)
        info = moteur.sonder(chemin)
        duree_m = float((info or {}).get("duree") or 0)
        est_film = bool((info or {}).get("video")) and duree_m > 0.2 and not chemin.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))
        if est_film and debut_film is None and demander and duree_m > (b - a) + 0.5:
            from PySide6.QtWidgets import QInputDialog
            v, ok = QInputDialog.getDouble(self, _("Fond vert"), _("Le film commence à (secondes) :"), 0.0, 0.0,
                                           round(duree_m - 0.1, 1), 1)
            if not ok:
                return None
            debut_film = v
        debut_film = max(0.0, min(float(debut_film or 0.0), max(0.0, duree_m - 0.1))) if est_film else 0.0
        P.marquer()

        def libre(piste):
            return all(fin_clip(x) <= a + 1e-3 or x["debut"] >= b - 1e-3 for x in P.clips_piste(piste) if x["id"] != c["id"])
        pv = P.pistes_video()
        i = pv.index(c["piste"]) if c["piste"] in pv else 0
        dessous = next((p for p in reversed(pv[:i]) if libre(p)), None)
        if dessous is None:                       # pas de place dessous : le plan monte au-dessus, le décor prend sa place
            dessous = c["piste"]
            dessus = next((p for p in pv[i + 1:] if libre(p)), None) or P.ajouter_piste("video")
            c["piste"] = dessus
        nm = P.ajouter_media(chemin, info)
        nm["nom"] = os.path.basename(chemin)
        inc = c.setdefault("incrust", {"echelle": 1.0, "x": 0.5, "y": 0.5, "opacite": 1.0})
        zone = None
        if not (inc.get("transparence") or {}).get("mode"):
            tr, zone = self._zone_couleur(c)
            inc["transparence"] = tr or {"mode": "personne"}
        place = {"echelle": 1.0, "x": 0.5, "y": 0.5, "opacite": 1.0}
        if zone:                                  # un écran, un panneau : le décor couvre le cadre droit de la zone
            x0, y0, x1, y1 = zone
            e = max(0.05, min(1.0, max(x1 - x0, y1 - y0) * 1.02))
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            place.update(echelle=round(e, 4), x=round(0.5 if e > 0.999 else min(1, max(0, (cx - e / 2) / (1 - e))), 4),
                         y=round(0.5 if e > 0.999 else min(1, max(0, (cy - e / 2) / (1 - e))), 4))
        if est_film:
            lg = min(duree_m - debut_film, b - a)
            d = P.ajouter_clip(nm["id"], dessous, a, debut_film, debut_film + lg)
        else:
            lg = b - a
            d = P.ajouter_clip(nm["id"], dessous, a, 0.0, lg)
        d["nom"] = _("Décor")
        if zone or dessous != P.pistes_video()[0]:
            d["incrust"] = dict(place)
        if est_film and lg < (b - a) - 0.05:      # film plus court : sa dernière image jusqu'à la fin du plan
            try:
                from . import generateurs as G
                from .creations import dossier
                import cv2
                v = (info.get("video") or {})
                img = G.image_fixe(chemin, max(0.0, duree_m - 0.05), int(v.get("largeur") or 1920), int(v.get("hauteur") or 1080))
                fi = os.path.join(dossier(), f"dernière image de {os.path.splitext(os.path.basename(chemin))[0]}.png")
                cv2.imwrite(fi, img)
                mi = P.ajouter_media(fi, moteur.sonder(fi))
                fig = P.ajouter_clip(mi["id"], dessous, a + lg, 0.0, (b - a) - lg)
                fig["nom"] = _("Décor (dernière image)")
                if "incrust" in d:
                    fig["incrust"] = dict(d["incrust"])
            except Exception as e:      # noqa: BLE001 : le décor reste posé ; seule l'image figée manque
                from .taches import texte_erreur
                self.encart.message(_("✕ Dernière image du film : {e}", e=texte_erreur(e)))
        self.biblio.remplir(P)
        self.rafraichir()
        tr = inc["transparence"]
        quoi = (_("la couleur {c}", c=tr.get("couleur")) if tr.get("mode") == "couleur" else
                _("la personne gardée (détourage IA de ce poste)"))
        self.encart.message((_("Décor posé dans la zone {c} (cadre droit, ajustable dans l'inspecteur › Transformer).", c=tr.get("couleur"))
                             if zone else _("Décor posé dessous. Fond rendu transparent : {m}. Réglage dans l'inspecteur › Transformer "
                                            "(Ctrl+Z revient).", m=quoi)), 10000)
        return d

    def _zone_couleur(self, c):
        """(transparence, zone) : la plus grande zone d'une couleur vive et unie (vert ou bleu de fond) dans l'image du début du
        plan. zone = (x0, y0, x1, y1) en fractions de l'image quand elle n'occupe qu'une partie (écran, panneau), None quand
        c'est tout le fond. (None, None) sans zone de couleur unie."""
        try:
            import cv2
            import numpy as np
            from . import suivi
            m = self.projet.media(c["media"]) or {}
            if m.get("genre") == "image":
                img = cv2.imread(m["chemin"])
            else:
                img = suivi.image_a(suivi._source(self.projet, m), c["src_debut"] + 0.1)
            if img is None:
                return None, None
            H, L = img.shape[:2]
            k = 480 / max(H, L) if max(H, L) > 480 else 1.0
            p = cv2.resize(img, (max(2, int(L * k)), max(2, int(H * k))), interpolation=cv2.INTER_AREA)
            h, w = p.shape[:2]
            hsv = cv2.cvtColor(p, cv2.COLOR_BGR2HSV)
            meilleur = None
            for bas, haut in ((35, 85), (95, 130)):            # vert, bleu (OpenCV : teinte de 0 à 180)
                sel = ((hsv[:, :, 0] >= bas) & (hsv[:, :, 0] <= haut) & (hsv[:, :, 1] > 90) & (hsv[:, :, 2] > 50)).astype(np.uint8)
                sel = cv2.morphologyEx(sel, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
                n, lab, st, _cg = cv2.connectedComponentsWithStats(sel)
                if n <= 1:
                    continue
                j = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
                aire = st[j, cv2.CC_STAT_AREA] / float(h * w)
                if aire >= 0.01 and (meilleur is None or aire > meilleur[0]):
                    meilleur = (aire, lab == j, st[j])
            if meilleur is None:
                return None, None
            aire, comp, st = meilleur
            med = np.median(p[comp], axis=0)
            bb, gg, rr = (int(x) for x in med)
            tr = {"mode": "couleur", "couleur": f"#{rr:02x}{gg:02x}{bb:02x}", "tolerance": 0.18}
            x, y, lw, lh = (int(st[q]) for q in (cv2.CC_STAT_LEFT, cv2.CC_STAT_TOP, cv2.CC_STAT_WIDTH, cv2.CC_STAT_HEIGHT))
            bords = sum((x <= 1, y <= 1, x + lw >= w - 1, y + lh >= h - 1))
            if aire > 0.5 or bords >= 3:
                return tr, None
            return tr, (x / w, y / h, (x + lw) / w, (y + lh) / h)
        except Exception:      # noqa: BLE001
            return None, None

    def shorts(self):
        """1.4.66 : une longue vidéo devient plusieurs Shorts, ou un résumé pour YouTube."""
        from .dialogues_shorts import DialogueShorts
        DialogueShorts(self).exec()

    def ambiance(self, sonoriser=False):
        """1.4.65 : ambiance sonore d'après l'image (fond par scène et bruitages) ; 1.4.114 : avec la musique (« Sonoriser »)."""
        from .dialogues_ambiance import DialogueAmbiance
        DialogueAmbiance(self, sonoriser).exec()

    def enchainements(self, choisir=None, lancer=False):
        """1.4.64 : Mes enchaînements."""
        from .dialogues_enchainements import DialogueEnchainements
        d = DialogueEnchainements(self)
        if choisir:
            d.remplir(choisir)
        if lancer:
            d.lancer()
            return
        d.exec()

    def dites_le(self, phrase=""):
        """« Dites-le en clair » : une phrase → des actions montrées, cochables, faites d'un coup (annulables)."""
        from .dialogues_commande import DialogueCommande
        DialogueCommande(self, (phrase or "").strip()).exec()

    def autre_idee(self, cle):
        if not self.proposition.recette:
            return
        if (self.proposition.recette.get("source") or "").startswith("cloud"):
            from . import ia
            if not ia.confirmer_cout(self, self.params, 4500, 0, _("Autre idée pour « {c} »", c=cle)):
                return
        t = Tache(lambda tache: A.autre_idee(self.projet, self.params, self.proposition.recette, cle), _("Autre idée"))
        self.taches.append(t)
        self.encart.suivre(t, _("Autre idée pour « {c} »", c=cle))
        t.fini.connect(lambda r, e: self.proposition.montrer(r) if r and not e else None)
        t.start()

    # ---------------------------------------------------------------- apercu rendu
    def _a_des_effets(self, a, b):
        """Y a-t-il entre a et b quelque chose que la lecture directe des rushes ne montre pas ?"""
        from .projet import fin_clip
        for c in self.projet.clips:
            if c["debut"] < b and fin_clip(c) > a and (any(e.get("actif", True) for e in c.get("effets") or [])
                                                       or c.get("transition")):
                return True
        return False                                      # titres et Goodies : déjà dessinés en direct par l'aperçu

    def _tranche_pour_lecture(self, t):
        """(début, fin, fichier) à jouer à la place des rushes à l'instant t : un passage rendu pour la lecture avec effets
        (même état du montage), sinon la tranche préparée en arrière-plan."""
        etat = self.apercu._etat_projet()
        for (d, f, e), chemin in list(getattr(self, "_segments_rendus", {}).items()):
            if e == etat and d - 0.02 <= t < f - 0.3 and os.path.exists(chemin):
                return (d, f, chemin)
        return self.preparation.tranche_prete(t)

    def _preparer_la_suite(self):
        """Toutes les secondes pendant la lecture : ce qui arrive dans les 12 s et n'est pas prêt (effet, transition) est
        rendu d'avance ; la lecture le prend au passage (fournisseur), sans s'arrêter."""
        try:
            a = self.apercu
            if not a.en_lecture or not self.params.get("lecture_effets", True) or not self.projet:
                return
            t = a.t
            if a.segment is not None:
                fin = a.segment[1]
                if fin - t < 8.0 and fin < self.projet.duree() - 0.2 and self._a_des_effets(fin, fin + 15.0) \
                        and not self._tranche_pour_lecture(fin + 0.05):
                    self._preparer_segment(fin, 15.0)
                return
            from .preparation import TRANCHE
            for n in range(int(t // TRANCHE), int(t // TRANCHE) + 4):
                x, y = n * TRANCHE, (n + 1) * TRANCHE
                if y <= t + 0.5 or x >= self.projet.duree():
                    continue
                if self._a_des_effets(x, y) and not self._tranche_pour_lecture(max(x, t) + 0.05):
                    self._preparer_segment(x, 12.0)
                    break
        except Exception:      # noqa: BLE001 : une veille ne doit jamais gêner la lecture
            pass

    def lecture_auto(self):
        """Espace / Lecture (0.9.31) : s'il y a des effets ou des transitions à venir, la lecture les
        montre (le passage est préparé en quelques secondes) ; sinon lecture directe des rushes, immédiate (titres et Goodies
        compris)."""
        if self.apercu.en_lecture:
            self.apercu.pause()
            return
        t = self.timeline.position
        if self.params.get("lecture_effets", True) and self._a_des_effets(t, t + 15):
            self.encart.message(_("Lecture avec les effets : préparation du passage (quelques secondes)… Pour une lecture immédiate sans "
                                  "effets, décochez « Lire avec les effets » (clic droit sur l'aperçu)."), 5000)
            self.lire_rendu()
        else:
            self.apercu.basculer()

    def lire_rendu(self, duree_max=15.0):
        """Lecture avec effets : le passage à venir est rendu en arrière-plan (720p) puis joué dans l'aperçu ; pendant
        qu'il se joue, le passage suivant se prépare, pour enchaîner sans arrêt. 1.4.66 (Philippe, 08/12 : « trop de temps de
        latence ») : le premier passage ne fait que 3 s, la lecture démarre donc vite ; les suivants font 15 s."""
        debut = self.timeline.position
        if self.projet.duree() - debut < 0.2:
            self.encart.message(_("Placez le curseur avant la fin du montage."))
            return
        self._preparer_segment(debut, min(3.0, duree_max), jouer=True, suite=duree_max)

    def _preparer_segment(self, debut, duree_max=15.0, jouer=False, suite=None):
        suite = suite or duree_max
        from . import export
        import copy, tempfile
        fin = min(self.projet.duree(), debut + duree_max)
        if fin - debut < 0.2:
            return
        cle = (round(debut, 2), round(fin, 2), self.apercu._etat_projet())
        cache = getattr(self, "_segments_rendus", {})
        if cle in cache and os.path.exists(cache[cle]):          # déjà prêt pour cet état du montage
            if jouer:
                self.apercu.jouer_segment(debut, fin, cache[cle])
                self._preparer_segment(fin, suite)
            return
        en_cours = getattr(self, "_segments_en_cours", set())
        if cle in en_cours:
            return
        en_cours.add(cle)
        self._segments_en_cours = en_cours
        self._n_segment = getattr(self, "_n_segment", 0) + 1
        sortie = os.path.join(tempfile.gettempdir(), f"philcut_lecture_{os.getpid()}_{self._n_segment % 6}.mp4")
        projet = copy.deepcopy(self.projet)
        st = list(self.projet.d.get("sous_titres") or [])

        def travail(tache):
            p = export.extrait(projet, debut, fin)
            ex = export.Exportateur(p, sortie, "whatsapp", qualite="allegee", encodeur="libx264", params=self.params)
            try:
                return ex.lancer(progression=lambda f: tache.avancer(f), arret=lambda: tache.arret,
                                 sous_titres=[(a - debut, b - debut) + tuple(x[2:]) for x in st for a, b in [(x[0], x[1])] if b > debut and a < fin])
            finally:
                ex.nettoyer()
        t = Tache(travail, _("Lecture avec effets"))
        self.taches.append(t)
        self.encart.suivre(t, _("Préparation de la lecture avec effets ({a} → {b})", a=_tc(debut), b=_tc(fin)) if jouer else
                           _("Préparation du passage suivant ({a} → {b})", a=_tc(debut), b=_tc(fin)))

        def fini(r, e):
            self._segments_en_cours.discard(cle)
            if e or not r:
                return
            cache = {k: v for k, v in getattr(self, "_segments_rendus", {}).items() if v != r}
            cache[cle] = r
            self._segments_rendus = cache
            if jouer:
                self.apercu.jouer_segment(debut, fin, r)
                self._preparer_segment(fin, suite)
            elif self.apercu.en_lecture and self.apercu.segment is None and debut - 0.05 <= self.apercu.t < fin - 0.3:
                # la suite arrive en retard (poste lent) : la lecture, repartie sur les rushes, la rejoint sans revenir en arrière
                self.apercu.segment = (debut, fin, r)
                self.apercu.clip = None
                self.apercu._source = None
                self.apercu.aller_a(self.apercu.t, forcer=True)
                self._preparer_segment(fin, suite)
        t.fini.connect(fini)
        t.start()

    def _segment_fini(self, fin):
        """Le passage rendu est fini : si le suivant est prêt pour cet état du montage, on enchaîne."""
        for (d, f, etat), chemin in getattr(self, "_segments_rendus", {}).items():
            if abs(d - fin) < 0.05 and etat == self.apercu._etat_projet() and os.path.exists(chemin):
                self.apercu.segment = (d, f, chemin)
                self.apercu.clip = None
                self.apercu._source = None
                self._preparer_segment(f, max(15.0, f - d))
                return

    def apercu_rendu(self):
        from . import export
        import copy, tempfile
        debut = max(0.0, self.timeline.position - 5.0)
        fin = min(self.projet.duree(), debut + 10.0)
        if fin <= debut:
            return
        sortie = os.path.join(tempfile.gettempdir(), "philcut_apercu.mp4")

        def travail(tache):
            p = export.extrait(self.projet, debut, fin)
            ex = export.Exportateur(p, sortie, "whatsapp", qualite="allegee", encodeur="libx264", params=self.params)
            try:
                return ex.lancer(progression=lambda f: tache.avancer(f), arret=lambda: tache.arret)
            finally:
                ex.nettoyer()
        t = Tache(travail, _("Aperçu rendu"))
        self.taches.append(t)
        self.encart.suivre(t, _("Aperçu rendu ({a:.0f} → {b:.0f} s)", a=debut, b=fin), (_("Ouvrir"), lambda: self.fenetre.ouvrir_externe(sortie)))
        t.start()
