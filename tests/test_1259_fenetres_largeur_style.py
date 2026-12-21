"""1.4.173 (Philippe, 21/12, soir) : une fenêtre qui devient plus large que l'écran après son affichage est ramenée dans
l'écran ; le style « cartoon années 60 » n'est plus envoyé deux fois au moteur local (« manière de » sans « à la » compris) ;
« Proposition de l'IA » : la longueur permise suit celle du texte."""
import os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from PySide6.QtWidgets import QApplication, QDialog, QVBoxLayout, QPushButton, QWidget
from app import ecran, styles_ia as S, assistant_idee as I, assistant_creation as A


class Fenetres(unittest.TestCase):
    def test_largeur_reprise_apres_affichage(self):
        ecran.installer(app)
        dispo = QApplication.primaryScreen().availableGeometry()
        d = QDialog()
        v = QVBoxLayout(d)
        v.addWidget(QPushButton("ok"))
        d.show(); app.processEvents()
        large = QWidget()
        large.setMinimumWidth(dispo.width() + 400)         # un contenu qui apparaît après coup, plus large que l'écran
        v.addWidget(large)
        d.resize(dispo.width() + 400, 300)
        for _ in range(6):
            app.processEvents()
        g = d.frameGeometry()
        self.assertLessEqual(g.width(), dispo.width())
        self.assertGreaterEqual(g.left(), dispo.left())
        d.close()


class Style(unittest.TestCase):
    def test_style_une_seule_fois(self):
        r = S.transposer("Avion jaune type piper manière de Cartoon Américain Années 60", "image")
        self.assertEqual(r["texte"], "Avion jaune type piper")
        self.assertEqual(r["ajout"].count("thick black ink outlines"), 1)
        self.assertEqual(r["ajout"].count("classic 1960s American theatrical cartoon style"), 1)
        self.assertIn("simple shapes", r["ajout"])
        self.assertIn("painted backgrounds", r["ajout"])


class Longueur(unittest.TestCase):
    def test_jetons_suivent_le_texte(self):
        vus = []
        with mock.patch.object(A, "demander", lambda p, c, t, im=(), niveau="claude", max_jetons=3000: (vus.append(max_jetons), {"texte": "x y", "pourquoi": "z"})[1]):
            I.ameliorer_texte({}, "a" * 3000, "la description d'une animation")
            I.ameliorer_texte({}, "court texte", "idee")
        self.assertGreaterEqual(vus[0], 3000)
        self.assertLess(vus[1], 800)


class Etapes(unittest.TestCase):
    def test_liste_des_etapes_prend_la_place(self):
        from app.fenetre import Fenetre
        from app.dialogues_motion_libre import DialogueMotionLibre
        f = Fenetre(); f.bienvenue = lambda *a, **k: None
        d = DialogueMotionLibre(f.nouveau_projet("16:9"))
        d.show(); app.processEvents()
        d.etapes.addItems([f"{k}. 0-1 s : une étape assez longue pour passer à la ligne dans la liste du plan" for k in range(1, 7)])
        d.g_etapes.show()
        for _ in range(5):
            app.processEvents()
        self.assertGreater(d.etapes.height(), 190)          # avant : 170 au plus, avec de la place vide dessous
        d.close(); f.close()


if __name__ == "__main__":
    unittest.main()
