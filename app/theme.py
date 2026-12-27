"""Theme plat facon Windows 10/11 (Fluent), identique sous Linux ; sombre par defaut (video), clair au choix.

Une seule feuille de style pour toute l'appli : boutons, champs, listes, onglets, cases, menus,
barres de defilement. Les couleurs viennent de COULEURS ; les petites images (coche, fleche)
sont ecrites en SVG dans le dossier de donnees au demarrage.
"""
import os

PALETTES = {
    "clair": {
        "accent": "#6d3fc6",        # violet PhilCut
        "accent_survol": "#5a31a8",
        "rouge": "#c9252d",
        "fond": "#f3f3f3",
        "surface": "#ffffff",
        "bord": "#d1d1d1",
        "bord_leger": "#e5e5e5",
        "survol": "#f5f5f5",
        "appui": "#ebebeb",
        "texte": "#1f1f1f",
        "texte2": "#616161",
        "desactive": "#a0a0a0",
        "selection": "#ece6fa",
        "alterne": "%(alterne)s",
        "bord_bas": "#b9b9b9",
        "glissiere": "#c4c4c4",
        "ascenseur": "#6f6f78",
        "appui_fort": "#e0e0e0",
        "trait_fleche": "#616161",
    },
    "sombre": {                     # video : fond sombre facon Premiere, pour juger les couleurs
        "accent": "#9b7bff",
        "accent_survol": "#b39aff",
        "rouge": "#ff5c5c",
        "fond": "#1e1e1e",
        "surface": "#2a2a2a",
        "bord": "#3d3d3d",
        "bord_leger": "#333333",
        "survol": "#333333",
        "appui": "#3a3a3a",
        "texte": "#e8e8e8",
        "texte2": "#a8a8a8",
        "desactive": "#6a6a6a",
        "selection": "#3b2f66",
        "alterne": "#262626",
        "bord_bas": "#4a4a4a",
        "glissiere": "#4a4a4a",
        "ascenseur": "#a9a9b6",
        "appui_fort": "#454545",
        "trait_fleche": "#a8a8a8",
    },
}
COULEURS = dict(PALETTES["sombre"])      # palette courante (mise a jour par appliquer())
THEME = "sombre"


def appliquer(nom):
    """Choisit la palette ; les modules qui lisent COULEURS voient la nouvelle valeur."""
    global THEME
    THEME = nom if nom in PALETTES else "sombre"
    COULEURS.clear()
    COULEURS.update(PALETTES[THEME])
    return THEME


_SVG = {
    "coche": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path d="M3.5 8.5l3 3 6-7" fill="none" '
             'stroke="#ffffff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    "fleche": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path d="M4 6l4 4 4-4" fill="none" '
              'stroke="#616161" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    "haut": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path d="M5 10l3-3 3 3" fill="none" '
            'stroke="#616161" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    "bas": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path d="M5 6l3 3 3-3" fill="none" '
           'stroke="#616161" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    "croix": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path d="M4.5 4.5l7 7M11.5 4.5l-7 7" fill="none" '
             'stroke="#616161" stroke-width="1.4" stroke-linecap="round"/></svg>',
    "point": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><circle cx="8" cy="8" r="3.5" fill="#ffffff"/></svg>',
}


def _images(dossier):
    d = os.path.join(dossier, "theme", THEME)
    os.makedirs(d, exist_ok=True)
    chemins = {}
    for nom, svg in _SVG.items():
        svg = svg.replace('#616161', COULEURS['trait_fleche'])
        p = os.path.join(d, nom + ".svg")
        try:
            if not os.path.exists(p) or open(p, encoding="utf-8").read() != svg:
                with open(p, "w", encoding="utf-8") as f:
                    f.write(svg)
        except OSError:
            pass
        chemins[nom] = p.replace("\\", "/")
    return chemins


def feuille(dossier, theme=None):
    if theme:
        appliquer(theme)
    c = dict(COULEURS)
    c.update(_images(dossier))
    return """
QWidget { color: %(texte)s; }
QDialog, QMainWindow, QScrollArea, QStackedWidget, QTabWidget > QWidget { background: %(fond)s; }
QScrollArea > QWidget > QWidget { background: %(fond)s; }
QAbstractScrollArea { background: %(fond)s; }
QLabel { background: transparent; }
QLabel#etat { color: %(accent)s; font-weight: 700; }
QToolTip { background: #2b2b2b; color: #fff; border: none; padding: 6px 8px; border-radius: 6px; }

/* ---------- boutons */
QPushButton {
    background: %(surface)s; border: 1px solid %(bord)s; border-bottom-color: %(bord_bas)s;
    border-radius: 4px; padding: 5px 14px; min-height: 20px;
}
QPushButton:hover { background: %(survol)s; }
QPushButton:pressed { background: %(appui)s; color: %(texte2)s; border-bottom-color: %(bord)s; }
QPushButton:disabled { color: %(desactive)s; background: %(fond)s; border-color: %(bord_leger)s; }
QPushButton:default, QPushButton[primaire="true"] {
    background: %(accent)s; color: #ffffff; border: 1px solid %(accent)s;
}
QPushButton:default:hover, QPushButton[primaire="true"]:hover { background: %(accent_survol)s; }
QPushButton:flat { background: transparent; border: none; }
QPushButton:flat:hover { background: %(appui)s; }
QPushButton::menu-indicator { image: url(%(fleche)s); subcontrol-position: right center; width: 12px; }
QToolButton { background: transparent; border: 1px solid transparent; border-radius: 4px; padding: 3px; }
QToolButton:hover { background: %(appui)s; }
QToolButton:pressed, QToolButton:checked { background: %(appui_fort)s; }
QToolButton::menu-indicator { image: none; }
QToolButton[popupMode="1"] { padding-right: 14px; }
QToolButton::menu-button { border: none; width: 12px; }
QToolButton::menu-arrow { image: url(%(fleche)s); width: 10px; height: 10px; }

/* ---------- champs */
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QDateEdit, QTimeEdit, QPlainTextEdit, QTextEdit {
    background: %(surface)s; border: 1px solid %(bord)s; border-bottom: 1px solid %(bord_bas)s;
    border-radius: 4px; padding: 4px 8px; selection-background-color: %(accent)s;
}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus, QPlainTextEdit:focus, QTextEdit:focus {
    border-bottom: 2px solid %(accent)s;
}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled { background: %(fond)s; color: %(desactive)s; }
QComboBox { padding-right: 24px; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox::down-arrow { image: url(%(fleche)s); width: 12px; height: 12px; }
QComboBox QAbstractItemView {
    background: %(surface)s; border: 1px solid %(bord)s; border-radius: 6px; padding: 4px; outline: none;
    selection-background-color: %(selection)s; selection-color: %(texte)s;
}
QSpinBox::up-button, QDoubleSpinBox::up-button { border: none; width: 18px; subcontrol-position: top right; }
QSpinBox::down-button, QDoubleSpinBox::down-button { border: none; width: 18px; subcontrol-position: bottom right; }
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow { image: url(%(haut)s); width: 10px; height: 10px; }
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow { image: url(%(bas)s); width: 10px; height: 10px; }

/* ---------- cases et boutons radio */
QCheckBox, QRadioButton { spacing: 8px; background: transparent; }
QCheckBox::indicator, QRadioButton::indicator {
    width: 16px; height: 16px; border: 1px solid %(bord_bas)s; background: %(surface)s;
}
QCheckBox::indicator { border-radius: 4px; }
QRadioButton::indicator { border-radius: 9px; }
QCheckBox::indicator:hover, QRadioButton::indicator:hover { background: %(survol)s; }
QCheckBox::indicator:checked { background: %(accent)s; border-color: %(accent)s; image: url(%(coche)s); }
QRadioButton::indicator:checked { background: %(accent)s; border-color: %(accent)s; image: url(%(point)s); }
QCheckBox::indicator:disabled, QRadioButton::indicator:disabled { border-color: %(bord)s; background: %(fond)s; }
QCheckBox:disabled, QRadioButton:disabled { color: %(desactive)s; }

/* ---------- listes, tableaux, arbres */
QListWidget, QListView, QTableWidget, QTableView, QTreeWidget, QTreeView {
    background: %(surface)s; border: 1px solid %(bord_leger)s; border-radius: 6px; outline: none;
    alternate-background-color: %(alterne)s; gridline-color: %(bord_leger)s;
}
QListView::item, QTreeView::item { padding: 3px; border-radius: 4px; }
QListView::item:hover, QTreeView::item:hover, QTableView::item:hover { background: %(survol)s; }
QListView::item:selected, QTreeView::item:selected, QTableView::item:selected { background: %(selection)s; color: %(texte)s; }
QHeaderView::section {
    background: %(surface)s; border: none; border-bottom: 1px solid %(bord_leger)s; border-right: 1px solid %(bord_leger)s;
    padding: 5px 8px; font-weight: 600; color: %(texte2)s;
}
QTableCornerButton::section { background: %(surface)s; border: none; }

/* ---------- onglets de dialogue */
QTabWidget::pane { border: 1px solid %(bord_leger)s; border-radius: 6px; background: %(surface)s; top: -1px; }
QTabBar::tab {
    background: %(appui)s; border: 1px solid %(bord_leger)s; border-bottom: none; padding: 7px 14px; margin-right: 3px;
    color: %(texte2)s; border-top-left-radius: 9px; border-top-right-radius: 9px;
}
QTabBar::tab:hover { color: %(texte)s; background: %(appui_fort)s; }
QTabBar::tab:selected { color: %(texte)s; font-weight: 600; background: %(surface)s; border-top: 3px solid %(accent)s; }
QTabBar::close-button { image: url(%(croix)s); subcontrol-position: right; margin: 2px; border-radius: 4px; }
QTabBar::close-button:hover { background: %(appui_fort)s; }

/* ---------- groupes, curseurs, barres */
QGroupBox { border: 1px solid %(bord_leger)s; border-radius: 6px; margin-top: 14px; padding: 10px 8px 8px 8px; background: %(surface)s; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; color: %(texte2)s; font-weight: 600; }
QSlider::groove:horizontal { height: 4px; background: %(glissiere)s; border-radius: 2px; }
QSlider::sub-page:horizontal { background: %(accent)s; border-radius: 2px; }
QSlider::handle:horizontal {
    background: %(surface)s; border: 5px solid %(accent)s; width: 10px; height: 10px; margin: -8px 0; border-radius: 10px;
}
QSlider::sub-page:horizontal:disabled { background: %(glissiere)s; }
QSlider::handle:horizontal:disabled { border-color: %(glissiere)s; }
QProgressBar { border: none; background: %(bord_leger)s; border-radius: 3px; height: 6px; text-align: center; color: transparent; }
QProgressBar::chunk { background: %(accent)s; border-radius: 3px; }
QSplitter::handle { background: %(bord_leger)s; }
QSplitter::handle:vertical { height: 6px; }
QSplitter::handle:hover { background: %(bord)s; }

/* ---------- barres de defilement bien visibles (1.4.75 : « on les voit peu ») */
QScrollBar:vertical { background: rgba(127,127,127,0.24); width: 16px; margin: 1px; border-radius: 7px; border: 1px solid %(bord_leger)s; }
QScrollBar:horizontal { background: rgba(127,127,127,0.24); height: 16px; margin: 1px; border-radius: 7px; border: 1px solid %(bord_leger)s; }
QScrollBar::handle:vertical { background: %(ascenseur)s; border-radius: 6px; min-height: 40px; margin: 2px; }
QScrollBar::handle:horizontal { background: %(ascenseur)s; border-radius: 6px; min-width: 40px; margin: 2px; }
QScrollBar::handle:hover { background: %(accent)s; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

/* ---------- menus */
QMenuBar { background: %(surface)s; border-bottom: 1px solid %(bord_leger)s; }
QMenuBar::item { padding: 6px 10px; background: transparent; border-radius: 4px; }
QMenuBar::item:selected { background: %(appui)s; }
QMenu { background: %(surface)s; border: 1px solid %(bord)s; border-radius: 8px; padding: 4px; }
QMenu::item { padding: 6px 28px 6px 12px; border-radius: 4px; }
QMenu::item:selected { background: %(selection)s; color: %(texte)s; }
QMenu::item:disabled { color: %(desactive)s; }
QMenu::icon { padding-left: 8px; }
QMenu::separator { height: 1px; background: %(bord_leger)s; margin: 4px 8px; }
QStatusBar { background: %(fond)s; color: %(texte2)s; }
""" % c


BULLE = "QToolTip{background:#2b2b2b;color:#ffffff;border:none;padding:6px 8px;border-radius:6px}"


def proteger_bulles():
    """Une feuille de style locale avec une regle QLabel{...} s'appliquait aussi aux bulles d'aide (ce sont des QLabel) :
    blanc sur blanc. On ajoute a chacune la regle des bulles, qui passe apres et l'emporte."""
    from PySide6.QtWidgets import QWidget
    if getattr(QWidget, "_bulles_protegees", False):
        return
    origine = QWidget.setStyleSheet

    def avec_bulles(self, css):
        if css and "QToolTip" not in css:
            css = css + " " + BULLE
        origine(self, css)
    QWidget.setStyleSheet = avec_bulles
    QWidget._bulles_protegees = True
