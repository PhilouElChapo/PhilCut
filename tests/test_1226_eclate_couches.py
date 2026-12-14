"""1.4.129 (Philippe, 14/12 : « à partir d'une image il en fait l'éclaté, effet pile d'image », le hamburger ; réponse :
« Couches de la photo ») : le sujet coupé en tranches là où sa couleur change, les tranches écartées, l'image et la vidéo."""
import os
import tempfile
import time
import unittest

import commun
app = commun.application()
import numpy as np
import cv2
from app import atelier_image as AI, eclate_image as E, moteur

BANDES = ((60, 110, (60, 150, 220)), (110, 140, (60, 180, 60)), (140, 200, (40, 60, 110)), (200, 250, (70, 160, 230)))


def burger():
    img = np.full((300, 400, 4), 255, np.uint8)
    img[:, :, :3] = (30, 30, 30)                                   # fond sombre uni
    for a, b, c in BANDES:
        img[a:b, 120:280, :3] = c
    m = np.zeros((300, 400), np.uint8)
    m[60:250, 120:280] = 255
    return img, m


class Brique(unittest.TestCase):
    def test_coupes_la_ou_la_couleur_change(self):
        img, m = burger()
        b = E.coupes(img, m, 4)
        self.assertEqual((b[0], b[-1]), (60, 250))
        for vrai, trouve in zip((110, 140, 200), b[1:-1]):
            self.assertLessEqual(abs(vrai - trouve), 4, b)
        tr = E.tranches(img, m, 4)
        self.assertEqual(len(tr), 4)
        self.assertEqual(tuple(int(v) for v in tr[1][0][5, 5, :3]), (60, 180, 60))
        self.assertEqual(len(E.tranches(np.full((300, 400, 4), 200, np.uint8), m, 5)), 5)      # couleur uniforme : parts égales
        self.assertEqual(len(E.tranches(img, m, 3, "horizontal")), 3)
        self.assertEqual(E.couleur_fond(img, m), (30, 30, 30))

    def test_positions_et_image(self):
        img, m = burger()
        tr = E.tranches(img, m, 4)
        toile, dx, dy = E.toile((400, 300), E.couleur_fond(img, m))
        self.assertEqual(toile.shape[:2], (600, 400))
        repos = [(x + dx, y + dy) for _c, x, y in tr]
        self.assertEqual(E.positions(repos, 0.0, 300), repos)
        p = E.positions(repos, 1.0, 300)
        self.assertAlmostEqual(p[0][1], repos[0][1] - 150)
        self.assertAlmostEqual(p[-1][1], repos[-1][1] + 150)
        assemble = E.image(toile, [c for c, _x, _y in tr], repos)
        self.assertEqual(tuple(int(v) for v in assemble[150 + 80, 200, :3]), (60, 150, 220))
        ecl = E.image(toile, [c for c, _x, _y in tr], p)
        colonne = ecl[:, 200, :3]
        trous = int((np.abs(colonne.astype(int) - 30).sum(1) < 6)[60:540].sum())
        self.assertGreater(trous, 200)                             # du décor visible entre les couches

    @unittest.skipUnless(moteur.ffmpeg(), "sans FFmpeg")
    def test_video(self):
        img, m = burger()
        tr = E.tranches(img, m, 4)
        toile, dx, dy = E.toile((400, 300), E.couleur_fond(img, m))
        repos = [(x + dx, y + dy) for _c, x, y in tr]
        f = E.video(toile, [c for c, _x, _y in tr], repos, E.positions(repos, 0.8, 300),
                    os.path.join(tempfile.mkdtemp(prefix="philcut-t1226-"), "e.mp4"))
        s = moteur.sonder(f)
        self.assertAlmostEqual(float(s["duree"]), 3.5, delta=0.2)


class Fenetre(unittest.TestCase):
    def _attendre(self, cond, s=20):
        t0 = time.time()
        while not cond() and time.time() - t0 < s:
            app.processEvents()
            time.sleep(0.02)
        self.assertTrue(cond())

    def test_decouper_ecarter_video(self):
        from app.dialogues_atelier_image import DialogueAtelierImage
        d = tempfile.mkdtemp(prefix="philcut-t1226-")
        img, m = burger()
        dlg = DialogueAtelierImage(None, AI.ecrire(img, os.path.join(d, "b.png")), params={})
        dlg.toile.poser_masque(m)
        dlg.sp_couches.setValue(4)
        dlg.decouper_couches()
        self._attendre(lambda: len(dlg._couches()) == 4)
        self.assertEqual(dlg.img.shape[:2], (600, 400))
        cs = dlg._couches()
        self.assertLess(cs[0].pos().y(), cs[0].repos[1])           # écart à 60 % : la couche du haut est montée
        dlg.s_ecart.setValue(0)
        self.assertAlmostEqual(cs[0].pos().y(), cs[0].repos[1])
        dlg.s_ecart.setValue(100)
        vus = []
        dlg.hote.garder_video = vus.append
        dlg.video_eclate(os.path.join(d, "e.mp4"))
        self._attendre(lambda: bool(vus))
        self.assertGreater(os.path.getsize(vus[0]), 1000)
        gardes = []
        dlg.hote.garder = gardes.append
        dlg.revenir()                                              # l'image entière revient
        self.assertEqual((dlg.img.shape[:2], len(dlg.calques)), ((300, 400), 0))
        dlg.retablir()
        self.assertEqual(len(dlg._couches()), 4)
        dlg.garder()
        self.assertEqual(AI.lire(gardes[0]).shape[:2], (600, 400))

    def test_sans_objet(self):
        from app.dialogues_atelier_image import DialogueAtelierImage
        d = tempfile.mkdtemp(prefix="philcut-t1226-")
        dlg = DialogueAtelierImage(None, AI.ecrire(burger()[0], os.path.join(d, "b.png")), params={})
        dlg.video_eclate()
        self.assertIn("Découpez", dlg.etat.text())


if __name__ == "__main__":
    unittest.main()
