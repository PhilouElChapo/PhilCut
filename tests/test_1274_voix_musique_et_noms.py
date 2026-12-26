"""1.4.197 (Philippe, 25/12) : voix de femme choisie, voix d'homme entendue ; curseur « Proche du morceau » à l'envers ; « Chantée avec »
incomplète sans raison ; country introuvable ; surbrillance des noms dans l'assistant et la Séquence IA."""
import json, os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import numpy as np
from app import bibliotheque_creations as B, creatif as C, labo_local as LL, musique_ia as MI, packs_ia as P, separation as S
from app import surbrillance as SB, voix_familles as VF

CHOEUR = ("A powerful and bombastic military march driven by a large, all-male choir singing in forceful unison. The piece opens with a "
          "triumphant brass fanfare")


class Musique(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.src = commun.musique_test(self.d, "rose.mp3", duree=12)
        MI.declarer(self.src, libre=True)
        self.recu = {}

    def _creer(self, manque=None, **f):
        def faux(style, sortie, duree=60, params=None, instrumental=True, paroles="", langue="fr", bpm=0, progression=None, arret=None,
                 voix="", options=None):
            self.recu = dict(style=style, options=options, paroles=paroles)
            return sortie

        def separer(src, dossier, *a, **k):
            return {"musique": os.path.join(dossier, "sans.wav"), "voix": "v", "bruits": "b"}
        fiche = dict(MI.fiche_vide(), instrumental=False, paroles="[verse]\nla la", inspiration={"caption_en": CHOEUR, "bpm": 127}, **f)
        with mock.patch.object(C, "musique", faux), mock.patch.object(S, "separer", separer), \
                mock.patch.object(S, "manquant", lambda p=None: manque):
            MI.creer(fiche, os.path.join(self.d, "o.mp3"))
        return self.recu

    FEMME = {"voix_decrite": {"en": "female soprano vocals", "fr": "soprano"}}

    def test_voix_de_femme_le_choeur_d_hommes_part(self):
        r = self._creer(source={"chemin": self.src, "force": 1.0, "fidele": True}, style="origine", **self.FEMME)
        self.assertFalse(r["options"]["source"].endswith("sans.wav"))                # 1.4.214 : il guide les paroles (essai réel du 26/12)
        self.assertFalse(r["options"]["timbre_source"])                              # mais son timbre n'est pas le modèle
        self.assertNotIn("choir", r["style"])
        self.assertNotRegex(r["style"], r"(?<!fe)male")
        self.assertIn("female soprano", r["style"])
        self.assertIn("brass fanfare", r["style"])
        self.assertNotIn("airy", r["style"])                                         # « le même que le morceau » : pas de style ajouté
        self.assertIn("la la", r["paroles"])

    def test_garder_la_melodie_sans_le_timbre(self):
        r = self._creer(source={"chemin": self.src, "force": 1.0, "fidele": True, "chant": "garder"}, **self.FEMME)
        self.assertEqual(r["options"]["source"], self.src)
        self.assertFalse(r["options"]["timbre_source"])

    def test_sans_le_modele_de_separation(self):
        r = self._creer(manque="modèle absent", source={"chemin": self.src, "force": 1.0}, **self.FEMME)
        self.assertEqual(r["options"]["source"], self.src)
        with self.assertRaises(RuntimeError):
            self._creer(manque="modèle absent", source={"chemin": self.src, "chant": "retirer"}, **self.FEMME)

    def test_sans_voix_demandee_rien_ne_change(self):
        r = self._creer(source={"chemin": self.src, "force": 0.5})
        self.assertEqual(r["options"]["source"], self.src)
        self.assertIn("all-male choir", r["style"])

    def test_timbre_au_moteur(self):
        appels = []

        def lancer(genre, args, *a, **k):
            appels.append(args)
            req = args[args.index("--request") + 1]
            json.load(open(req))
            open(os.path.join(os.path.dirname(req), "demande.mp3"), "wb").write(b"son")
        with mock.patch.object(C, "_lancer", lancer), mock.patch.object(P, "dossier_modele", lambda c: self.d):
            for t in (True, False):
                C._musique("x", os.path.join(self.d, "out.mp3"), 10, {}, False, "la", "en", 100, None, lambda: False, "m", {}, {}, "musique",
                           options={"source": self.src, "force_source": 1.0, "fidele": True, "timbre_source": t})
        self.assertIn("--ref-audio", appels[0])
        self.assertNotIn("--ref-audio", appels[1])

    def test_description_sans_chanteurs(self):
        self.assertEqual(MI.sans_voix("pop, male vocals, bright piano, tight drums"), "pop, bright piano, tight drums")
        self.assertIn("tight drum groove", MI.sans_voix("rock with a tight drum groove and female singer, electric guitar"))
        self.assertIn("Violin solo", MI.sans_voix("folk ballad led by a warm baritone voice over banjo. Violin solo."))

    def test_fenetre(self):
        from app.dialogues_musique_ia import DialogueFabriqueMusique
        d = DialogueFabriqueMusique(None, {})
        self.assertEqual(d.style.findData("origine"), -1)
        d._montrer_inspiration({"chemin": self.src, "caption_en": CHOEUR, "resume": "x", "compris": True})
        self.assertEqual(d.style.currentData(), "origine")                          # d'office, tant qu'aucun style n'est choisi
        d.partir.setChecked(True)
        d.proximite.setValue(5)
        self.assertIn("100 %", d.apercu_consigne.text())                            # le pourcentage suit le curseur
        self.assertEqual(d.fiche()["source"]["force"], 1.0)                         # à gauche = au plus près
        d.proximite.setValue(100)
        self.assertAlmostEqual(d.fiche()["source"]["force"], 0.05)
        self.assertFalse(d.boite_chant.isHidden())
        self.assertTrue(d.b_voix_seule.isEnabled())
        vu = {}
        with mock.patch("app.dialogues_chant.DialogueChanter") as D:
            d.b_voix_seule.click()
            vu["morceau"] = D.call_args[0][2]
        self.assertEqual(vu["morceau"], self.src)
        d._sans_inspiration()
        self.assertEqual(d.style.currentData(), "pop_aerienne")
        self.assertFalse(d.b_voix_seule.isEnabled())
        d.famille.setCurrentIndex(d.famille.findData("country"))
        self.assertGreaterEqual(d.style.count(), 6)
        d.close()

    def test_mes_styles_dans_la_liste(self):
        from app.dialogues_musique_ia import DialogueFabriqueMusique
        params = {}
        e = B.garder(params, "style_musical", "Z1274 punk", "punk", None,
                     {"inspiration": {"caption_en": "skate punk, fast drums, male vocals, distorted guitars", "bpm": 190}})
        try:
            d = DialogueFabriqueMusique(None, params)
            self.assertEqual(d.style.currentData(), "pop_aerienne")
            d.style.setCurrentIndex(d.style.findData("perso:" + e["id"]))
            d.instrumental.setChecked(False)
            f = d.fiche()
            c = MI.consigne(f, params)
            self.assertIn("skate punk", c["caption"])
            self.assertIn("male vocals", c["caption"])
            self.assertEqual(c["bpm"], 190)
            self.assertNotIn("airy", c["caption"])
            c = MI.consigne(dict(f, **self.FEMME), params)
            self.assertNotIn(" male vocals", c["caption"])
            self.assertIn("distorted guitars", c["caption"])
            d.close()
            d2 = DialogueFabriqueMusique(None, params)
            d2.appliquer_fiche(f)
            self.assertEqual(d2.style.currentData(), "perso:" + e["id"])
            d2.close()
        finally:
            B.retirer(params, e)

    def test_octave(self):
        def voix(nom, f):
            t = np.arange(44100 * 3) / 44100
            ch = os.path.join(self.d, nom)
            import wave
            with wave.open(ch, "wb") as w:
                w.setnchannels(1), w.setsampwidth(2), w.setframerate(44100)
                w.writeframes((np.sin(2 * np.pi * f * t) * 12000).astype("<i2").tobytes())
            return ch
        h, f = voix("h.wav", 120), voix("f.wav", 260)
        self.assertAlmostEqual(LL.hauteur_mediane(h), 120, delta=3)
        self.assertEqual((LL.octave_pour(h, f), LL.octave_pour(f, h), LL.octave_pour(h, h)), (12, -12, 0))


class Voix(unittest.TestCase):
    def test_toutes_les_voix_avec_la_raison(self):
        d, params, faites = tempfile.mkdtemp(), {}, []
        son = commun.musique_test(d, "v.mp3", duree=3)
        try:
            for nom, fi, do in (("Z1274 seule", {"voix_seule": son}, {"accord": True}), ("Z1274 decrite", {}, {}),
                                ("Z1274 sans accord", {"parole": son}, {})):
                faites.append(B.garder(params, "voix", nom, "x", fi, do))
            v = {e["nom"]: (bool(ch), r) for e, ch, _s, r in VF.voix_chantees(params) if e["nom"].startswith("Z1274")}
            self.assertEqual(v["Z1274 seule"], (True, ""))
            self.assertFalse(v["Z1274 decrite"][0])
            self.assertTrue(v["Z1274 decrite"][1] and v["Z1274 sans accord"][1])
            self.assertNotEqual(v["Z1274 decrite"][1], v["Z1274 sans accord"][1])
            from app.dialogues_musique_ia import DialogueFabriqueMusique
            dl = DialogueFabriqueMusique(None, params)
            etats = {dl.ma_voix.itemText(i): dl.ma_voix.model().item(i).isEnabled() for i in range(dl.ma_voix.count())}
            self.assertTrue(etats["Z1274 seule"])
            self.assertFalse(next(x for k, x in etats.items() if k.startswith("Z1274 decrite")))
            dl.close()
        finally:
            for e in faites:
                B.retirer(params, e)


class Noms(unittest.TestCase):
    def test_suivi(self):
        from PySide6.QtWidgets import QLabel, QPlainTextEdit
        c, l = QPlainTextEdit(), QLabel()
        s = SB.Suivi(c, l, lambda t: [("Directrice", ["Directrice", "la patronne"], True), ("Marc", ["Marc"], False)])
        self.assertTrue(l.isHidden())
        c.setPlainText("La patronne salue Marc et le Copilote.")
        self.assertEqual(s.maj(), (["Directrice"], ["Marc", "Copilote"]))
        self.assertIn("Directrice", l.text())
        c.setPlainText("")
        s.maj()
        self.assertTrue(l.isHidden())


if __name__ == "__main__":
    unittest.main()
