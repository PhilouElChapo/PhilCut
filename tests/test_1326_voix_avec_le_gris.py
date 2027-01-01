"""1.4.249 (Philippe, 01/01 : « la voix, Blender ou pas, cela doit se faire », « pas de bouton ?? », « les ascenseurs ne marchent pas ») :
la phrase part avec le gris chez Muse, le plan suivant reprend son image tout seul, la consigne se lit en entier, la dépense du mois est à jour."""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.abspath(__file__))]
import commun                                                   # noqa: E402

app_ = commun.application()
from app import credit_ia as C, generateurs_video as GV, moteur, pas_a_pas as PAP, semi_pro as SP, sequence_ia as Q, trace_plan as TP      # noqa: E402
from app.consigne_bilingue import ConsigneBilingue      # noqa: E402

D = tempfile.mkdtemp(prefix="philcut-t1326-")


def video(nom, d=5):
    ch = os.path.join(D, nom)
    moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc=s=320x180:r=24:d={d}", "-pix_fmt", "yuv420p", ch])
    return ch


def son(nom, f=440, d=4):
    ch = os.path.join(D, nom)
    moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", f"sine=f={f}:d={d}", ch])
    return ch


def seq(source="inventer"):
    return {"cree": 1767290000, "pas_a_pas": True, "personnages": [dict(Q.personnage("Manager", "M", ""), source=source)], "lieux": [],
            "plans": [dict(Q.plan("La Manager s'assoit.", ["Manager"]), duree=5, dit={"qui": "Manager", "texte": "Bonjour à tous", "voix": {}}),
                      dict(Q.plan("Elle sourit.", ["Manager"]), duree=5)]}


class Voix(unittest.TestCase):
    def envoi(self, voix):
        corps = {}

        def faux(cle, modele, c, sortie, *a, **k):
            corps.update(c)
            os.replace(video("recu.mp4"), sortie)
        sortie = os.path.join(D, "s.mp4")
        with mock.patch.object(GV, "attendre_fal", faux), mock.patch.object(GV, "televerser", lambda cle, ch: "u:" + os.path.basename(ch)):
            GV.restyler_muse({"clef_fal": "x"}, video("gris.mp4"), "She sits.", sortie, voix=voix)
        return corps, sortie

    def test_le_son_part_avec_le_gris_et_revient(self):
        for role, verbe in (("mimer", "says"), ("chanter", "sings")):
            corps, sortie = self.envoi([("Manager", son("v.wav"), role)])
            self.assertEqual(len(corps["reference_audio_urls"]), 1)
            self.assertEqual(len(corps["video_urls"]), 1)
            self.assertTrue(corps["prompt"].endswith("Copy the audio from @Audio1 as is."))
            self.assertIn(f"Manager {verbe}", corps["prompt"])
            self.assertNotIn("No speech", corps["prompt"])
            self.assertTrue((moteur.sonder(sortie) or {}).get("audio"))

    def test_sans_voix_rien_ne_change(self):
        corps, _s = self.envoi(None)
        self.assertNotIn("reference_audio_urls", corps)
        self.assertIn("No speech, no music.", corps["prompt"])

    def test_le_plan_trace_dit_la_phrase(self):
        wav, plan = son("p.wav"), {"duree": 6.0, "chemin_en": "0-6 s: walks."}
        with mock.patch.object(Q, "phrase_a_mimer", lambda s, i, p: wav):
            dit = TP.faire_dire(plan, seq(), 0, {})
            self.assertEqual(plan["voix"], [("Manager", wav, "mimer")])
            self.assertIn("Speech, from 0.4s", plan["chemin_en"])
            self.assertEqual(dit["parole_wav"], wav)
            self.assertIsNone(TP.faire_dire({"duree": 6.0}, seq("photo"), 0, {}))      # visage d'une personne sans accord : jamais

    def test_le_semi_pro_le_dit(self):
        textes = lambda ident: " ".join(t for ok, t in SP.controle(seq(), 0, "", ident=ident) if ok)
        self.assertIn("Muse fait les lèvres", textes("muse-guide"))
        self.assertNotIn("Muse fait les lèvres", textes("kling-o3-guide"))


class Depart(unittest.TestCase):
    def test_reprise_toute_seule(self):
        for choisie in (True, False):
            s = seq()
            v = video("plan1.mp4")
            s["plans"][0].update(fichier=v, garde=True, image=v)
            if choisie:
                s["plans"][0]["fin_choisie"] = os.path.join(D, "fin.png")
                Q.derniere_image(v, s["plans"][0]["fin_choisie"])
            s["plans"][1]["image"] = ""
            with mock.patch.object(Q, "dossier", lambda _s: D):
                self.assertFalse(PAP.peut_fabriquer(s, 1)[0])
                self.assertTrue(PAP.reprendre_depart(s, 1))
                self.assertTrue(os.path.exists(s["plans"][1]["image"]))
                self.assertTrue(PAP.peut_fabriquer(s, 1)[0])
                self.assertFalse(PAP.reprendre_depart(s, 1))      # une image déjà là n'est jamais remplacée


class Lire(unittest.TestCase):
    def test_la_case_grandit_et_s_agrandit(self):
        c = ConsigneBilingue(76, maxi=230)
        c.resize(600, 300)
        c.show()
        c.setPlainText("A short text.")
        commun.application().processEvents()
        petite = c.anglais.height()
        c.setPlainText("The manager walks to the desk and sits down. " * 30)
        commun.application().processEvents()
        self.assertGreater(c.anglais.height(), petite)
        self.assertLessEqual(c.anglais.height(), 230)

        def grand(d, paires):
            paires[-1][1].setPlainText("Corrected text.")
            return True
        c._test_grand = grand
        c.agrandir()
        self.assertEqual(c.toPlainText(), "Corrected text.")
        c.close()


class Depense(unittest.TestCase):
    def test_un_plan_guide_est_compte(self):
        notes = []
        with mock.patch.object(GV, "_generer_guide", lambda *a, **k: "ok"), mock.patch.object(C, "noter_depense", lambda f, m: notes.append((f, m))):
            GV.generer_guide({}, "muse-guide", "", [], "", "", 5)
        self.assertEqual(notes[0][0], GV.guide("muse-guide")["fournisseur"])
        self.assertGreater(notes[0][1], 0.3)


if __name__ == "__main__":
    unittest.main()
