"""Fenetres adaptees a la taille de l'ecran (ex. 1024 × 768) : aucune fenetre ne depasse l'ecran.

Un filtre pose sur toute l'application regarde chaque fenetre au moment ou elle s'affiche : si elle est plus grande
que la place disponible, elle est reduite et centree ; si son contenu ne tient pas, il est mis dans une zone qui
defile (les boutons OK / Annuler restent visibles en bas)."""
from PySide6.QtCore import QObject, QEvent, Qt, QTimer
from PySide6.QtWidgets import (QDialog, QMainWindow, QScrollArea, QWidget, QVBoxLayout, QDialogButtonBox,
                               QFrame, QApplication)


def place(w):
    ecr = w.screen() or QApplication.primaryScreen()
    return ecr.availableGeometry() if ecr else None


def _defilant(d, dispo):
    """Met le contenu de la fenetre dans une zone qui defile ; les boutons du bas restent hors de la zone."""
    from PySide6.QtWidgets import QMessageBox
    lay = d.layout()
    if lay is None or getattr(d, "_defilant", False) or isinstance(d, QMessageBox):
        return
    d._defilant = True
    boutons = None
    if lay.count():                                   # derniere ligne = boutons OK / Annuler : gardee visible
        it = lay.itemAt(lay.count() - 1)
        if it.widget() is not None and isinstance(it.widget(), QDialogButtonBox):
            boutons = it.widget()
            lay.removeWidget(boutons)
    interieur = QWidget()
    interieur.setLayout(lay)                          # le layout passe dans le widget qui defile
    zone = QScrollArea()
    zone.setWidgetResizable(True)
    zone.setFrameShape(QFrame.NoFrame)
    zone.setWidget(interieur)
    nouveau = QVBoxLayout(d)
    nouveau.setContentsMargins(0, 0, 0, 0)
    nouveau.addWidget(zone, 1)
    if boutons is not None:
        h = QWidget()
        hv = QVBoxLayout(h)
        hv.setContentsMargins(10, 4, 10, 10)
        hv.addWidget(boutons)
        nouveau.addWidget(h)


def ajuster(w):
    dispo = place(w)
    if dispo is None:
        return
    maxw, maxh = int(dispo.width() * 0.96), int(dispo.height() * 0.94)
    from PySide6.QtWidgets import QMessageBox
    if isinstance(w, QMessageBox):
        # 1.4.163 (Philippe, 19/12 : questions coupées à droite, avec barres de défilement) : une question n'est jamais mise
        # dans une zone qui défile ; son texte revient à la ligne dans une largeur lisible
        _message_lisible(w, maxw)
        rentrer(w, dispo)
        return
    trop = w.minimumSizeHint().width() > maxw or w.minimumSizeHint().height() > maxh or \
        w.minimumWidth() > maxw or w.minimumHeight() > maxh
    if isinstance(w, QDialog) and trop:
        w.setMinimumSize(min(w.minimumWidth(), maxw), min(w.minimumHeight(), maxh))
        _defilant(w, dispo)
    if w.width() > maxw or w.height() > maxh or trop:
        w.setMinimumSize(min(w.minimumWidth(), maxw), min(w.minimumHeight(), maxh))
        w.resize(min(w.width(), maxw), min(w.height(), maxh))
        if not isinstance(w, QMainWindow) or not w.isMaximized():
            g = w.frameGeometry()
            g.moveCenter(dispo.center())
            w.move(max(dispo.left(), g.left()), max(dispo.top(), g.top()))
    rentrer(w, dispo)


def _message_lisible(m, maxw):
    from PySide6.QtWidgets import QLabel, QSizePolicy
    largeur = max(360, min(760, maxw - 80))
    for lab in m.findChildren(QLabel):
        if lab.objectName() == "qt_msgbox_label" or (lab.text() and len(lab.text()) > 80):
            lab.setWordWrap(True)
            lab.setMinimumWidth(min(largeur, max(360, lab.fontMetrics().horizontalAdvance(lab.text()[:90]))))
            lab.setMaximumWidth(largeur)
            lab.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.MinimumExpanding)
    m.adjustSize()


def rentrer(w, dispo=None):
    """1.4.19 (Philippe, 01/12 : l'assistant ouvert avec sa barre de titre au-dessus de l'écran) : une fenêtre qui dépasse
    en haut, en bas ou sur un côté est ramenée dans l'écran, barre de titre comprise."""
    if isinstance(w, QMainWindow) and (w.isMaximized() or w.isFullScreen()):
        return
    dispo = dispo or place(w)
    if dispo is None:
        return
    g = w.frameGeometry()
    x = min(max(g.left(), dispo.left()), max(dispo.left(), dispo.right() - g.width() + 1))
    y = min(max(g.top(), dispo.top()), max(dispo.top(), dispo.bottom() - g.height() + 1))
    if (x, y) != (g.left(), g.top()):
        w.move(x, y)


class _Filtre(QObject):
    def eventFilter(self, obj, ev):
        t = ev.type()
        if t == QEvent.Show and isinstance(obj, (QDialog, QMainWindow)) and obj.isWindow():
            try:
                ajuster(obj)
                QTimer.singleShot(0, lambda o=obj: _encore(o))
            except RuntimeError:
                pass
        elif t in (QEvent.Resize, QEvent.LayoutRequest) and isinstance(obj, QDialog) and obj.isWindow() and obj.isVisible():
            # 0.9.40 : une fenêtre qui grandit après coup (aperçu du résultat, liste qui s'allonge) ne dépasse jamais
            # l'écran : son contenu passe dans une zone qui défile.
            try:
                dispo = place(obj)
                if dispo is not None and not getattr(obj, "_ajustement_prevu", False) and _depasse(obj, dispo):
                    obj._ajustement_prevu = True
                    QTimer.singleShot(0, lambda o=obj: _reprendre(o))
            except RuntimeError:
                pass
        return False


def _depasse(o, dispo):
    """Plus haute OU plus large que la place disponible (avant 1.4.173 seule la hauteur était surveillée)."""
    return (o.height() > dispo.height() * 0.94 or o.minimumSizeHint().height() > dispo.height() * 0.94 or
            o.width() > dispo.width() * 0.96 or o.minimumSizeHint().width() > dispo.width() * 0.96)


def _reprendre(o):
    try:
        o._ajustement_prevu = False
        dispo = place(o)
        if dispo is not None and _depasse(o, dispo):
            if not getattr(o, "_defilant", False):
                _defilant(o, dispo)
            ajuster(o)
            maxh, maxw = int(dispo.height() * 0.94), int(dispo.width() * 0.96)
            if o.height() > maxh or o.width() > maxw:
                # 1.4.173 (Philippe, 21/12 : Atelier IA plus large que l'écran, bord gauche coupé) : la largeur est reprise aussi
                o.setMinimumSize(min(o.minimumWidth(), maxw), 0)
                o.resize(min(o.width(), maxw), min(o.height(), maxh))
                g = o.frameGeometry()
                g.moveCenter(dispo.center())
                o.move(max(dispo.left(), g.left()), max(dispo.top(), g.top()))
    except RuntimeError:
        pass


def _encore(o):
    try:
        ajuster(o)
    except RuntimeError:
        pass


_filtre = None


def installer(app):
    global _filtre
    _filtre = _Filtre(app)
    app.installEventFilter(_filtre)
