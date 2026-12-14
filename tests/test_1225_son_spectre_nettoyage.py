"""1.4.129 (Philippe, 14/12 10h26 : la liste du traitement du son) : limiteur, compresseur multi-bande, attaque et relâchement,
bruit par IA, voix plus claire, réverbération réduite, bourdonnement, fréquence atténuée, bruit d'après un passage, spectre et
spectrogramme avec « Atténuer cette fréquence »."""
import os
import tempfile
import unittest

import commun
app = commun.application()
import numpy as np
from app import atelier_son as S

T = S.TAUX


def amp(z, f, a=1.0):
    seg = z[int(a * T):int(a * T) + T, 0]
    return abs(np.fft.rfft(seg)[f]) / (T / 2)


class Moteur(unittest.TestCase):
    def setUp(self):
        t = np.arange(T * 3) / T
        self.x = np.stack([0.3 * np.sin(2 * np.pi * 440 * t) + 0.2 * np.sin(2 * np.pi * 50 * t)] * 2, 1).astype(np.float32)

    def test_frequence_attenuee(self):
        y = S.appliquer_effet(self.x, "coupe_bande", 0.8, freq=440)
        self.assertLess(amp(y, 440), 0.02)
        self.assertGreater(amp(y, 50), 0.15)                      # le reste n'est pas touché
        y = S.appliquer_effet(self.x, "bourdonnement", 0.8)
        self.assertLess(amp(y, 50), 0.03)
        self.assertGreater(amp(y, 440), 0.25)
        self.assertIn("440 Hz", S.libelle({"op": "effet", "nom": "coupe_bande", "force": 0.8, "freq": 440}))

    def test_limiteur_et_multibande(self):
        fort = np.clip(self.x * 3, -1, 1)
        y = S.appliquer_effet(fort, "limiteur", 0.7)
        self.assertLess(float(np.abs(y[T:2 * T]).max()), 0.6)
        y = S.appliquer_effet(self.x, "multibande", 0.6)
        self.assertEqual(y.shape, self.x.shape)
        self.assertTrue(np.isfinite(y).all())
        ch = S.filtres([{"op": "compresseur", "seuil": -20, "ratio": 4, "attaque": 3, "relache": 400}], 3.0)
        self.assertIn("attack=3.0", ch)
        self.assertIn("release=400", ch)
        self.assertIn("attack=10.0:release=150", S.filtres([{"op": "compresseur", "seuil": -20, "ratio": 4}], 3.0))

    def test_bruit_d_apres_un_passage(self):
        rng = np.random.default_rng(1)
        b = (0.05 * rng.standard_normal(self.x.shape)).astype(np.float32)
        z = self.x + b
        z[:T] = b[:T]                                             # la première seconde : le bruit seul
        y = S.appliquer_effet(z, "bruit_profil", 0.7, profil=(0.1, 0.9))
        self.assertLess(float(np.abs(y[2000:T - 2000]).mean()), 0.25 * float(np.abs(z[2000:T - 2000]).mean()))
        self.assertGreater(amp(y, 440), 0.2)
        self.assertEqual(S.appliquer_effet(z, "bruit_profil", 0.7).shape, z.shape)     # sans passage : le plus calme
        with self.assertRaises(ValueError):
            S.debruiter_profil(z, z[:100], 0.5)

    def test_reverberation_reduite(self):
        x = np.zeros((T * 2, 2), np.float32)
        x[T // 4:T // 4 + 2400] = 0.5 * np.sin(2 * np.pi * 800 * np.arange(2400) / T)[:, None]     # un son bref
        r = S.appliquer_effet(x, "reverb_eglise", 0.8)
        d = S.appliquer_effet(r, "dereverb", 0.8)
        queue = slice(T // 4 + 12000, T // 4 + 60000)
        self.assertLess(float(np.abs(d[queue]).mean()), 0.75 * float(np.abs(r[queue]).mean()))
        direct = slice(T // 4, T // 4 + 2400)
        self.assertGreater(float(np.abs(d[direct]).mean()), 0.6 * float(np.abs(r[direct]).mean()))

    def test_voix(self):
        for nom in ("bruit_ia", "voix_studio", "decalage"):
            y = S.appliquer_effet(self.x, nom, 0.5)
            self.assertEqual(y.shape, self.x.shape)
        self.assertTrue(S.effet_disponible("echo"))


class Spectre(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        t = np.arange(T * 3) / T
        rng = np.random.default_rng(2)
        x = (0.02 * rng.standard_normal(T * 3) + 0.2 * np.sin(2 * np.pi * 3150 * t)).astype(np.float32)
        self.f = S.ecrire_wav(np.stack([x, x], 1), os.path.join(self.d, "siffle.wav"))

    def test_pics_et_image(self):
        fr, db = S.spectre(self.f)
        pics = S.pics_spectre(fr, db)
        self.assertTrue(pics and abs(pics[0][0] - 3150) < 20, pics)
        img = S.spectrogramme(self.f, 400, 200)
        self.assertEqual(img.shape, (200, 400, 3))
        ligne = int(np.argmax(img[:, :, 0].astype(int).sum(1) + img[:, :, 1].astype(int).sum(1)))
        self.assertLess(abs(S.frequence_a(ligne, 200) - 3150), 400)        # le trait du sifflement

    def test_fenetres(self):
        from app.dialogues_atelier_son import DialogueAtelierSon, DialogueSpectre
        dl = DialogueAtelierSon(None, self.f)
        dl._lire = lambda *a, **k: None
        self.assertGreaterEqual(dl.c_nettoyer.findData("coupe_bande"), 0)
        dl.c_nettoyer.setCurrentIndex(dl.c_nettoyer.findData("limiteur"))
        self.assertTrue(dl.freq.isHidden())
        dl.c_nettoyer.setCurrentIndex(dl.c_nettoyer.findData("bruit_profil"))
        dl.onde.sel = None
        n = len(dl.retouches)
        dl.appliquer_effet("bruit_profil", 0.5)
        self.assertEqual(len(dl.retouches), n)                    # il faut d'abord le passage de bruit
        dl.onde.sel = (0.2, 0.9)
        dl.appliquer_effet("bruit_profil", 0.5)
        self.assertEqual(dl.retouches[-1]["profil"], [0.2, 0.9])
        self.assertNotIn("a", dl.retouches[-1])                   # tout le son est nettoyé
        dl.onde.sel = None
        sp = DialogueSpectre(dl, self.f)
        self.assertLess(abs(sp.freq.value() - 3150), 20)
        sp.attenuer.connect(dl.attenuer_frequence)
        sp._attenuer()
        self.assertEqual(dl.retouches[-1]["nom"], "coupe_bande")
        self.assertLess(abs(dl.retouches[-1]["freq"] - 3150), 20)
        y = S.rendre_tableau(self.f, [dl.retouches[-1]])
        self.assertLess(amp(y, 3150), 0.03)
        dl.seuil.setValue(-20), dl.ratio.setValue(4), dl.attaque.setValue(3), dl.relache.setValue(400)
        dl._reglages_changes()
        c = next(r for r in dl.retouches if r["op"] == "compresseur")
        self.assertEqual((c["attaque"], c["relache"]), (3.0, 400.0))


if __name__ == "__main__":
    unittest.main()
