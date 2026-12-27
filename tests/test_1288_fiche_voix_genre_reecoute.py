"""1.4.216 (vérification de Philippe, 27/12) : à quoi sert chaque son, homme / femme / duo choisi dans la fiche, phrase dite en entier."""
import os, sys, tempfile, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import numpy as np
from app import (atelier_son as S, bibliotheque_creations as B, musique_ia as MI, voix_clone as VC, voix_familles as VF)

FEMME = {"en": "female vocals, alto to mezzo range, straight tone, bright clear timbre",
         "fr": "voix de femme, registre d'alto, voix droite, sans vibrato, timbre clair et brillant"}


def son(f, s=6.0):
    t = np.arange(int(s * 44100)) / 44100
    y = (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    S.ecrire_wav(np.stack([y, y], axis=1), f, 44100)
    return f


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut_1288_")
        self.params = {}

    def fiche(self, nom, description="", fichiers=None, **d):
        e = B.garder(self.params, "voix", nom, description, fichiers, d)
        self.addCleanup(lambda: B.lire(self.params, "voix", e["id"]) and B.retirer(self.params, B.lire(self.params, "voix", e["id"])))
        return e

    def relire(self, e):
        return B.lire(self.params, "voix", e["id"])


class Genre(Base):
    def test_un_chanteur_aigu_reste_un_homme(self):
        m = dict(f0=250, etendue=10, vibrato=5, brillance=3000, souffle=0.05, nettete=0.7)
        en, fr = MI.decrire_voix_mesures(m, deviner=False)
        self.assertEqual(VF.genre_du_texte(en), "")
        self.assertNotIn("femme", fr)
        vd = VF.avec_genre({"en": en, "fr": fr}, "homme")
        self.assertTrue(vd["en"].startswith("high male vocals, tenor range"))
        self.assertIn("bright clear timbre", vd["en"])

    def test_jamais_les_deux(self):
        for g, mot in (("homme", "male"), ("femme", "female")):
            for autre in (FEMME, {"en": "deep low male vocals, warm dark timbre", "fr": "voix d'homme grave, timbre chaud et sombre"}):
                vd = VF.avec_genre(autre, g)
                self.assertEqual(VF.genre_du_texte(vd["en"]), g)
                self.assertEqual(VF.genre_du_texte(vd["fr"]), g)
        self.assertIn("straight tone", VF.avec_genre(FEMME, "homme")["en"])

    def test_le_choix_commande_tout(self):
        e = self.fiche("Z1288 Rock", FEMME["fr"], voix_decrite=FEMME, role="chanteur",
                       variantes=[{"id": "a", "nom": "Chaude", "reglages": {"chaleur": 80}, "voix_decrite": dict(FEMME)}])
        self.assertEqual(VF.contradiction(e), "femme")
        self.assertEqual(VF.genre_de(e), "femme")                       # rien ne change sans un clic
        d, texte = VF.choisir_genre(e, "chanteur")
        e = B.garder(self.params, "voix", e["nom"], texte, None, d, e["id"])
        self.assertEqual(VF.contradiction(e), "")
        self.assertNotIn("femme", e["description"])
        for va in (None, VF.variantes(e)[0]):
            self.assertEqual(VF.genre_du_texte(VF.choix(e, va)["voix_decrite"]["en"]), "homme")
        f = dict(MI.fiche_vide(), instrumental=False, voix_decrite=dict(FEMME, fichier=e["nom"]), voix_choisie={"entree": e["id"]})
        c = MI.consigne(f, self.params)["caption"]                      # même une fiche de musique d'hier suit le choix
        self.assertNotIn("female", c)
        self.assertIn("male lead vocals", c)

    def test_duo(self):
        e = self.fiche("Z1288 Duo", "Deux amis, voix de femme et guitare", voix_decrite=FEMME, role="chanteur")
        d, texte = VF.choisir_genre(e, "duo")
        self.assertIn("duo homme / femme", texte)
        e = B.garder(self.params, "voix", e["nom"], texte, None, d, e["id"])
        c = VF.choix(e)
        f = dict(MI.fiche_vide(), instrumental=False, voix_decrite=c["voix_decrite"], voix_choisie=c)
        self.assertIn("male and female duet vocals, alternating verses", MI.consigne(f, self.params)["caption"])
        self.assertIsNone(MI.contradiction_voix(f, self.params))         # PhilCut ne redemande pas ce que la fiche dit
        self.assertEqual(MI.genre_voulu(f, self.params), "")


class Fenetre(Base):
    @classmethod
    def setUpClass(cls):
        from app.dialogues_bibliotheque_creations import DialogueBibliothequeCreations
        from app.fenetre import Fenetre as F
        cls.fen = F()
        cls.fen.bienvenue = lambda *a, **k: None
        cls.dlg = DialogueBibliothequeCreations(cls.fen.nouveau_projet("16:9"))
        cls.dlg.resize(1000, 680)
        cls.dlg.show()

    def textes(self):
        from PySide6.QtWidgets import QLabel
        for _i in range(3):
            app.processEvents()
        return [x.text() for x in self.dlg.findChildren(QLabel) if x.isVisibleTo(self.dlg)]

    def test_contradiction_signalee_et_corrigee(self):
        e = self.fiche("Z1288 Classique", FEMME["fr"], voix_decrite=FEMME, role="chanteur", accord=True)
        self.dlg.remplir(e["id"])
        self.assertTrue(any("mais la description dit" in t for t in self.textes()))
        self.dlg.b_corriger_genre.click()
        x = self.relire(e)
        self.assertEqual(x["donnees"]["genre_voix"], "homme")
        self.assertTrue(x["description"].startswith("voix d'homme"), x["description"])
        self.assertFalse(any("mais la description dit" in t for t in self.textes()))

    def test_nouvelle_fiche_ne_choisit_pas_a_votre_place(self):
        e = self.fiche("Z1288 Neuve")
        self.dlg.remplir(e["id"])
        self.assertEqual(self.dlg.extra["role"].currentData(), "")
        self.assertTrue(any("Le premier son sert tout de suite" in t for t in self.textes()))

    def test_a_quoi_sert_chaque_son(self):
        e = self.fiche("Z1288 Sons", "", {"voix_seule": son(os.path.join(self.d, "v.wav"), 8), "son_1": son(os.path.join(self.d, "m.wav"))},
                       accord=True, reel=True, role="chanteur")
        self.dlg.remplir(e["id"])
        t = self.textes()
        self.assertEqual(sum("sert maintenant" in x for x in t), 1)
        self.assertEqual(sum("servira après l'apprentissage" in x for x in t), 1)
        t0 = time.monotonic()
        while "calcul" in self.dlg.l_duree_voix.text() and time.monotonic() - t0 < 20:
            app.processEvents()
        self.assertIn("0:08", self.dlg.l_duree_voix.text())
        self.assertIn("1 son(s) pas encore isolé", self.dlg.l_duree_voix.text())
        self.dlg.grab().save("/tmp/philcut_sons.png") if os.environ.get("VOIR") else None

    def test_curseurs_d_une_vraie_voix(self):
        from app.dialogues_mes_voix import DialogueMesVoix
        e = self.fiche("Z1288 Vraie", "", {"voix_seule": son(os.path.join(self.d, "w.wav"), 8)}, accord=True, reel=True, vraie=True)
        VF.ajouter_variante(self.params, e, "Douce", VF.appliquer(VF.reglages_de(e), {"chaleur": 12, "souffle": 30}))
        d = DialogueMesVoix(None, self.params)
        d.recherche.setText("Z1288 Vraie")
        d.show()
        d.arbre.setCurrentItem(d.arbre.topLevelItem(0).child(1))
        app.processEvents()
        self.assertTrue(d.curseurs["etendue"].isHidden())
        self.assertFalse(d.curseurs["souffle"].isHidden())
        self.assertTrue(d.l_reelle.isVisible())
        self.assertIn("plus chaude", d.desc.text())
        self.assertNotIn("soufflée", d.desc.text())
        self.assertIn("du souffle dans « Peaufiner »", d.desc.text())
        d.grab().save("/tmp/philcut_curseurs.png") if os.environ.get("VOIR") else None
        d.close()


class Reecoute(unittest.TestCase):
    T = "Bonjour, c'est ma voix dans PhilCut. Voici comment je sonne quand vous m'utilisez."

    def test_compare(self):
        for entendu in ("bonjour c'est ma voix dans phil cut voici comment je sonne quand vous m'utilisez",
                        "Bonjour c'est ma foi dans film coute, voici coment jeu sonne quant vous mutilisé"):      # un accent n'est pas un oubli
            self.assertEqual(VC.manque_a_la_fin(self.T, entendu), 0)
        self.assertEqual(VC.manque_a_la_fin(self.T, "Bonjour, c'est ma voix dans PhilCut."), 8)
        self.assertGreater(VC.manque_a_la_fin(self.T, ""), 10)

    def test_seul_le_bout_manquant_est_redit(self):
        entendus, dits = iter(["Bonjour, c'est ma voix dans PhilCut.", "voici comment je sonne quand vous m'utilisez"]), []
        y, oubli = VC._en_entier(np.ones(10, np.float32), self.T, lambda _s: next(entendus), lambda t: (dits.append(t), np.ones(5, np.float32))[1])
        self.assertEqual(dits, ["Voici comment je sonne quand vous m'utilisez."])
        self.assertEqual(oubli, "")
        self.assertEqual(y.size, 15 + int(0.12 * VC.TAUX))

    def test_ce_qui_manque_est_dit(self):
        _y, oubli = VC._en_entier(np.ones(10, np.float32), self.T, lambda _s: "", lambda t: np.ones(5, np.float32))
        self.assertIn("Voici comment", oubli)
        y, oubli = VC._en_entier(np.ones(10, np.float32), self.T, lambda _s: None, None)            # pas de transcription : rien ne change
        self.assertEqual((y.size, oubli), (10, ""))


class Belle(unittest.TestCase):
    @staticmethod
    def bruit(coupe=None):
        r = np.random.default_rng(1).standard_normal((44100 * 6, 2)).astype(np.float32)
        X = np.fft.rfft(r, axis=0)
        F = np.fft.rfftfreq(len(r), 1 / 44100)
        X *= (1 / np.maximum(F, 100) ** 0.8)[:, None]
        if coupe:
            X[F > coupe] *= 1e-3
        y = np.fft.irfft(X, len(r), axis=0).astype(np.float32)
        return y / np.abs(y).max() * 0.5

    @staticmethod
    def niveau(x, a, b):
        P = np.abs(np.fft.rfft(x.mean(axis=1))) ** 2
        F = np.fft.rfftfreq(len(x), 1 / 44100)
        return 10 * np.log10(P[(F > a) & (F < b)].mean())

    def test_mp3_repare_seulement_s_il_est_coupe(self):
        from app import embellir as E
        plein, coupe = self.bruit(), self.bruit(16000)
        self.assertEqual(E.coupure(plein, 44100), 0)
        self.assertAlmostEqual(E.coupure(coupe, 44100), 16000, delta=500)
        self.assertTrue(np.array_equal(E.reparer_mp3(plein, 44100), plein))
        y = E.reparer_mp3(coupe, 44100, 0.8)
        self.assertEqual(y.shape, coupe.shape)
        self.assertGreater(self.niveau(y, 16800, 18500), self.niveau(coupe, 16800, 18500) + 25)
        self.assertLess(self.niveau(y, 16800, 18500), self.niveau(coupe, 13000, 15000))        # jamais plus fort que ce qui est dessous
        self.assertAlmostEqual(self.niveau(y, 500, 10000), self.niveau(coupe, 500, 10000), delta=0.3)

    def test_embellir_baisse_une_resonance_et_garde_le_reste(self):
        from app import embellir as E
        x = self.bruit()
        t = np.arange(len(x)) / 44100
        dur = x + (0.12 * np.sin(2 * np.pi * 2900 * t) * (np.sin(2 * np.pi * 1.5 * t) > 0))[:, None].astype(np.float32)
        y = E.embellir(dur, 44100, 0.7)
        self.assertEqual(y.shape, dur.shape)
        self.assertLess(self.niveau(y, 2850, 2950), self.niveau(dur, 2850, 2950) - 3.5)
        self.assertAlmostEqual(self.niveau(y, 200, 600), self.niveau(dur, 200, 600), delta=2.5)
        self.assertLessEqual(float(np.abs(E.sans_plafond(y * 3)).max()), 0.8901)

    def test_dans_l_atelier(self):
        for nom in ("embellir", "mp3"):
            y = S.appliquer_effet(self.bruit(16000), nom, 0.5)
            self.assertEqual(y.shape, (44100 * 6, 2))


class Onde(Base):
    def test_un_son_cree_montre_son_onde(self):
        from app import moteur
        from app.fenetre import Fenetre as F
        f = F()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        s = son(os.path.join(self.d, "retouche.wav"))
        m = ed.projet.ajouter_media(s, moteur.sonder(s))
        ed.projet.ajouter_clip(m["id"], "audio", 0.0)
        ed.rafraichir()
        t0 = time.monotonic()
        while not m.get("onde") and time.monotonic() - t0 < 20:
            app.processEvents()
        self.assertGreater(max(m["onde"]), 0.2)


if __name__ == "__main__":
    unittest.main(exit=False)
    sys.stdout.flush()
    os._exit(0)
