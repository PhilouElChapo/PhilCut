"""1.4.242 (Philippe, 01/01/2027 : « ACE Music à mettre », « l'intégrer tout de suite ») : ACE Music V1 Flash sur ce poste, par acemusic.cpp.
Le moteur n'est pas lancé ici (il pèse 6 Go de modèle) : on vérifie la demande et la commande. L'essai réel tourne dans le workflow
« Moteur ACE Music » (outils_dev/essai_acemusic.py)."""
import json, os, sys, tempfile, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
commun.application()
from app import creatif as C, moteur, packs_ia as P

CLE = "chanson_ace_music"
ROLES = {"lm": "lm.gguf", "dit": "dit.gguf", "decoder": "dec.gguf"}
M = {"genre": "chanson", "nom": "Chansons complètes ACE Music V1 Flash", "moteur": "acemusic", "moteur_gpu": "acemusic_gpu", "fichiers": []}


class Base(unittest.TestCase):
    def setUp(self):
        self.ancien = os.environ.get("PHILCUT_IA_DOSSIER")
        os.environ["PHILCUT_IA_DOSSIER"] = tempfile.mkdtemp(prefix="philcut-t1312-")
        d = P.dossier_modele(CLE)
        os.makedirs(d, exist_ok=True)
        for n in ROLES.values():
            open(os.path.join(d, n), "wb").close()
        P._noter(CLE, {"genre": "chanson", "nom": M["nom"], "fichiers": list(ROLES.values()), "roles": ROLES, "date": time.strftime("%Y-%m-%d")})
        self.p = mock.patch.object(P, "modeles", lambda genre=None, avec_essai=False: {CLE: M} if genre in (None, "chanson") else {})
        self.p.start()

    def tearDown(self):
        self.p.stop()
        if self.ancien is None:
            os.environ.pop("PHILCUT_IA_DOSSIER", None)
        else:
            os.environ["PHILCUT_IA_DOSSIER"] = self.ancien


class TestMoteur(Base):
    def test_demande_et_commande(self):
        vu = {}

        def lancer(genre, args, *a, **k):
            vu.update(genre=genre, args=args, req=json.load(open(args[args.index("--request") + 1], encoding="utf-8")))
            moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "sine=d=2", args[args.index("--out") + 1]])
            return []
        sortie = os.path.join(tempfile.mkdtemp(), "s.mp3")
        with mock.patch.object(C, "_lancer", lancer), mock.patch.object(C, "_moteur", lambda g, gg, *a: g):
            C.musique("warm folk", sortie, 95, {}, instrumental=False, paroles="[verse]\nLe ciel de Cannes", bpm=100,
                      options={"keyscale": "G major"})
        self.assertTrue(os.path.exists(sortie))
        self.assertEqual(vu["genre"], "acemusic")
        a = vu["args"]
        self.assertEqual(os.path.basename(a[a.index("--lm") + 1]), "lm.gguf")
        self.assertEqual(os.path.basename(a[a.index("--decoder") + 1]), "dec.gguf")
        r = vu["req"]
        self.assertEqual((r["caption"], r["duration"], r["bpm"], r["keyscale"], r["output_format"]), ("warm folk", 95.0, 100, "G major", "mp3"))
        self.assertIn("Le ciel de Cannes", r["lyrics"])

    def test_instrumental_et_refus_du_morceau_de_depart(self):
        vu = {}

        def lancer(genre, args, *a, **k):
            vu["req"] = json.load(open(args[args.index("--request") + 1], encoding="utf-8"))
            open(args[args.index("--out") + 1], "wb").write(b"x")
        with mock.patch.object(C, "_lancer", lancer), mock.patch.object(C, "_moteur", lambda g, gg, *a: g):
            C.musique("calm piano", os.path.join(tempfile.mkdtemp(), "s.mp3"), 5, {}, cle=CLE)
            self.assertEqual((vu["req"]["lyrics"], vu["req"]["duration"]), ("", 10.0))
            self.assertIn("instrumental", vu["req"]["caption"])
            with self.assertRaises(C.ErreurCreatif):
                C.musique("x", os.path.join(tempfile.mkdtemp(), "s.mp3"), 30, {}, options={"source": "/tmp/a.mp3"})

    def test_modele_incomplet(self):
        os.remove(os.path.join(P.dossier_modele(CLE), "dit.gguf"))
        with self.assertRaises(C.ErreurCreatif):
            C.musique_acemusic("x", "/tmp/x.mp3", 10, {}, True, "", "fr", 0, None, lambda: False, CLE, M)


class TestChoix(Base):
    def test_seul_installe_il_fait_la_musique(self):
        self.assertEqual(P.modele_actif("musique", {}), CLE)
        self.assertEqual(P.executable("acemusic").rsplit(os.sep, 1)[-1].split(".")[0], "am-synth")
        self.assertIn("chanson", P.GENRES)

    def test_dans_la_fabrique(self):
        from app.dialogues_musique_ia import DialogueFabriqueMusique
        fm = DialogueFabriqueMusique(None, {})
        self.assertGreaterEqual(fm.modele_local.findData(CLE), 0)
        fm.modele_local.setCurrentIndex(fm.modele_local.findData(CLE))
        fm._modele_change()
        self.assertEqual(fm.params["ia_locale_modeles"]["musique"], CLE)
        b = os.path.join(tempfile.mkdtemp(), "b.mp3")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "sine=d=2", b])
        fm._fini(dict(fm.fiche(), moteur=""), (b, {"caption": "x"}), None)
        self.assertIn("ACE Music (acemusic.ai)", fm.info.text())               # la licence demande son nom et son lien
        fm.done(0)


class TestCatalogue(unittest.TestCase):
    def test_genre_a_part_et_moteur_garde(self):
        sys.path.insert(0, os.path.join(commun.RACINE, "outils_dev"))
        import moteurs_creatifs as MC
        nom, genre, parts, opts = MC.MODELES[CLE]
        self.assertEqual(genre, "chanson")                                      # les versions d'avant ne le proposent pas
        self.assertEqual((opts["moteur"], opts["moteur_gpu"]), ("acemusic", "acemusic_gpu"))
        self.assertEqual([r for r, _d, _v in parts], ["lm", "dit", "decoder"])
        self.assertIn("acemusic.ai", opts["note"])


if __name__ == "__main__":
    unittest.main()
