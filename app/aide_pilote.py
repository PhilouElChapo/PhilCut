"""Aide qui agit, étape par étape (1.4.94, « aide A ») : l'aide montre ET fait chaque étape, dans les fenêtres de PhilCut.

Demande de Philippe (11/12, 10 h 12) : « il faut qu'on arrive à avoir une vraie interaction avec le logiciel, comme avec toi en
ce moment ». Choix du 10 h 21 : « A tout de suite, puis B progressivement… on a déjà qu'il nous montre où cliquer, donc
c'est superposable ».

Jusqu'ici l'aide ne savait montrer que les menus (barre, clic droit) et faire une seule action. Ici, une étape peut viser un
élément d'une fenêtre ouverte :
- {"bouton": "+ Personnage de ma bibliothèque…"} : un bouton ou une case (cliqué, ou coché) ;
- {"champ": "Description", "valeur": "…"} : un champ de texte (rempli) ;
- {"liste": "Effets vidéo par", "valeur": "Kling"} : une liste déroulante (choix) ;
- {"volet": "effets", "chercher": "…"} : le volet des effets (déjà connu des guides).
Optionnel : "fenetre" (une partie de son titre) quand plusieurs fenêtres sont ouvertes.
Rien de payant ne part sans la confirmation habituelle de la fenêtre (prix affiché) : l'aide clique comme l'utilisateur.
"""
import re
import unicodedata

from .langue import _

GENRES_CIBLE = ("bouton", "champ", "liste", "onglet", "ligne")   # 1.4.101 : onglets et lignes des listes
MAX_LIGNES = 40


class _Onglet:
    """Un onglet d'une fenêtre (cible « onglet »)."""
    def __init__(self, tw, i):
        self.tw, self.i, self.widget = tw, i, tw.tabBar()

    def isEnabled(self):
        return self.tw.isEnabled() and self.tw.isTabEnabled(self.i)


class _Ligne:
    """Une ligne d'une liste, d'un arbre ou d'un tableau (cible « ligne »)."""
    def __init__(self, vue, item):
        self.vue, self.item, self.widget = vue, item, vue

    def isEnabled(self):
        from PySide6.QtCore import Qt
        return self.vue.isEnabled() and bool(self.item.flags() & Qt.ItemIsEnabled)
MAX_ELEMENTS = 40                    # par fenêtre, dans ce qui est décrit à l'IA


def _norm(t):
    t = (t or "").replace("&", "").replace("…", "").replace("...", "").replace("✨", "").replace("★", "").replace("☆", "")
    t = unicodedata.normalize("NFD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9$]+", " ", t).strip()


def fenetres(exclure=()):
    """Les fenêtres de travail visibles (dialogues), la plus récente d'abord."""
    from PySide6.QtWidgets import QApplication, QDialog
    out = [w for w in QApplication.topLevelWidgets()
           if isinstance(w, QDialog) and w.isVisible() and w not in exclure and type(w).__name__ != "DialogueAideIA"]
    actif = QApplication.activeWindow()
    out.sort(key=lambda w: w is not actif)
    return out


def _etiquette(w):
    """Le nom affiché d'un champ ou d'une liste : l'étiquette de sa ligne de formulaire, ou le texte juste avant, ou son texte
    d'exemple."""
    from PySide6.QtWidgets import QFormLayout, QLabel
    if w.accessibleName():                   # nom donné exprès pour l'aide (le plus sûr)
        return w.accessibleName()
    p = w.parentWidget()
    if p is not None and isinstance(p.layout(), QFormLayout):
        lab = p.layout().labelForField(w)
        if isinstance(lab, QLabel) and lab.text():
            return re.sub(r"<[^>]+>", "", lab.text())
    lay = p.layout() if p is not None else None
    if lay is not None:
        for i in range(lay.count()):
            it = lay.itemAt(i)
            sub = it.layout() if it is not None else None
            if sub is None:
                continue
            for j in range(sub.count()):
                if sub.itemAt(j).widget() is w and j > 0:
                    prec = sub.itemAt(j - 1).widget()
                    if isinstance(prec, QLabel) and prec.text():
                        return re.sub(r"<[^>]+>", "", prec.text())
    ph = getattr(w, "placeholderText", None)
    t = ph() if callable(ph) else ""
    if t:
        return t if len(t) <= 70 else t[:67].rstrip() + "…"
    return _etiquette_voisine(w)


def _etiquette_voisine(w):
    """1.4.101 : sans étiquette directe — le texte qui le précède dans sa ligne (même plus loin), sinon le titre de son
    cadre, sinon sa bulle d'aide courte."""
    from PySide6.QtWidgets import QGroupBox, QLabel

    def chercher(lay):
        if lay is None:
            return None
        dernier = None
        for i in range(lay.count()):
            it = lay.itemAt(i)
            if it is None:
                continue
            if it.widget() is w:
                return dernier or ""
            if isinstance(it.widget(), QLabel) and it.widget().text().strip():
                dernier = re.sub(r"<[^>]+>", "", it.widget().text()).strip().rstrip(":").strip()
            if it.layout() is not None:
                r = chercher(it.layout())
                if r is not None:
                    return r or dernier or ""
        return None
    p = w.parentWidget()
    r = chercher(p.layout()) if p is not None else None
    if r:
        return r if len(r) <= 70 else r[:67].rstrip() + "…"
    while p is not None:
        if isinstance(p, QGroupBox) and p.title():
            return re.sub(r"^\d+\.\s*", "", p.title())
        p = p.parentWidget()
    tip = re.sub(r"<[^>]+>", "", w.toolTip() or "").strip()
    return tip if 0 < len(tip) <= 70 else ""


def _cadre(w):
    """Le titre du cadre (ou de la ligne de crédit) qui contient l'élément : sert à distinguer deux boutons au même texte."""
    from PySide6.QtWidgets import QGroupBox, QLabel
    p = w.parentWidget()
    while p is not None:
        if isinstance(p, QGroupBox) and p.title():
            return re.sub(r"^\d+\.\s*", "", p.title())
        if type(p).__name__ == "LigneCredit":
            for lab in p.findChildren(QLabel):
                t = re.sub(r"<[^>]+>", "", lab.text()).strip()
                if t:
                    return t.split(":")[0][:40]
        p = p.parentWidget()
    return ""


def elements(fen):
    """[(genre, texte, widget)] des boutons, cases, champs et listes visibles d'une fenêtre."""
    from PySide6.QtWidgets import QAbstractButton, QComboBox, QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox
    out = []
    boutons = [w for w in fen.findChildren(QAbstractButton)
               if w.isVisibleTo(fen) and ((w.text() or "").strip() or w.accessibleName())]
    textes = [(w.accessibleName() or w.text()).replace("&", "").strip() for w in boutons]
    for w, t in zip(boutons, textes):
        if textes.count(t) > 1 and not w.accessibleName():      # 1.4.101 : deux boutons au même texte → « texte (cadre) »
            c = _cadre(w)
            if c:
                t = f"{t} ({c})"
        out.append(("bouton", t, w))
    for cls in (QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox):
        for w in fen.findChildren(cls):
            if isinstance(w, QLineEdit) and isinstance(w.parentWidget(), (QComboBox, QSpinBox, QDoubleSpinBox)):
                continue
            if w.isVisibleTo(fen) and not getattr(w, "isReadOnly", lambda: False)():
                lab = _etiquette(w)
                if lab:
                    out.append(("champ", lab.strip(), w))
    for w in fen.findChildren(QComboBox):
        if w.isVisibleTo(fen):
            lab = _etiquette(w)
            if lab:
                out.append(("liste", lab.strip(), w))
    from PySide6.QtWidgets import QListWidget, QTabWidget, QTableWidget, QTreeWidget, QTreeWidgetItemIterator
    for tw in fen.findChildren(QTabWidget):
        if tw.isVisibleTo(fen):
            for i in range(tw.count()):
                out.append(("onglet", tw.tabText(i).replace("&", "").strip(), _Onglet(tw, i)))
    for lw in fen.findChildren(QListWidget):
        if lw.isVisibleTo(fen):
            for i in range(min(lw.count(), MAX_LIGNES)):
                it = lw.item(i)
                if it.text().strip() and not it.isHidden():
                    out.append(("ligne", it.text().strip().split("\n")[0], _Ligne(lw, it)))
    for tr in fen.findChildren(QTreeWidget):
        if tr.isVisibleTo(fen):
            itr, n = QTreeWidgetItemIterator(tr), 0
            while itr.value() is not None and n < MAX_LIGNES:
                it = itr.value()
                if it.text(0).strip() and not it.isHidden():
                    out.append(("ligne", it.text(0).strip(), _Ligne(tr, it)))
                    n += 1
                itr += 1
    for tb in fen.findChildren(QTableWidget):
        if tb.isVisibleTo(fen):
            for r in range(min(tb.rowCount(), MAX_LIGNES)):
                cases = [tb.item(r, c) for c in range(min(3, tb.columnCount()))]
                texte = " · ".join(c.text().strip() for c in cases if c is not None and c.text().strip())
                premier = next((c for c in cases if c is not None), None)
                if texte and premier is not None:
                    out.append(("ligne", texte[:80], _Ligne(tb, premier)))
    return out


def decrire(exclure=()):
    """Les fenêtres ouvertes et leurs éléments, en texte pour l'IA (les textes exacts à recopier dans les cibles)."""
    lignes = []
    for f in fenetres(exclure)[:4]:
        el = elements(f)
        par = {}
        for g, t, w in el:
            par.setdefault(g, [])
            if t not in par[g]:
                par[g].append(t)
        lignes.append(f"Fenêtre « {f.windowTitle()} » :")
        for g, nom in (("onglet", "onglets"), ("bouton", "boutons et cases"), ("champ", "champs"), ("liste", "listes"),
                       ("ligne", "lignes de listes (à choisir)")):
            if par.get(g):
                lignes.append(f"  {nom} : " + " | ".join(par[g][:MAX_ELEMENTS]))
                if g == "liste":
                    from PySide6.QtWidgets import QComboBox
                    for gg, t, w in el:
                        if gg == "liste" and isinstance(w, QComboBox) and w.count() <= 12:
                            lignes.append(f"    « {t} » : " + " / ".join(w.itemText(i) for i in range(w.count())))
    return "\n".join(lignes)


def trouver(cible, exclure=()):
    """Le widget visé par la cible, ou None. Texte exact d'abord, puis début de texte (l'IA abrège un peu), puis contenu."""
    genre = next((g for g in GENRES_CIBLE if cible.get(g)), None)
    if genre is None:
        return None
    voulu = _norm(cible[genre])
    if not voulu:
        return None
    fen = fenetres(exclure)
    if cible.get("fenetre"):
        nf = _norm(cible["fenetre"])
        fen = [f for f in fen if nf in _norm(f.windowTitle())] or fen
    for test in (lambda t: t == voulu, lambda t: t.startswith(voulu) or voulu.startswith(t) and len(t) >= 6,
                 lambda t: len(voulu) >= 6 and voulu in t):
        for f in fen:
            for g, t, w in elements(f):
                if g == genre and test(_norm(t)):
                    return w
    return None


class Halo:
    """Un cadre qui clignote autour d'un élément (« c'est ici »), sans rien bloquer."""
    def __init__(self, w, fois=6, couleur="#a78bfa"):
        from PySide6.QtCore import QRect, Qt, QTimer
        from PySide6.QtWidgets import QFrame
        fen = w.window()
        self.cadre = QFrame(fen)
        self.cadre.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.cadre.setStyleSheet(f"border: 3px solid {couleur}; border-radius: 6px; background: transparent;")
        p = w.mapTo(fen, w.rect().topLeft())
        self.cadre.setGeometry(QRect(p.x() - 4, p.y() - 4, w.width() + 8, w.height() + 8))
        self.cadre.show()
        self.cadre.raise_()
        self.n = fois * 2
        self.t = QTimer(self.cadre)
        self.t.timeout.connect(self._tic)
        self.t.start(260)

    def _tic(self):
        self.n -= 1
        if self.n <= 0:
            self.t.stop()
            self.cadre.deleteLater()
            return
        self.cadre.setVisible(self.n % 2 == 0)


def _rendre_visible(w):
    from PySide6.QtWidgets import QScrollArea, QTabWidget
    p = w.parentWidget()
    enfant = w
    while p is not None:
        if isinstance(p, QTabWidget):
            i = p.indexOf(enfant)
            if i >= 0:
                p.setCurrentIndex(i)
        if isinstance(p, QScrollArea):
            p.ensureWidgetVisible(w)
        enfant, p = p, p.parentWidget()
    fen = w.window()
    fen.showNormal() if fen.isMinimized() else None
    fen.raise_()
    fen.activateWindow()


def montrer(cible, exclure=()):
    w = trouver(cible, exclure)
    if w is None:
        return False
    if isinstance(w, (_Onglet, _Ligne)):
        _rendre_visible(w.widget)
        if isinstance(w, _Ligne):
            w.vue.scrollToItem(w.item)
        Halo(w.widget)
        return True
    _rendre_visible(w)
    try:
        w.setFocus()
    except RuntimeError:
        pass
    Halo(w)
    return True


def faire(cible, exclure=()):
    """L'étape faite comme par l'utilisateur. Renvoie un texte court de ce qui a été fait, ou None si l'élément manque."""
    from PySide6.QtWidgets import QAbstractButton, QComboBox, QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox
    w = trouver(cible, exclure)
    if w is None or not w.isEnabled():
        return None
    v = cible.get("valeur")
    if isinstance(w, _Onglet):
        _rendre_visible(w.tw)
        w.tw.setCurrentIndex(w.i)
        Halo(w.widget, 2)
        return _("onglet « {t} » ouvert", t=w.tw.tabText(w.i).replace("&", ""))
    if isinstance(w, _Ligne):
        _rendre_visible(w.vue)
        w.vue.setCurrentItem(w.item)
        w.vue.scrollToItem(w.item)
        if v is True:                                      # « valeur »: true = l'ouvrir, comme un double-clic
            from PySide6.QtWidgets import QTableWidget, QTreeWidget
            if isinstance(w.vue, QTreeWidget):
                w.vue.itemDoubleClicked.emit(w.item, 0)
            elif isinstance(w.vue, QTableWidget):
                w.vue.cellDoubleClicked.emit(w.item.row(), w.item.column())
            else:
                w.vue.itemDoubleClicked.emit(w.item)
        Halo(w.widget, 2)
        return _("« {t} » choisi", t=cible.get("ligne"))
    _rendre_visible(w)
    if isinstance(w, QAbstractButton):
        if w.isCheckable() and isinstance(v, bool):
            w.setChecked(v)
            Halo(w, 2)
            return _("« {t} » : {e}", t=w.text().replace("&", ""), e=_("coché") if v else _("décoché"))
        Halo(w, 2)
        w.click()
        return _("« {t} » : cliqué", t=w.text().replace("&", ""))
    if isinstance(w, QComboBox):
        nv = _norm(str(v or ""))
        i = next((k for k in range(w.count()) if _norm(w.itemText(k)) == nv), -1)
        if i < 0:
            i = next((k for k in range(w.count()) if nv and nv in _norm(w.itemText(k))), -1)
        if i < 0:
            return None
        w.setCurrentIndex(i)
        Halo(w, 2)
        return _("« {l} » : {v}", l=cible.get("liste"), v=w.itemText(i))
    if isinstance(w, (QSpinBox, QDoubleSpinBox)):
        try:
            w.setValue(float(str(v).replace(",", ".")) if isinstance(w, QDoubleSpinBox) else int(float(str(v).replace(",", "."))))
        except (TypeError, ValueError):
            return None
        Halo(w, 2)
        return _("« {l} » : {v}", l=cible.get("champ"), v=w.text())
    if isinstance(w, (QLineEdit, QPlainTextEdit, QTextEdit)):
        texte = str(v or "")
        if not texte:
            return None
        w.setPlainText(texte) if not isinstance(w, QLineEdit) else w.setText(texte)
        Halo(w, 2)
        return _("« {l} » rempli", l=cible.get("champ"))
    return None


def visible(cible, exclure=()):
    return trouver(cible, exclure) is not None


def forme(m):
    """Une cible d'élément de fenêtre, nettoyée (ou None)."""
    if not isinstance(m, dict):
        return None
    for g in GENRES_CIBLE:
        if isinstance(m.get(g), str) and m[g].strip():
            out = {g: m[g].strip()[:120]}
            if isinstance(m.get("fenetre"), str) and m["fenetre"].strip():
                out["fenetre"] = m["fenetre"].strip()[:80]
            if "valeur" in m and isinstance(m["valeur"], (str, int, float, bool)):
                out["valeur"] = m["valeur"] if not isinstance(m["valeur"], str) else m["valeur"][:2000]
            return out
    return None
