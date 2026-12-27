"""1.4.217 (Philippe, 27/12 : « jouer en direct comme une table de mixage ») : couches de la voix, écoute en direct, passage refait."""
import os, sys, tempfile, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import numpy as np
from app import atelier_son as S, labo_local as LL, table_voix as TV

T = TV.TAUX


def chant(s=4.0, f0=330):
    t = np.arange(int(s * T)) / T
    y = sum(np.sin(2 * np.pi * f0 * k * t) / k for k in range(1, 20)) * (0.55 + 0.45 * np.sin(2 * np.pi * 0.7 * t)) * 0.18
    return np.stack([y, y], axis=1).astype(np.float32)


def musique(s=4.0):
    t = np.arange(int(s * T)) / T
    return np.stack([0.15 * np.sin(2 * np.pi * 110 * t), 0.15 * np.sin(2 * np.pi * 165 * t)], axis=1).astype(np.float32)


def niveau(y, a, b):
    P = np.abs(np.fft.rfft(y.mean(axis=1))) ** 2
    F = np.fft.rfftfreq(len(y), 1 / T)
    return 10 * np.log10(P[(F > a) & (F < b)].sum() + 1e-12)


class Melange(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.v, cls.m = chant(), musique()
        cls.t = TV.Table(cls.v, cls.m)

    def test_original_exact(self):
        y = self.t.mixer(0, self.t.n, TV.borner(TV.ORIGINAL))
        self.assertLess(float(np.abs(y - (self.v + self.m)).max()), 0.002)

    def test_par_petits_bouts_comme_d_un_coup(self):
        r = TV.borner(dict(TV.DEPART, vibrato=40, souffle=30))
        entier = self.t.mixer(20000, 9000, r)
        bouts = np.concatenate([self.t.mixer(20000 + i, 1000, r) for i in range(0, 9000, 1000)])
        self.assertLess(float(np.abs(entier - bouts).max()), 1e-4)

    def test_chaque_curseur_agit(self):
        base = self.t.mixer(0, self.t.n, TV.borner(TV.ORIGINAL), musique=False)
        for cle, val, bande, sens in (("corps", 8, (200, 500), 1), ("mediums", -8, (1000, 3000), -1), ("aigu", -8, (5500, 6500), -1), ("voix", 6, (200, 6000), 1)):
            y = self.t.mixer(0, self.t.n, TV.borner(dict(TV.ORIGINAL, **{cle: val})), musique=False)
            self.assertGreater(sens * (niveau(y, *bande) - niveau(base, *bande)), 4, cle)
        for cle in ("souffle", "vibrato", "echo", "durete"):
            y = self.t.mixer(0, self.t.n, TV.borner(dict(TV.ORIGINAL, **{cle: 60})), musique=False)
            self.assertGreater(float(np.abs(y - base).max()), 0.005, cle)
        y = self.t.mixer(0, self.t.n, TV.borner(dict(TV.ORIGINAL, corps=9)))
        self.assertAlmostEqual(niveau(y, 100, 120), niveau(self.m, 100, 120), delta=0.5)          # la musique n'est pas touchée

    def test_jamais_au_plafond(self):
        y = self.t.rendre(TV.borner(dict(TV.ORIGINAL, voix=12, musique=12)))
        self.assertLessEqual(float(np.abs(y).max()), 0.971)
        self.assertEqual(len(y), self.t.n)

    def test_variante(self):
        r = TV.avec_variante(TV.borner(TV.ORIGINAL), {"chaleur": 12, "souffle": 30, "hauteur": 5})
        self.assertEqual((r["corps"], r["souffle"], r["vibrato"]), (3.0, 36.0, 0.0))

    def test_assez_rapide_pour_le_direct(self):
        r = TV.borner(dict(TV.DEPART, vibrato=30, souffle=30))
        t0 = time.perf_counter()
        for i in range(40):
            self.t.mixer(i * 2048, 2048, r)
        self.assertLess(time.perf_counter() - t0, 40 * 2048 / T / 2)                             # deux fois plus vite que le son


class Fenetre(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut_1290_")
        p = mock.patch.object(LL, "dossier_sorties", lambda: self.d)
        p.start()
        self.addCleanup(p.stop)
        self.sortie = os.path.join(self.d, "Titre essai ma voix 1.wav")
        S.ecrire_wav(chant() + musique(), self.sortie, T)
        self.p = LL.pistes_de(self.sortie)
        os.makedirs(os.path.dirname(self.p["voix"]))
        for f, y in ((self.p["voix"], chant()), (self.p["musique"], musique()), (os.path.join(os.path.dirname(self.p["voix"]), "origine.flac"), chant(f0=300))):
            TV._ecrire_flac(y, f)
        S.ecrire_wav(chant(), os.path.join(os.path.dirname(self.p["voix"]), "reference.wav"), T)
        TV.ecrire_recette(self.sortie, ressemblance=0.7, demi_tons=0)

    def fenetre(self, **k):
        from app.dialogues_table_voix import DialogueTable
        d = DialogueTable(None, {}, self.sortie, **k)
        d.show()
        self.attendre(d)
        return d

    def attendre(self, d):
        t0 = time.monotonic()
        while (d.table is None or any(t.isRunning() for t in d.taches) or not d.b_lire.isEnabled()) and time.monotonic() - t0 < 60:
            app.processEvents()
            time.sleep(0.01)

    def test_curseurs_en_direct(self):
        from app.dialogues_table_voix import Lecture
        d = self.fenetre(ecarts={"chaleur": 20}, nom_variante="Chaude")
        self.assertLessEqual(d.minimumSizeHint().width(), 1000)
        self.assertLessEqual(d.height(), 720)
        e = Lecture(d.table, d.reglages)
        a = np.frombuffer(e.readData(4 * 4096), "<i2")
        self.assertEqual(a.size, 2 * 4096)
        self.assertEqual(e.pos, 4096)
        d.curseurs["voix"].setValue(-12)
        self.assertEqual(d.reglages()["voix"], -12)
        d.b_original.setChecked(True)
        self.assertEqual(d.reglages()["corps"], 0)
        d.curseurs["aigu"].setValue(-7)                                                          # un geste ramène à sa version
        self.assertFalse(d.b_original.isChecked())
        c = d.reglages()["corps"]
        d.c_variante.setChecked(True)
        self.assertEqual(d.reglages()["corps"], c + 5)
        d.grab().save("/tmp/philcut_table.png") if os.environ.get("VOIR") else None
        d.done(0)
        self.assertEqual(TV.lire_recette(self.sortie)["table"]["aigu"], -7)                        # retrouvé la fois suivante

    def test_passage_refait_et_ancienne_prise(self):
        avant = S.lire_tableau(self.p["voix"], T)

        def faux(src, ref, sortie, ress, demi, pas, **k):
            y = S.lire_tableau(src, T)
            S.ecrire_wav(np.full_like(y, 0.25), sortie, T)
        TV.refaire_passage(self.sortie, 1.0, 2.0, convertir=faux)
        y = S.lire_tableau(self.p["voix"], T)
        self.assertEqual(len(y), len(avant))
        self.assertAlmostEqual(float(y[int(1.5 * T), 0]), 0.25, delta=0.001)
        self.assertLess(float(np.abs(y[:int(0.99 * T)] - avant[:int(0.99 * T)]).max()), 0.001)
        self.assertLess(float(np.abs(y[int(2.01 * T):] - avant[int(2.01 * T):]).max()), 0.001)
        self.assertTrue(TV.revenir(self.sortie))
        self.assertLess(float(np.abs(S.lire_tableau(self.p["voix"], T) - avant).max()), 0.001)

    def test_restaurer_dose_sans_remplacer(self):
        from app import packs_ia as P, renaissance as R
        vrai = R.restaurer_fichier
        d = self.fenetre()
        self.assertTrue(d.curseurs["restaurer"].isHidden())
        avant = d.table.mixer(0, d.table.n, TV.borner(TV.ORIGINAL), musique=False)
        with mock.patch.object(R, "manquant", lambda p=None: None), mock.patch.object(P, "modeles", lambda: {}), \
                mock.patch.object(R, "restaurer_fichier", lambda e, s, p, a, x: vrai(e, s, p, a, lambda X: X)):          # modèle neutre : il rend ce qu'il reçoit
            d.restaurer()
            self.attendre(d)
        self.assertFalse(d.curseurs["restaurer"].isHidden())
        self.assertTrue(d.table.restauree)
        self.assertEqual(d.reglages()["restaurer"], 50)
        for q in (0, 50, 100):
            y = d.table.mixer(0, d.table.n, TV.borner(dict(TV.ORIGINAL, restaurer=q)), musique=False)
            self.assertLess(float(np.abs(y - avant)[2000:-2000].max()), 0.02, q)                  # même calage, même niveau
        d.done(0)

    def test_restauree_jamais_saturee(self):
        from app import renaissance as R
        e, r = os.path.join(tempfile.mkdtemp(), "v.wav"), None
        S.ecrire_wav(chant(3.0) * 1.2, e, T)
        r = e[:-4] + "_r.flac"
        pointes = lambda X: X + 0.9 * np.roll(X, 7, axis=2)                                     # un modèle qui ajoute des pointes  # noqa: E731
        R.restaurer_fichier(e, r, executer=pointes)
        self.assertLess(float(np.abs(S.lire_tableau(r, T)).max()), 0.97)

    def test_proposee_apres_un_essai(self):
        from app.dialogues_chant import DialogueChanter
        c = DialogueChanter(None, {}, self.sortie, self.sortie)
        c._test_ecoute = lambda ch: None
        c._fini(self.sortie, None, True)
        self.assertIn("🎚 Peaufiner…", [c.actions.itemAt(i).widget().text() for i in range(c.actions.count())])
        c.close()


if __name__ == "__main__":
    unittest.main(exit=False)
    sys.stdout.flush()
    os._exit(0)
