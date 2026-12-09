"""1.4.77 (Philippe, 09/12 : « distractions : A » ; « astuce reflet oui, et vidéo ») : distractions repérées par le cloud
puis effacées sur ce poste (fils et câbles en cloud) ; ombre portée et reflet d'un objet repérés sans modèle, en photo et
en vidéo."""
import os
import tempfile
import unittest
from unittest import mock

import commun
commun.application()
import cv2
import numpy as np
from PySide6.QtCore import Qt
from app import atelier_image as AI, effacer_video as EV

H, W = 300, 400
TEX = (np.random.default_rng(0).random((101, 41, 3)) * 120 + 40).astype(np.uint8)


def objet():
    m = np.zeros((H, W), np.uint8)
    cv2.rectangle(m, (180, 80), (220, 180), 255, -1)
    return m


def scene(mur=(200, 170, 140), sol=(150, 160, 165)):
    img = np.zeros((H, W, 4), np.uint8)
    img[..., 3] = 255
    img[:181, :, :3] = mur
    img[181:, :, :3] = sol
    img[80:181, 180:221, :3] = TEX
    return img


def avec_ombre():
    img = scene()
    om = np.zeros((H, W), np.uint8)
    cv2.fillPoly(om, [np.array([[180, 181], [220, 181], [300, 230], [260, 230]], np.int32)], 255)
    img[..., :3][om > 0] = (img[..., :3][om > 0] * 0.5).astype(np.uint8)
    return img, om


def avec_reflet():
    img = scene((220, 200, 170), (120, 90, 60))
    img[181:282, 180:221, :3] = (cv2.flip(TEX, 0) * 0.6 + np.array([120, 90, 60]) * 0.3).astype(np.uint8)
    return img


class Effets(unittest.TestCase):
    def test_ombre(self):
        img, om = avec_ombre()
        o = AI.trouver_effets(img, objet())["ombre"]
        self.assertIsNotNone(o)
        self.assertGreater(((o > 0) & (om > 0)).sum() / (om > 0).sum(), 0.7)
        self.assertLess(((o > 0) & ~(om > 0)).sum(), 0.5 * (om > 0).sum())

    def test_reflet(self):
        r = AI.trouver_effets(avec_reflet(), objet())
        self.assertIsNotNone(r["reflet"])
        self.assertGreater((r["reflet"][181:282, 180:221] > 0).mean(), 0.9)

    def test_rien_a_trouver(self):
        self.assertEqual(AI.trouver_effets(scene(), objet()), {"ombre": None, "reflet": None, "lumiere": None})

    def test_masque_boite_sans_sam(self):
        img = scene()
        with mock.patch.object(AI, "modele_labo", return_value=None):
            m = AI.masque_boite(img, (170, 70, 230, 190))
        self.assertGreater((m[80:181, 180:221] > 0).mean(), 0.5)
        self.assertEqual(int(m[10, 10]), 0)


class Distractions(unittest.TestCase):
    REPONSE = {"elements": [{"nom": "passant", "type": "personne", "box_2d": [266, 450, 600, 550]},
                            {"nom": "câble", "type": "fil", "box_2d": [50, 0, 80, 1000]},
                            {"nom": "bizarre", "type": "truc", "box_2d": [900, 900, 950, 950]},
                            {"nom": "vide", "type": "objet", "box_2d": [10, 10, 10, 10]}]}

    def test_reperage(self):
        with mock.patch("app.ia.demander", return_value=self.REPONSE) as d:
            el = AI.reperer_distractions({}, scene())
        self.assertIn("main subject", d.call_args[0][1])
        self.assertEqual(len(el), 3)
        self.assertEqual(el[0]["boite"], (180.0, 79.8, 220.0, 180.0))
        self.assertEqual(el[2]["type"], "objet")
        mf = AI.masque_fils(scene(), el)
        self.assertEqual(int(mf[20, 200]), 255)
        self.assertEqual(int(mf[150, 200]), 0)

    def test_atelier(self):
        from app.dialogues_atelier_image import DialogueAtelierImage
        d = tempfile.mkdtemp()
        dl = DialogueAtelierImage(None, AI.ecrire(scene(), os.path.join(d, "s.png")), None, {"ia_confirmer_cout": False})
        try:
            with mock.patch("app.ia.demander", return_value=self.REPONSE):
                dl.reperer()
                for t in dl.taches:
                    t.wait(10000)
                commun.application().processEvents()
            self.assertEqual(dl.l_distr.count(), 3)
            self.assertEqual(len(dl.cadres), 3)
            dl.l_distr.item(2).setCheckState(Qt.Unchecked)
            self.assertEqual(len(dl._cochees()), 2)
            with mock.patch.object(AI, "modele_labo", return_value=None), \
                    mock.patch.object(AI, "retoucher_phrase", side_effect=lambda p, img, m, dem, mot: img) as rp:
                dl.effacer_distractions()
                for t in dl.taches:
                    t.wait(20000)
                commun.application().processEvents()
            self.assertIn("power lines", rp.call_args[0][3])
            self.assertTrue(dl.b_annuler.isEnabled())
            self.assertLess(dl.img[130, 200, :3].astype(float).std(), TEX.astype(float).std())   # le passant est parti
            self.assertEqual(dl.l_distr.count(), 0)
        finally:
            dl.close()

    def test_atelier_ombre(self):
        from app.dialogues_atelier_image import DialogueAtelierImage
        d = tempfile.mkdtemp()
        img, om = avec_ombre()
        dl = DialogueAtelierImage(None, AI.ecrire(img, os.path.join(d, "s.png")), None, {})
        try:
            dl.toile.poser_masque(objet())
            dl.chercher_effets()
            self.assertTrue(dl.c_ombre.isVisibleTo(dl) and dl.c_ombre.isChecked())
            self.assertFalse(dl.c_reflet.isVisibleTo(dl))
            m = dl.toile.masque_np()
            self.assertGreater(((m > 127) & (om > 0)).sum() / (om > 0).sum(), 0.7)
            dl.c_ombre.setChecked(False)
            m = dl.toile.masque_np()
            self.assertEqual(((m > 127) & (om > 0)).sum(), 0)
        finally:
            dl.close()


class Video(unittest.TestCase):
    def test_effets_par_image(self):
        d = tempfile.mkdtemp()
        im, mk, out = (os.path.join(d, x) for x in ("i", "m", "o"))
        os.makedirs(im)
        os.makedirs(mk)
        img, om = avec_ombre()
        for k in range(4):
            cv2.imwrite(os.path.join(im, f"{k:05d}.jpg"), img[:, :, :3], [cv2.IMWRITE_JPEG_QUALITY, 98])
            cv2.imwrite(os.path.join(mk, f"{k:05d}.png"), objet() if k != 2 else np.zeros((H, W), np.uint8))
        n = EV.ajouter_effets(im, mk, out)
        self.assertEqual(n, 3)
        m = cv2.imread(os.path.join(out, "00001.png"), cv2.IMREAD_GRAYSCALE)
        self.assertGreater(((m > 127) & (om > 0)).sum() / (om > 0).sum(), 0.7)
        m2 = cv2.imread(os.path.join(out, "00002.png"), cv2.IMREAD_GRAYSCALE)
        self.assertGreater((m2 > 127).sum(), 0)          # image voisine réunie : la zone ne clignote pas


if __name__ == "__main__":
    unittest.main()
