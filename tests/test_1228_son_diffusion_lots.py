"""1.4.131 (Philippe, 14/12 13h34-13h35 : dé-esseur, porte de bruit, volume de diffusion LUFS, silences, saturations ;
images : traitement par lots, flou d'arrière-plan, visage, nouveau fond)."""
import os, sys, tempfile, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import numpy as np
from app import atelier_image as AI, atelier_son as S, reglages_image as RI

T = S.TAUX


def son(d, nom="s.wav"):
    t = np.arange(T * 6) / T
    x = (0.3 * np.sin(2 * np.pi * 300 * t)).astype(np.float32)
    x[T * 2:T * 4] = 0.0                                           # deux secondes de silence au milieu
    x[T:T + 400] = 1.0                                             # une saturation à 1 s
    return S.ecrire_wav(np.stack([x, x], 1), os.path.join(d, nom))


class Son(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1228-")
        self.f = son(self.d)

    def test_silences_et_saturations(self):
        sil = S.silences(self.f)
        self.assertEqual(len(sil), 1)
        self.assertAlmostEqual(sil[0][0], 2.2, delta=0.06)
        self.assertAlmostEqual(sil[0][1], 3.8, delta=0.06)
        sat = S.saturations(self.f)
        self.assertEqual(len(sat), 1)
        self.assertAlmostEqual(sat[0][0], 1.0, delta=0.01)

    def test_effets_et_diffusion(self):
        x = S.lire_tableau(self.f)
        for nom in ("deesser", "porte"):
            self.assertEqual(S.appliquer_effet(x, nom, 0.5).shape, x.shape)
        calme = (x * 0.003).astype(np.float32)
        self.assertLess(float(np.abs(S.appliquer_effet(calme, "porte", 0.6)[T * 5:]).mean()), 0.5 * float(np.abs(calme[T * 5:]).mean()))
        r = S.normaliser([{"op": "normaliser", "crete": -1.0}], lufs=-14)
        self.assertEqual(len(r), 1)
        self.assertIn("-14 LUFS", S.libelle(r[0]))
        faible = S.ecrire_wav(S.lire_tableau(son(self.d, "f.wav")) * 0.1, os.path.join(self.d, "faible.wav"))
        y = S.rendre_tableau(faible, r)
        self.assertGreater(float(np.abs(y).mean()), 3 * float(np.abs(S.lire_tableau(faible)).mean()))     # nettement remonté
        self.assertLessEqual(float(np.abs(y).max()), 1.0)

    def test_fenetre(self):
        from app.dialogues_atelier_son import DialogueAtelierSon
        dl = DialogueAtelierSon(None, self.f)
        dl.couper_silences()
        self.assertEqual(len([r for r in dl.retouches if r["op"] == "couper"]), 1)
        self.assertIn("1 silence", dl.etat.text())
        dl.trouver_saturations()
        self.assertAlmostEqual(dl.onde.sel[0], 0.95, delta=0.02)
        self.assertEqual(dl.c_nettoyer.currentData(), "saturation")
        dl.normaliser_diffusion(-16)
        self.assertEqual([r.get("lufs") for r in dl.retouches if r["op"] == "normaliser"], [-16.0])
        dl.normaliser()                                            # la crête remplace le volume de diffusion
        self.assertEqual([r.get("lufs") for r in dl.retouches if r["op"] == "normaliser"], [None])


class Lots(unittest.TestCase):
    def test_par_lots(self):
        d = tempfile.mkdtemp(prefix="philcut-t1228-")
        fs = []
        for i in range(3):
            img = np.full((100, 200, 4), 255, np.uint8)
            img[:, :, :3] = 60 + 20 * i
            fs.append(AI.ecrire(img, os.path.join(d, f"i{i}.png")))
        open(os.path.join(d, "casse.png"), "wb").write(b"rien")
        sortie = os.path.join(d, "copies")
        faits, rates = RI.par_lots(fs + [os.path.join(d, "casse.png")], sortie, dict(RI.neutre(), luminosite=50), 100, ".jpg")
        self.assertEqual((len(faits), len(rates)), (3, 1))
        r = AI.lire(faits[0])
        self.assertEqual(r.shape[:2], (50, 100))
        self.assertGreater(int(r[10, 10, 0]), 90)
        faits2, _r = RI.par_lots(fs[:1], sortie, None, None, ".jpg")
        self.assertNotEqual(faits2[0], faits[0])                   # rien n'est écrasé
        self.assertEqual(AI.lire(fs[0])[10, 10, 0], 60)            # l'original n'a pas changé

    def test_fenetre(self):
        from app.dialogues_atelier_image import DialogueAtelierImage
        d = tempfile.mkdtemp(prefix="philcut-t1228-")
        img = np.full((100, 200, 4), 255, np.uint8)
        img[:, :, :3] = 80
        f = AI.ecrire(img, os.path.join(d, "a.png"))
        dlg = DialogueAtelierImage(None, f, params={})
        dlg.s_reglages["luminosite"].setValue(40)
        dlg.c_lot.setCurrentIndex(dlg.c_lot.findData(".webp"))
        dlg.par_lots([f], os.path.join(d, "lot"))
        t0 = time.time()
        while not getattr(dlg, "lot_resultat", None) and time.time() - t0 < 20:
            app.processEvents()
            time.sleep(0.02)
        faits, rates = dlg.lot_resultat
        self.assertTrue(faits[0].endswith(".webp") and not rates)
        self.assertIn("1 image", dlg.etat.text())
        self.assertGreaterEqual(dlg.c_recette.findData("fond_flou"), 0)


if __name__ == "__main__":
    unittest.main()
