"""1.4.241 (Philippe, 01/01/2027 : « Lyria à intégrer », « moteur et pistes séparées ») : Lyria 4 sur la clef Gemini, retouches et pistes.
1.4.244 (« mes anciens moteurs gardés en préférentiel ») : Lyria 3.5 reste le moteur par défaut, Lyria 4 seulement quand on le choisit.
Pas de vraie clef ici : Google est remplacé par une réponse de la forme documentée (parts : texte, puis son + thoughtSignature)."""
import base64, json, os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
commun.application()
from app import ia, moteur, musique_cloud as MC, registre_ia as REG

PARAMS = {"clef_gemini": "AIza-test"}


def mp3(d, nom="s.mp3", duree=50):
    f = os.path.join(d, nom)
    moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", f"sine=f=330:d={duree}", "-c:a", "libmp3lame", f])
    return f


class FauxGoogle:
    """Enregistre chaque demande et rend un MP3 de 50 s, avec une signature différente à chaque fois."""
    def __init__(self, d):
        self.demandes, self.son = [], base64.b64encode(open(mp3(d), "rb").read()).decode()

    def __call__(self, url, corps=None, entetes=None, methode=None, delai=None):
        self.demandes.append((url, corps))
        return {"candidates": [{"content": {"parts": [{"text": "[Verse] la la"},
                                                      {"inlineData": {"mimeType": "audio/mpeg", "data": self.son},
                                                       "thoughtSignature": f"sig{len(self.demandes)}"}]}}]}


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.g = FauxGoogle(self.d)
        self.p = mock.patch.object(ia, "_http", self.g)
        self.p.start()

    def tearDown(self):
        self.p.stop()


class TestMorceau(Base):
    def test_lyria_35_par_defaut_jamais_retouchable(self):
        self.assertEqual(REG.modeles("musique_lyria", {})[0], "lyria-3.5")
        self.assertEqual((MC.PRIX, MC.PRIX_4), (0.08, 0.10))
        s = os.path.join(self.d, "m35.mp3")
        MC.musique("warm acoustic folk", s, 40, PARAMS)
        self.assertIn("/models/lyria-3.5:generateContent", self.g.demandes[0][0])
        self.assertFalse(MC.retouchable(s))

    def test_lyria_4_choisi_et_son_garde_pour_retoucher(self):
        s = os.path.join(self.d, "m.mp3")
        MC.musique("warm acoustic folk", s, 40, PARAMS, instrumental=True, quatre=True)
        self.assertIn("/models/lyria-4:generateContent", self.g.demandes[0][0])
        self.assertTrue(MC.retouchable(s))
        garde = json.load(open(MC.fichier_retouche(s), encoding="utf-8"))
        self.assertEqual((garde["modele"], garde["part"]["thoughtSignature"]), ("lyria-4", "sig1"))
        self.assertAlmostEqual(float(moteur.sonder(s)["duree"]), 40, delta=0.6)            # coupé en fondu à la durée voulue

    def test_retouche_renvoie_le_son_et_la_phrase(self):
        s = os.path.join(self.d, "m.mp3")
        MC.musique("warm acoustic folk", s, 40, PARAMS, quatre=True)
        r = MC.retoucher(s, MC.phrase_retouche("retirer", "batterie"), os.path.join(self.d, "r.mp3"), PARAMS)
        url, corps = self.g.demandes[1]
        self.assertIn("/models/lyria-4:generateContent", url)
        parts = corps["contents"][0]["parts"]
        self.assertEqual(parts[0]["thoughtSignature"], "sig1")
        self.assertIn("Remove the drums and percussion", parts[1]["text"])
        self.assertTrue(MC.retouchable(r))                                              # la retouche se retouche à son tour
        self.assertEqual(json.load(open(MC.fichier_retouche(r)))["part"]["thoughtSignature"], "sig2")

    def test_pistes_une_demande_par_instrument(self):
        s = os.path.join(self.d, "m.mp3")
        MC.musique("rock", s, 40, PARAMS, quatre=True)
        out = MC.pistes(s, ["voix", "batterie"], self.d, PARAMS)
        self.assertEqual(sorted(out), ["batterie", "voix"])
        self.assertTrue(all(os.path.exists(f) for f in out.values()))
        self.assertEqual(len(self.g.demandes), 3)
        self.assertIn("Isolate the lead and backing vocals", self.g.demandes[1][1]["contents"][0]["parts"][1]["text"])

    def test_morceau_sans_fichier_garde_refuse(self):
        f = mp3(self.d, "vieux.mp3", 5)
        with self.assertRaises(ia.ErreurIA):
            MC.retoucher(f, "x", os.path.join(self.d, "r.mp3"), PARAMS)
        self.assertEqual(self.g.demandes, [])                                           # rien n'est envoyé, rien n'est payé


class TestPhrases(unittest.TestCase):
    def test_en_positif(self):
        for a in ("isoler", "retirer", "ajouter"):
            t = MC.phrase_retouche(a, "cordes")
            self.assertIn("strings", t)
            self.assertNotRegex(t.lower(), r"\b(no|not|don't|never|without)\b")
        self.assertIn("Swap the brass for a soft cello", MC.phrase_retouche("remplacer", "cuivres", "a soft cello"))


class TestFenetres(unittest.TestCase):
    def test_choix_et_prix(self):
        from app.dialogues_lyria import ChoixRetoucheLyria
        d = ChoixRetoucheLyria(None, True)
        self.assertEqual(d.b_ok.text(), "Faire 3 piste(s) (0,30 $)")
        d.cases["cordes"].setChecked(True)
        self.assertEqual(d.b_ok.text(), "Faire 4 piste(s) (0,40 $)")
        d.show()
        self.assertLessEqual(d.sizeHint().width(), 1024)
        r = ChoixRetoucheLyria(None, False)
        self.assertEqual(r.b_ok.text(), "Retoucher (0,10 $)")
        r.show()
        r.c_action.setCurrentIndex(r.c_action.findData("remplacer"))
        self.assertTrue(r.e_par.isVisible())
        r._test_sans_confirmation = True
        r._valider()
        self.assertIn("remplacer", r.manque.text())

    def test_boutons_dans_la_fabrique(self):
        from app.dialogues_musique_ia import DialogueFabriqueMusique
        d = tempfile.mkdtemp()
        g = FauxGoogle(d)
        s = os.path.join(d, "m.mp3")
        with mock.patch.object(ia, "_http", g):
            MC.musique("folk", s, 40, PARAMS, quatre=True)
        fm = DialogueFabriqueMusique(None, dict(PARAMS))
        self.assertGreaterEqual(fm.moteur_m.findData("lyria4"), 0)
        fm._fini(dict(fm.fiche(), moteur="lyria4"), (s, {"caption": "x"}), None)
        textes = [fm.actions.itemAt(i).widget().text() for i in range(fm.actions.count())]
        self.assertIn("Retoucher un instrument (Lyria, 0,10 $)…", textes)
        self.assertIn("Pistes séparées (Lyria, 0,10 $ la piste)…", textes)
        fm._fini_lyria(True, {"voix": s, "batterie": s}, None)                        # pistes prêtes : une à écouter par instrument
        textes = [fm.actions.itemAt(i).widget().text() for i in range(fm.actions.count())]
        self.assertIn("Ecouter : Batterie", textes)
        self.assertIn("Revenir au morceau entier", textes)
        fm.done(0)


if __name__ == "__main__":
    unittest.main()
