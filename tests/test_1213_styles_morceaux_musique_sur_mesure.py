"""1.4.115 (Philippe, 13/12 10h07) : un seul rangement des styles (la bibliothèque) ; un style fait de plusieurs morceaux
(points communs, plages, écart signalé, morceau ajouté ou retiré) ; la musique d'une animation créée sur mesure d'après ce
qu'elle montre, tempo calé sur les plans, style au choix (« à la manière d'AC/DC »)."""
import os, sys, tempfile, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from PySide6.QtWidgets import QApplication
from app import bibliotheque_creations as B, musique_ia as MI, musique_animation as MA, styles_ia as S


def _m(cap, bpm, ton="E major", fichier="a.mp3"):
    return {"caption_en": cap, "bpm": bpm, "tonalite": ton, "mesure": "4/4", "resume": "rythme marqué", "fichier": fichier}


ROCK = "rock, electric guitars, strong steady beat, prominent drums"


class Fusion(unittest.TestCase):
    def test_points_communs_et_plages(self):
        f = MI.fusionner([_m(ROCK + ", major key", 120), _m(ROCK + ", minor key", 128, "A minor"), _m(ROCK + ", major key", 132)])
        self.assertIn("electric guitars", f["caption_en"])
        self.assertIn("major key", f["caption_en"])                  # 2 sur 3
        self.assertNotIn("minor key", f["caption_en"])
        self.assertIn("120-132", f["caption_en"])
        self.assertEqual((f["bpm"], f["bpm_min"], f["bpm_max"], f["tonalite"]), (128, 120, 132, "E major"))
        self.assertEqual(f["ecart"], "")

    def test_ecart_signale(self):
        f = MI.fusionner([_m(ROCK, 128), _m("solo piano, slow, rubato, soft", 64)])
        self.assertTrue(f["ecart"])

    def test_bibliotheque_ajouter_retirer(self):
        from app.dialogues_bibliotheque_creations import calculer_style, morceaux_du_style
        params = {}
        r = calculer_style([_m(ROCK, 120, fichier="un.mp3")], params)
        e = B.garder(params, "style_musical", "Mon rock 1213", "", None, r)
        self.assertEqual(len(morceaux_du_style(e)), 1)
        with mock.patch.object(MI, "rediger_style", lambda f, ms, p=None: "hard rock, riffs, 120-130 bpm, energetic"):
            r = calculer_style(morceaux_du_style(e) + [_m(ROCK, 130, fichier="deux.mp3")], params)
        e = B.garder(params, "style_musical", e["nom"], "", None, r, e["id"])
        self.assertEqual(len(morceaux_du_style(e)), 2)
        self.assertEqual(S.description_biblio(e), "hard rock, riffs, 120-130 bpm, energetic")   # rédigé, relu
        tr = S.transposer("une musique à la manière de Mon rock 1213", "musique", params)
        self.assertIn("hard rock, riffs", tr["ajout"])
        B.retirer(params, e)

    def test_ancien_style_un_morceau(self):
        from app.dialogues_bibliotheque_creations import morceaux_du_style
        e = {"nom": "x", "donnees": {"inspiration": {"caption_en": ROCK, "bpm": 120, "resume": "r"}}}
        self.assertEqual(len(morceaux_du_style(e)), 1)

    def test_fiche_de_la_bibliotheque(self):
        from app.dialogues_bibliotheque_creations import DialogueBibliothequeCreations
        from app.fenetre import Fenetre
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        params = ed.params
        e = B.garder(params, "style_musical", "Fiche 1213", "", None,
                     {"morceaux": [_m(ROCK, 120), _m(ROCK, 126, fichier="b.mp3")], "inspiration": MI.fusionner([_m(ROCK, 120), _m(ROCK, 126)])})
        d = DialogueBibliothequeCreations(ed)
        d.remplir(e["id"])
        self.assertEqual(d.extra["morceaux"].count(), 2)
        d.extra["caption_en"].setText("garage rock, fuzzy")
        d.extra["morceaux"].setCurrentRow(0)
        d.retirer_morceau()
        e2 = B.lire(params, "style_musical", e["id"])
        self.assertEqual(len(e2["donnees"]["morceaux"]), 1)
        d.close()
        B.retirer(params, e2)


class SurMesure(unittest.TestCase):
    def test_tempo_cale_sur_les_plans(self):
        bpm = MA.caler_tempo([2.0, 4.0, 6.0], 8)
        for c in (2.0, 4.0, 6.0):
            r = (c * bpm / 60.0) % 1
            self.assertLess(min(r, 1 - r), 0.05)
        self.assertEqual(MA.caler_tempo([], 8, 100), 100)

    def test_style_sans_voix_ni_nom(self):
        st, inc = MA.style_de("à la manière d'AC/DC", {})
        self.assertIn("hard rock", st)
        self.assertNotIn("vocals", st)
        self.assertNotIn("AC/DC", st)
        self.assertEqual(MA.style_de("Groupe Zorg Inventé", {})[1], ["Groupe Zorg Inventé"])

    def test_consigne_et_creation(self):
        d = tempfile.mkdtemp()
        v = commun.video_test(d, "a.mp4", duree=3, son=False)
        vu = {}

        def faux(caption, sortie, duree, params=None, **k):
            vu.update(caption=caption, duree=duree, bpm=k.get("bpm"))
            open(sortie, "wb").write(b"x")
            return sortie
        from app import creatif as C
        with mock.patch.object(C, "musique", faux):
            r = MA.creer({"description": "Un avion cartoon et deux pilotes"}, v, "AC/DC", {}, sortie=os.path.join(d, "m.mp3"))
        self.assertIn("hard rock", vu["caption"])
        self.assertIn("instrumental", vu["caption"])
        self.assertNotIn("AC/DC", vu["caption"])
        self.assertGreaterEqual(vu["duree"], 4.5)
        self.assertIsNotNone(vu["bpm"])                           # sans plan : le tempo du moteur

    def test_fenetre(self):
        from app.fenetre import Fenetre
        from app.dialogues_motion import ResultatAnimation
        from app import motion_libre as ML, packs_ia as P
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        d = tempfile.mkdtemp()
        v = commun.video_test(d, "b.mp4", duree=2, son=False)
        m = commun.musique_test(d, "m.mp3", duree=5)
        r = ResultatAnimation(ed, v, ML.fiche("avion"))
        r._test_style_musique = "AC/DC"
        with mock.patch.object(P, "modele_actif", lambda g, p=None: "musique_qualite"), \
                mock.patch.object(MA, "creer", lambda *a, **k: {"chemin": m, "duree": 2.0, "bpm": 120, "coupures": [1.0]}):
            t = r.musique_sur_mesure()
            fin = time.time() + 20
            while (t.isRunning() or r.musique != m) and time.time() < fin:
                QApplication.processEvents()
                time.sleep(0.02)
        self.assertEqual(r.musique, m)
        self.assertTrue(r.avec_musique.isChecked())
        with mock.patch.object(P, "modele_actif", lambda g, p=None: None):
            self.assertIsNone(r.musique_sur_mesure())
            self.assertIn("Préférences", r.l_sur_mesure.text())


if __name__ == "__main__":
    unittest.main()
