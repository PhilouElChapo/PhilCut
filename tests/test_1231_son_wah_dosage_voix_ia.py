"""1.4.134 (Philippe, 14/12 15h25 : « wah-wah, dosage direct / traité des effets, reconstruction de voix par un vrai modèle
d'IA ») : wah-wah, dosage, voix envoyée à fal.ai (doublure ici) puis rejouée au rendu sans nouvel envoi."""
import os, sys, tempfile, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import numpy as np
from app import atelier_son as S

T = S.TAUX


def amp(z, f, a=0.5):
    seg = z[int(a * T):int(a * T) + T, 0]
    return abs(np.fft.rfft(seg)[f]) / (T / 2)


class Moteur(unittest.TestCase):
    def setUp(self):
        t = np.arange(T * 3) / T
        self.x = np.stack([0.2 * np.sin(2 * np.pi * 1000 * t)] * 2, 1).astype(np.float32)

    def test_wahwah(self):
        y = S.appliquer_effet(self.x, "wahwah", 0.6)
        self.assertEqual(y.shape, self.x.shape)
        env = np.abs(y[:, 0]).reshape(-1, 480).max(1)               # niveau par tranche de 10 ms
        self.assertGreater(float(env.max() / max(1e-6, env[10:-10].min())), 2.0)     # le niveau monte et descend
        self.assertIn("wahwah", [k for k, v in S.EFFETS.items() if v[1] == "effet"])

    def test_dosage(self):
        plein = S.appliquer_effet(self.x, "telephone", 1.0)
        moitie = S.appliquer_effet(self.x, "telephone", 1.0, dosage=0.5)
        self.assertTrue(np.allclose(moitie, 0.5 * (plein + self.x), atol=1e-4))
        self.assertTrue(np.allclose(S.appliquer_effet(self.x, "echo", 0.5, dosage=0.0), self.x, atol=1e-6))
        self.assertIn("dosage 50 %", S.libelle({"op": "effet", "nom": "echo", "force": 0.5, "dosage": 0.5}))

    def test_passage_rendu_par_l_ia(self):
        d = tempfile.mkdtemp(prefix="philcut-t1231-")
        f = S.ecrire_wav(np.full((T, 2), 0.25, np.float32), os.path.join(d, "ia.wav"))
        y = S.appliquer_effet(self.x, "ia_cloud", 1.0, 1.0, 2.0, fichier=f)
        self.assertAlmostEqual(float(y[int(1.5 * T), 0]), 0.25, places=3)
        self.assertTrue(np.allclose(y[:T - 10], self.x[:T - 10]))
        self.assertTrue(np.allclose(S.appliquer_effet(self.x, "ia_cloud", 1.0, fichier="/absent.wav"), self.x))

    def test_prix(self):
        self.assertAlmostEqual(S.prix_voix("voix_studio_ia", 20), 0.0125)
        self.assertAlmostEqual(S.prix_voix("voix_studio_ia", 61), 0.025)
        self.assertAlmostEqual(S.prix_voix("voix_debruit_ia", 30), 0.03)
        self.assertAlmostEqual(S.prix_voix("voix_hd_ia", 100), 0.015)

    def test_voix_cloud(self):
        from app import generateurs_video as GV, registre_ia as REG
        d = tempfile.mkdtemp(prefix="philcut-t1231-")
        src = S.ecrire_wav(self.x, os.path.join(d, "voix.wav"))
        envoye = {}

        def demande(cle, point, corps, *a, **k):
            envoye.update(point=point, corps=corps)
            return {"audio_file" if "deepfilter" in point else "audio": {"url": "https://exemple/x.wav"}}
        with mock.patch.object(GV, "clef", lambda p, n: "cle"), mock.patch.object(GV, "televerser", lambda c, ch: "https://envoi"), \
                mock.patch.object(GV, "demande_fal", demande), \
                mock.patch.object(GV, "telecharger", lambda url, sortie: S.ecrire_wav(self.x * 0.5, sortie)):
            f = S.voix_cloud({}, src, "voix_studio_ia", 1.0, 2.0, os.path.join(d, "ia"))
            self.assertEqual(envoye["point"], REG.modele("voix_studio_ia"))
            self.assertIsNone(envoye["corps"]["target_lufs"])
            self.assertTrue(os.path.exists(f))
            envoye.clear()
            self.assertEqual(S.voix_cloud({}, src, "voix_studio_ia", 1.0, 2.0, os.path.join(d, "ia")), f)
            self.assertEqual(envoye, {})                                # déjà reçu : pas de nouvel envoi
            g = S.voix_cloud({}, src, "voix_debruit_ia", None, None, os.path.join(d, "ia"))
            self.assertEqual(envoye["corps"]["audio_format"], "wav")
            self.assertNotEqual(f, g)


class Fenetre(unittest.TestCase):
    def test_fenetre(self):
        from app.dialogues_atelier_son import DialogueAtelierSon
        d = tempfile.mkdtemp(prefix="philcut-t1231-")
        t = np.arange(T * 3) / T
        src = S.ecrire_wav(np.stack([0.2 * np.sin(2 * np.pi * 440 * t)] * 2, 1).astype(np.float32), os.path.join(d, "s.wav"))
        dl = DialogueAtelierSon(None, src)
        self.assertGreaterEqual(dl.c_effet.findData("wahwah"), 0)
        self.assertIn("tout le son", dl.b_voix_ia.text())
        dl.f_dosage.setValue(40)
        dl.appliquer_effet("echo", 0.5)
        self.assertEqual(dl.retouches[-1]["dosage"], 0.4)
        dl.appliquer_effet("souffle", 0.5)                         # « Nettoyer » : pas de dosage
        self.assertNotIn("dosage", dl.retouches[-1])
        dl.onde.sel = (0.5, 1.5)
        dl._maj_prix_voix()
        self.assertIn("le passage", dl.b_voix_ia.text())
        dl._confirmer_voix = lambda texte: True
        reçu = S.ecrire_wav(np.full((T, 2), 0.1, np.float32), os.path.join(d, "r.wav"))
        with mock.patch.object(S, "voix_cloud", lambda *a, **k: reçu):
            dl.voix_ia()
            t0 = time.time()
            while dl.retouches[-1].get("nom") != "ia_cloud" and time.time() - t0 < 10:
                app.processEvents()
                time.sleep(0.02)
        x = dl.retouches[-1]
        self.assertEqual((x["nom"], x["a"], x["b"], x["fichier"]), ("ia_cloud", 0.5, 1.5, reçu))
        y = S.rendre_tableau(src, [x])
        self.assertAlmostEqual(float(y[int(1.0 * T), 0]), 0.1, places=3)


if __name__ == "__main__":
    unittest.main()
