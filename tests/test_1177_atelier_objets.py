"""1.4.69 (Philippe, 08/12 22h34) : Atelier image — zoom, revenir / rétablir toujours visibles, objets avec poignées (taille,
angle, retirer), perspective 3D, détacher en objet, projecteurs avec pipette, placer un élément de la bibliothèque ; style
musical (reprendre un modèle, sans, morceau d'origine) ; transition depuis le menu du plan."""
import os
import tempfile
import unittest
from unittest import mock

import commun
commun.application()
import numpy as np
from PySide6.QtCore import QPointF
from app import atelier_image as AI, musique_ia as MI


def _scene():
    import cv2
    f = np.zeros((240, 400, 4), np.uint8)
    f[:] = (170, 150, 120, 255)
    cv2.rectangle(f, (180, 60), (220, 200), (30, 30, 200, 255), -1)       # « le pilote »
    return f


class TestAtelierObjets(unittest.TestCase):
    def setUp(self):
        from app.dialogues_atelier_image import DialogueAtelierImage
        d = tempfile.mkdtemp()
        self.src = AI.ecrire(_scene(), os.path.join(d, "s.png"))
        self.dl = DialogueAtelierImage(None, self.src, None, {})

    def tearDown(self):
        self.dl.close()

    def test_zoom_et_etapes(self):
        dl = self.dl
        f0 = dl.toile.facteur()
        dl.toile.zoomer(2.0)
        self.assertAlmostEqual(dl.toile.facteur(), f0 * 2, places=3)
        self.assertFalse(dl.toile.ajuste)
        dl.toile.ajuster()
        self.assertTrue(dl.toile.ajuste)
        self.assertFalse(dl.b_annuler.isEnabled())
        img0 = dl.img
        dl._changer(AI.eclairer(dl.img, "gauche", "#ffffff", 0.5, relief=False))
        self.assertTrue(dl.b_annuler.isEnabled())
        dl.revenir()
        self.assertIs(dl.img, img0)
        self.assertTrue(dl.b_refaire.isEnabled(), "« Rétablir » refait ce qui a été défait")
        dl.retablir()
        self.assertIsNot(dl.img, img0)

    def test_detacher_et_poignees(self):
        dl = self.dl
        m = np.zeros((240, 400), np.uint8)
        m[60:201, 180:221] = 255
        dl.toile.poser_masque(m)
        dl.detacher()
        self.assertEqual(len(dl.calques), 1)
        c = dl.calques[0]
        self.assertAlmostEqual(c.pos().x(), 200.5, delta=1)
        self.assertLess(abs(int(dl.img[130, 200, 2]) - 200), 150, "le trou est rempli")
        self.assertGreater(len(dl.poignees), 5, "cadre, 4 coins, rond, croix")
        dl.poignee_saisie("coin", None, QPointF(220, 200))
        dl.poignee_tiree("coin", QPointF(200.5 + 2 * 19.5, 130.5 + 2 * 70))
        self.assertAlmostEqual(c.k, 2.0, delta=0.05, msg="tirer un coin double la taille")
        dl.poignee_saisie("angle", None, QPointF(260, 130.5))
        dl.poignee_tiree("angle", QPointF(200.5, 190.5))
        self.assertAlmostEqual(c.rot % 360, 90, delta=1, msg="tirer le rond tourne l'objet")
        dl._regler_calque(lacet=40)
        q = c.quad()
        g = abs(q[3][1] - q[0][1])
        dr = abs(q[2][1] - q[1][1])
        self.assertGreater(abs(g - dr) + abs(q[0][0] - q[3][0]) + abs(q[1][0] - q[2][0]), 1, "l'inclinaison déforme en perspective")
        compo, masque = dl._poser(dl.img, c)
        self.assertGreater((masque > 127).sum(), 1000)
        dl.poignee_saisie("suppr", None, QPointF(0, 0))
        self.assertEqual(dl.calques, [], "la croix retire l'objet")
        self.assertEqual(dl.poignees, [])

    def test_projecteurs_pipette(self):
        dl = self.dl
        dl.ajouter_projecteur()
        dl.ajouter_projecteur()
        self.assertEqual(len(dl.projecteurs), 2)
        dl.l_proj.setCurrentRow(0)
        dl.pipette(200, 130)
        self.assertEqual(dl.projecteurs[0].couleur.lower(), "#c81e1e", "la pipette prend la couleur de l'image")
        p = dl.projecteurs[1]
        p.source.setPos(10, 10)
        p.cible.setPos(350, 200)
        p.couleur = "#ffffff"
        avant = dl.img.copy()
        dl.l_ou.setCurrentIndex(dl.l_ou.findData("tout"))
        dl.eclairer()
        self.assertGreater(int(dl.img[200, 350, :3].sum()), int(avant[200, 350, :3].sum()), "le point visé est plus clair")
        dl.retirer_projecteur()
        self.assertEqual(len(dl.projecteurs), 1)

    def test_placer_biblio(self):
        dl = self.dl
        dl._entrees = [{"id": "x", "nom": "Directrice", "description": ""}]
        dl.c_elem.clear()
        dl.c_elem.addItem("Directrice", "x")
        m = np.zeros((240, 400), np.uint8)
        m[40:220, 60:120] = 255
        dl.toile.poser_masque(m)
        dl.accord.setChecked(True)
        dl.e_attitude.setText("marche à côté de la personne de gauche")
        dl.params["ia_confirmer_cout"] = False
        out = AI.ecrire(_scene(), os.path.join(tempfile.mkdtemp(), "r.png"))
        with mock.patch("app.remplacer_element.remplacer", return_value=out) as r:
            dl.placer_biblio()
            for t in dl.taches:
                t.wait(5000)
            commun.application().processEvents()
        a = r.call_args[0]
        self.assertEqual(a[6], "place")
        self.assertEqual(a[8], "marche à côté de la personne de gauche")
        self.assertAlmostEqual(a[2][3] - a[2][1], 0.75, places=2)

    def test_consigne_taille(self):
        from app import remplacer_element as R
        c = R.consigne("", {"nom": "Directrice"}, "place", "fiche", "marche")
        self.assertIn("FILLS the outline", c)
        self.assertIn("top of the head", c)
        self.assertIn("marche", c)


class TestStyleMusical(unittest.TestCase):
    def test_sans(self):
        c = MI.consigne(dict(MI.fiche_vide(), sans="batterie"), {})
        self.assertIn("without batterie", c["caption"])

    def test_reprendre_style(self):
        from app.dialogues_musique_ia import DialogueFabriqueMusique
        d = DialogueFabriqueMusique(None, {})
        ch = os.path.join(tempfile.mkdtemp(), "m.wav")
        open(ch, "wb").close()
        e = {"genre": "style_musical", "nom": "Ballade Rock Basse",
             "donnees": {"inspiration": {"resume": "tempo 129", "caption_en": "rock ballad", "chemin": ch}, "instruments": "piano",
                         "sans": "batterie"}}
        with mock.patch("app.dialogues_bibliotheque_creations.choisir_entree", return_value=e) as ce:
            d.reprendre_modele()
        self.assertIn("style_musical", ce.call_args[0][2], "« Reprendre un modèle » propose aussi les styles")
        self.assertEqual(d.inspiration["chemin"], ch, "le morceau d'origine revient : on peut en rester proche")
        self.assertEqual(d.instruments.text(), "piano")
        self.assertEqual(d.sans.text(), "batterie")
        self.assertTrue(d.a_moi.isEnabled())
        d.close()


if __name__ == "__main__":
    unittest.main()
