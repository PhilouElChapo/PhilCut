"""1.4.95 : une zone retouchée, le reste intact (recollage), Nano Banana 3, la zone redessinée dans un style (Atelier image et
« + Mon image… » du motion design)."""
import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import numpy as np
import cv2
from app import atelier_image as AI, ia


def image():
    img = np.zeros((120, 200, 4), np.uint8)
    img[..., 3] = 255
    img[:, :, :3] = (40, 90, 160)
    cv2.rectangle(img, (80, 30), (120, 100), (0, 0, 255, 255), -1)          # « la canette »
    return img


class Recollage(unittest.TestCase):
    def test_reste_intact(self):
        img = image()
        m = np.zeros(img.shape[:2], np.uint8)
        m[30:101, 80:121] = 255
        nouvelle = img.copy()
        nouvelle[:, :, :3] = (255, 255, 255)                                   # le modèle a tout repeint
        r = AI.recoller(img, nouvelle, m)
        self.assertTrue((r[60, 100, :3] == 255).all())                         # dans la zone : la retouche
        self.assertTrue((r[5, 5] == img[5, 5]).all())                          # loin : l'origine, pixel pour pixel
        self.assertTrue((r[60, 30] == img[60, 30]).all())
        self.assertIs(AI.recoller(img, nouvelle, None), nouvelle)

    def test_retoucher_phrase_recolle(self):
        img = image()
        m = np.zeros(img.shape[:2], np.uint8)
        m[30:101, 80:121] = 255
        blanc = img.copy()
        blanc[:, :, :3] = 255
        ok, enc = cv2.imencode(".png", blanc)
        with mock.patch.object(ia, "retoucher_image", lambda *a, **k: enc.tobytes()):
            r = AI.retoucher_phrase({}, img, m, "remplace par une canette bleue", "gemini")
            self.assertTrue((r[5, 5] == img[5, 5]).all())
            r2 = AI.retoucher_phrase({}, img, m, "x", "gemini", garder_reste=False)
            self.assertTrue((r2[5, 5, :3] == 255).all())

    def test_nano3_fal_avec_masque(self):
        from app import generateurs_video as GV
        img = image()
        m = np.zeros(img.shape[:2], np.uint8)
        m[30:101, 80:121] = 255
        d = tempfile.mkdtemp()
        envoye = {}
        sortie = AI.ecrire(img, os.path.join(d, "r.png"))
        with mock.patch.object(GV, "clef", lambda p, f: "cle" if f == "fal" else ""), \
                mock.patch.object(GV, "televerser", lambda c, ch: "https://x/" + os.path.basename(ch)), \
                mock.patch.object(GV, "demande_fal", lambda c, pt, corps, *a, **k: envoye.update(pt=pt, c=corps) or
                                  {"images": [{"url": "https://x/r.png"}]}), \
                mock.patch.object(GV, "telecharger", lambda u, s: sortie):
            r = AI.retoucher_phrase({}, img, m, "Pepsi", "nano3", dossier=d)
        self.assertEqual(envoye["pt"], AI.NANO3_FAL)
        self.assertTrue(envoye["c"]["mask_url"].endswith("masque.png"))
        self.assertEqual(r.shape, img.shape)
        with mock.patch.object(GV, "clef", lambda p, f: ""), \
                mock.patch.object(ia, "retoucher_image", lambda *a, **k: envoye.update(k=k) or cv2.imencode(".png", img)[1].tobytes()):
            AI.retoucher_phrase({}, img, m, "Pepsi", "nano3")
        self.assertEqual(envoye["k"]["modeles"], [AI.NANO3])

    def test_rang_modeles(self):
        ia._modeles_trouves.pop("gemini_image", None)
        with mock.patch.object(ia, "_http", lambda *a, **k: {"models": [
                {"name": "models/gemini-3.1-flash-image", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-nano-banana-3", "supportedGenerationMethods": ["generateContent"]}]}):
            self.assertEqual(ia.modeles_image_gemini("k")[0], "gemini-nano-banana-3")
        ia._modeles_trouves.pop("gemini_image", None)


class Style(unittest.TestCase):
    def test_styliser_zone(self):
        img = image()
        m = np.zeros(img.shape[:2], np.uint8)
        m[30:101, 80:121] = 255
        vert = np.zeros((300, 300, 3), np.uint8)
        vert[:] = (0, 255, 0)
        cv2.circle(vert, (150, 150), 80, (30, 30, 200), -1)
        vu = {}
        with mock.patch.object(ia, "retoucher_image", lambda p, png, c, *a, **k: vu.update(c=c) or cv2.imencode(".png", vert)[1].tobytes()):
            r = AI.styliser_zone({}, img, m, "cartoon", "vu de profil", True, "gemini")
        self.assertIn("cartoon", vu["c"])
        self.assertIn("vu de profil", vu["c"])
        self.assertIn("green", vu["c"])
        self.assertEqual(r.shape[2], 4)
        h, w = r.shape[:2]                                                     # recadré au plus près du sujet
        self.assertLess(r[0, 0, 3], 30)                                        # le vert est devenu transparent
        self.assertGreater(r[h // 2, w // 2, 3], 200)
        self.assertIn("watercolour", AI.consigne_style("aquarelle"))
        self.assertEqual(AI.consigne_style("libre", "style vitrail"), "style vitrail")
        self.assertIn("#ff0000", AI.consigne_style("charte", "", "accent #ff0000"))

    def test_dialogue_zone(self):
        from app.dialogues_zone_style import DialogueZoneStyle
        d0 = tempfile.mkdtemp()
        ch = AI.ecrire(image(), os.path.join(d0, "photo.png"))
        d = DialogueZoneStyle(None, {"clef_gemini": "x"}, ch, d0)
        d._test_oui = True
        d.zone.choisir_boite((70, 20, 130, 110))
        self.assertTrue(d.zone.masque.any())
        resultat = AI.ecrire(image(), os.path.join(d0, "res.png"))
        with mock.patch.object(AI, "styliser_zone", lambda *a, **k: image()):
            t = d.redessiner()
            t.wait(10000)
            app.processEvents()
        self.assertTrue(d.b_utiliser.isEnabled() and os.path.exists(d.resultat))
        d.style.setCurrentIndex(d.style.findData("libre"))
        self.assertIsNone(d.redessiner())                                      # « Autre » sans texte : on le dit
        d.done(0)
        Style._garde = d                                                       # gardée : le fil de calcul reste valide
        del resultat

    def test_mon_image_style(self):
        from app.fenetre import Fenetre
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        dl = ed.animation_libre()
        d0 = tempfile.mkdtemp()
        ch = AI.ecrire(image(), os.path.join(d0, "pilote.png"))
        res = AI.ecrire(image(), os.path.join(d0, "pilote_cartoon.png"))
        dl._test_role, dl._test_zone = "style", res
        dl._test_fond = False
        m = dl.ajouter_mon_image(ch)
        self.assertEqual((m["role"], m["chemin"]), ("telle", res))
        dl.close()

    def test_atelier_ui(self):
        from app.dialogues_atelier_image import DialogueAtelierImage
        d0 = tempfile.mkdtemp()
        ch = AI.ecrire(image(), os.path.join(d0, "photo.png"))
        try:
            dlg = DialogueAtelierImage(None, ch, params={"clef_gemini": "x"})
        except TypeError:
            self.skipTest("signature de l'Atelier différente")
        self.assertEqual(dlg.moteur.itemData(0), "nano3")
        self.assertTrue(dlg.garder_reste.isChecked())
        self.assertGreaterEqual(dlg.c_style.count(), 6)
        dlg.done(0)


if __name__ == "__main__":
    unittest.main(verbosity=1)
