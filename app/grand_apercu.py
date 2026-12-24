"""1.4.195 (Philippe, 24/12 22h35) : partout où une photo se voit ou se choisit, la bulle dit quoi faire, puis, le temps de la lire, la
photo s'affiche en grand à côté de la souris. Elle disparaît dès que la souris s'en va, clique ou fait défiler.

Un widget : avec_image(widget, chemin). Une ligne de liste, d'arbre ou de liste déroulante : avec_image(ligne, chemin), ou
donnee_image(combo, rang, chemin). Rien d'autre à faire : un seul guetteur pour tout le logiciel (installer(app))."""
import os

from PySide6.QtCore import QEvent, QObject, QPoint, QSize, Qt, QTimer
from PySide6.QtGui import QCursor, QGuiApplication, QImageReader, QPixmap
from PySide6.QtWidgets import QAbstractItemView, QFrame, QLabel, QToolTip, QVBoxLayout, QWidget

ROLE = Qt.UserRole + 4195
PROPRIETE = "grand_apercu"


def avec_image(quoi, chemin):
    """L'image à montrer en grand pour ce widget ou cette ligne de liste ("" : aucune)."""
    if isinstance(quoi, QWidget):
        quoi.setProperty(PROPRIETE, chemin or "")
    else:
        quoi.setData(ROLE, chemin or "")
    return quoi


def donnee_image(combo, rang, chemin):
    combo.setItemData(rang, chemin or "", ROLE)


def temps_de_lecture(texte):
    """Combien de temps la bulle reste avant la grande image (ms) : environ 20 lettres à la seconde, 0,3 à 3,5 s."""
    import re
    t = re.sub(r"<[^>]+>", " ", texte or "").strip()
    return int(max(300, min(3500, 500 + 50 * len(t)))) if t else 300


def charger(chemin, taille):
    """La photo à la taille voulue, orientation de l'appareil respectée, jamais agrandie plus de deux fois."""
    r = QImageReader(chemin)
    r.setAutoTransform(True)
    im = r.read()
    if im.isNull():
        return QPixmap()
    cible = im.size().scaled(taille, Qt.KeepAspectRatio)
    if cible.width() > im.width() * 2:
        cible = im.size() * 2
    return QPixmap.fromImage(im.scaled(cible, Qt.KeepAspectRatio, Qt.SmoothTransformation))


class GrandApercu(QObject):
    def __init__(self, app):
        super().__init__(app)
        self.cible, self.fenetre = None, None
        self.attente = QTimer(self)
        self.attente.setSingleShot(True)
        self.attente.timeout.connect(self.montrer)
        self.garde = QTimer(self)
        self.garde.setInterval(120)
        self.garde.timeout.connect(self._surveiller)
        app.installEventFilter(self)

    # ---- ce qui est sous la souris
    @staticmethod
    def _sous(obj, point):
        """(widget, ligne ou None, chemin, texte de la bulle) si une image est attachée à cet endroit."""
        vue = obj if isinstance(obj, QAbstractItemView) else obj.parent()
        if isinstance(vue, QAbstractItemView) and vue.viewport() is obj:
            i = vue.indexAt(point)
            ch = i.data(ROLE) if i.isValid() else ""
            return (obj, (i.row(), i.parent().row()), ch, i.data(Qt.ToolTipRole) or "") if ch else None
        ch = obj.property(PROPRIETE)
        return (obj, None, ch, obj.toolTip()) if ch else None

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t == QEvent.ToolTip and isinstance(obj, QWidget):
            try:
                c = self._sous(obj, ev.pos())
            except RuntimeError:
                c = None
            if c and os.path.isfile(c[2]) and (self.cible is None or c[:3] != self.cible[:3]):
                self.cacher()
                self.cible = c
                self.attente.start(temps_de_lecture(c[3]))
                self.garde.start()
        elif t in (QEvent.MouseButtonPress, QEvent.Wheel, QEvent.KeyPress, QEvent.WindowDeactivate) and self.cible is not None \
                and obj is not self.fenetre:
            self.cacher()
        return False

    def _encore(self):
        c = self.cible
        if c is None:
            return False
        try:
            p = c[0].mapFromGlobal(QCursor.pos())
            if not c[0].isVisible() or not c[0].rect().contains(p):
                return False
            ici = self._sous(c[0], p)
            return bool(ici) and ici[:3] == c[:3]
        except RuntimeError:                       # widget détruit
            return False

    def _surveiller(self):
        if not self._encore():
            self.cacher()

    def montrer(self):
        if not self._encore():
            self.cacher()
            return
        self.ouvrir(self.cible[2], QCursor.pos())

    def ouvrir(self, chemin, point):
        """La grande image près du point, entièrement dans l'écran et jamais sous la souris."""
        ecran = QGuiApplication.screenAt(point) or QGuiApplication.primaryScreen()
        z = ecran.availableGeometry()
        px = charger(chemin, QSize(int(z.width() * 0.42), int(z.height() * 0.62)))
        if px.isNull():
            return None
        QToolTip.hideText()
        f = QFrame(None, Qt.ToolTip | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput)
        f.setAttribute(Qt.WA_ShowWithoutActivating)
        f.setAttribute(Qt.WA_TransparentForMouseEvents)
        f.setStyleSheet("QFrame{background:#1b1b1f;border:1px solid #8b7cff}QLabel{border:none}")
        v = QVBoxLayout(f)
        v.setContentsMargins(6, 6, 6, 6)
        lb = QLabel()
        lb.setPixmap(px)
        v.addWidget(lb)
        f.adjustSize()
        f.move(self.place(f.size(), point, z))
        self.fenetre = f
        f.show()
        return f

    @staticmethod
    def place(t, p, z, ecart=24):
        x = p.x() + ecart if p.x() + ecart + t.width() <= z.right() else p.x() - ecart - t.width()
        y = max(z.top(), min(p.y() - t.height() // 2, z.bottom() - t.height()))
        return QPoint(max(z.left(), x), y)

    def cacher(self):
        self.attente.stop()
        self.garde.stop()
        self.cible = None
        f, self.fenetre = self.fenetre, None
        if f is not None:
            f.hide()
            f.deleteLater()


def installer(app):
    """A appeler une fois au démarrage (PhilCut et futurs logiciels PhilFactory)."""
    if getattr(app, "_grand_apercu", None) is None:
        app._grand_apercu = GrandApercu(app)
    return app._grand_apercu
