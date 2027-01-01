"""1.4.245 (Philippe, 01/01/2027) : ménage à 45 jours, créations de l'assistant comprises ; tout PhilCut sur un disque externe et retour."""
import json, os, sys, tempfile, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import bibliotheque_creations as B, config, creations as CR, emporter as E
from app.widgets import debordements


def ecrire(p, texte="x"):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(texte)
    return p


def vieillir(d, jours):
    t = time.time() - jours * 86400
    for x, _s, fs in os.walk(d):
        for f in fs:
            os.utime(os.path.join(x, f), (t, t))


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1321-")
        self.ici("A")

    def ici(self, poste):
        """Le poste A, puis le poste B : chacun ses données."""
        D = os.path.join(self.d, poste, "donnees")
        os.makedirs(D, exist_ok=True)
        if hasattr(self, "_m"):
            self._m.stop()
        self._m = mock.patch.object(config, "dossier_donnees", lambda: D)
        self._m.start()
        self.addCleanup(mock.patch.stopall)
        return D


class Menage(Base):
    def test_dossiers_de_l_assistant(self):
        r = CR.dossier_sequences()
        for n, j in (("vieux", 60), ("recent", 3), ("dans_un_projet", 60)):
            ecrire(os.path.join(r, n, "plan01.mp4"), "v" * 100)
            vieillir(os.path.join(r, n), j)
        sert = frozenset({os.path.normcase(os.path.join(r, "dans_un_projet", "plan01.mp4"))})
        self.assertEqual(CR.prevoir(45, sert), (1, 100))
        self.assertTrue(os.path.isdir(os.path.join(r, "vieux")))               # prévoir ne supprime rien
        self.assertEqual(CR.nettoyer(45, sert), (1, 100))
        self.assertEqual(sorted(os.listdir(r)), ["dans_un_projet", "recent"])
        self.assertEqual(CR.nettoyer(0, sert), (0, 0))

    def test_45_jours_une_seule_fois(self):
        p = {"creations_purge_jours": 90}
        self.assertEqual(CR.duree(p), 45)
        p["creations_purge_jours"] = 90                                          # choisi ensuite : respecté
        self.assertEqual(CR.duree(p), 90)
        self.assertEqual(CR.duree({"creations_purge_jours": 0}), 0)
        self.assertEqual(CR.duree({}), 45)

    def test_voisins_des_projets_recents(self):
        v = ecrire(os.path.join(self.d, "r.mp4"))
        ecrire(os.path.join(self.d, "p", "a.philcut"), json.dumps({"medias": []}))
        ecrire(os.path.join(self.d, "p", "b.philcut"), json.dumps({"medias": [{"chemin": v}]}))
        self.assertIn(os.path.normcase(v), CR.en_usage({"recents": [os.path.join(self.d, "p", "a.philcut")]}))

    def test_premiere_fois_montree(self):
        from app.fenetre import Fenetre
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        f.params.pop("creations_purge_accord", None)
        v = os.path.join(CR.dossier_sequences(), "vieux")
        ecrire(os.path.join(v, "x.mp4"))
        vieillir(v, 60)
        f._test_menage = ""
        f.nettoyer_creations().wait(5000)
        app.processEvents()
        self.assertTrue(os.path.isdir(v))
        f._test_menage = "oui"
        f.nettoyer_creations().wait(5000)
        fin = time.time() + 6
        while os.path.isdir(v) and time.time() < fin:
            app.processEvents()
            time.sleep(0.02)
        self.assertFalse(os.path.isdir(v))


class Disque(Base):
    def poste_a(self):
        D = config.dossier_donnees()
        self.params = type("P", (dict,), {"enregistrer": lambda s: None})(machine="A", clef_fal="SECRET-FAL", langue="fr", theme="clair")
        video = ecrire(os.path.join(self.d, "A", "films", "vol.mp4"), "v" * 5000)
        plan = ecrire(os.path.join(D, "sequences", "s1", "plan01.mp4"), "p" * 300)
        ecrire(os.path.join(D, "sequences", "s1", "sequence.json"), json.dumps({"plans": [{"fichier": plan}], "texte": "a/b reste"}))
        ecrire(os.path.join(D, "parametres.json"), json.dumps(dict(self.params)))
        ecrire(os.path.join(D, "coffre.json"), "SECRET-FAL")
        ecrire(os.path.join(D, "ia", "modeles", "gros.bin"), "m" * 900)
        ecrire(os.path.join(D, "journaux", "j.txt"), "j")
        B.garder(self.params, "lieu", "Restaurant", "l'entrée", {"image1": video})
        pr = ecrire(os.path.join(self.d, "A", "docs", "film.philcut"), json.dumps({"medias": [{"chemin": video}, {"chemin": plan}, {"chemin": "/absent.mp4"}]}))
        self.params["recents"] = [pr]
        return D, video, plan, pr

    def test_aller_retour(self):
        D, video, plan, pr = self.poste_a()
        disque = os.path.join(self.d, "disque")
        os.makedirs(disque)
        r = E.emporter(self.params, disque)
        self.assertFalse(r["rates"])
        tout = [os.path.join(x, f) for x, _s, fs in os.walk(disque) for f in fs]
        for f in tout:
            with open(f, encoding="utf-8") as g:
                self.assertNotIn("SECRET", g.read(), f)
        self.assertFalse([f for f in tout if "gros.bin" in f or "journaux" in f or f.endswith(".part")])
        self.assertEqual(E.emporter(self.params, disque)["copies"], 0)          # rien de changé : rien de recopié
        # l'autre ordinateur ; le premier n'existe pas là-bas
        os.rename(os.path.join(self.d, "A"), os.path.join(self.d, "A_ailleurs"))
        D2 = self.ici("B")
        ecrire(os.path.join(D2, "sequences", "s1", "plan01.mp4"), "déjà là")
        p2 = type("P", (dict,), {"enregistrer": lambda s: None})(machine="B", theme="sombre")
        ou = os.path.join(self.d, "B", "PhilCut")
        r = E.reprendre(p2, disque, ou)
        self.assertFalse(r["rates"])
        self.assertEqual((p2["theme"], p2["machine"], "clef_fal" in p2), ("clair", "B", False))
        with open(os.path.join(D2, "sequences", "s1", "plan01.mp4"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "déjà là")                                  # jamais écrasé
        with open(os.path.join(D2, "sequences", "s1", "sequence.json"), encoding="utf-8") as f:
            s = json.load(f)
        self.assertEqual((s["plans"][0]["fichier"], s["texte"]), (os.path.join(D2, "sequences", "s1", "plan01.mp4"), "a/b reste"))
        self.assertEqual(len(r["projets"]), 1)
        with open(r["projets"][0], encoding="utf-8") as f:
            m = [x["chemin"] for x in json.load(f)["medias"]]
        self.assertTrue(os.path.isfile(m[0]) and m[0].startswith(ou))
        self.assertTrue(m[1].startswith(D2))
        self.assertEqual(m[2], "/absent.mp4")
        self.assertEqual([e["nom"] for e in B.lister(p2, ("lieu",))], ["Restaurant"])
        self.assertEqual(E.reprendre(p2, os.path.join(disque, E.NOM), ou)["ajoutes"], 0)

    def test_chemins_windows(self):
        t = E._traducteur([(r"C:\Users\Phil\AppData\Roaming\PhilCut", "/home/phil/.config/philcut"), (r"D:\Films\vol.mp4", "/home/phil/v.mp4")])
        self.assertEqual(t({"a": [r"c:\users\phil\appdata\roaming\PhilCut\ia_creations\Été.mp3", r"D:\Films\vol.mp4", "bonjour/soir", 3]}),
                         {"a": ["/home/phil/.config/philcut/ia_creations/Été.mp3", "/home/phil/v.mp4", "bonjour/soir", 3]})

    def test_refus(self):
        d = os.path.join(self.d, "rien")
        os.makedirs(d)
        with self.assertRaises(ValueError):
            E.reprendre({}, d, d)
        ecrire(os.path.join(d, "manifeste.json"), json.dumps({"philcut_emporte": 1, "donnees": "/x", "partage": "/x", "videos": {"/a": "../../mal"}}))
        with self.assertRaises(ValueError):                                      # jamais hors du dossier
            E.reprendre({}, d, d)
        self.poste_a()
        with mock.patch.object(E.shutil, "disk_usage", return_value=mock.Mock(free=10)), self.assertRaises(ValueError):
            E.emporter(self.params, d)

    def test_fenetre(self):
        from app.dialogues_emporter import DialogueEmporter
        from app.fenetre import Fenetre
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        self.poste_a()
        f.params["recents"] = self.params["recents"]
        d = DialogueEmporter(f)
        d._test_oui = True
        d.show()
        disque = os.path.join(self.d, "d2")
        os.makedirs(disque)
        d.emporter(disque)
        fin = time.time() + 15
        while "✓" not in d.etat.text() and time.time() < fin:
            app.processEvents()
            time.sleep(0.02)
        self.assertIn("✓", d.etat.text())
        self.assertFalse(debordements(d))
        if os.environ.get("PHILCUT_VUE"):
            d.grab().save(os.environ["PHILCUT_VUE"])
        d.hide()


if __name__ == "__main__":
    unittest.main()
