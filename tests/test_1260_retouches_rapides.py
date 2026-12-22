"""1.4.180 — retouches rapides (yeux rouges, boutons, dents, fils), fond amélioré et par l'IA, image de Motion design retouchée."""
import os, sys, tempfile, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import cv2
import numpy as np
from app import atelier_image as AI, fond as F, retouche_plus as RP


def visage():
    img = np.full((300, 400, 4), 255, np.uint8)
    img[:, :, :3] = (150, 170, 215)
    for cx in (140, 260):
        cv2.circle(img, (cx, 120), 14, (255, 255, 255, 255), -1)
        cv2.circle(img, (cx, 120), 7, (30, 30, 230, 255), -1)
    cv2.ellipse(img, (200, 230), (50, 10), 0, 0, 360, (60, 50, 200, 255), -1)       # les lèvres
    return img


def ciel_et_fils():
    H, L = 600, 900
    img = np.zeros((H, L, 4), np.uint8)
    img[:, :, 3] = 255
    for y in range(H):
        img[y, :, :3] = (230 - y // 8, 190 - y // 10, 140)
    xs = np.arange(L)
    fil = np.zeros((H, L), np.uint8)
    for y0 in (120, 200):
        pts = np.stack([xs, (y0 + 40 * ((xs - 450) / 450.0) ** 2).astype(int)], 1).astype(np.int32)
        cv2.polylines(img, [pts], False, (40, 40, 40, 255), 2, cv2.LINE_AA)
        cv2.polylines(fil, [pts], False, 255, 1)
    img[400:, :, :3] = np.random.RandomState(1).randint(0, 255, (200, L, 3))        # un feuillage : rien à y prendre
    return img, fil


class Fonctions(unittest.TestCase):
    def test_yeux_rouges(self):
        img = visage()
        out, n = RP.yeux_rouges(img)
        self.assertEqual(n, 2)
        b, g, r = [int(x) for x in out[120, 144, :3]]
        self.assertLess(r, 80)                                             # la pupille n'est plus rouge
        self.assertTrue((out[230, 200] == img[230, 200]).all())            # les lèvres ne sont pas prises pour un œil
        self.assertEqual(RP.yeux_rouges(np.full((50, 50, 4), 200, np.uint8))[1], 0)
        m = np.zeros((300, 400), np.uint8)
        m[100:140, 120:160] = 255                                          # zone peinte : un seul œil
        self.assertEqual(RP.yeux_rouges(img, m)[1], 1)

    def test_boutons_sans_toucher_aux_traits(self):
        img = np.full((300, 400, 4), 255, np.uint8)
        img[:, :, :3] = (150, 170, 215)
        for p in ((80, 80), (200, 150), (300, 220)):
            cv2.circle(img, p, 3, (90, 90, 190, 255), -1)
        cv2.line(img, (50, 40), (150, 45), (60, 60, 80, 255), 3)           # un sourcil
        out, n = RP.imperfections(img)
        self.assertEqual(n, 3)
        self.assertLess(abs(int(out[150, 200, 2]) - 215), 12)              # le bouton a pris la couleur de la peau
        self.assertEqual(tuple(int(x) for x in out[42, 100, :3]), (60, 60, 80))

    def test_dents(self):
        img = np.full((100, 200, 4), 255, np.uint8)
        img[:, :, :3] = (60, 50, 190)
        img[40:60, 50:150, :3] = (150, 215, 230)                           # dents jaunes
        m = np.zeros((100, 200), np.uint8)
        m[30:70, 40:160] = 255
        out = RP.blanchir_dents(img, m)
        b, g, r = [int(x) for x in out[50, 100, :3]]
        self.assertGreater(b, 175)                                         # moins jaune : le bleu remonte
        self.assertLess(np.abs(out[35, 100, :3].astype(int) - img[35, 100, :3]).max(), 4)    # la lèvre ne bouge pas
        self.assertIs(RP.blanchir_dents(img, None), img)

    def test_fils_trouves_pas_le_feuillage(self):
        img, fil = ciel_et_fils()
        m = RP.trouver_fils(img)
        self.assertGreater((m[fil > 0] > 0).mean(), 0.9)                   # les deux fils sont couverts
        self.assertEqual(int((m[400:] > 0).sum()), 0)                      # rien dans le feuillage
        self.assertLess((m[:400] > 0).mean(), 0.06)                        # et le ciel n'est pas pris

    def test_recettes_cloud(self):
        cles = {k for k, _l, _c in AI.RECETTES}
        self.assertTrue({"yeux_rouges", "imperfections", "dents", "fils"} <= cles)


class Fond(unittest.TestCase):
    def test_ameliore(self):
        img = np.full((200, 300, 3), (200, 230, 180), np.uint8)
        cv2.circle(img, (150, 100), 60, (0, 0, 220), -1)
        out, m = F.retirer_fond(np.dstack([img, np.full((200, 300), 255, np.uint8)]), "ameliore")
        self.assertEqual(m, "ameliore")
        self.assertGreater(int(out[100, 150, 3]), 200)                     # le sujet reste
        self.assertLess(int(out[5, 5, 3]), 40)                             # le fond part
        self.assertIn("ameliore", F.METHODES)

    def test_ia_ne_garde_que_la_forme(self):
        img = np.zeros((100, 100, 4), np.uint8)
        img[:, :, :3] = (10, 200, 30)
        img[:, :, 3] = 255
        rep = np.zeros((50, 50, 4), np.uint8)                              # l'IA répond plus petit, et REDESSINE en rouge
        rep[:, :, :3] = (0, 0, 255)
        rep[10:40, 10:40, 3] = 255
        out = F.appliquer_decoupe(img, rep)
        self.assertEqual(out.shape, (100, 100, 4))
        self.assertEqual(tuple(int(x) for x in out[50, 50, :3]), (10, 200, 30))     # pixels d'origine, pas ceux de l'IA
        self.assertEqual((int(out[50, 50, 3]), int(out[5, 5, 3])), (255, 0))

    def test_fenetre_par_ia_demande_le_prix(self):
        from app.dialogues_fond import DialogueFond
        d = tempfile.mkdtemp(prefix="philcut-t1260-")
        img = np.full((120, 160, 4), 255, np.uint8)
        img[:, :, :3] = (200, 230, 180)
        cv2.circle(img, (80, 60), 30, (0, 0, 220, 255), -1)
        dl = DialogueFond(None, AI.ecrire(img, os.path.join(d, "p.png")))
        t0 = time.time()
        while dl.sortie is None and time.time() - t0 < 30:
            app.processEvents()
            time.sleep(0.02)
        rep = img.copy()
        rep[:, :, 3] = 0
        rep[40:80, 60:100, 3] = 255
        with mock.patch.object(AI, "detourer_cloud", return_value=rep) as appel:
            dl._test_ia = False
            dl.par_ia()
            self.assertFalse(appel.called)                                 # refus : rien n'est envoyé
            dl._test_ia = True
            dl.sortie = None
            dl.par_ia()
            t0 = time.time()
            while dl.sortie is None and time.time() - t0 < 30:
                app.processEvents()
                time.sleep(0.02)
            self.assertTrue(appel.called)
        self.assertIsNotNone(dl.sortie)
        self.assertEqual(int(dl._alpha[5, 5]), 0)
        self.assertEqual(int(dl._alpha[60, 80]), 255)


class Atelier(unittest.TestCase):
    def test_boutons_rapides(self):
        from app.dialogues_atelier_image import DialogueAtelierImage
        d = tempfile.mkdtemp(prefix="philcut-t1260-")
        dlg = DialogueAtelierImage(None, AI.ecrire(visage(), os.path.join(d, "v.png")), params={"lieu_synchro": d})
        self.assertEqual(dlg.yeux_rouges(), 2)
        self.assertLess(int(dlg.img[120, 144, 2]), 80)
        self.assertFalse(dlg.blanchir_dents())                             # sans zone peinte : demandé, rien de fait
        self.assertIn("Peignez", dlg.etat.text())
        dlg.close()
        img, fil = ciel_et_fils()
        dlg = DialogueAtelierImage(None, AI.ecrire(img, os.path.join(d, "c.png")), params={"lieu_synchro": d})
        self.assertTrue(dlg.trouver_fils())
        m = dlg.toile.masque_np()
        self.assertGreater((m[fil > 0] > 127).mean(), 0.8)                 # les fils sont la zone rouge, prête à effacer
        dlg.close()


class MotionDesign(unittest.TestCase):
    def test_retoucher_et_retirer_le_fond_d_une_image_de_la_liste(self):
        from app.fenetre import Fenetre
        from app.dialogues_motion_libre import DialogueMotionLibre
        d = tempfile.mkdtemp(prefix="philcut-t1260-")
        img = np.full((200, 300, 3), (200, 230, 180), np.uint8)
        cv2.circle(img, (150, 100), 50, (0, 0, 220), -1)
        ch = os.path.join(d, "tarmac.jpg")
        cv2.imwrite(ch, img)
        f = Fenetre(); f.bienvenue = lambda *a, **k: None
        dl = DialogueMotionLibre(f.nouveau_projet("16:9"))
        self.assertIsNone(dl.retoucher_image(lambda at: None))             # liste vide : dit quoi faire
        self.assertIn("Choisissez", dl.etat.text())
        dl._test_role = "decor"
        dl.ajouter_mon_image(ch)
        retouche = os.path.join(d, "tarmac_retouche.png")
        cv2.imwrite(retouche, img)
        self.assertEqual(dl.retoucher_image(lambda at: at.hote.garder(retouche)), retouche)
        self.assertEqual(dl._mes_images[0]["chemin"], retouche)
        self.assertTrue(dl._mes_images[0].get("decor"))                    # retouché, toujours un décor
        self.assertIsNone(dl.retoucher_image(lambda at: None))             # fermé sans garder : rien ne change
        self.assertEqual(dl._mes_images[0]["chemin"], retouche)
        sans = os.path.join(d, "sans.png")
        cv2.imwrite(sans, np.zeros((10, 10, 4), np.uint8))
        self.assertEqual(dl.retirer_fond_image(lambda fd: setattr(fd, "resultat", sans)), sans)
        self.assertNotIn("decor", dl._mes_images[0])
        dl.close()
        f.close()


if __name__ == "__main__":
    unittest.main()
