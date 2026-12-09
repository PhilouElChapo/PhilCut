"""1.4.82 (Philippe, 09/12 au soir) : écran dans l'image (une zone du plan où passe une vidéo, suivie), sujet détouré
déplacé sur le nouveau décor, reflets (vitre, lunettes, objet brillant, objectif) et lumière d'un objet lumineux enlevés."""
import os
import subprocess
import tempfile
import unittest
from unittest import mock

import commun
commun.application()
import cv2
import numpy as np
from app import atelier_image as AI, ecran_image as EI, effets as E, export, moteur
from app.projet import Projet

D = tempfile.mkdtemp()


def video_qui_glisse(chemin, n=40, L=320, H=240, ips=20):
    """Un décor texturé qui glisse vers la droite de 2 px par image, un cadre blanc (la « télévision ») dedans."""
    rng = np.random.default_rng(3)
    grand = (rng.random((H, L + 2 * n + 40, 3)) * 255).astype(np.uint8)
    grand = cv2.GaussianBlur(grand, (0, 0), 1.2)
    cv2.rectangle(grand, (120, 80), (200, 150), (255, 255, 255), -1)
    vw = cv2.VideoWriter(chemin, cv2.VideoWriter_fourcc(*"mp4v"), ips, (L, H))
    for i in range(n):
        x0 = 2 * n - 2 * i                     # la fenêtre recule : le décor (et le cadre) avancent de 2 px vers la droite
        vw.write(np.ascontiguousarray(grand[:, x0:x0 + L]))
    vw.release()
    return chemin


class Ecran(unittest.TestCase):
    def test_poser_et_coins(self):
        fond = np.zeros((240, 320, 3), np.uint8)
        media = np.full((90, 160, 3), (0, 0, 255), np.uint8)
        coins = [0.25, 0.25, 0.75, 0.25, 0.75, 0.75, 0.25, 0.75]
        out = EI.poser(fond, media, coins, 320, 240, bords=0)
        self.assertGreater(out[120, 160, 2], 240)                  # rouge au milieu de la zone
        self.assertEqual(out[10, 10].max(), 0)                     # rien hors de la zone
        devant = np.zeros((240, 320), np.uint8)
        devant[100:140, 140:180] = 255
        cal = EI.poser(None, media, coins, 320, 240, bords=0, devant=devant)
        self.assertLess(cal[120, 160, 3], 30)                      # une personne devant : l'écran s'efface là
        self.assertGreater(cal[80, 100, 3], 200)
        p = {"suivi": [[0, *coins], [1, *[c + 0.1 for c in coins]]]}
        self.assertAlmostEqual(EI.coins_a(p, 0.5)[0], 0.30, places=4)
        self.assertEqual(EI.coins_de({"coins": [1, 2]}), EI.COINS_DEFAUT)
        r = EI.recadrer(np.zeros((100, 400, 3), np.uint8), coins, 320, 240)
        self.assertAlmostEqual(r.shape[1] / r.shape[0], 320 / 240, delta=0.05)

    def test_suivre(self):
        v = video_qui_glisse(os.path.join(D, "glisse.mp4"))
        coins = [120 / 320, 80 / 240, 200 / 320, 80 / 240, 200 / 320, 150 / 240, 120 / 320, 150 / 240]
        r = EI.suivre(v, 0.0, 1.9, coins)
        self.assertGreater(len(r), 10)
        dx = (r[-1][1] - r[0][1]) * 320
        t = r[-1][0]
        self.assertAlmostEqual(dx, 2 * 20 * t, delta=6)            # 2 px par image, 20 images/s

    def test_export(self):
        v = commun.video_test(D, "a.mp4", duree=2)
        p = Projet()
        m = p.ajouter_media(v, moteur.sonder(v))
        img = os.path.join(D, "rouge.png")
        cv2.imwrite(img, np.full((180, 320, 3), (0, 0, 255), np.uint8))
        m2 = p.ajouter_media(img, moteur.sonder(img))
        c = p.ajouter_clip(m["id"])
        c["effets"] = [{"id": "ecran", "params": {"media": m2["id"], "devant": False, "coins": [0.3, 0.3, 0.7, 0.3, 0.7, 0.7, 0.3, 0.7]}}]
        png = os.path.join(D, "ecran.png")
        export.image_rendue(p, 1.0, png, largeur=640)
        im = cv2.imread(png)
        h, w = im.shape[:2]
        b, g, r_ = im[h // 2, w // 2]
        self.assertGreater(int(r_), 200)
        self.assertLess(int(g), 60)

    def test_catalogue(self):
        self.assertIn("ecran", E.GENERES)
        self.assertIsNone(E.filtre({"id": "ecran", "params": {}}, {}))


class SujetDeplace(unittest.TestCase):
    def test_superposer(self):
        class Faux:
            filtres = []
            _n = 0

            def _nom(self, x):
                self._n += 1
                return f"{x}{self._n}"
        f = Faux()
        export.Exportateur._poser_sujet(f, "a", "b", "c", {"params": {}})
        self.assertIn("overlay=0:0", f.filtres[-1])
        export.Exportateur._poser_sujet(f, "a", "b", "c", {"params": {"taille": 0.5, "decal_x": 0.2}})
        self.assertIn("scale=iw*0.5000", f.filtres[-2])
        self.assertIn("0.2000*main_w", f.filtres[-1])
        noms = [x[0] for x in E.fiche("detourage")["parametres"]]
        self.assertTrue({"taille", "decal_x", "decal_y"} <= set(noms))
        noms = [x[0] for x in E.fiche("chroma_key")["parametres"]]
        self.assertTrue({"taille", "decal_x", "decal_y"} <= set(noms))

    def test_chroma_deplace_export(self):
        v = os.path.join(D, "vert.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x00ff00:s=320x180:r=25:d=2", "-vf",
                        "drawbox=x=140:y=60:w=40:h=60:color=red:t=fill", "-pix_fmt", "yuv420p", v], check=True)
        bleu = os.path.join(D, "bleu.png")
        cv2.imwrite(bleu, np.full((180, 320, 3), (255, 0, 0), np.uint8))
        p = Projet()
        m = p.ajouter_media(v, moteur.sonder(v))
        m2 = p.ajouter_media(bleu, moteur.sonder(bleu))
        c = p.ajouter_clip(m["id"])
        c["effets"] = [{"id": "chroma_key", "params": {"media": m2["id"], "decal_x": -0.3}}]
        png = os.path.join(D, "chroma.png")
        export.image_rendue(p, 1.0, png, largeur=640)
        im = cv2.imread(png)
        h, w = im.shape[:2]
        self.assertGreater(int(im[h // 2, w // 2][0]), 180)         # au centre : le décor bleu (le sujet est parti)
        self.assertGreater(int(im[h // 2, int(w * 0.2)][2]), 150)   # le sujet rouge, déplacé à gauche


class Reflets(unittest.TestCase):
    def test_consignes(self):
        img = np.full((60, 80, 3), 100, np.uint8)
        vu = {}

        def faux(params, png, consigne, zones=None, delai=240):
            vu["c"], vu["z"] = consigne, zones
            return AI.png(img)
        with mock.patch("app.ia.retoucher_image", faux):
            for k in AI.REFLETS:
                AI.enlever_reflets({}, img, k)
                self.assertIn(AI.REFLETS[k], vu["c"])
                self.assertIsNone(vu["z"])
            m = np.zeros((60, 80), np.uint8)
            m[10:30, 10:30] = 255
            AI.enlever_reflets({}, img, "lunettes", m)
            self.assertIn("red", vu["c"])
            self.assertIsNotNone(vu["z"])
            AI.effacer_cloud({}, img, m, avec_lumiere=True)
            self.assertIn("light source", vu["c"])

    def test_halo(self):
        img = np.full((240, 320, 3), 60, np.uint8)
        cv2.circle(img, (160, 120), 70, (150, 150, 150), -1)                   # la tache de lumière
        cv2.circle(img, (160, 120), 12, (255, 255, 255), -1)                   # la lampe
        m = np.zeros((240, 320), np.uint8)
        cv2.circle(m, (160, 120), 12, 255, -1)
        h = AI.trouver_halo(img, m)
        self.assertIsNotNone(h)
        self.assertGreater(h[120, 200], 0)
        self.assertEqual(h[10, 10], 0)
        noir = np.full((240, 320, 3), 60, np.uint8)
        cv2.circle(noir, (160, 120), 12, (255, 255, 255), -1)
        self.assertIsNone(AI.trouver_halo(noir, m))
        self.assertIn("lumiere", AI.trouver_effets(img, m))


class Interface(unittest.TestCase):
    def test_placer_et_atelier(self):
        from app.dialogues_ecran import DialoguePlacerEcran
        img = np.full((180, 320, 3), 90, np.uint8)
        d = DialoguePlacerEcran(None, img, {}, np.full((50, 80, 3), (0, 0, 255), np.uint8))
        self.assertEqual(d.resultat()["coins"], EI.COINS_DEFAUT)
        d.toile.coins[0] = 0.1
        d.toile.maj()
        self.assertEqual(d.resultat()["coins"][0], 0.1)
        from app.dialogues_atelier_image import DialogueAtelierImage
        src = os.path.join(D, "i.png")
        cv2.imwrite(src, img)
        a = DialogueAtelierImage(None, src, None, {})
        self.assertEqual(a.c_reflets.count(), 4)
        self.assertTrue(a.avec_lumiere.isChecked())
        self.assertIn("Labo", [a.onglets.tabText(i) for i in range(a.onglets.count())])
        a.close()


if __name__ == "__main__":
    unittest.main()
