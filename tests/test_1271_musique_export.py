"""1.4.194 (Philippe, 24/12 22h05 et 22h08) : nom libre à l'export ; styles de musique respectés ; Lyria au choix."""
import base64, os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import export as EX, ia, moteur, musique_animation as MA, musique_cloud as MC, musique_ia as MI
from test_garde_fous import _fenetre


class Export(unittest.TestCase):
    def test_chemin(self):
        d = tempfile.mkdtemp(prefix="philcut-t1271-")
        for t, n in (("Noël Equipe", "Noël Equipe.mp4"), ("Film 1.2", "Film 1.2.mp4"), ("a.MP4", "a.mp4"), ("b.mov", "b.mov"), ("qui ? quoi", "qui - quoi.mp4"),
                     ("", "video.mp4")):
            self.assertEqual(EX.chemin_choisi(t, d), os.path.join(d, n), t)

    def test_fenetre(self):
        f, ed = _fenetre()
        from app.dialogues_video import DialogueExport
        d0 = tempfile.mkdtemp(prefix="philcut-t1271-")
        params = dict(f.params, dernier_dossier_export=d0, export_nom="projet")
        d = DialogueExport(f, ed.projet, params)
        self.assertLess(d.minimumSizeHint().width(), 1000)
        self.assertEqual(d.modele_nom.currentData(), "projet")
        d.nom.setText("Noël Equipe")
        d.nom.textEdited.emit("Noël Equipe")
        voulu = os.path.join(d0, "Noël Equipe.mp4")
        self.assertEqual((d.chemin.text(), d.modele_nom.currentData()), (voulu, "libre"))
        d.dest.setCurrentIndex((d.dest.currentIndex() + 1) % d.dest.count())
        self.assertEqual(d.chemin.text(), voulu)                                      # la destination ne reprend plus le nom
        d.chemin.setText(os.path.join(d0, "Noël"))
        d.chemin.textEdited.emit(d.chemin.text())
        self.assertEqual(d.nom.text(), "Noël")
        open(os.path.join(d0, "Noël.mp4"), "w").close()
        d._test_existe = 2                                                            # « Changer le nom » : la fenêtre reste
        d.accept()
        self.assertEqual(d.result(), 0)
        d._test_existe = 0                                                            # « Garder les deux »
        d.accept()
        self.assertEqual((d.result(), d.chemin.text()), (1, os.path.join(d0, "Noël (2).mp4")))
        ed.projet.modifie = False


class Styles(unittest.TestCase):
    def consigne(self, phrase, style="pop_aerienne", **k):
        return MI.consigne(dict(MI.fiche_vide(), phrase=phrase, style=style, **k))

    def test_reference_seule(self):
        c = self.consigne("à la manière de Beethoven", instrumental=True)
        self.assertIn("full symphony orchestra", c["caption"])
        self.assertNotIn("pop", c["caption"])
        self.assertEqual(c["bpm"], 108)
        c = self.consigne("à la manière de Beethoven", "symphonie", instrumental=True)
        self.assertTrue(c["caption"].startswith("early romantic symphony") and "ninety players" in c["caption"])
        c = self.consigne("à la manière d'AC/DC", instrumental=True)
        self.assertIn("overdriven electric guitars", c["caption"])
        self.assertNotIn("vocals", c["caption"])                                      # sans chant : pas la voix du groupe
        self.assertEqual(c["bpm"], 125)
        self.assertIn("vocals", self.consigne("à la manière d'AC/DC", instrumental=False)["caption"])

    def test_sans_reference_ou_voix_seule(self):
        self.assertIn("airy uplifting pop", self.consigne("un voyage")["caption"])
        self.assertIn("operatic", self.consigne("chanté à la manière de Frank Sinatra", "opera", instrumental=False)["caption"])

    def test_animation(self):
        with mock.patch.object(MA, "ambiance_de", return_value="festive bells") as a, mock.patch.object(MA, "coupures_de", return_value=[1.3, 4.1]), \
                mock.patch.object(moteur, "sonder", return_value={"duree": 10}):
            c = MA.consigne({"description": "Noël"}, "x", "AC/DC", {})
            self.assertFalse(a.called)
            self.assertNotIn("bells", c["caption"])
            self.assertTrue(118 <= c["bpm"] <= 132)
            self.assertIn("festive bells", MA.consigne({"description": "Noël"}, "x", "", {})["caption"])


class Lyria(unittest.TestCase):
    def test_demande_et_duree(self):
        d = tempfile.mkdtemp(prefix="philcut-t1271-")
        m = commun.musique_test(d, duree=9)
        rep = {"candidates": [{"content": {"parts": [{"text": "structure"}, {"inlineData": {"mimeType": "audio/mpeg", "data":
               base64.b64encode(open(m, "rb").read()).decode()}}]}}]}
        e404 = ia.ErreurIA("inconnu")
        e404.code = 404
        with mock.patch.object(ia, "_http", side_effect=[e404, rep]) as h:
            r, c = MI.creer(dict(MI.fiche_vide(), phrase="à la manière de Beethoven", duree=5, instrumental=True, moteur="lyria"),
                            os.path.join(d, "s.mp3"), {"clef_gemini": "K"})
        self.assertAlmostEqual(moteur.sonder(r)["duree"], 5, delta=0.3)
        url, corps = h.call_args[0][:2]
        self.assertNotIn("K", url.split("models/")[1].replace("lyria", ""))
        self.assertIn("lyria-3-pro", url)                                             # 1.4.244 : Lyria 3.5 d'abord (le moteur validé)
        t = corps["contents"][0]["parts"][0]["text"]
        self.assertIn("Instrumental only", t)
        self.assertNotIn("eethoven", t)
        rec = MI.recette(dict(MI.fiche_vide(), moteur="lyria"), c)
        self.assertNotIn("moteur", rec["fiche"])                                      # refaire ne relance jamais un moteur payant

    def test_erreurs(self):
        with self.assertRaises(ia.ErreurIA):
            MC.musique("x", "/tmp/x.mp3", 30, {})
        with self.assertRaises(ia.ErreurIA) as e:
            MC._son({"candidates": [{"finishReason": "SAFETY"}]})
        self.assertIn("SAFETY", str(e.exception))
        e500 = ia.ErreurIA("panne")
        e500.code = 500
        with mock.patch.object(ia, "_http", side_effect=e500) as h, self.assertRaises(ia.ErreurIA):
            MC.musique("x", "/tmp/x.mp3", 30, {"clef_gemini": "K"})
        self.assertEqual(h.call_count, 1)                                             # jamais deux envois payants

    def test_prix_sur_le_bouton(self):
        from app.dialogues_musique_ia import choix_moteur_musique
        vu = []
        with mock.patch("app.packs_ia.modele_actif", return_value="musique_x"):
            c = choix_moteur_musique({"clef_gemini": "K"}, lambda k, p: vu.append((k, p)))
            self.assertEqual(choix_moteur_musique({}, lambda k, p: None).count(), 1)
        self.assertEqual(vu, [("", "0,08")])                                          # gratuit d'office
        c.setCurrentIndex(1)
        self.assertEqual(vu[-1], ("lyria", "0,08"))                                   # 1.4.244 : Lyria 3.5 reste le « Lyria » habituel
        c.setCurrentIndex(2)
        self.assertEqual(vu[-1], ("lyria4", "0,10"))                                  # Lyria 4 : une ligne à part


if __name__ == "__main__":
    unittest.main()
