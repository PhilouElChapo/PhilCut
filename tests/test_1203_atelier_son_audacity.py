"""1.4.103 (Philippe, 11/12 22h34 : Atelier son « un peu comme Audacity » : effets, écho, fonctions de base ; sélection à tout
zoom ; onde en ligne) : effets et nettoyage sur un passage, inverser, copier-coller, silence inséré, garder le passage."""
import os
import tempfile
import unittest

import commun
app = commun.application()
import numpy as np
from app import atelier_son as S, moteur


class Moteur(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.f = commun.musique_test(self.d, "m.mp3", duree=4)
        self.x = S.lire_tableau(self.f)

    def test_tous_les_effets(self):
        for nom in S.EFFETS:
            y = S.appliquer_effet(self.x, nom, 0.7, 1.0, 2.0)
            self.assertEqual(y.shape, self.x.shape, nom)
            self.assertTrue(np.isfinite(y).all(), nom)
            self.assertTrue(np.array_equal(y[: S.TAUX // 2], self.x[: S.TAUX // 2]), f"{nom} : avant le passage, rien ne change")
        y = S.appliquer_effet(self.x, "telephone", 0.5, 1.0, 2.0)
        self.assertGreater(float(np.abs(y[S.TAUX:2 * S.TAUX] - self.x[S.TAUX:2 * S.TAUX]).max()), 0.01, "le passage change")

    def test_traine_de_l_echo(self):
        x = np.zeros((S.TAUX * 3, 2), np.float32)
        x[int(0.1 * S.TAUX):int(0.2 * S.TAUX)] = 0.5
        y = S.appliquer_effet(x, "echo", 0.5, 0.0, 0.5)
        self.assertGreater(float(np.abs(y[int(0.6 * S.TAUX):]).max()), 0.01, "l'écho déborde après le passage")

    def test_rendu_coller_silence_inverser(self):
        r = [{"op": "coller", "a": 0.5, "b": 1.5, "t": 3.0}, {"op": "silence", "t": 1.0, "duree": 0.5},
             {"op": "couper", "a": 2.0, "b": 2.5}, {"op": "inverser", "a": 0.0, "b": 1.0},
             {"op": "effet", "nom": "reverb_salle", "force": 0.5}, {"op": "normaliser", "crete": -1.0}]
        o = S.rendre(self.f, r, os.path.join(self.d, "o.wav"))
        self.assertAlmostEqual(float(moteur.sonder(o)["duree"]), S.duree_apres(r, 4.0), delta=0.05)
        self.assertAlmostEqual(S.duree_apres(r, 4.0), 5.0)
        self.assertAlmostEqual(S.mesurer_crete(o), -1.0, delta=0.3)
        self.assertEqual(len(S.lire_liste(o)["retouches"]), len(r))
        y = S.lire_tableau(o)
        i = int(1.0 * S.TAUX)
        self.assertLess(float(np.abs(y[i + 200:i + int(0.4 * S.TAUX)]).max()), 1e-3, "le silence inséré à 1 s")
        for x in r:
            self.assertTrue(S.libelle(x))


class Fenetre(unittest.TestCase):
    def setUp(self):
        from app.dialogues_atelier_son import DialogueAtelierSon, Hote
        self.d = tempfile.mkdtemp()
        self.f = commun.musique_test(self.d, "m.mp3", duree=4)
        self.dl = DialogueAtelierSon(None, self.f, Hote())

    def tearDown(self):
        self.dl.close()

    def test_passage_tape_et_tout(self):
        dl = self.dl
        dl.s_debut.setValue(1.0)
        dl.s_fin.setValue(2.5)
        dl._sel_tapee()
        self.assertEqual(dl.onde.sel, (1.0, 2.5))
        dl.tout_choisir()
        self.assertAlmostEqual(dl.onde.sel[1], dl.duree, places=2)
        dl.onde.tete = 3.0
        dl._borne_tete(1)
        self.assertAlmostEqual(dl.onde.sel[1], 3.0)
        dl.onde.v0, dl.onde.v1 = 0.0, 0.5                       # zoomé
        dl.onde.sel = (1.0, 3.0)
        dl.voir_passage()
        self.assertLessEqual(dl.onde.v0, 1.0)
        self.assertGreaterEqual(dl.onde.v1, 3.0)

    def test_maj_clic_etend(self):
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtGui import QMouseEvent
        o = self.dl.onde
        o.resize(800, 170)
        o.v0, o.v1 = 0.0, 1.0                                   # zoomé sur la première seconde
        o.sel = (0.2, 0.4)
        o.v0, o.v1 = 2.0, 3.0                                   # on a défilé plus loin
        ev = QMouseEvent(QMouseEvent.MouseButtonPress, QPointF(400, 80), QPointF(400, 80), Qt.LeftButton, Qt.LeftButton,
                         Qt.ShiftModifier)
        o.mousePressEvent(ev)
        self.assertAlmostEqual(o.sel[0], 0.2)
        self.assertAlmostEqual(o.sel[1], 2.5, places=2)

    def test_fonctions_et_effets(self):
        dl = self.dl
        dl.onde.sel = (1.0, 2.0)
        dl._maj_selection()
        dl.copier()
        self.assertTrue(dl.b_coller.isEnabled())
        dl.onde.tete = 3.0
        dl.coller()
        dl.inserer_silence()
        dl._sur_passage("inverser")
        dl.appliquer_effet("echo", 0.6)
        dl.onde.sel = None
        dl.appliquer_effet("declic", 0.5)
        ops = [x["op"] for x in dl.retouches]
        self.assertEqual(ops, ["coller", "silence", "inverser", "effet", "effet"])
        self.assertIn("a", dl.retouches[3])
        self.assertNotIn("a", dl.retouches[4])                     # rien de choisi : tout le son
        dl.onde.sel = (1.0, 2.0)
        dl.garder_seulement()
        self.assertEqual([x for x in dl.retouches if x["op"] == "couper"][-2:],
                         [{"op": "couper", "a": 0.0, "b": 1.0}, {"op": "couper", "a": 2.0, "b": round(dl.duree, 3)}])
        dl.onde.update()
        img = dl.onde.grab()                                        # l'onde se dessine (en ligne, avec les fanions)
        self.assertFalse(img.isNull())


if __name__ == "__main__":
    unittest.main()
