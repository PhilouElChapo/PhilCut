"""1.4.201 (Philippe, 25/12) : fenêtre élargie par les boutons du bas (ascenseur hors de l'écran), molette qui changeait un réglage, et chant
jamais refait : le Python portable de Windows ignore PYTHONPATH."""
import os, stat, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication, QComboBox, QDialog, QDoubleSpinBox, QLabel, QScrollArea, QSlider, QVBoxLayout, QWidget
from app import labo_local as LL, widgets


class Secours(unittest.TestCase):
    @unittest.skipIf(os.name == "nt", "lanceur sh")
    def test_python_portable_qui_ignore_pythonpath(self):
        d = tempfile.mkdtemp()
        exe = os.path.join(d, "python")                                   # -I -S : ni PYTHONPATH, ni dossier du script, ni setuptools
        with open(exe, "w") as f:
            f.write(f'#!/bin/sh\nexec "{sys.executable}" -I -S "$@"\n')
        os.chmod(exe, os.stat(exe).st_mode | stat.S_IEXEC)
        script, sortie = os.path.join(d, "philcut_labo.py"), os.path.join(d, "ok.txt")
        with open(script, "w") as f:
            f.write("import sys, pkg_resources, voisin\nopen(sys.argv[-1], 'w').write(' '.join(sys.argv[1:-1]) + voisin.X + __name__)\n")
        with open(os.path.join(d, "voisin.py"), "w") as f:
            f.write("X = ' voisin '\n")
        with mock.patch.dict(os.environ, {"PHILCUT_LABO_PYTHON": exe, "PHILCUT_LABO_SCRIPT": script, "PHILCUT_LABO_MODELES": ";"}), \
                mock.patch.object(LL, "_sans_pkg", False):
            LL.lancer("voixchant", ["--a", "b c", sortie])
            self.assertTrue(LL._sans_pkg)                                 # retenu : pas de second échec
        with open(sortie) as f:
            self.assertEqual(f.read(), LL.COMMANDES["voixchant"] + " --a b c voisin __main__")


def molette(w):
    e = QWheelEvent(QPointF(5, 5), QPointF(w.mapToGlobal(QPoint(5, 5))), QPoint(0, 0), QPoint(0, -120), Qt.NoButton, Qt.NoModifier,
                    Qt.NoScrollPhase, False)
    QApplication.sendEvent(w, e)


class Molette(unittest.TestCase):
    def test_la_page_defile_le_reglage_reste(self):
        f = widgets._MoletteSurAscenseur(app)
        app.installEventFilter(f)
        try:
            d = QDialog()
            v = QVBoxLayout(d)
            z = QScrollArea()
            z.setWidgetResizable(True)
            v.addWidget(z)
            dedans = QWidget()
            vd = QVBoxLayout(dedans)
            c, n, s = QComboBox(), QDoubleSpinBox(), QSlider(Qt.Horizontal)
            c.addItems(["a", "b", "c"])
            for w in (c, n, s):
                w.setFocusPolicy(Qt.StrongFocus)
                vd.addWidget(w)
            for k in range(60):
                vd.addWidget(QLabel(str(k)))
            z.setWidget(dedans)
            n.setValue(5)
            s.setValue(5)
            d.resize(300, 200)
            d.show()
            c.setFocus()
            app.processEvents()
            app.processEvents()
            self.assertIsNot(d.focusWidget(), c)                          # le clavier est sur la page
            for w in (c, n, n.lineEdit(), s):
                avant = z.verticalScrollBar().value()
                molette(w)
                self.assertGreater(z.verticalScrollBar().value(), avant, w)
            self.assertEqual((c.currentIndex(), n.value(), s.value()), (0, 5, 5))
            hors = QComboBox()                                            # hors d'une page qui défile : comme avant
            self.assertIsNone(f.page(hors))
            d.close()
        finally:
            app.removeEventFilter(f)


class Fenetre(unittest.TestCase):
    def test_les_boutons_du_bas_vont_a_la_ligne(self):
        from app.dialogues_musique_ia import DialogueFabriqueMusique
        d = DialogueFabriqueMusique(None, {})
        d.show()
        app.processEvents()
        for t in ("Poser sous la vidéo", "Poser à la ligne rouge", "Garder sans poser", "Enregistrer sous…", "☆ Garder dans ma bibliothèque",
                  "Chanter avec ma voix…", "Recréer", "Rechanter avec « Archangel Voix Chanteuse › Chaude » (gratuit)"):
            d._action(t, lambda: None)
        d.apercu.show()
        d.apercu.zone_video.hide()                                        # un morceau : pas d'image
        d.info.setText("Musique créée. Écoutez-la, gardez le passage voulu, puis choisissez :")
        for l, h in ((1000, 640), (900, 560)):
            d.resize(l, h)
            app.processEvents()
            app.processEvents()
            self.assertLessEqual(d.width(), l)
            self.assertLessEqual(d.height(), h)
            for k in range(d.actions.count()):                            # tous visibles, aucun hors de la fenêtre
                b = d.actions.itemAt(k).widget()
                r = b.rect().translated(b.mapTo(d, QPoint(0, 0)))
                self.assertTrue(d.rect().contains(r), (b.text(), r, d.rect()))
            z = max(d.findChildren(QScrollArea), key=lambda a: a.width() * a.height())
            self.assertGreater(z.height(), 150)
            b = z.verticalScrollBar()
            self.assertTrue(b.isVisible())
            self.assertTrue(d.rect().contains(b.rect().translated(b.mapTo(d, QPoint(0, 0)))))      # l'ascenseur est dans la fenêtre
        self.assertTrue(d.apercu.zone_passage.isHidden())
        d.close()


if __name__ == "__main__":
    unittest.main()
