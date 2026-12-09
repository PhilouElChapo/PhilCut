"""1.4.74 : effet « Projecteur » (faisceau, cône dans la fumée, fixe / balayage / suivi) et « Effacer un objet de ce plan »
(images du passage, suivi par le moteur Labo, remplissage rapide ou soigné, vidéo remontée avec son son)."""
import json
import os
import sys
import tempfile
import textwrap
import unittest
from unittest import mock

import commun
commun.application()
import cv2
import numpy as np
from app import effets as E, effacer_video as EV, generateurs as G, moteur
from app.projet import Projet

FAUX = textwrap.dedent('''
    import sys, os, json, shutil
    a = sys.argv[1:]
    def v(k):
        return a[a.index(k) + 1] if k in a else ""
    import cv2, numpy as np
    noms = sorted(f for f in os.listdir(v("--images")) if f.endswith(".jpg"))
    os.makedirs(v("--sortie"), exist_ok=True)
    if a[0] == "masques":
        x, y, _l = (float(z) for z in v("--clics").split(";")[0].split(","))
        boites = []
        for k, n in enumerate(noms):
            im = cv2.imread(os.path.join(v("--images"), n))
            h, w = im.shape[:2]
            m = np.zeros((h, w), np.uint8)
            cx, cy = int(x * w) + 2 * k, int(y * h)
            m[cy - 10:cy + 10, cx - 10:cx + 10] = 255
            cv2.imwrite(os.path.join(v("--sortie"), n[:-4] + ".png"), m)
            boites.append([cx / w, cy / h, 20 / w, 20 / h])
            print("PHILCUT %.3f suivi" % ((k + 1) / len(noms)), flush=True)
        json.dump(boites, open(os.path.join(v("--sortie"), "boites.json"), "w"))
    else:
        for n in noms:
            shutil.copy(os.path.join(v("--images"), n), os.path.join(v("--sortie"), n))
        print("PHILCUT 1.000 fini", flush=True)
''')


class Projecteur(unittest.TestCase):
    def test_positions(self):
        p = {"source_x": 0.1, "source_y": -0.1, "cible_x": 0.2, "cible_y": 0.5, "cible2_x": 0.8, "cible2_y": 0.5}
        self.assertEqual(E.positions_projecteur(dict(p, mouvement="fixe"), 4)(2.0), (0.1, -0.1, 0.2, 0.5))
        f = E.positions_projecteur(dict(p, mouvement="balayage"), 4)
        self.assertAlmostEqual(f(0)[2], 0.2)
        self.assertAlmostEqual(f(2)[2], 0.5)
        self.assertAlmostEqual(f(4)[2], 0.8)
        f = E.positions_projecteur(dict(p, mouvement="suivi", suivi=[[0, 0.3, 0.4], [2, 0.7, 0.6]]), 4)
        self.assertAlmostEqual(f(1)[2], 0.5)
        self.assertAlmostEqual(f(1)[3], 0.5)
        self.assertEqual(f(9)[2:], (0.7, 0.6))

    def test_image(self):
        L, H = 320, 180
        im = G.projecteur_image(L, H, 30, -10, 200, 130, force=0.8, largeur=0.2, fumee=0.6, assombrir=0.4,
                                bruit=G._bruit_fumee(L, H, 11))
        self.assertEqual(im.shape, (H, L, 4))
        a = im[..., 3].astype(float)
        self.assertGreater(a[130, 200], 150)                       # tache sur la cible
        self.assertGreater(im[130, 200, :3].mean(), 150)           # claire
        self.assertLess(im[170, 10, :3].mean(), 30)                # loin du faisceau : assombri (noir)
        self.assertGreater(a[170, 10], 60)
        milieu = (int((30 + 200) / 2), int((-10 + 130) / 2))
        self.assertGreater(a[milieu[1], milieu[0]], 20)             # cône visible entre les deux
        sans = G.projecteur_image(L, H, 30, -10, 200, 130, fumee=0.0, assombrir=0.0)
        self.assertLess(sans[milieu[1], milieu[0], 3], a[milieu[1], milieu[0]])

    def test_au_catalogue_et_genere(self):
        self.assertIn("projecteur", E.CATALOGUE)
        self.assertIn("projecteur", E.GENERES)
        self.assertEqual(E.defauts("projecteur")["mouvement"], "fixe")

    def test_export(self):
        from app.export import Exportateur
        d = tempfile.mkdtemp()
        v = commun.video_test(d, "a.mp4", 1)
        p = Projet()
        m = p.ajouter_media(v, moteur.sonder(v))
        c = p.ajouter_clip(m["id"], "video", 0, 0, 1)
        c["effets"] = [{"id": "projecteur", "params": {"cible_x": 0.5, "cible_y": 0.5, "assombrir": 0.6}}]
        f = os.path.join(d, "out.mp4")
        Exportateur(p, f, "whatsapp", qualite="allegee", encodeur="libx264", params={}).lancer()
        self.assertTrue(os.path.exists(f))
        cap = cv2.VideoCapture(f)
        cap.set(cv2.CAP_PROP_POS_MSEC, 500)
        ok, img = cap.read()
        cap.release()
        self.assertTrue(ok)
        h, w = img.shape[:2]
        self.assertGreater(img[h // 2, w // 2].mean(), img[h - 5, 5].mean() + 40)

    def test_fenetre_placer(self):
        from app.dialogues_projecteur import DialoguePlacerProjecteur
        img = np.full((180, 320, 3), 90, np.uint8)
        d = DialoguePlacerProjecteur(None, img, dict(E.defauts("projecteur"), mouvement="balayage"))
        self.assertEqual(len(d.toile.poignees()), 3)
        d.toile.p["cible_x"] = 0.3
        self.assertEqual(d.resultat()["cible_x"], 0.3)


class Effacer(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.script = os.path.join(self.d, "faux_labo.py")
        with open(self.script, "w", encoding="utf-8") as f:
            f.write(FAUX)
        self.env = mock.patch.dict(os.environ, {"PHILCUT_LABO_PYTHON": sys.executable, "PHILCUT_LABO_SCRIPT": self.script,
                                                "PHILCUT_LABO_MODELES": "sam2=/x/s.pt"})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.video = commun.video_test(self.d, "plan.mp4", 2)

    def test_chaine_complete(self):
        t = os.path.join(self.d, "travail")
        n, ips = EV.extraire(self.video, 0.5, 1.5, os.path.join(t, "images"))
        self.assertAlmostEqual(n, 30, delta=2)
        self.assertAlmostEqual(ips, 30.0)
        vu = []
        boites = EV.suivre(os.path.join(t, "images"), [(0.5, 0.5, 1), (0.1, 0.1, 0)], 0, os.path.join(t, "masques"),
                           progression=lambda f, x: vu.append(f))
        self.assertEqual(len(boites), n)
        self.assertTrue(vu and vu[-1] <= 1.0)
        ap = EV.apercu(os.path.join(t, "images"), os.path.join(t, "masques"), 3)
        self.assertEqual(ap.shape[2], 3)
        for methode in ("rapide", "soigne"):
            s = os.path.join(self.d, f"sortie_{methode}.mp4")
            EV.effacer(t, methode, s, self.video, 0.5, 1.5, ips)
            f = moteur.sonder(s)
            self.assertAlmostEqual(float(f["duree"]), 1.0, delta=0.15)
            self.assertTrue(f.get("audio"))

    def test_remplissage_rapide_change_la_zone(self):
        im, mk, out = (os.path.join(self.d, x) for x in ("i", "m", "o"))
        os.makedirs(im)
        os.makedirs(mk)
        for k in range(5):
            img = np.full((64, 96, 3), 120, np.uint8)
            img[20:40, 30:50] = (0, 0, 255)
            cv2.imwrite(os.path.join(im, f"{k:05d}.jpg"), img)
            m = np.zeros((64, 96), np.uint8)
            m[18:42, 28:52] = 255
            cv2.imwrite(os.path.join(mk, f"{k:05d}.png"), m)
        EV.remplir_rapide(im, mk, out)
        r = cv2.imread(os.path.join(out, "00002.jpg"))
        self.assertLess(abs(int(r[30, 40, 2]) - 120), 60)          # plus de rouge au milieu

    def test_manque(self):
        self.assertEqual(EV.manque("rapide"), "")
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("PHILCUT_LABO_PYTHON")
            with mock.patch("app.labo_local.sys.platform", "linux"):
                self.assertTrue(EV.manque("soigne"))


class Catalogue(unittest.TestCase):
    def test_modeles_labo(self):
        sys.path.insert(0, os.path.join(commun.RACINE, "outils_dev"))
        import moteur_labo as ML
        from app import labo_local as LL, packs_ia as P
        for cle in ("suivi_sam2_local", "effacer_video_local"):
            self.assertIn(cle, ML.MODELES)
        self.assertEqual(set(LL.MODELES.values()), set(ML.MODELES))
        self.assertTrue(all(g in P.GENRES for g in LL.MODELES))
        self.assertTrue(all(LL.COMMANDES[g] for g in LL.MODELES))
        json.dumps(ML.MODELES)


if __name__ == "__main__":
    unittest.main()
