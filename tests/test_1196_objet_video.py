"""1.4.97 : changer un objet dans un plan vidéo, le reste intact (fal LTX-2.3 ; masque sur ce PC ou chez Modal)."""
import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import numpy as np
import cv2
from app import zone_video as ZV


def video_carre(d, n=30, L=320, H=240):
    ch = os.path.join(d, "carre.mp4")
    ecr = cv2.VideoWriter(ch, cv2.VideoWriter_fourcc(*"mp4v"), 24, (L, H))
    for i in range(n):
        img = np.full((H, L, 3), 110, np.uint8)
        cv2.circle(img, (40, 40), 20, (0, 200, 0), -1)                 # un repère fixe qui ne doit pas changer
        x = 60 + i * 4
        cv2.rectangle(img, (x, 100), (x + 40, 150), (0, 0, 230), -1)   # « la canette » qui bouge
        ecr.write(img)
    ecr.release()
    return ch


class ObjetVideo(unittest.TestCase):
    def test_nombres(self):
        self.assertEqual(ZV.images_ltx(5.0), 121)
        self.assertEqual((ZV.images_ltx(0.1), ZV.images_ltx(60)), (9, 481))
        self.assertEqual(ZV.taille(1920, 1080), (1280, 704))
        self.assertGreater(ZV.prix(1920, 1080, 5, True), ZV.prix(1920, 1080, 5))
        self.assertAlmostEqual(ZV.prix(1920, 1080, 5), round(0.0024075 * 1280 * 704 / 1e6 * 121, 2))

    def test_chaine_complete_fal_simule(self):
        d = tempfile.mkdtemp()
        src = video_carre(d)
        m0 = np.zeros((240, 320), np.uint8)
        m0[100:151, 60:101] = 255
        envoye = {}

        def faux_fal(params, video, masque, phrase, n, *a, **k):
            envoye.update(phrase=phrase, n=n, masque=masque)
            imgs = ZV.lire_images(video)
            blanc = [np.full_like(i, 255) for i in imgs]               # le modèle « repeint tout » : le recollage protège
            return ZV.ecrire_video(blanc, os.path.join(os.path.dirname(video), "f.mp4"))
        sortie = os.path.join(d, "sortie.mp4")
        with mock.patch.object(ZV, "retoucher_fal", faux_fal):
            ZV.changer({}, src, 0.0, 1.0, 320, 240, m0, "a blue Pepsi can", sortie, "local")
        self.assertEqual(envoye["phrase"], "a blue Pepsi can")
        self.assertEqual(envoye["n"], 25)
        masques = ZV.lire_images(envoye["masque"])
        self.assertEqual(len(masques), 25)
        out = ZV.lire_images(sortie)
        self.assertEqual(len(out), 25)
        w, h = ZV.taille(320, 240)
        k = w / 320.0
        repere = out[-1][int(40 * k * h / w / k * k) if False else int(40 * h / 240), int(40 * k)]
        self.assertTrue(repere[1] > 150 and repere[2] < 80, repere)          # le repère vert fixe est resté intact
        x = int((60 + 24 * 4 + 20) * k)
        self.assertTrue((out[-1][int(125 * h / 240), x] > 200).all())       # l'objet, lui, a été refait (blanc)

    def test_suivi_sans_csrt(self):
        """PhilCut est livré avec OpenCV de base (sans CSRT) : le cadre doit quand même suivre l'objet (MIL)."""
        import cv2 as CV
        d = tempfile.mkdtemp()
        imgs = ZV.lire_images(video_carre(d))
        base = {k: getattr(CV, k) for k in ("TrackerCSRT_create",) if hasattr(CV, k)}
        try:
            for k in base:
                delattr(CV, k)
            with mock.patch.object(CV, "legacy", None, create=True):
                ms = ZV.masques_local({}, imgs, (60, 100, 100, 150))
        finally:
            for k, v in base.items():
                setattr(CV, k, v)
        x = 60 + 29 * 4 + 20                                              # centre de l'objet sur la dernière image
        self.assertGreater(ms[-1][125, x], 127)
        self.assertLess(ms[-1][125, 70], 128)                             # là où il était au début : plus rien

    def test_sans_clef_fal(self):
        d = tempfile.mkdtemp()
        v = video_carre(d, 9)
        with self.assertRaises(ZV.ErreurZoneVideo):
            ZV.retoucher_fal({}, v, v, "x", 9)

    def test_fal_corps(self):
        from app import generateurs_video as GV
        d = tempfile.mkdtemp()
        v = video_carre(d, 9)
        vu = {}
        with mock.patch.object(GV, "clef", lambda p, f: "k"), mock.patch.object(GV, "televerser", lambda c, ch: "u://" + os.path.basename(ch)), \
                mock.patch.object(GV, "demande_fal", lambda c, pt, corps, *a, **k: vu.update(pt=pt, c=corps) or {"video": {"url": "u://r"}}), \
                mock.patch.object(GV, "telecharger", lambda u, s: s):
            ZV.retoucher_fal({}, v, v, "pepsi", 9)
        self.assertEqual(vu["pt"], ZV.POINT_FAL)
        self.assertEqual((vu["c"]["num_frames"], vu["c"]["frames_per_second"], vu["c"]["generate_audio"]), (9, 24, False))
        self.assertIn("mask_video_url", vu["c"])

    def test_modal_appelle(self):
        from app import calcul_modal as CM
        d = tempfile.mkdtemp()
        src = video_carre(d, 9)
        m0 = np.zeros((240, 320), np.uint8)
        m0[100:151, 60:101] = 255
        vu = {}

        def faux_sam(params, video, boite, prog=None):
            vu["boite"] = boite
            n = len(ZV.lire_images(video))
            w, h = ZV.taille(320, 240)
            return [np.zeros((h, w), np.uint8) for _ in range(n)]
        with mock.patch.object(CM, "sam2_video", faux_sam), \
                mock.patch.object(ZV, "retoucher_fal", lambda p, v, m, ph, n, *a, **k: v):
            ZV.changer({}, src, 0.0, 0.4, 320, 240, m0, "x", os.path.join(d, "s.mp4"), "modal")
        self.assertEqual(len(vu["boite"]), 4)
        self.assertIsNone(ZV.boite_du_masque(np.zeros((4, 4), np.uint8)))

    def test_fenetre(self):
        from app.fenetre import Fenetre
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        d = tempfile.mkdtemp()
        from app import moteur
        v = video_carre(d)
        mb = ed.projet.ajouter_media(v, moteur.sonder(v))
        c = ed.projet.ajouter_clip(mb["id"], "video", 0.0, 0.0, 1.2)
        ed.rafraichir()
        ed.params["clef_fal"], ed.params["clef_modal"] = "k", "ak-1:as-2"
        dl = ed.changer_objet_video(c["id"])
        self.assertEqual(dl.methode.currentData(), "modal")
        self.assertIn("$", dl.b_go.text())
        self.assertIsNone(dl.lancer())                                # sans objet choisi : on le dit
        dl.zone.choisir_boite((60, 100, 100, 150))
        dl.phrase.setText("une canette de Pepsi")
        dl._test_oui = True
        from app import zone_video as Z
        with mock.patch.object(Z, "changer", lambda *a, **k: a[8]):
            t = dl.lancer()
            t.wait(20000)
            app.processEvents()
        self.assertTrue(dl.resultat)
        dl.close()
        ObjetVideo._garde = dl


if __name__ == "__main__":
    unittest.main()
