"""Petits composants communs (repris de PhilCut) : disposition en flux, liste ordonnable, boutons en francais,
icone oeil des mots de passe, saisie d'un secret."""
import os
from PySide6.QtCore import Qt, QRect, QSize, QPoint, QObject, QEvent, QTimer, Signal
from PySide6.QtGui import QIcon, QAction, QColor, QPainter
from PySide6.QtWidgets import (QLayout, QWidget, QListWidget, QListWidgetItem, QDialog, QDialogButtonBox, QVBoxLayout,
                               QHBoxLayout, QLabel, QLineEdit, QPushButton, QToolButton, QAbstractItemView, QWidgetItem)
from .icones import icone
from .langue import _


def boutons_fr(bb):
    """Libelles francais pour les boutons standard."""
    noms = {QDialogButtonBox.Ok: "OK", QDialogButtonBox.Cancel: _('Annuler'), QDialogButtonBox.Save: _('Enregistrer'),
            QDialogButtonBox.Discard: _('Ne pas enregistrer'), QDialogButtonBox.Close: _('Fermer'),
            QDialogButtonBox.Yes: "Oui", QDialogButtonBox.No: "Non", QDialogButtonBox.Apply: _('Appliquer')}
    for k, v in noms.items():
        b = bb.button(k)
        if b:
            b.setText(v)
    return bb


def question_fr(parent, titre, texte, boutons, defaut=None):
    """QMessageBox.question avec des boutons toujours en français (même si la traduction de Qt manque)."""
    from PySide6.QtWidgets import QMessageBox
    m = QMessageBox(QMessageBox.Question, titre, texte, boutons, parent)
    noms = {QMessageBox.Save: _("Enregistrer"), QMessageBox.Discard: _("Ne pas enregistrer"), QMessageBox.Cancel: _("Annuler"),
            QMessageBox.Yes: _("Oui"), QMessageBox.No: _("Non"), QMessageBox.Ok: "OK", QMessageBox.Close: _("Fermer")}
    for k, v in noms.items():
        b = m.button(k)
        if b:
            b.setText(v)
    if defaut is not None:
        m.setDefaultButton(defaut)
    return m.exec()


def choisir_clair(parent, titre, texte, choix, defaut=0, annuler=True):
    """1.4.184 (Philippe, 22/12 : « tes boutons sont oui non, pas très logiques : oui non à quoi ? ») : une question dont chaque
    bouton dit ce qu'il fait. choix : libellés ; renvoie le numéro du choix, ou None (Annuler, fenêtre fermée)."""
    from PySide6.QtWidgets import QMessageBox
    m = QMessageBox(QMessageBox.Question, titre, texte, QMessageBox.NoButton, parent)
    boutons = [m.addButton(lib, QMessageBox.AcceptRole if k == 0 else QMessageBox.ActionRole) for k, lib in enumerate(choix)]
    if annuler:
        m.setEscapeButton(m.addButton(_("Annuler"), QMessageBox.RejectRole))
    m.setDefaultButton(boutons[defaut])
    m.exec()
    clic = m.clickedButton()
    return next((k for k, b in enumerate(boutons) if b is clic), None)


def installer_traduction_qt(app, langue):
    """Textes propres à Qt (Oui, Non, Annuler, Copier, Coller, boîtes de fichiers…) dans la langue de PhilCut."""
    import os, sys
    from PySide6.QtCore import QTranslator, QLibraryInfo
    dossiers = [QLibraryInfo.path(QLibraryInfo.TranslationsPath)]
    base = getattr(sys, "_MEIPASS", None)
    if base:
        dossiers += [os.path.join(base, "PySide6", "Qt", "translations"), os.path.join(base, "PySide6", "translations")]
    tr = QTranslator(app)
    for d in dossiers:
        if d and tr.load(f"qtbase_{langue}", d):
            app.installTranslator(tr)
            app._traduction_qt = tr          # garder une référence
            return True
    return False


# ------------------------------------------------------------------ choix d'une zone

class FluxLayout(QLayout):
    """Disposition « en flux » : les elements vont a la ligne quand la place manque (barre d'outils sur plusieurs
    lignes quand la fenetre est etroite, au lieu d'icones cachees)."""

    def __init__(self, parent=None, marge=6, espace=2, etirer=False):
        super().__init__(parent)
        self._items = []
        self.etirer = etirer                          # 1.4.82 : la place libre d'une ligne va aux curseurs, listes et champs
        self.droite = None                            # element colle a droite (volet), hors du flux
        self.setContentsMargins(marge, 2, marge, 2)
        self.setSpacing(espace)

    def addItem(self, item):
        self._items.append(item)

    def set_droite(self, w):
        from PySide6.QtWidgets import QWidgetItem
        if w is None:
            self.droite = None
        else:
            self.addChildWidget(w)
            self.droite = QWidgetItem(w)
        self.invalidate()

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, largeur):
        return self._placer(QRect(0, 0, largeur, 0), simuler=True)

    def setGeometry(self, r):
        super().setGeometry(r)
        self._placer(r, simuler=False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        t = QSize()
        for it in self._items:
            t = t.expandedTo(it.minimumSize())
        m = self.contentsMargins()
        return t + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _placer(self, r, simuler):
        m = self.contentsMargins()
        zone = r.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, haut_ligne = zone.x(), zone.y(), 0
        e = self.spacing()
        bas_droite = zone.y()
        if self.droite is not None and not self.droite.widget().isHidden():
            td = self.droite.sizeHint()
            if not simuler:
                self.droite.setGeometry(QRect(QPoint(zone.right() - td.width() + 1, zone.y()), td))
            zone = zone.adjusted(0, 0, -(td.width() + e), 0)
            bas_droite = zone.y() + td.height()
        ligne = []

        def poser(ligne, y, haut):
            if simuler or not ligne:
                return
            libre = zone.right() + 1 - (ligne[-1][1] + ligne[-1][2].width())
            ressort = next((k for k, (it, _x, _t) in enumerate(ligne) if it.spacerItem() is not None), None)
            if ressort is not None:                   # un ressort : ce qui le suit est poussé à droite (alignement gardé)
                for k, (it, x0, t) in enumerate(ligne):
                    if it.spacerItem() is None:
                        it.setGeometry(QRect(QPoint(x0 + (max(0, libre) if k > ressort else 0), y + (haut - t.height()) // 2), t))
                return
            souples = [k for k, (it, _x, _t) in enumerate(ligne) if self.etirer and _souple(it)]
            if not souples and self.etirer and len(ligne) == 1 and isinstance(ligne[0][0].widget(), _BOUTONS_PLEINS):
                souples = [0]                         # un bouton seul sur sa ligne prend toute la largeur
            part = libre // len(souples) if souples and libre > 0 else 0
            decal = 0
            for k, (it, x0, t) in enumerate(ligne):
                largeur = t.width() + (part if k in souples else 0)
                it.setGeometry(QRect(QPoint(x0 + decal, y + (haut - t.height()) // 2), QSize(largeur, t.height())))
                decal += part if k in souples else 0
        for it in self._items:
            if it.widget() is not None and it.widget().isHidden():
                continue
            t = QSize(0, 0) if it.spacerItem() is not None else it.sizeHint()
            t = QSize(min(t.width(), max(zone.width(), it.minimumSize().width())), t.height())
            if x + t.width() > zone.right() + 1 and haut_ligne > 0:
                poser(ligne, y, haut_ligne)
                ligne = []
                x = zone.x()
                y += haut_ligne + e
                haut_ligne = 0
            ligne.append((it, x, t))
            x += t.width() + e
            haut_ligne = max(haut_ligne, t.height())
        poser(ligne, y, haut_ligne)
        return max(y + haut_ligne, bas_droite) - r.y() + m.bottom()


def _souple(it):
    from PySide6.QtWidgets import QComboBox, QLineEdit, QSlider, QSizePolicy, QSpinBox
    w = it.widget()
    if w is None:
        return False
    return isinstance(w, (QSlider, QComboBox, QLineEdit, QSpinBox)) or (
        w.sizePolicy().horizontalPolicy() in (QSizePolicy.Expanding, QSizePolicy.MinimumExpanding)) and not isinstance(w, QLabel)


try:
    from PySide6.QtWidgets import QPushButton as _QPB
    _BOUTONS_PLEINS = (_QPB,)
except Exception:      # noqa: BLE001
    _BOUTONS_PLEINS = ()


def en_flux(conteneur):
    """1.4.82 : chaque rangée (QHBoxLayout) du conteneur devient une rangée « en flux » : ce qui ne tient pas passe à la ligne
    au lieu de sortir de la fenêtre ; curseurs et listes prennent la place libre. Règle de Philippe (09/12/2026)."""
    from PySide6.QtWidgets import QBoxLayout, QHBoxLayout, QScrollArea
    if isinstance(conteneur, QScrollArea):
        return en_flux(conteneur.widget()) if conteneur.widget() is not None else 0
    if isinstance(conteneur, QLabel):
        if not conteneur.wordWrap() and len(conteneur.text()) > 60:
            conteneur.setWordWrap(True)               # un long libellé passe à la ligne
        return 0
    lay = conteneur.layout() if isinstance(conteneur, QWidget) else conteneur
    if lay is None:
        return 0
    n = 0
    for i in range(lay.count() - 1, -1, -1):
        it = lay.itemAt(i)
        sous = it.layout()
        if sous is None:
            if it.widget() is not None and not isinstance(it.widget(), (CaseLongue, OngletsEnBoutons)):
                n += en_flux(it.widget())
            elif isinstance(it.widget(), OngletsEnBoutons):
                for k in range(it.widget().count()):
                    n += en_flux(it.widget().widget(k))
            continue
        if getattr(sous, "_garder", False):
            continue
        if isinstance(sous, QHBoxLayout) and isinstance(lay, QBoxLayout) and lay.direction() in (QBoxLayout.TopToBottom,
                                                                                                    QBoxLayout.BottomToTop):
            porteur = QWidget()
            flux = FluxLayout(porteur, marge=0, espace=6, etirer=True)
            while sous.count():
                x = sous.takeAt(0)
                if x.widget() is not None:
                    flux.addWidget(x.widget())
                elif x.spacerItem() is not None:
                    flux.addItem(x)                   # le ressort garde l'alignement à droite
                elif x.layout() is not None:          # rangée imbriquée : ses éléments rejoignent le flux
                    while x.layout().count():
                        y = x.layout().takeAt(0)
                        if y.widget() is not None:
                            flux.addWidget(y.widget())
            porteur._ancien = (lay.takeAt(i), sous)    # gardée vide (jamais détruite deux fois)
            lay.insertWidget(i, porteur)
            n += 1
        else:
            n += en_flux(sous)
    return n


class OngletsEnBoutons(QWidget):
    """1.4.82 : des onglets qui ne sont jamais coupés : leurs boutons vont à la ligne quand la place manque (même usage que
    QTabWidget : addTab, count, tabText, widget, currentIndex, setCurrentIndex, currentChanged)."""
    currentChanged = Signal(int)

    def __init__(self, parent=None):
        from PySide6.QtWidgets import QButtonGroup, QStackedWidget, QVBoxLayout
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(4)
        self._barre = QWidget()
        self._flux = FluxLayout(self._barre, marge=0, espace=4)
        v.addWidget(self._barre)
        self._pile = QStackedWidget()
        v.addWidget(self._pile, 1)
        self._groupe = QButtonGroup(self)
        self._groupe.setExclusive(True)
        self._noms = []
        self._groupe.idClicked.connect(self.setCurrentIndex)

    def addTab(self, w, texte):
        from PySide6.QtWidgets import QPushButton
        b = QPushButton(texte)
        b.setCheckable(True)
        b.setObjectName("onglet_bouton")
        b.setStyleSheet("QPushButton#onglet_bouton{border-radius:9px;padding:5px 12px;border:1px solid rgba(128,128,128,0.45)}"
                        "QPushButton#onglet_bouton:checked{background:#5b5bd6;color:white;border-color:#5b5bd6}")
        k = len(self._noms)
        self._groupe.addButton(b, k)
        self._flux.addWidget(b)
        self._noms.append(texte)
        self._pile.addWidget(w)
        if k == 0:
            b.setChecked(True)
        return k

    def count(self):
        return len(self._noms)

    def tabText(self, i):
        return self._noms[i] if 0 <= i < len(self._noms) else ""

    def widget(self, i):
        return self._pile.widget(i)

    def currentIndex(self):
        return self._pile.currentIndex()

    def currentWidget(self):
        return self._pile.currentWidget()

    def setCurrentIndex(self, i):
        if 0 <= i < len(self._noms):
            self._groupe.button(i).setChecked(True)
            if self._pile.currentIndex() != i:
                self._pile.setCurrentIndex(i)
                self.currentChanged.emit(i)

    def setUsesScrollButtons(self, _v):
        pass


def defilable(w):
    """Barre d'outils qui defile horizontalement quand la fenetre est etroite (au lieu d'empecher de la reduire)."""
    from PySide6.QtWidgets import QScrollArea, QFrame as _F
    z = QScrollArea()
    z.setWidget(w)
    z.setWidgetResizable(True)
    z.setFrameShape(_F.NoFrame)
    z.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    z.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    z.setStyleSheet("QScrollArea{background:transparent} QScrollBar:horizontal{height:6px}")

    def ajuster():
        z.setFixedHeight(w.sizeHint().height() + (8 if z.horizontalScrollBar().isVisible() else 0))
    z.horizontalScrollBar().rangeChanged.connect(lambda *_a: ajuster())
    ajuster()
    return z



class _SurveilleTaille(QObject):
    def __init__(self, w, rappel):
        super().__init__(w)
        self.rappel = rappel
        w.installEventFilter(self)

    def eventFilter(self, obj, ev):
        if ev.type() in (ev.Type.Resize, ev.Type.Show):
            QTimer.singleShot(0, self.rappel)
        return False



class _ListeOrdonnable(QListWidget):
    """Grille d'apercus que l'on reordonne en glissant un element a sa nouvelle place."""

    def __init__(self, rappel):
        super().__init__()
        self.rappel = rappel
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(QListWidget.InternalMove)
        self.setDefaultDropAction(Qt.MoveAction)

    def place_depot(self, pos):
        """(index d'insertion, element voisin) pour un depot a cet endroit : sur un element, ou entre deux
        (l'element le plus proche ; a gauche de son milieu = avant lui, a droite = apres)."""
        if self.count() == 0:
            return 0, None
        proche, dmin = None, None
        for i in range(self.count()):
            r = self.visualItemRect(self.item(i))
            c = r.center()
            dist = (c.x() - pos.x()) ** 2 + ((c.y() - pos.y()) * 2) ** 2      # la rangee compte plus que la colonne
            if dmin is None or dist < dmin:
                proche, dmin = i, dist
        r = self.visualItemRect(self.item(proche))
        return (proche if pos.x() < r.center().x() else proche + 1), self.item(proche)

    # Qt refuse le depot quand la souris passe SUR un element (les elements ne sont pas « deposables ») : seul
    # l'espace vide en fin de liste acceptait. On accepte partout et on dessine nous-memes la barre d'insertion.
    def _interne(self, ev):
        return ev.source() is self or (ev.source() is None and
                                       ev.mimeData().hasFormat("application/x-qabstractitemmodeldatalist"))

    def dragEnterEvent(self, ev):
        if self._interne(ev):
            ev.setDropAction(Qt.MoveAction)
            ev.accept()
        else:
            super().dragEnterEvent(ev)

    def dragMoveEvent(self, ev):
        if not self._interne(ev):
            return super().dragMoveEvent(ev)
        ev.setDropAction(Qt.MoveAction)
        ev.accept()
        self._barre = self._rect_barre(ev.position().toPoint())
        self.viewport().update()
        # defilement automatique pres des bords
        y, h = ev.position().y(), self.viewport().height()
        sb = self.verticalScrollBar()
        if y < 20:
            sb.setValue(sb.value() - 12)
        elif y > h - 20:
            sb.setValue(sb.value() + 12)

    def dragLeaveEvent(self, ev):
        self._barre = None
        self.viewport().update()
        super().dragLeaveEvent(ev)

    def _rect_barre(self, pos):
        """Barre verticale bleue la ou l'element sera insere."""
        i, _it = self.place_depot(pos)
        if self.count() == 0:
            return None
        if i < self.count():
            r = self.visualItemRect(self.item(i))
            x = r.left() - 3
        else:
            r = self.visualItemRect(self.item(self.count() - 1))
            x = r.right() + 3
        return QRect(x - 2, r.top() + 4, 4, r.height() - 8)

    def paintEvent(self, ev):
        super().paintEvent(ev)
        if getattr(self, "_barre", None) is not None:
            p = QPainter(self.viewport())
            p.fillRect(self._barre, QColor("#1462c2"))
            p.end()

    def dropEvent(self, ev):
        self._barre = None
        self.viewport().update()
        if not self._interne(ev):
            return super().dropEvent(ev)
        src = self.currentRow()
        dst, it = self.place_depot(ev.position().toPoint())
        ev.setDropAction(Qt.IgnoreAction)
        ev.accept()
        if src < 0 or dst in (src, src + 1):
            return
        ids = [self.item(i).data(Qt.UserRole)["id"] for i in range(self.count())]
        x = ids.pop(src)
        ids.insert(dst - 1 if dst > src else dst, x)
        cat = (it.data(Qt.UserRole) or {}).get("categorie", "") if it is not None else None
        self.rappel(ids, x, cat)



def oeil(champ):
    """Champ de mot de passe masque, avec un oeil a droite pour l'afficher ou le masquer."""
    from .icones import icone
    from . import theme
    teinte = theme.COULEURS.get("texte2", "#888888")
    champ.setEchoMode(QLineEdit.Password)
    a = champ.addAction(icone("oeil", teinte), QLineEdit.TrailingPosition)
    a.setToolTip(_("Afficher le mot de passe"))

    def basculer():
        visible = champ.echoMode() == QLineEdit.Password
        champ.setEchoMode(QLineEdit.Normal if visible else QLineEdit.Password)
        a.setIcon(icone("oeil_barre" if visible else "oeil", teinte))
        a.setToolTip(_("Masquer le mot de passe") if visible else _("Afficher le mot de passe"))
    a.triggered.connect(basculer)
    return champ


def demander_secret(parent, titre, texte, indice="", avec_indice=False):
    """Comme QInputDialog.getText en mode mot de passe, avec l'oeil et un indice eventuel. Renvoie (texte, ok) ;
    avec_indice (aucun indice encore) : un champ pour en ecrire un, renvoie (texte, ok, indice)."""
    d = QDialog(parent)
    d.setWindowTitle(titre)
    d.setMinimumWidth(420)
    v = QVBoxLayout(d)
    lb = QLabel(texte)
    lb.setWordWrap(True)
    v.addWidget(lb)
    if indice:
        li = QLabel(_("Indice : {indice}", indice=indice))
        li.setWordWrap(True)
        li.setStyleSheet("color:#8a5a00")
        v.addWidget(li)
    champ = oeil(QLineEdit())
    v.addWidget(champ)
    ind = None
    if avec_indice and not indice:
        li = QLabel(_("Indice pour vous souvenir du mot de passe principal (facultatif, enregistré en clair et envoyé à vos "
                      "autres postes ; jamais le mot de passe lui-même) :"))
        li.setWordWrap(True)
        li.setStyleSheet("color:#555;font-size:12px")
        v.addWidget(li)
        ind = QLineEdit()
        ind.setPlaceholderText(_("ex. « le code du carnet bleu »"))
        v.addWidget(ind)
    bb = boutons_fr(QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel))
    bb.accepted.connect(d.accept)
    bb.rejected.connect(d.reject)
    v.addWidget(bb)
    champ.setFocus()
    ok = d.exec() == QDialog.Accepted
    if avec_indice:
        return champ.text(), ok, (ind.text().strip() if ind is not None else "")
    return champ.text(), ok



# ------------------------------------------------------------------ mise en page : jamais de défilement horizontal
class CaseLongue(QWidget):
    """Case à cocher dont le texte passe à la ligne (une QCheckBox ne sait pas le faire et élargit toute la fenêtre).
    Mêmes appels que QCheckBox : isChecked, setChecked, toggled, text, setText, setToolTip, setEnabled."""
    toggled = Signal(bool)

    def __init__(self, texte="", parent=None):
        super().__init__(parent)
        from PySide6.QtWidgets import QCheckBox, QSizePolicy
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)
        self.case = QCheckBox()
        self.libelle = QLabel(texte)
        self.libelle.setWordWrap(True)
        self.libelle.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.libelle.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.libelle.mousePressEvent = lambda e: self.case.isEnabled() and self.case.toggle()
        h.addWidget(self.case, 0, Qt.AlignTop)
        h.addWidget(self.libelle, 1)
        self.case.toggled.connect(self.toggled.emit)

    def isChecked(self):
        return self.case.isChecked()

    def setChecked(self, v):
        self.case.setChecked(bool(v))

    def text(self):
        return self.libelle.text()

    def setText(self, t):
        self.libelle.setText(t)

    def setToolTip(self, t):
        super().setToolTip(t)
        self.case.setToolTip(t)
        self.libelle.setToolTip(t)


def a_gauche(*widgets):
    """Boutons à leur taille, alignés à gauche (règle commune : pas de bouton étiré sur toute la largeur)."""
    h = QHBoxLayout()
    h.setContentsMargins(0, 0, 0, 0)
    for w in widgets:
        h.addWidget(w)
    h.addStretch(1)
    return h


def page_a_largeur(zone):
    """Zone défilante qui suit la largeur de la fenêtre : défilement vertical seulement, textes repliés."""
    zone.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    w = zone.widget()
    if w is not None:
        for lbl in w.findChildren(QLabel):
            if not lbl.pixmap() or lbl.pixmap().isNull():
                lbl.setWordWrap(True)
    return zone


# ---------------------------------------------------------------------- choisir un fichier (0.9.14)
# Règle : la première fois, le dossier du système qui va avec (Images, Vidéos, Musique, Téléchargements, Documents) ;
# ensuite, le dernier dossier où l'utilisateur a pris un fichier de ce genre (retenu dans les réglages de ce poste).
CLEFS_DOSSIER = {"images": "dossier_images", "videos": "dossier_rushes", "musique": "dossier_musique_import",
                 "telechargements": "dossier_telechargements", "documents": "dossier_documents"}


def _params_de(parent):
    w = parent
    while w is not None:
        for nom in ("params",):
            p = getattr(w, nom, None)
            if p is not None and hasattr(p, "get"):
                return p
        ed = getattr(w, "ed", None)
        if ed is not None and hasattr(getattr(ed, "params", None), "get"):
            return ed.params
        w = w.parent() if hasattr(w, "parent") else None
    try:
        from .config import Parametres
        return Parametres()
    except Exception:      # noqa: BLE001
        return {}


def dossier_depart(parent, genre, params=None):
    from .session import dossier_systeme
    p = params if params is not None else _params_de(parent)
    d = p.get(CLEFS_DOSSIER.get(genre, "dossier_" + genre)) if p is not None else ""
    return d if d and os.path.isdir(d) else dossier_systeme(genre if genre != "telechargements" else "telechargements")


def retenir_dossier(parent, genre, chemin, params=None):
    p = params if params is not None else _params_de(parent)
    if p is None or not chemin:
        return
    p[CLEFS_DOSSIER.get(genre, "dossier_" + genre)] = os.path.dirname(chemin) if os.path.isfile(chemin) else chemin
    try:
        p.enregistrer()
    except AttributeError:
        pass


def ouvrir_fichier(parent, titre, filtre, genre="images", params=None):
    """Un fichier ; part du dossier du système (Images…) puis du dernier dossier utilisé pour ce genre."""
    from PySide6.QtWidgets import QFileDialog
    p, _f = QFileDialog.getOpenFileName(parent, titre, dossier_depart(parent, genre, params), filtre)
    if p:
        retenir_dossier(parent, genre, p, params)
    return p


def enregistrer_fichier(parent, titre, nom, filtre, genre="videos", params=None):
    """1.3.11 : où enregistrer un fichier ; part du dossier du système (Vidéos…) puis du dernier utilisé pour ce genre."""
    from PySide6.QtWidgets import QFileDialog
    p, _f = QFileDialog.getSaveFileName(parent, titre, os.path.join(dossier_depart(parent, genre, params), nom), filtre)
    if p:
        retenir_dossier(parent, genre, p, params)
    return p


def ouvrir_fichiers(parent, titre, filtre, genre="videos", params=None):
    from PySide6.QtWidgets import QFileDialog
    ps, _f = QFileDialog.getOpenFileNames(parent, titre, dossier_depart(parent, genre, params), filtre)
    if ps:
        retenir_dossier(parent, genre, ps[0], params)
    return ps


# ---------------------------------------------------------------------- menu → vraie fenêtre de choix (0.9.15)
class FenetreChoix(QDialog):
    """Les choix d'un outil (Voix, Sous-titres, Musique, Cadrage…) dans une vraie fenêtre : une ligne par choix,
    son explication dessous, les groupes séparés, ce qui est déjà en place coché ✓. Clic pour voir l'explication,
    double-clic ou « OK » pour le faire. Remplace les petits menus qui s'ouvraient sous la souris."""

    def __init__(self, parent, menu, titre, intro=""):
        super().__init__(parent)
        from PySide6.QtWidgets import QLabel
        self.setWindowTitle(titre)
        self.resize(640, 480)
        self._choisie = None
        v = QVBoxLayout(self)
        if intro:
            lb = QLabel(intro)
            lb.setWordWrap(True)
            v.addWidget(lb)
        self.liste = QListWidget()
        self.liste.setWordWrap(True)
        self.liste.setIconSize(QSize(22, 22))       # petites icônes alignées : une ligne avec icône ne dépareille pas les autres
        self._avec_icones = any(not a.icon().isNull() for a in menu.actions())
        self.liste.setSpacing(2)
        self.liste.setStyleSheet("QListWidget::item{padding:6px}")
        for a in menu.actions():
            if a.isSeparator():
                it = QListWidgetItem("")
                it.setFlags(Qt.NoItemFlags)
                it.setSizeHint(QSize(10, 8))
                self.liste.addItem(it)
                continue
            if a.menu() is not None:                       # sous-menu : ses choix suivent, sous son titre
                tete = QListWidgetItem(a.text().replace("&", ""))
                tete.setFlags(Qt.NoItemFlags)
                f = tete.font()
                f.setBold(True)
                tete.setFont(f)
                self.liste.addItem(tete)
                for b in a.menu().actions():
                    if not b.isSeparator():
                        self._ajouter(b, "    ")
                continue
            self._ajouter(a)
        self.liste.itemDoubleClicked.connect(lambda it: self._prendre(it))
        v.addWidget(self.liste, 1)
        self.detail = QLabel("")
        self.detail.setWordWrap(True)
        self.detail.setStyleSheet("color:#9aa4b2")
        v.addWidget(self.detail)
        self.liste.currentItemChanged.connect(lambda it, _p: self.detail.setText((it.data(Qt.UserRole + 1) or "") if it else ""))
        bb = boutons_fr(QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel))
        bb.button(QDialogButtonBox.Ok).setText(_("Faire"))
        bb.accepted.connect(lambda: self._prendre(self.liste.currentItem()))
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        for i in range(self.liste.count()):                 # le premier choix possible est présélectionné
            if self.liste.item(i).flags() & Qt.ItemIsEnabled:
                self.liste.setCurrentRow(i)
                break

    def _ajouter(self, a, retrait=""):
        texte = a.text().replace("&", "")
        if a.isCheckable() and a.isChecked():
            texte = "✓ " + texte
        it = QListWidgetItem(retrait + texte)
        if not a.icon().isNull():
            it.setIcon(a.icon())
        elif getattr(self, "_avec_icones", False):
            from PySide6.QtGui import QPixmap
            vide = QPixmap(22, 22)
            vide.fill(Qt.transparent)
            it.setIcon(QIcon(vide))
        aide = a.toolTip() if a.toolTip() and a.toolTip() != a.text().replace("&", "") else (a.statusTip() or "")
        it.setData(Qt.UserRole, a)
        it.setData(Qt.UserRole + 1, aide)
        if aide:
            it.setToolTip(aide)
        if not a.isEnabled():
            it.setFlags(Qt.NoItemFlags)
        self.liste.addItem(it)

    def _prendre(self, it):
        if it is None or not (it.flags() & Qt.ItemIsEnabled):
            return
        self._choisie = it.data(Qt.UserRole)
        self.accept()

    def faire(self):
        if self.exec() == QDialog.Accepted and self._choisie is not None:
            self._choisie.trigger()
            return True
        return False


def fenetre_choix(parent, menu, titre, intro=""):
    """Affiche les choix du menu dans une fenêtre ; déclenche celui qui est choisi."""
    return FenetreChoix(parent, menu, titre, intro).faire()


class SuiviAttente(QWidget):
    """Pour toute attente sans pourcentage (IA qui écrit, moteur qui démarre) : une barre animée, ce qui se passe et le
    temps écoulé, mis à jour chaque seconde, et « Arrêter ». On voit que ça travaille, on ne croit pas à un plantage (0.9.31)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QLabel, QProgressBar, QPushButton
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        self.barre = QProgressBar()
        self.barre.setRange(0, 0)
        self.barre.setMaximumWidth(160)
        self.barre.setTextVisible(False)
        h.addWidget(self.barre)
        self.texte = QLabel("")
        self.texte.setWordWrap(True)
        h.addWidget(self.texte, 1)
        self.b_arret = QPushButton(_("Arrêter"))
        self.b_arret.hide()
        h.addWidget(self.b_arret)
        self._minuterie = QTimer(self)
        self._minuterie.timeout.connect(self._tic)
        self._t0, self._quoi, self._tache = 0.0, "", None
        self.b_arret.clicked.connect(self._arreter)
        self.hide()

    def demarrer(self, quoi, tache=None, conseil=""):
        import time
        self._t0, self._quoi, self._conseil, self._tache = time.monotonic(), quoi, conseil, tache
        self.b_arret.setVisible(tache is not None and hasattr(tache, "stopper"))
        self._tic()
        self.show()
        self._minuterie.start(1000)

    def etape(self, quoi):
        """Change ce qui est annoncé sans remettre le chrono à zéro (plan 2 sur 4…)."""
        self._quoi = quoi
        self._tic()

    def _tic(self):
        import time
        e = int(time.monotonic() - self._t0)
        t = f"{e // 60}:{e % 60:02d}"
        self.texte.setText(_("{q} — en cours depuis {t}.", q=self._quoi, t=t) + (" " + self._conseil if self._conseil else ""))

    def _arreter(self):
        if self._tache is not None:
            try:
                self._tache.stopper()
            except Exception:     # noqa: BLE001
                pass
        self.finir()

    def finir(self):
        self._minuterie.stop()
        self.hide()


# ------------------------------------------------------------------ calculs qui continuent fenêtre fermée (0.9.64)
def _encart_de(dlg):
    """La barre du bas de l'éditeur qui a ouvert la fenêtre (None hors éditeur)."""
    w = dlg
    while w is not None:
        e = getattr(w, "encart", None) or getattr(getattr(w, "ed", None), "encart", None)
        if e is not None:
            return e
        w = w.parent() if hasattr(w, "parent") else None
    return None


def reafficher(dlg):
    dlg.show()
    dlg.raise_()
    dlg.activateWindow()


def suivre_en_fond(dlg, tache, texte):
    """Une création lancée depuis une fenêtre est suivie dans la barre du bas et au Centre d'activité : fermer la fenêtre
    ne l'arrête pas ; « Afficher la fenêtre » la rouvre pendant le calcul, « Voir le résultat » à la fin."""
    e = _encart_de(dlg)
    if e is None:
        from . import activite
        activite.centre().suivre(tache, texte, ouvrir=(_("Voir le résultat"), lambda: reafficher(dlg)),
                                 pendant=(_("Afficher la fenêtre"), lambda: reafficher(dlg)))
        return
    e.suivre(tache, texte, action=(_("Voir le résultat"), lambda: reafficher(dlg)),
             pendant=(_("Afficher la fenêtre"), lambda: reafficher(dlg)))


def garder_calcul(dlg, en_cours):
    """Fermer pendant un calcul : la fenêtre se range, rien ne s'arrête ; True si c'est le cas."""
    if not en_cours:
        return False
    dlg.hide()
    try:                                       # les calculs pas encore suivis le sont maintenant (barre du bas, Centre d'activité)
        from . import activite
        suivis = {id(l.get("tache")) for l in activite.centre().lignes}
        ts = list(getattr(dlg, "taches", None) or []) + list(getattr(dlg, "_taches", None) or [])
        if getattr(dlg, "tache", None) is not None:
            ts.append(dlg.tache)
        for t in ts:
            if hasattr(t, "isRunning") and t.isRunning() and id(t) not in suivis:
                suivre_en_fond(dlg, t, dlg.windowTitle())
    except Exception:      # noqa: BLE001 : ne jamais empêcher de ranger la fenêtre
        pass
    e = _encart_de(dlg)
    if e is not None and getattr(e, "tache", None) is None:
        e.message(_("La création continue : la barre du bas la suit, puis « Voir le résultat » rouvre la fenêtre."), 8000)
    return True


def non_bloquante(proprietaire, cle, fabrique):
    """Ouvre une fenêtre de travail sans bloquer PhilCut (0.9.68) : une seule par clef ; si elle est déjà là (visible ou
    rangée pendant un calcul), elle revient au premier plan au lieu d'en ouvrir une autre."""
    ouvertes = proprietaire.__dict__.setdefault("_fenetres_travail", {})
    anc = ouvertes.get(cle)
    if anc is not None:
        try:
            en_cours = any(getattr(t, "isRunning", lambda: False)() for t in (getattr(anc, "taches", None) or [])) or \
                bool(getattr(anc, "tache", None) is not None and anc.tache.isRunning())
            if anc.isVisible() or en_cours or travail_garde(anc):      # 1.1.2 : travail gardé dans une fenêtre rangée
                reafficher(anc)
                return anc
        except RuntimeError:
            pass
    d = fabrique()
    d.setModal(False)
    ouvertes[cle] = d
    fenetre_de_travail(d, lambda: non_bloquante(proprietaire, cle, fabrique))
    d.show()
    return d


def _saisie(d):
    """Ce que l'utilisateur a pu taper ou régler dans la fenêtre (pour savoir s'il y a un travail à garder)."""
    from PySide6.QtWidgets import (QAbstractSlider, QAbstractSpinBox, QCheckBox, QComboBox, QLineEdit, QPlainTextEdit,
                                   QRadioButton, QTextEdit)
    vals = []
    try:
        for w in d.findChildren(QWidget):
            if isinstance(w, QLineEdit) and not isinstance(w.parent(), (QAbstractSpinBox, QComboBox)):
                vals.append(w.text())
            elif isinstance(w, (QPlainTextEdit, QTextEdit)) and not w.isReadOnly():
                vals.append(w.toPlainText())
            elif isinstance(w, QAbstractSpinBox):
                vals.append(w.text())
            elif isinstance(w, QComboBox):
                vals.append(w.currentIndex())
            elif isinstance(w, (QCheckBox, QRadioButton)):
                vals.append(w.isChecked())
            elif isinstance(w, QAbstractSlider):
                vals.append(w.value())
    except RuntimeError:
        return None
    return tuple(vals)


def travail_garde(d):
    """1.1.2 (Philippe, 21/11 20h15 et 20h35 : « si je fais fermer on perd tout ») : la fenêtre contient un travail (quelque
    chose de tapé ou réglé, un calcul fait, un résultat) : la fermer la range, le même menu la rouvre telle quelle."""
    try:
        if getattr(d, "_jeter", False):
            return False
        if hasattr(d, "a_garder"):
            return bool(d.a_garder())
        if getattr(d, "resultat", None) or getattr(d, "_a_calcule", False):
            return True
        depart = getattr(d, "_saisie_depart", None)
        return depart is not None and _saisie(d) != depart
    except RuntimeError:
        return False


def _layout_de(lay, w):
    """Le layout qui contient ce widget, et sa place."""
    if lay is None:
        return None, -1
    for i in range(lay.count()):
        it = lay.itemAt(i)
        if it.widget() is w:
            return lay, i
        if it.layout() is not None:
            r = _layout_de(it.layout(), w)
            if r[0] is not None:
                return r
    return None, -1


def _nb_widgets(lay):
    return sum(1 for i in range(lay.count()) if lay.itemAt(i).widget() is not None)


def ranger_fenetre(d):
    """Réduire : la fenêtre se range, le calcul continue, rien n'est perdu ; la barre du bas la rouvre."""
    try:
        if calcul_en_cours(d):
            garder_calcul(d, True)
            return
        d.hide()
        e = _encart_de(d)
        if e is not None and getattr(e, "tache", None) is None:
            e.suivre_message(_("« {t} » rangée : votre travail est gardé.", t=d.windowTitle()),
                             (_("Afficher la fenêtre"), lambda: reafficher(d)), 20000)
    except RuntimeError:
        pass


def fenetre_de_travail(d, rouvrir=None):
    """1.1.2 : toute fenêtre de travail a « Réduire » (toujours là) et « Repartir de zéro » ; fermer une fenêtre qui contient un
    travail la range au lieu de le perdre. `rouvrir` ouvre une fenêtre neuve (pour repartir de zéro)."""
    if getattr(d, "_de_travail", False):
        return d
    d._de_travail = True
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QPushButton
    QTimer.singleShot(0, lambda: setattr(d, "_saisie_depart", _saisie(d)))
    b = getattr(d, "b_reduire", None)
    if b is None:
        b = QPushButton(_("Réduire"))
        fermer = next((x for x in d.findChildren(QPushButton) if x.text().replace("&", "") in (_("Fermer"), _("Annuler"))), None)
        lay, i = _layout_de(d.layout(), fermer) if fermer is not None else (None, -1)
        if lay is not None and _nb_widgets(lay) >= 3 and d.layout() is not None and hasattr(d.layout(), "addLayout"):
            from PySide6.QtWidgets import QHBoxLayout              # rangée déjà pleine : une rangée à part, rien de serré
            rang = QHBoxLayout()
            rang.addStretch(1)
            rang.addWidget(b)
            d.layout().addLayout(rang)
        elif lay is not None:
            lay.insertWidget(i, b)
        else:
            from PySide6.QtWidgets import QDialogButtonBox
            boites = d.findChildren(QDialogButtonBox)
            if boites:
                boites[-1].addButton(b, QDialogButtonBox.ActionRole)
            elif d.layout() is not None:
                d.layout().addWidget(b)
        d.b_reduire = b
        b.clicked.connect(lambda: ranger_fenetre(d))
    else:
        try:
            b.clicked.disconnect()
        except (RuntimeError, TypeError):
            pass
        b.clicked.connect(lambda: ranger_fenetre(d))
        veille = QTimer(d)                                 # certaines fenêtres le cachaient hors calcul : toujours visible
        veille.timeout.connect(lambda: b.isHidden() and d.isVisible() and b.show())
        veille.start(400)
    b.setToolTip(_("Range la fenêtre sans rien perdre ; « Afficher la fenêtre » dans la barre du bas, ou le même menu, la "
                   "rouvre telle quelle"))
    b.show()
    if rouvrir is not None and not hasattr(d, "nouvelle"):
        r = QPushButton(_("Repartir de zéro"))
        r.setToolTip(_("Ferme cette fenêtre en oubliant ce qui y est, et en ouvre une neuve"))

        def repartir():
            if calcul_en_cours(d):                     # 1.4.21 (Philippe, 01/12 : « Repartir de zéro ne fonctionne pas »)
                if not arreter_calcul(d, _("Repartir de zéro")):
                    return
            elif travail_garde(d) and not getattr(d, "_test_oui", False):
                from PySide6.QtWidgets import QMessageBox
                if QMessageBox.question(d, d.windowTitle(), _("Oublier ce qui est dans cette fenêtre et repartir de zéro ?")) \
                        != QMessageBox.Yes:
                    return
            d._jeter = True
            d.close()
            rouvrir()
        r.clicked.connect(repartir)
        lay, i = _layout_de(d.layout(), b)
        if lay is not None:
            lay.insertWidget(i, r)
        d.b_repartir = r

    def fini(_r):
        if calcul_en_cours(d):
            garder_calcul(d, True)
        elif travail_garde(d):
            ranger_fenetre(d)
    d.finished.connect(fini)
    return d


def _bouton_reduire(d):
    """0.9.72 : toute fenêtre de travail reçoit « Réduire » pendant un calcul (pas de bouton de réduction Windows sur une
    boîte de dialogue) ; la fermer pendant un calcul la range aussi, le calcul continue et la barre du bas le suit."""
    if getattr(d, "b_reduire", None) is not None:              # la fenêtre a déjà le sien (Séquence IA)
        return
    from PySide6.QtWidgets import QDialogButtonBox, QPushButton
    from PySide6.QtCore import QTimer
    boites = d.findChildren(QDialogButtonBox)
    b = QPushButton(_("Réduire (suivi dans la barre du bas)"))
    b.setToolTip(_("Le calcul continue ; « Afficher la fenêtre » dans la barre du bas la rouvre"))
    b.clicked.connect(lambda: garder_calcul(d, True))
    b.hide()
    if boites:
        boites[-1].addButton(b, QDialogButtonBox.ActionRole)
    else:
        lay = d.layout()
        if lay is None:
            return
        lay.addWidget(b)
    d.b_reduire = b
    veille = QTimer(d)
    veille.timeout.connect(lambda: b.setVisible(calcul_en_cours(d)))
    veille.start(400)

    def fini(_r):
        if calcul_en_cours(d):
            garder_calcul(d, True)
    d.finished.connect(fini)


def arreter_calcul(dlg, quoi):
    """Demande s'il faut arrêter le calcul en cours de la fenêtre ; s'il le faut, chaque tâche reçoit l'ordre d'arrêt (elle
    s'arrête à la prochaine étape ; ce qui est déjà payé et fait reste gardé). Rend True si on continue."""
    if not getattr(dlg, "_test_oui", False):
        from PySide6.QtWidgets import QMessageBox
        if QMessageBox.question(dlg, dlg.windowTitle(), _("Un calcul est en cours dans cette fenêtre. L'arrêter pour « {q} » ? "
                                                          "Ce qui est déjà fait reste gardé.", q=quoi)) != QMessageBox.Yes:
            return False
    ts = list(getattr(dlg, "taches", None) or []) + list(getattr(dlg, "_taches", None) or [])
    if getattr(dlg, "tache", None) is not None:
        ts.append(dlg.tache)
    for t in ts:
        try:
            t.arret = True
        except (RuntimeError, AttributeError):
            pass
    if hasattr(dlg, "_realisateur_pause"):
        dlg._realisateur_pause = True
    return True


def calcul_en_cours(dlg):
    """Une tâche de la fenêtre tourne-t-elle encore (attributs habituels : tache, taches, _taches) ?"""
    ts = list(getattr(dlg, "taches", None) or []) + list(getattr(dlg, "_taches", None) or [])
    if getattr(dlg, "tache", None) is not None:
        ts.append(dlg.tache)
    try:
        return any(t.isRunning() for t in ts if hasattr(t, "isRunning"))
    except RuntimeError:
        return False


# ------------------------------------------------------------------ 0.9.76 : bulles d'aide qui passent à la ligne
class _InfoBulles(QObject):
    """Une bulle d'aide longue en texte simple s'affichait sur une seule ligne, coupée par le bord de l'écran (règle : jamais
    de texte tronqué) : elle est montrée en texte riche, que Qt fait passer à la ligne."""

    def eventFilter(self, obj, ev):
        from PySide6.QtCore import QEvent
        if ev.type() == QEvent.ToolTip and isinstance(obj, QWidget):
            t = obj.toolTip()
            if t and len(t) > 70 and not t.lstrip().startswith("<"):
                import html
                from PySide6.QtWidgets import QToolTip
                QToolTip.showText(ev.globalPos(), "<p style='white-space:pre-wrap'>" + html.escape(t) + "</p>", obj)
                return True
        return False


class _BoitesMessages(QObject):
    """1.3.2 (capture de Philippe, 25/11 21h11 : « Fiches manquantes » rognée, texte coupé dans une petite boîte) : un long
    message de QMessageBox est montré dans une boîte assez large, le texte passe à la ligne et tout se lit sans défiler."""

    def eventFilter(self, obj, ev):
        from PySide6.QtCore import QEvent
        from PySide6.QtWidgets import QMessageBox, QLabel, QScrollArea
        if ev.type() == QEvent.Show and isinstance(obj, QMessageBox) and not obj.property("philcut_large"):
            obj.setProperty("philcut_large", True)
            lab = obj.findChild(QLabel, "qt_msgbox_label")
            if lab is not None and len(lab.text()) > 120:
                ecran = obj.screen().availableGeometry() if obj.screen() else None
                largeur = min(560, int(ecran.width() * 0.6)) if ecran else 560
                lab.setWordWrap(True)
                lab.setMinimumWidth(largeur)
                for zone in obj.findChildren(QScrollArea):          # Qt récent : le texte dans une zone qui défile
                    zone.setWidgetResizable(True)
                    zone.setMinimumWidth(largeur + 4)
                    zone.setMinimumHeight(min(lab.heightForWidth(largeur) + 8, int(ecran.height() * 0.7) if ecran else 600))
                obj.adjustSize()
        return False


class _MoletteSurAscenseur(QObject):
    """1.4.201 (Philippe, 25/12 : « le focus ne devrait pas être sur des choses sélectionnables de liste mais sur les ascenseurs, cela
    éviterait des erreurs de sélection ») : dans une page qui défile, la molette au-dessus d'une liste déroulante, d'un nombre ou d'un
    curseur fait défiler la page et ne change jamais le réglage ; à l'ouverture, le clavier est sur la page, pas sur la première liste."""

    @staticmethod
    def _reglage(obj):
        from PySide6.QtWidgets import QAbstractSpinBox, QComboBox, QSlider
        w = obj
        while isinstance(w, QWidget):
            if isinstance(w, (QComboBox, QAbstractSpinBox, QSlider)):
                return w
            if w.isWindow():                          # la liste ouverte d'un menu déroulant : la molette y fait défiler les choix
                return None
            w = w.parentWidget()
        return None

    @staticmethod
    def page(w):
        """La page qui défile autour de ce réglage (la première qui a de quoi défiler), ou None."""
        from PySide6.QtWidgets import QScrollArea
        premiere, w = None, w.parentWidget()
        while w is not None:
            if isinstance(w, QScrollArea):
                premiere = premiere or w
                if w.verticalScrollBar().maximum() > 0:
                    return w
            if w.isWindow():
                break
            w = w.parentWidget()
        return premiere

    def eventFilter(self, obj, ev):
        from PySide6.QtCore import QEvent, QTimer
        from PySide6.QtWidgets import QApplication, QDialog
        t = ev.type()
        if t == QEvent.Wheel and isinstance(obj, QWidget):
            w = self._reglage(obj)
            page = self.page(w) if w is not None else None
            if page is not None:
                QApplication.sendEvent(page.verticalScrollBar(), ev)
                return True
        elif t == QEvent.Show and isinstance(obj, QDialog) and obj.isWindow():
            QTimer.singleShot(0, lambda o=obj: self._clavier(o))
        return False

    def _clavier(self, d):
        try:
            w = self._reglage(d.focusWidget()) if d.focusWidget() is not None else None
            page = self.page(w) if w is not None else None
            if page is not None:
                page.setFocusPolicy(Qt.StrongFocus)
                page.setFocus()
        except RuntimeError:                              # fenêtre déjà fermée
            pass


def installer_infobulles(app):
    app._molette = _MoletteSurAscenseur(app)
    app.installEventFilter(app._molette)
    app._infobulles = _InfoBulles(app)
    app.installEventFilter(app._infobulles)
    app._boites = _BoitesMessages(app)
    app.installEventFilter(app._boites)



# ------------------------------------------------------------------ 1.4.75 : groupes d'outils qui s'ouvrent au survol
class _MenusAuSurvol:
    """Un bouton qui n'est qu'un menu (« Ajouter… », listes déroulantes de boutons) s'ouvre quand la souris s'y pose un
    instant, sans clic (façon Photoshop 2027). Le menu ouvert ainsi se referme quand la souris s'en éloigne."""
    DELAI, DEPART = 420, 650

    def __init__(self, app):
        from PySide6.QtCore import QObject, QTimer

        class Filtre(QObject):
            def eventFilter(s, obj, ev):
                self.evenement(obj, ev)
                return False
        self.filtre = Filtre(app)
        self.minuteur = QTimer()
        self.minuteur.setSingleShot(True)
        self.minuteur.timeout.connect(self.ouvrir)
        self.garde = QTimer()
        self.garde.setInterval(150)
        self.garde.timeout.connect(self.surveiller)
        self.bouton, self.ouvert, self.dehors = None, None, 0
        app.installEventFilter(self.filtre)

    @staticmethod
    def _menu_seul(w):
        from PySide6.QtWidgets import QPushButton, QToolButton
        if isinstance(w, QPushButton):
            return w.menu() is not None
        if isinstance(w, QToolButton):
            return w.menu() is not None and w.popupMode() == QToolButton.InstantPopup
        return False

    def evenement(self, obj, ev):
        from PySide6.QtCore import QEvent
        t = ev.type()
        if t == QEvent.Enter and self._menu_seul(obj) and obj.isEnabled() and not obj.property("sans_survol"):
            self.bouton = obj
            self.minuteur.start(self.DELAI)
        elif t == QEvent.Leave and obj is self.bouton and self.ouvert is None:
            self.minuteur.stop()
            self.bouton = None

    def ouvrir(self):
        from PySide6.QtGui import QCursor
        b = self.bouton
        if b is None or not b.isVisible() or not b.rect().contains(b.mapFromGlobal(QCursor.pos())):
            return
        m = b.menu()
        if m is None or m.isVisible():
            return
        self.ouvert, self.dehors = m, 0
        self.garde.start()
        b.showMenu()                    # bloque jusqu'à la fermeture du menu
        self.garde.stop()
        self.ouvert, self.bouton = None, None

    def surveiller(self):
        from PySide6.QtGui import QCursor
        m, b = self.ouvert, self.bouton
        if m is None or b is None:
            return
        p = QCursor.pos()
        dedans = m.geometry().contains(p) or b.rect().contains(b.mapFromGlobal(p)) or any(
            a.menu() is not None and a.menu().isVisible() and a.menu().geometry().contains(p) for a in m.actions())
        self.dehors = 0 if dedans else self.dehors + 150
        if self.dehors >= self.DEPART:
            m.close()


def installer_menus_au_survol(app):
    """A appeler une fois au démarrage (PhilCut et futurs logiciels PhilFactory)."""
    if getattr(app, "_menus_au_survol", None) is None:
        app._menus_au_survol = _MenusAuSurvol(app)
    return app._menus_au_survol


# ------------------------------------------------------------------ 1.4.82 : rien hors de la fenêtre, aucun texte coupé
def debordements(fenetre):
    """Boutons, cases, libellés et listes visibles qui sortent de la partie visible de la fenêtre (ou de la zone qui défile
    qui les contient), ou dont le texte est coupé. Renvoie [(texte, raison)]. Règle de Philippe (09/12/2026) : chaque fois
    qu'on pose des boutons, vérifier qu'on les voit tous et que ce qui est écrit n'est pas coupé."""
    from PySide6.QtCore import QPoint, QRect
    from PySide6.QtWidgets import (QAbstractButton, QAbstractScrollArea, QComboBox, QLabel, QScrollArea, QSlider, QTabBar)
    out = []
    for w in fenetre.findChildren(QWidget):
        if not isinstance(w, (QAbstractButton, QComboBox, QLabel, QSlider)) or not w.isVisibleTo(fenetre) or w.width() <= 0:
            continue
        if isinstance(w, QLabel) and (not w.text().strip() or w.pixmap() is not None and not w.pixmap().isNull()):
            continue
        if w.parent() is not None and isinstance(w.parent(), QTabBar):
            continue
        texte = getattr(w, "text", lambda: "")() if not isinstance(w, QComboBox) else w.currentText()
        # la zone qui le montre : la fenêtre, ou la vue de la zone qui défile qui le contient
        vue, p = fenetre, w.parentWidget()
        while p is not None and p is not fenetre:
            if isinstance(p, QAbstractScrollArea) and p.isAncestorOf(w):
                vue = p.viewport()
                break
            p = p.parentWidget()
        hg = w.mapTo(vue, QPoint(0, 0)) if vue is not fenetre else w.mapTo(fenetre, QPoint(0, 0))
        r = QRect(hg, w.size())
        zone = vue.rect()
        defile = isinstance(vue.parentWidget(), QScrollArea)
        if defile:                              # dans une zone qui défile : seul le dépassement horizontal compte
            if r.right() > zone.right() + 2 or r.left() < -2:
                out.append((texte or w.objectName() or type(w).__name__, "dépasse à droite de la zone"))
                continue
        elif not zone.adjusted(-2, -2, 2, 2).contains(r):
            out.append((texte or w.objectName() or type(w).__name__, "hors de la fenêtre"))
            continue
        if isinstance(w, QAbstractButton) and texte:
            if w.sizeHint().width() > w.width() + 4 and "\n" not in texte:
                out.append((texte, "texte coupé"))
        elif isinstance(w, QLabel) and not w.wordWrap() and texte and "<" not in texte:
            if w.fontMetrics().horizontalAdvance(texte.split("\n")[0]) > w.width() + 4:
                out.append((texte, "texte coupé"))
    return out


def marquer_etat(lab, plus=2):
    """1.4.102 (Philippe, 11/12 22h13 : ce qu'une fenêtre est en train de faire « devrait être écrit en violet gras et police
    plus grosse pour que l'on sache ») : la ligne d'état d'une fenêtre, violette (couleur du thème), en gras, plus grande."""
    lab.setObjectName("etat")
    f = lab.font()
    if f.pointSizeF() > 0:
        f.setPointSizeF(f.pointSizeF() + plus)
    f.setBold(True)
    lab.setFont(f)
    return lab


def choisir_element(parent, titre, libelle, elements, courant=0, _modifiable=False):
    """1.4.102 (Philippe, 11/12 22h36 : « position de la fenêtre quand on fait reprendre une création toujours pas corrigé ») :
    comme QInputDialog.getItem, mais la fenêtre reste dans l'écran, centrée sur la fenêtre de PhilCut, et un texte très long
    est coupé (« … ») au lieu de l'élargir hors de l'écran. Renvoie (texte choisi, ok)."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QLabel, QVBoxLayout
    fen = parent.window() if parent is not None else None
    d = QDialog(fen)
    d.setWindowTitle(titre)
    v = QVBoxLayout(d)
    v.addWidget(QLabel(libelle))
    c = QComboBox()
    c.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    c.setMinimumContentsLength(30)
    for e in elements:
        c.addItem(e)
        c.setItemData(c.count() - 1, e, Qt.ToolTipRole)
    c.setCurrentIndex(max(0, min(int(courant or 0), c.count() - 1)))
    c.view().setTextElideMode(Qt.ElideRight)
    v.addWidget(c)
    b = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    b.accepted.connect(d.accept)
    b.rejected.connect(d.reject)
    v.addWidget(b)
    # 1.4.108 (Philippe, 13/12 : « la position est bonne mais fais un peu plus large pour qu'on puisse lire ») : assez large
    # pour le plus long titre (jusqu'à 80 % de la fenêtre de PhilCut), la liste déroulante aussi
    besoin = max([c.fontMetrics().horizontalAdvance(e) for e in elements] + [0]) + 90
    placer_dans_ecran(d, fen, largeur=0.8, voulu=besoin)
    c.view().setMinimumWidth(c.width())
    ok = d.exec() == QDialog.Accepted
    return c.currentText(), ok


def placer_dans_ecran(d, fen=None, largeur=0.55, voulu=0):
    """La fenêtre d, au plus `largeur` de la fenêtre parente (ou de l'écran), centrée dessus et entière dans l'écran."""
    from PySide6.QtGui import QGuiApplication
    d.adjustSize()
    ecran = (fen.screen() if fen is not None else None) or QGuiApplication.primaryScreen()
    zone = ecran.availableGeometry()
    ref = fen.frameGeometry() if fen is not None and fen.isVisible() else zone
    w = min(max(d.sizeHint().width(), 420, int(voulu)), int(ref.width() * largeur), zone.width() - 40)
    h = min(d.sizeHint().height(), zone.height() - 40)
    d.resize(w, h)
    x = ref.center().x() - w // 2
    y = ref.center().y() - h // 2
    x = max(zone.left() + 10, min(x, zone.right() - w - 10))
    y = max(zone.top() + 10, min(y, zone.bottom() - h - 10))
    d.move(x, y)
