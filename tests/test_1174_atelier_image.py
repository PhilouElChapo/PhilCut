"""1.4.67 (Philippe, 08/12) : Atelier image (socle commun avec PhilPic) : effacer (sur ce poste ou en cloud), ajouter un
objet transformable sans perte, harmoniser la lumière (sur ce poste ou en cloud, 3 variantes)."""
import os
import tempfile
import unittest
from unittest import mock

import commun
commun.application()
import numpy as np
from app import atelier_image as AI


def _scene():
    import cv2
    f = np.zeros((180, 320, 4), np.uint8)
    f[:] = (180, 140, 90, 255)
    cv2.rectangle(f, (0, 120), (320, 180), (60, 120, 60, 255), -1)
    cv2.circle(f, (160, 90), 15, (0, 0, 255, 255), -1)
    m = np.zeros((180, 320), np.uint8)
    cv2.circle(m, (160, 90), 18, 255, -1)
    return f, m


class TestAtelierImage(unittest.TestCase):
    def test_effacer_local(self):
        f, m = _scene()
        e = AI.effacer_local(f, m)
        self.assertLess(abs(int(e[90, 160, 2]) - 90), 25, "le rouge a disparu, le ciel l'a remplacé")
        self.assertTrue((e[10, 10] == f[10, 10]).all(), "le reste ne bouge pas")

    def test_zone_rouge_et_cloud(self):
        f, m = _scene()
        z = AI.zone_rouge(f, m)
        self.assertEqual(tuple(z[90, 160, :3]), (0, 0, 255))
        rendu = AI.png(np.dstack([np.full((90, 160, 3), 128, np.uint8), np.full((90, 160), 255, np.uint8)]))
        with mock.patch("app.ia.retoucher_image", return_value=rendu) as r:
            e = AI.effacer_cloud({}, f, m, "gemini")
        self.assertEqual(e.shape, f.shape, "remis à la taille d'origine")
        self.assertEqual(len(r.call_args[0]), 4, "image, consigne et zone rouge envoyées")
        with mock.patch("app.ia.generer_image_refs_grok", return_value=rendu) as g:
            AI.effacer_cloud({}, f, m, "grok")
        self.assertEqual(len(g.call_args[0][2]), 2)

    def test_calque_et_harmoniser(self):
        f, _m = _scene()
        cal = np.zeros((40, 30, 4), np.uint8)
        cal[:] = (255, 255, 255, 255)
        compo, masque = AI.poser_calque(f, cal, 100, 120, 1.5, 30)
        self.assertTrue((masque > 0).any())
        self.assertEqual(tuple(compo[120, 100, :3]), (255, 255, 255))
        h = AI.harmoniser_local(f, cal, 100, 120, 1.5, 30)
        self.assertLess(int(h[120, 100, :3].mean()), 250, "le blanc a pris la lumière de la scène")
        rendu = AI.png(f)
        with mock.patch("app.ia.retoucher_image", return_value=rendu):
            vs = AI.harmoniser_cloud({}, compo, masque, "gemini", 3)
        self.assertEqual(len(vs), 3)

    def test_fenetre(self):
        from app.dialogues_atelier_image import DialogueAtelierImage, Hote
        d = tempfile.mkdtemp()
        f, m = _scene()
        src = AI.ecrire(f, os.path.join(d, "s.png"))
        gardes = []
        h = Hote()
        h.garder = gardes.append
        dl = DialogueAtelierImage(None, src, h, {})
        from PySide6.QtGui import QColor, QPainter
        p = QPainter(dl.toile.masque)
        p.setBrush(QColor(255, 255, 255))
        p.drawEllipse(145, 75, 30, 30)
        p.end()
        dl.effacer_local()
        self.assertEqual(len(dl.historique), 1)
        dl.revenir()
        self.assertEqual(len(dl.historique), 0)
        with mock.patch("app.dialogues_atelier_image.AI.lire", return_value=np.full((40, 30, 4), 255, np.uint8)), \
                mock.patch("app.widgets.ouvrir_fichier", return_value=src):
            dl.ajouter()
        self.assertEqual(len(dl.calques), 1)
        dl.harmoniser_local()
        self.assertEqual(len(dl.calques), 0)
        dl.garder()
        self.assertTrue(os.path.exists(gardes[0]))
        self.assertTrue(os.path.exists(src), "l'original reste")


if __name__ == "__main__":
    unittest.main()
