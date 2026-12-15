"""1.4.143 (liste son du 14/12) : son de test, contraste voix / fond, repères nommés, suites d'actions."""
import os, shutil, sys, tempfile, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import numpy as np
from app import atelier_son as S, son_plus as SP


def son(d):
    t = np.arange(48000 * 6) / 48000
    v = np.sin(2 * np.pi * 200 * t) * 0.5 * ((t % 2) < 1.2)
    bruit = np.random.default_rng(0).standard_normal(len(t)) * 0.01
    return S.ecrire_wav(np.stack([v + bruit] * 2, 1), os.path.join(d, "voix.wav"))


class Briques(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1240-")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_sons_de_test(self):
        for g, _l in SP.GENRES:
            y = SP.generer(g, 1.0, 440, -6, graine=1)
            self.assertEqual(len(y), 48000)
            if g != "silence":
                self.assertAlmostEqual(float(np.abs(y).max()), 10 ** (-6 / 20), places=2)
        y = SP.generer("sinus", 1.0, 1000, -6)
        F = np.abs(np.fft.rfft(y))
        self.assertAlmostEqual(np.argmax(F) * 48000 / len(y), 1000, delta=2)
        rose = SP.generer("rose", 2.0, graine=2)
        F = np.abs(np.fft.rfft(rose)) ** 2
        fr = np.fft.rfftfreq(len(rose), 1 / 48000)
        self.assertGreater(F[(fr > 100) & (fr < 200)].mean(), F[(fr > 8000) & (fr < 16000)].mean() * 5)

    def test_contraste(self):
        f = son(self.d)
        r = SP.contraste(f)
        self.assertTrue(r["ok"])
        self.assertGreater(r["ecart"], 25)
        fort = S.ecrire_wav(np.stack([SP.generer("blanc", 4, niveau_db=-3, graine=1)] * 2, 1), os.path.join(self.d, "b.wav"))
        self.assertFalse(SP.contraste(fort)["ok"])

    def test_reperes_et_suites(self):
        f = son(self.d)
        SP.ecrire_reperes(f, [{"t": 2.0, "fin": 3.0, "nom": "Refrain"}, {"t": 0.5, "fin": 0.5, "nom": "Début"}])
        self.assertEqual([r["nom"] for r in SP.lire_reperes(f)], ["Début", "Refrain"])
        lab = SP.exporter_audacity(SP.lire_reperes(f), os.path.join(self.d, "l.txt"))
        self.assertEqual(SP.importer_audacity(lab), SP.lire_reperes(f))
        r = S.ajouter([], "egaliseur", gains=[3, 0, 0, 0, 0])
        r = S.ajouter(r, "couper", a=0.1, b=0.2)
        ch = os.path.join(self.d, "a.json")
        self.assertEqual([x["op"] for x in SP.garder_action("Podcast", r, ch)], ["egaliseur"])
        faits, rates = SP.jouer_lots([f], os.path.join(self.d, "o"), SP.actions(ch)["Podcast"])
        self.assertEqual((len(faits), rates), (1, []))


class Atelier(unittest.TestCase):
    def setUp(self):
        from app.dialogues_atelier_son import DialogueAtelierSon
        self.d = tempfile.mkdtemp(prefix="philcut-t1240-")
        self.f = son(self.d)
        self.dlg = DialogueAtelierSon(None, self.f)
        self.dlg._test_muet = True

    def tearDown(self):
        self.dlg.done(0)
        shutil.rmtree(self.d, ignore_errors=True)

    def test_outils(self):
        dlg = self.dlg
        dlg.c_test.setCurrentIndex(dlg.c_test.findData("bip"))
        f = dlg.creer_son_test()
        self.assertTrue(os.path.exists(f))
        os.remove(f)
        self.assertTrue(dlg.mesurer_contraste()["ok"])
        dlg.onde.tete = 2.5
        dlg.poser_repere("Refrain")
        self.assertEqual(SP.lire_reperes(self.f)[0]["nom"], "Refrain")
        dlg.renommer_repere("Refrain 2")
        self.assertEqual(SP.lire_reperes(self.f)[0]["nom"], "Refrain 2")
        self.assertTrue(os.path.exists(dlg.exporter_reperes(os.path.join(self.d, "r.txt"))))
        dlg.retirer_repere()
        self.assertEqual(SP.lire_reperes(self.f), [])

    def test_suites(self):
        dlg = self.dlg
        ch = os.path.join(self.d, "actions.json")
        SP.fichier_actions = lambda: ch
        self.assertIsNone(dlg.garder_suite("Vide"))
        dlg._changer(S.ajouter(dlg.retouches, "compresseur", seuil=-20, ratio=3))
        dlg.garder_suite("Voix")
        dlg._changer([])
        dlg.appliquer_suite()
        self.assertEqual([x["op"] for x in dlg.retouches], ["compresseur"])
        dlg.suite_lots([self.f], os.path.join(self.d, "lots"))
        t0 = time.time()
        while not hasattr(dlg, "lot_resultat") and time.time() - t0 < 60:
            app.processEvents()
            time.sleep(0.02)
        self.assertEqual(len(dlg.lot_resultat[0]), 1)


if __name__ == "__main__":
    unittest.main()
