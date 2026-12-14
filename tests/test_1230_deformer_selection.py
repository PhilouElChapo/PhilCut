"""1.4.133 (Philippe, 14/12 15h25 : « fluidité, marionnette, point de fuite ; sélections fines (plume, cheveux) ») :
briques deformer_image et selection_image, et les outils de l'Atelier image (onglets « Déformer » et « Sélection »)."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import numpy as np
import cv2
from PySide6.QtCore import QPointF
from app import atelier_image as AI, deformer_image as DF, selection_image as SI


def image():
    img = np.zeros((300, 400, 4), np.uint8)
    img[:, :, 3] = 255
    img[130:170, 180:220, :3] = 255                            # un carré blanc au milieu
    return img


def centre(img):
    ys, xs = np.nonzero(img[:, :, 0] > 128)
    return xs.mean(), ys.mean()


class Briques(unittest.TestCase):
    def test_fluidite(self):
        f = DF.Fluidite(image())
        f.trait("pousser", (200, 150), (240, 150), 60, 1.0)
        self.assertGreater(centre(f.finale())[0], 210)            # le carré a été poussé vers la droite
        f = DF.Fluidite(image())
        for _k in range(8):
            f.trait("gonfler", (200, 150), (200, 150), 60, 1.0)
        self.assertGreater((f.finale()[:, :, 0] > 128).sum(), 2 * 1600)
        f = DF.Fluidite(image())
        for _k in range(8):
            f.trait("pincer", (200, 150), (200, 150), 60, 1.0)
        self.assertLess((f.finale()[:, :, 0] > 128).sum(), 1600)
        big = np.zeros((2800, 2000, 4), np.uint8)
        f = DF.Fluidite(big)
        self.assertLess(max(f.petite.shape[:2]), 1401)            # aperçu sur une copie réduite
        f.trait("tourner", (900, 900), (900, 900), 300, 1.0)
        self.assertEqual(f.finale().shape, big.shape)

    def test_marionnette(self):
        dep = [(20, 20), (380, 20), (20, 280), (380, 280), (200, 150)]
        arr = dep[:4] + [(200, 210)]
        r = DF.marionnette(image(), dep, arr)
        self.assertAlmostEqual(centre(r)[1], 210, delta=6)        # le carré suit l'épingle
        self.assertTrue((DF.marionnette(image(), dep, dep) == image()).all())
        out = DF.mls_rigide([(20, 20), (100, 200)], dep, dep)
        self.assertTrue(np.allclose(out, [(20, 20), (100, 200)], atol=1e-6))

    def test_perspective(self):
        self.assertEqual(DF.ordonner([(500, 380), (100, 20), (520, 30), (90, 390)]).tolist(),
                         [[100, 20], [520, 30], [500, 380], [90, 390]])
        img = np.zeros((300, 400, 4), np.uint8)
        img[:, :, 3] = 255
        quad = [(100, 60), (300, 90), (300, 230), (100, 260)]   # un trapèze blanc : un tableau pris de biais
        cv2.fillPoly(img, [np.int32(quad)], (255, 255, 255, 255))
        r = DF.redresser_perspective(img, quad)
        ys, xs = np.nonzero(r[:, :, 0] > 128)
        gauche = ys[xs < xs.min() + 5]
        droite = ys[xs > xs.max() - 5]
        self.assertLess(abs((gauche.max() - gauche.min()) - (droite.max() - droite.min())), 8)   # côtés de même hauteur
        logo = np.full((50, 80, 4), 255, np.uint8)
        logo[:, :, :3] = (0, 0, 255)
        p = DF.poser_dans_plan(np.zeros((300, 400, 4), np.uint8), logo, quad)
        self.assertEqual(tuple(int(v) for v in p[160, 200, :3]), (0, 0, 255))

    def test_selections(self):
        m = SI.masque_plume((400, 300), [(100, 100), (300, 100), (300, 200), (100, 200)], douce=False)
        self.assertEqual(int(m[150, 200]), 255)
        self.assertEqual(int(m[50, 50]), 0)
        self.assertGreater(len(SI.courbe([(0, 0), (10, 0), (10, 10), (0, 10)])), 4)
        img = np.zeros((200, 200, 4), np.uint8)
        img[:, :, 3] = 255
        img[:, 100:, :3] = 255
        grossier = np.zeros((200, 200), np.uint8)
        grossier[:, 90:] = 255                                     # la zone déborde de 10 px sur le noir
        fin = SI.affiner(img, grossier, rayon=12)
        self.assertLess(int(fin[100, 93]), 60)                     # le débord suit l'image
        self.assertEqual(int(fin[100, 150]), 255)
        c = SI.par_couleur(img, 150, 50, 20)
        self.assertEqual((int(c[10, 150]), int(c[10, 50])), (255, 0))
        self.assertEqual(int(SI.luminosite(img, "lumieres")[10, 150]), 255)
        self.assertEqual(int(SI.luminosite(img, "ombres")[10, 150]), 0)


class Fenetre(unittest.TestCase):
    def setUp(self):
        from app.dialogues_atelier_image import DialogueAtelierImage
        d = tempfile.mkdtemp(prefix="philcut-t1230-")
        self.dlg = DialogueAtelierImage(None, AI.ecrire(image(), os.path.join(d, "a.png")), params={})

    def test_fluidite_un_trait_une_etape(self):
        dlg = self.dlg
        dlg.outils["fluidite"].setChecked(True)
        dlg.taille.setValue(30)
        dlg.outil_presse("fluidite", QPointF(200, 150), False)
        for x in range(205, 245, 5):
            dlg.outil_tire("fluidite", QPointF(x, 150))
        dlg.outil_lache("fluidite", QPointF(240, 150))
        self.assertEqual(len(dlg.historique), 1)
        self.assertGreater(centre(dlg.img)[0], 210)
        self.assertEqual(dlg.toile.fond.scale(), 1.0)
        dlg.revenir()
        self.assertAlmostEqual(centre(dlg.img)[0], 199.5, delta=0.5)

    def test_epingles(self):
        dlg = self.dlg
        dlg.outils["epingles"].setChecked(True)
        for x, y in ((20, 20), (380, 20), (20, 280), (380, 280)):
            dlg.outil_presse("epingles", QPointF(x, y), False)
            dlg.outil_lache("epingles", QPointF(x, y))
        dlg.outil_presse("epingles", QPointF(200, 150), False)
        dlg.outil_tire("epingles", QPointF(200, 200))
        dlg.outil_lache("epingles", QPointF(200, 200))
        self.assertEqual(len(dlg.epingles), 5)
        self.assertEqual(len(dlg.historique), 0)                   # rien n'est encore appliqué
        dlg.outils["pinceau"].setChecked(True)                     # quitter l'outil applique
        self.assertEqual((len(dlg.historique), len(dlg.epingles)), (1, 0))
        self.assertAlmostEqual(centre(dlg.img)[1], 200, delta=8)

    def test_plan_et_plume(self):
        dlg = self.dlg
        dlg.redresser_plan()
        self.assertIn("quatre coins", dlg.etat.text())
        for x, y in ((100, 60), (300, 90), (300, 230), (100, 260)):
            dlg.outil_presse("plan", QPointF(x, y), False)
            dlg.outil_lache("plan", QPointF(x, y))
        self.assertEqual(len(dlg.plan), 4)
        dlg.outil_presse("plan", QPointF(300, 230), False)        # un coin déplacé
        dlg.outil_tire("plan", QPointF(310, 240))
        dlg.outil_lache("plan", QPointF(310, 240))
        self.assertEqual(dlg.plan[2], (310, 240))
        dlg.redresser_plan()
        self.assertEqual((len(dlg.historique), len(dlg.plan)), (1, 0))
        for x, y in ((50, 50), (150, 50), (150, 150), (50, 150)):
            dlg.outil_presse("plume", QPointF(x, y), False)
        dlg.outil_presse("plume", QPointF(51, 51), False)          # clic sur le premier point : fermé
        self.assertEqual(dlg.plume, [])
        m = dlg.toile.masque_np()
        self.assertEqual((int(m[100, 100]), int(m[10, 10])), (255, 0))
        dlg.affiner_contour()
        dlg.choisir_luminosite("lumieres")
        self.assertEqual(int(dlg.toile.masque_np()[150, 200]), 255)

    def test_poser_dans_le_plan(self):
        dlg = self.dlg
        logo = np.full((40, 60, 4), 255, np.uint8)
        logo[:, :, :3] = (0, 0, 255)
        dlg._nouveau_calque(logo, "")
        for x, y in ((100, 60), (300, 90), (300, 230), (100, 260)):
            dlg.outil_presse("plan", QPointF(x, y), False)
        dlg.poser_dans_plan()
        self.assertEqual(len(dlg.calques), 0)
        self.assertEqual(tuple(int(v) for v in dlg.img[200, 120, :3]), (0, 0, 255))
        dlg.revenir()
        self.assertEqual(len(dlg.calques), 1)



class Variantes(unittest.TestCase):
    def test_force_du_style(self):
        self.assertIn("subtle touch", AI.consigne_style("cartoon", force=0.2))
        self.assertIn("moderate", AI.consigne_style("cartoon", force=0.6))
        self.assertNotIn("subtle", AI.consigne_style("cartoon", force=1.0))

    def test_poussieres(self):
        rng = np.random.default_rng(4)
        img = np.zeros((400, 600, 4), np.uint8)
        img[:, :, :3] = 120
        img[:, :, 3] = 255
        img[100:200, 100:300, :3] = 200                           # un vrai détail, plus gros
        for _k in range(40):
            y, x = rng.integers(10, 390), rng.integers(10, 590)
            img[y:y + 2, x:x + 2, :3] = 250                        # poussières
        img[300, 50:400, :3] = 20                                  # une rayure fine
        r, n = AI.poussieres(img, 0.6)
        self.assertGreaterEqual(n, 30)
        self.assertLess(abs(int(r[300, 200, 0]) - 120), 15)        # la rayure est bouchée
        self.assertEqual(int(r[150, 200, 0]), 200)                 # le gros détail reste
        self.assertEqual(AI.poussieres(np.full((50, 50, 4), 128, np.uint8), 0.6)[1], 0)

    def test_variantes_proches(self):
        from app.dialogues_atelier_image import DialogueAtelierImage
        import time
        d = tempfile.mkdtemp(prefix="philcut-t1230-")
        dlg = DialogueAtelierImage(None, AI.ecrire(image(), os.path.join(d, "a.png")), params={})
        dlg.variantes_proches()
        self.assertIn("Faites d'abord", dlg.etat.text())
        dlg._confirmer = lambda *a, **k: True
        compte = []

        def appel():
            compte.append(1)
            return np.full((300, 400, 4), 40 * len(compte), np.uint8)
        dlg._derniere_ia = {"appel": appel, "objet": False, "titre": "x"}
        dlg._choisir_vue = lambda imgs: (self.assertEqual(len(imgs), 4), 2)[1]
        dlg.variantes_proches()
        t0 = time.time()
        while int(dlg.img[5, 5, 0]) != 80 and time.time() - t0 < 10:
            app.processEvents()
            time.sleep(0.02)
        self.assertEqual((len(compte), int(dlg.img[5, 5, 0])), (3, 80))


if __name__ == "__main__":
    unittest.main()
