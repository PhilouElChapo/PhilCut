"""1.4.82 (Philippe, 09/12 19h23 : « Les 4 sont à faire ») : visages plus nets, retouche beauté, silhouette, personnage mis
en valeur. Les modèles réels sont essayés par outils_dev/essai_visages.py ; ici, des sessions factices et des images
dessinées."""
import os
import tempfile
import unittest
from unittest import mock

import commun
commun.application()
import cv2
import numpy as np
from app import moteur, personnages as PE

D = tempfile.mkdtemp()


def visage():
    """Un visage dessiné et ses 68 repères (gabarit iBUG approché)."""
    img = np.full((360, 320, 3), (180, 190, 200), np.uint8)
    cv2.ellipse(img, (160, 180), (90, 120), 0, 0, 360, (150, 170, 215), -1)
    t = np.linspace(0, np.pi, 17)
    pts = [(160 - 88 * np.cos(a), 170 + 110 * np.sin(a)) for a in t]                         # 0-16 contour
    pts += [(95 + 12 * i, 120) for i in range(5)] + [(177 + 12 * i, 120) for i in range(5)]   # 17-26 sourcils
    pts += [(160, 140 + 12 * i) for i in range(4)] + [(140 + 10 * i, 192) for i in range(5)]  # 27-35 nez
    for cx in (120, 200):                                                                     # 36-47 yeux
        pts += [(cx - 18, 145), (cx - 8, 138), (cx + 8, 138), (cx + 18, 145), (cx + 8, 151), (cx - 8, 151)]
    for i in range(12):                                                                       # 48-59 lèvres
        a = 2 * np.pi * i / 12
        pts.append((160 - 34 * np.cos(a), 235 - 14 * np.sin(a)))
    for i in range(8):                                                                        # 60-67 bouche
        a = 2 * np.pi * i / 8
        pts.append((160 - 22 * np.cos(a), 235 - 6 * np.sin(a)))
    pts = np.array(pts, np.float32)
    for a, b in ((36, 42), (42, 48)):
        cv2.fillPoly(img, [pts[a:b].astype(np.int32)], (90, 80, 70))
    cv2.fillPoly(img, [pts[48:60].astype(np.int32)], (110, 90, 170))
    cv2.fillPoly(img, [pts[60:68].astype(np.int32)], (160, 200, 215))          # dents un peu jaunes
    return img, pts


class Beaute(unittest.TestCase):
    def test_reglages(self):
        img, pts = visage()
        rien = PE.beaute(img, pts, {})
        self.assertEqual(np.abs(rien.astype(int) - img).max(), 0)
        dents = PE.beaute(img, pts, {"dents": 1})
        zone = cv2.fillPoly(np.zeros(img.shape[:2], np.uint8), [pts[60:68].astype(np.int32)], 1) > 0
        s0 = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)[..., 1][zone].mean()
        s1 = cv2.cvtColor(dents, cv2.COLOR_BGR2HSV)[..., 1][zone].mean()
        self.assertLess(s1, s0 * 0.75)                                           # moins jaunes
        yeux = PE.beaute(img, pts, {"yeux": 1})
        z = cv2.fillPoly(np.zeros(img.shape[:2], np.uint8), [pts[36:42].astype(np.int32)], 1) > 0
        self.assertGreater(yeux[z].mean(), img[z].mean())
        aff = PE.beaute(img, pts, {"affiner": 1})
        peau = (np.abs(aff.astype(int) - (150, 170, 215)).sum(2) < 40)
        peau0 = (np.abs(img.astype(int) - (150, 170, 215)).sum(2) < 40)
        self.assertLess(peau[200].sum(), peau0[200].sum())                       # le bas du visage s'affine
        mq = PE.beaute(img, pts, {"maquillage": 1})
        self.assertGreater(np.abs(mq.astype(int) - img).mean(), 0.1)

    def test_lisseur(self):
        l = PE.Lisseur(0.5)
        a = np.zeros((68, 2), np.float32)
        l(0, a)
        b = l(0, a + 4)
        self.assertAlmostEqual(float(b.mean()), 2.0)
        c = l(0, a + 200)                                                        # saut : nouveau visage, pas de lissage
        self.assertAlmostEqual(float(c.mean()), 200.0)


class Silhouette(unittest.TestCase):
    def test_affiner_et_jambes(self):
        img = np.full((400, 300, 3), 200, np.uint8)
        m = np.zeros((400, 300), np.uint8)
        cv2.rectangle(m, (120, 60), (180, 340), 255, -1)
        img[m > 0] = (40, 90, 160)
        o = PE.silhouette(img, m, affiner=1, jambes=1)
        ys, xs = np.nonzero(np.abs(o.astype(int) - (40, 90, 160)).sum(2) < 30)
        self.assertLess(xs.max() - xs.min(), 59)
        self.assertGreater(ys.max() - ys.min(), 288)
        self.assertEqual(o.shape, img.shape)
        self.assertEqual(np.abs(PE.silhouette(img, m).astype(int) - img).max(), 0)
        self.assertEqual(np.abs(PE.silhouette(img, np.zeros_like(m), 1, 1).astype(int) - img).max(), 0)


class Restauration(unittest.TestCase):
    def test_recollage(self):
        """GFPGAN remplacé par un faux qui rend le visage tout blanc : seul le visage change, bords fondus."""
        img, _pts = visage()
        p5 = np.array([[120, 145], [200, 145], [160, 175], [135, 235], [185, 235]], np.float32)
        faces = [((70, 60, 180, 240), p5, 0.9)]
        with mock.patch.object(PE, "_restaurer_512", lambda v, params=None: np.full_like(v, 255)):
            out = PE.visages_nets(img, 1.0, faces=faces)
            demi = PE.visages_nets(img, 0.5, faces=faces)
        self.assertGreater(out[175, 160].mean(), 240)
        self.assertEqual(np.abs(out[5:20, 5:20].astype(int) - img[5:20, 5:20]).max(), 0)
        self.assertLess(demi[175, 160].mean(), out[175, 160].mean())

    def test_manque(self):
        with mock.patch.object(PE, "modele", return_value=None):
            self.assertIn("Visages", PE.manque({}))
            with self.assertRaises(RuntimeError):
                PE.visages(np.zeros((10, 10, 3), np.uint8))

    def test_traiter(self):
        im = os.path.join(D, "im")
        os.makedirs(im, exist_ok=True)
        img, pts = visage()
        for k in range(2):
            cv2.imwrite(os.path.join(im, f"{k:05d}.jpg"), img)
        with mock.patch.object(PE, "visages", return_value=[((70, 60, 180, 240), None, 0.9)]), \
                mock.patch.object(PE, "reperes", return_value=pts):
            self.assertEqual(PE.traiter(im, os.path.join(D, "b"), "beaute", {"dents": 1}), 2)
        with mock.patch.object(PE, "masque_personne", return_value=np.zeros(img.shape[:2], np.uint8)):
            self.assertEqual(PE.traiter(im, os.path.join(D, "s"), "silhouette", {"affiner": 1}), 2)


class Catalogue(unittest.TestCase):
    def test_manifeste_et_genre(self):
        import sys
        sys.path.insert(0, os.path.join(commun.RACINE, "outils_dev"))
        import moteurs_creatifs as M
        from app import packs_ia as P
        nom, genre, parts, opts = M.MODELES["visages"]
        self.assertEqual(genre, "visages")
        self.assertIn("visages", P.GENRES)
        self.assertEqual({r for r, _u, _i in parts}, {"detection", "reperes", "restauration"})
        self.assertTrue(all(i["sha256"] and i["taille"] > 1000 for _r, _u, i in parts))


class Editeur(unittest.TestCase):
    def test_dialogues(self):
        from app.config import Parametres
        pa = Parametres()
        pa.update(bienvenue_vue=True, maj_auto=False, synchro=False)
        pa.enregistrer()
        from app.fenetre import Fenetre
        f = Fenetre()
        f.show()
        ed = f.nouveau_projet("16:9")
        v = commun.video_test(D, "a.mp4", duree=3)
        img, _pts = visage()
        photo = os.path.join(D, "photo.png")
        cv2.imwrite(photo, img)
        mv = ed.projet.ajouter_media(v, moteur.sonder(v))
        cv = ed.ajouter_a_la_timeline(mv["id"])
        mp = ed.projet.ajouter_media(photo, moteur.sonder(photo))
        cp = ed.ajouter_a_la_timeline(mp["id"])
        from app.dialogues_plan_ia import DialoguePersonnages, DialogueEffetObjet
        for mode in ("nets", "beaute", "silhouette"):
            d = DialoguePersonnages(ed, cp, mode)
            for t in d.taches:
                t.wait(30000)
            commun.application().processEvents()
            self.assertEqual(d.n, 1)
            self.assertTrue(d.image_seule)
            d.close()
        d = DialoguePersonnages(ed, cv, "beaute")
        for t in d.taches:
            t.wait(30000)
        commun.application().processEvents()
        self.assertGreater(d.n, 10)
        # silhouette sur la photo, appliquée puis remplacée (Annuler revient)
        d = DialoguePersonnages(ed, cp, "silhouette")
        for t in d.taches:
            t.wait(30000)
        commun.application().processEvents()
        with mock.patch.object(PE, "masque_personne", return_value=cv2.inRange(img, (140, 160, 200), (160, 180, 230))):
            d.appliquer()
            for t in d.taches:
                t.wait(60000)
            commun.application().processEvents()
        self.assertTrue(d.resultat and d.resultat.endswith(".png"))
        d.remplacer()
        self.assertNotEqual(ed.projet.clip(cp["id"])["media"], mp["id"])
        d.close()
        o = DialogueEffetObjet(ed, cv, "valeur")
        self.assertEqual(o.effet.currentData(), "valeur")
        o.close()
        libs = [a[0] for a in ed.actions_contexte([cp["id"]])]
        self.assertIn("Beauté…", libs)
        self.assertIn("Silhouette…", libs)
        f.hide()


if __name__ == "__main__":
    unittest.main()
