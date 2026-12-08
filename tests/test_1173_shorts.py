"""1.4.66 (Philippe, 08/12) : une longue vidéo devient plusieurs Shorts (9:16, sous-titres, accroche) ou un résumé
(ordre de l'histoire, chapitres) ; passages choisis par les paroles, l'action et l'IA."""
import os
import tempfile
import unittest
from unittest import mock

import commun
commun.application()
from app import shorts as SH, moteur
from app.projet import Projet

PH = [(0.5, 4.0, "Bonjour à tous, aujourd'hui on part en balade."), (4.2, 9.0, "Regardez ce paysage, c'est magnifique !"),
      (9.5, 14.0, "On continue vers le sommet."), (14.5, 20.0, "Attention, ça glisse ici ?"), (21.0, 28.0, "Et voilà l'arrivée, enfin."),
      (29.0, 36.0, "Merci d'avoir regardé, abonnez-vous.")]


class TestShorts(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.p = Projet("Balade")
        v = commun.video_test(self.d, "a.mp4", duree=20)
        m = self.p.ajouter_media(v, moteur.sonder(v))
        self.p.ajouter_clip(m["id"], "video", 0, 0, 20)
        self.p.ajouter_clip(m["id"], "video", 20, 0, 18)

    def test_phrases_depuis_sous_titres(self):
        self.p.d["sous_titres"] = [(0.0, 1.0, "Une ligne"), (1.1, 2.0, "qui continue."), (3.0, 4.0, "Autre phrase.")]
        self.assertEqual([t for _a, _b, t in SH.phrases(self.p)], ["Une ligne qui continue.", "Autre phrase."])

    def test_candidats_et_choix(self):
        prof = SH.action(self.p)
        self.assertEqual(len(prof), int(38 / SH.PAS) + (1 if 38 % SH.PAS else 0))
        cands = SH.candidats(self.p, PH, prof, mini=8, maxi=20, cible=12)
        self.assertTrue(cands)
        for c in cands:                                       # bornés sur des phrases entières
            self.assertIn(c["debut"], [round(a, 2) for a, _b, _t in PH])
            self.assertIn(c["fin"], [round(b, 2) for _a, b, _t in PH])
        ch = SH.choisir(cands, 2)
        self.assertEqual(len(ch), 2)
        self.assertLessEqual(ch[0]["fin"], ch[1]["debut"])
        sans_paroles = SH.candidats(self.p, [], prof, mini=8, maxi=20, cible=10)
        self.assertTrue(sans_paroles, "l'action seule propose aussi des passages")

    def test_resume_et_chapitres(self):
        prof = SH.action(self.p)
        ps = SH.pour_resume(self.p, PH, prof, 20.0)
        self.assertTrue(ps)
        self.assertEqual(ps, sorted(ps, key=lambda x: x["debut"]), "dans l'ordre de l'histoire")
        r = SH.projet_resume(self.p, ps, PH, "Balade — résumé")
        self.assertAlmostEqual(r.duree(), sum(p["fin"] - p["debut"] for p in ps), delta=0.1)
        self.assertEqual(r.d["chapitres"][0][0], 0.0)
        self.assertTrue(SH.texte_chapitres(r.d["chapitres"]).startswith("0:00 "))
        self.assertTrue(r.d["sous_titres"])
        self.assertIsNot(r, self.p)
        self.assertEqual(len(self.p.clips), 2, "le film d'origine ne change pas")

    def test_short(self):
        s = SH.projet_short(self.p, {"debut": 4.2, "fin": 20.0, "titre": "Le sommet"}, PH, "Balade — Short 1", recadrer=True)
        self.assertEqual(s.format, "9:16")
        self.assertAlmostEqual(s.duree(), 15.8, delta=0.1)
        self.assertTrue(s.d["sous_titres"])
        self.assertEqual(s.titres[0]["modele"], "grand_titre")
        f = os.path.join(self.d, "short.mp4")
        from app.export import Exportateur
        Exportateur(s, f, "whatsapp", qualite="allegee", encodeur="libx264", params={}).lancer()
        info = moteur.sonder(f)
        self.assertGreater(int((info.get("video") or {}).get("hauteur") or info.get("hauteur") or 1), 0)

    def test_ia(self):
        with mock.patch("app.ia.demander", return_value={"passages": [{"debut": 4.2, "fin": 20, "titre": "Vers le sommet", "raison": "fort"}]}), \
                mock.patch("app.ia.moteurs_pilote", return_value=[("claude", "x")]):
            ps = SH.par_ia(self.p, {}, PH, SH.action(self.p), "shorts", 1)
        self.assertEqual((ps[0]["debut"], ps[0]["titre"]), (4.2, "Vers le sommet"))

    def test_fenetre(self):
        from PySide6.QtWidgets import QWidget
        from app.dialogues_shorts import DialogueShorts

        class Ed(QWidget):
            pass
        ed = Ed()
        ed.projet, ed.params = self.p, {}
        d = DialogueShorts(ed)
        d.passages = [{"debut": 0.5, "fin": 9.0, "titre": "A", "raison": "paroles"}, {"debut": 14.5, "fin": 28.0, "titre": "B", "raison": "IA"}]
        d.remplir()
        d.lignes[0][0].setChecked(False)
        d.lignes[1][1].setText("Titre changé")
        self.assertEqual([p["titre"] for p in d.choisis()], ["Titre changé"])


if __name__ == "__main__":
    unittest.main()
