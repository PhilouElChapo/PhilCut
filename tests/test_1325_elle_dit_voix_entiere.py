"""1.4.248 (Philippe, 01/01 : « quand je fais écouter ça fait planter », « seul le Bonjour s'entend », « on avait pas un moteur IA pour la voix ? ») :
« Elle dit… » calcule en tâche de fond, propose ZONOS3 et Gemini, vérifie que toute la phrase est dite avant de payer, et règle la durée du plan."""
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.abspath(__file__))]
import commun                                                   # noqa: E402

app_ = commun.application()
from app import moteur, pas_a_pas as PAP, sequence_ia as Q, voix as V      # noqa: E402

PHRASE = "Bonjour, je vais vous dire le plan de vol, asseyons nous et regardons"
D = tempfile.mkdtemp(prefix="philcut-t1325-")


def son(nom, parle, total):
    ch = os.path.join(D, nom)
    moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", f"sine=f=220:d={parle}", "-af", f"apad=whole_dur={total}", ch])
    return ch


def seq(duree=5, voix="v.wav"):
    return {"cree": 1767290000, "moteur": "muse-2-ref", "personnages": [dict(Q.personnage("Manager", "M", ""), source="inventer")], "lieux": [],
            "plans": [dict(Q.plan("La Manager s'assoit.", ["Manager"]), duree=duree, dit={"qui": "Manager", "texte": PHRASE, "voix": {"nom": "V", "chemin": voix}})]}


class Phrase(unittest.TestCase):
    def setUp(self):
        self.appels = []
        for p in (mock.patch.object(V, "manque_clone", lambda m, params=None: ""), mock.patch.object(Q, "dossier", lambda s: D),
                  mock.patch("app.voix_clone._ecouter", lambda *a: None)):
            p.start()
            self.addCleanup(p.stop)

    def dire(self, durees):
        def faux(texte, sortie, params, ref, moteur="chatterbox", manques=None, **k):
            self.appels.append(moteur)
            os.replace(son("x.wav", durees[moteur], 5.0), sortie)
            return sortie
        return mock.patch.object(V, "lire_ma_voix", faux)

    def test_mesure(self):
        self.assertAlmostEqual(V.duree_parlee(son("a.wav", 0.8, 5.0)), 0.8, delta=0.15)
        self.assertTrue(V.phrase_incomplete(son("a.wav", 0.8, 5.0), PHRASE))
        self.assertEqual(V.phrase_incomplete(son("b.wav", 4.5, 5.0), PHRASE), "")

    def test_l_autre_moteur_est_essaye(self):
        s = seq()
        with self.dire({"zonos": 0.8, "chatterbox": 4.5}):
            PAP.dire_texte(s, 0, {})
            PAP.dire_texte(s, 0, {})                       # déjà dite : pas refaite
        self.assertEqual(self.appels, ["zonos", "chatterbox"])
        self.assertEqual(s["plans"][0]["dit"]["dite"]["souci"], "")

    def test_rien_ne_part_si_la_phrase_est_coupee(self):
        s, paye = seq(8), []
        with self.dire({"zonos": 0.8, "chatterbox": 0.8}), mock.patch("app.generateurs_video.generer", lambda *a, **k: paye.append(1)):
            with self.assertRaises(ValueError) as e:
                Q.fabriquer_plan(s, 0, {"clef_fal": "x"}, "muse-2-ref")
            self.assertIn("rien n'a été envoyé", str(e.exception))
            s["plans"][0]["dit"]["dite"]["ecoutee"] = True      # écoutée et gardée ainsi : c'est votre choix
            self.assertTrue(Q.phrase_a_mimer(s, 0, {}))
        self.assertEqual(paye, [])

    def test_trop_longue_pour_le_plan(self):
        s = seq(5)
        with self.dire({"zonos": 4.8, "chatterbox": 4.8}):
            with self.assertRaises(ValueError) as e:
                Q.phrase_a_mimer(s, 0, {})
            self.assertIn("6 s", str(e.exception))
            s["plans"][0]["duree"] = 6
            a = Q.phrase_a_mimer(s, 0, {})
            self.assertEqual(Q.phrase_a_mimer(s, 0, {}), a)
            s["plans"][0]["duree"] = 5                        # raccourci après coup : on le redit
            self.assertRaises(ValueError, Q.phrase_a_mimer, s, 0, {})

    def test_consigne(self):
        s = seq(6)
        s["plans"][0]["dit"]["dite"] = {"duree": 5.0}
        t = Q.consigne_muse(s, s["plans"][0], traduire=False)
        self.assertIn("Speech, from 0.4s to 5.4s", t)
        self.assertEqual(t.count(PHRASE), 1)
        self.assertIn("0-6s: Character A s'assoit", t.replace("La Character", "Character"))

    def test_qui_fait_les_levres(self):
        from app import generateurs_video as GV
        oui = {m["id"] for m in GV.MODELES if Q.fait_les_levres(m)}
        self.assertTrue({"muse-2-ref", "seedance-26-ref"} <= oui)
        self.assertNotIn("kling-o3-ref", oui)


class Fenetre(unittest.TestCase):
    def setUp(self):
        from PySide6.QtWidgets import QWidget
        self.p = QWidget()
        for p in (mock.patch("app.voix_familles.voix_parlees", lambda params: [{"nom": "Directrice Voix", "chemin": "v.wav"}]),
                  mock.patch.object(Q, "dossier", lambda s: D), mock.patch.object(V, "manque_clone", lambda m, params=None: "")):
            p.start()
            self.addCleanup(p.stop)

    def ouvrir(self, s):
        from app.dialogues_assistant_creation import DialogueParole
        d = DialogueParole(self.p, s, 0, {"clef_gemini": "x"})
        self.addCleanup(d.deleteLater)
        return d

    def test_moteurs_duree_et_levres(self):
        d = self.ouvrir(seq(5))
        self.assertEqual([d.moteur_voix.itemData(k) for k in range(2)], ["zonos", "chatterbox"])
        self.assertTrue(d.r_moteur.isChecked())                    # Muse fait les lèvres : proposé d'office
        self.assertEqual(d.b_duree.text(), "Mettre le plan à 6 s")
        d.b_duree.click()
        self.assertEqual(d.valeurs()["duree"], 6)
        self.assertFalse(d.b_duree.isVisibleTo(d))
        d.voix.setCurrentIndex(d.voix.findData("gemini:Kore"))
        self.assertFalse(d.moteur_voix.isVisibleTo(d))
        self.assertIn("$", d.b_ecouter.text())
        self.assertEqual(d.valeurs()["voix"]["gemini"], "Kore")
        self.assertLessEqual(d.minimumSizeHint().height(), 768)
        d._fermer("parler")
        self.assertEqual(d.geste, "noter")

    def test_ecouter_ne_bloque_pas(self):
        def lent(texte, sortie, params, ref, progression=None, **k):
            for n in range(10):
                progression(n / 10, "Voix")
                time.sleep(0.03)
            os.replace(son("y.wav", 4.6, 4.7), sortie)
            return sortie
        d = self.ouvrir(seq(6))
        with mock.patch.object(V, "lire_ma_voix", lent):
            t0 = time.time()
            d.ecouter()
            self.assertLess(time.time() - t0, 0.25)
            self.assertEqual(d.b_ecouter.text(), "Arrêter")
            vus, fin = set(), time.time() + 20
            while d.tache is not None and time.time() < fin:
                app_.processEvents()
                vus.add(d.l_duree.text())
                time.sleep(0.01)
        self.assertTrue(any("%" in x for x in vus), vus)
        self.assertIn("4,7 s", d.l_duree.text())
        self.assertTrue(d.valeurs()["dite"]["ecoutee"])


if __name__ == "__main__":
    unittest.main()
