"""1.4.241 (Philippe, 01/01/2027 : Lyria 4, « moteur et pistes séparées ») : ce que l'on demande à Lyria de retoucher dans un morceau
qu'il a fait. La fenêtre ne fait que le choix ; la Fabrique musique lance la demande et montre l'attente. Chaque demande coûte 0,10 $."""
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFormLayout, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                               QPushButton, QVBoxLayout)

from . import musique_cloud as MC
from .langue import _


def euros(x):
    return f"{x:.2f}".replace(".", ",")


class ChoixRetoucheLyria(QDialog):
    """pistes=False : une retouche (isoler, retirer, ajouter, remplacer un instrument, ou une phrase) ; pistes=True : une piste par
    instrument coché. Après « OK » : self.action, self.instrument, self.par, self.phrase, self.instruments."""

    def __init__(self, parent, pistes=False):
        super().__init__(parent)
        self.pistes = pistes
        self.setWindowTitle(_("Pistes séparées (Lyria)") if pistes else _("Retoucher le morceau (Lyria)"))
        self.setMinimumWidth(460)
        lay = QVBoxLayout(self)
        info = QLabel(_("Lyria refait le morceau en ne gardant qu'un instrument à la fois : une demande par piste, 0,10 $ chacune. "
                        "Les pistes ont la même longueur que le morceau, pour les superposer dans le montage.") if pistes else
                      _("Lyria change un seul instrument à la fois, le reste du morceau est gardé. Chaque retouche coûte 0,10 $ et peut "
                        "être retouchée à son tour."))
        info.setWordWrap(True)
        lay.addWidget(info)
        self.cases = {}
        if pistes:
            grille = QGridLayout()
            for n, (k, nom, _en) in enumerate(MC.INSTRUMENTS):
                c = QCheckBox(nom)
                c.setChecked(k in ("voix", "batterie", "basse"))
                c.toggled.connect(self._maj)
                self.cases[k] = c
                grille.addWidget(c, n // 2, n % 2)
            lay.addLayout(grille)
        else:
            self.form = form = QFormLayout()
            self.c_action = QComboBox()
            for k, nom in MC.ACTIONS:
                self.c_action.addItem(nom, k)
            self.c_action.currentIndexChanged.connect(self._maj)
            form.addRow(_("Retouche"), self.c_action)
            self.c_instrument = QComboBox()
            for k, nom, _en in sorted(MC.INSTRUMENTS, key=lambda x: x[1]):
                self.c_instrument.addItem(nom, k)
            form.addRow(_("Instrument"), self.c_instrument)
            self.e_par = QLineEdit()
            self.e_par.setPlaceholderText(_("par exemple : un violoncelle doux"))
            form.addRow(_("Par"), self.e_par)
            self.e_phrase = QLineEdit()
            self.e_phrase.setPlaceholderText(_("par exemple : un refrain plus énergique"))
            form.addRow(_("Phrase"), self.e_phrase)
            lay.addLayout(form)
        self.manque = QLabel("")
        self.manque.setWordWrap(True)
        lay.addWidget(self.manque)
        bas = QHBoxLayout()
        bas.addStretch(1)
        self.b_ok = QPushButton()
        self.b_ok.setDefault(True)
        self.b_ok.clicked.connect(self._valider)
        b_annuler = QPushButton(_("Annuler"))
        b_annuler.clicked.connect(self.reject)
        bas.addWidget(self.b_ok)
        bas.addWidget(b_annuler)
        lay.addLayout(bas)
        self._maj()

    def choisis(self):
        return [k for k, _n, _e in MC.INSTRUMENTS if self.cases.get(k) and self.cases[k].isChecked()]

    def prix(self):
        return MC.PRIX_4 * (len(self.choisis()) if self.pistes else 1)

    def _maj(self, *_a):
        if self.pistes:
            n = len(self.choisis())
            self.b_ok.setText(_("Faire {n} piste(s) ({p} $)", n=n, p=euros(self.prix())))
            self.b_ok.setEnabled(n > 0)
            self.manque.setText("" if n else _("Cochez au moins un instrument."))
            return
        a = self.c_action.currentData()
        self.c_instrument.setEnabled(a != "phrase")
        for w, vis in ((self.e_par, a == "remplacer"), (self.e_phrase, a == "phrase")):
            w.setVisible(vis)
            self.form.labelForField(w).setVisible(vis)
        self.b_ok.setText(_("Retoucher ({p} $)", p=euros(self.prix())))

    def _valider(self):
        if not self.pistes:
            a = self.c_action.currentData()
            if a == "remplacer" and not self.e_par.text().strip():
                self.manque.setText(_("Ecrivez par quoi remplacer l'instrument."))
                return
            if a == "phrase" and not self.e_phrase.text().strip():
                self.manque.setText(_("Ecrivez la retouche voulue."))
                return
        if not getattr(self, "_test_sans_confirmation", False):
            q = QMessageBox.question(self, self.windowTitle(), _("Envoyer à Lyria (Google, votre clef Gemini) ? Coût : {p} $.",
                                                                  p=euros(self.prix())))
            if q != QMessageBox.Yes:
                return
        self.instruments = self.choisis()
        if not self.pistes:
            self.action, self.instrument = self.c_action.currentData(), self.c_instrument.currentData()
            self.par, self.phrase = self.e_par.text().strip(), self.e_phrase.text().strip()
        self.accept()
