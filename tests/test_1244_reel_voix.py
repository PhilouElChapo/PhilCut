"""1.4.151 (Philippe, 15/12 22h18 : « le mode 2 doit être fait ») : assistant « Reel d'après ma voix » : voix coupée et mise
à plat, plans (IA ou règles), cadres de verre, grille, pages, vieille télévision, sous-titres parlés, bruitages, musique."""
import os, shutil, sys, tempfile, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import export, moteur, reel_rendu as R, reel_voix as RV, titres as T
from app.projet import Projet

PHRASE = ("Et si je vous disais que voler coûte moins cher ? Il faut trois choses. Un avion, une piste, et du courage. "
          "Euh le Cessna, le Piper, le Robin. Voilà le vrai secret : la passion. Abonnez-vous !")


def mots_factices():
    out, t = [], 0.4
    for w in PHRASE.split():
        out.append([round(t, 3), round(t + 0.26, 3), w])
        t += 0.32 + (1.1 if w.endswith(("?", ".")) else 0)
    return out


def faux_transcrire(projet, params, langue, prog, arret, piste, ids):
    projet.media(ids[0])["mots"] = mots_factices()
    return 1


class Briques(unittest.TestCase):
    def test_normaliser(self):
        ms = [{"t0": a, "t1": b, "mot": w} for a, b, w in mots_factices()]
        prep = {"mots": ms, "apres": ms[-1]["t1"] + 0.3}
        p = RV.normaliser([{"t0": 0.3, "t1": 3, "genre": "hote"}, {"t0": 3, "t1": 5, "genre": "hote"},
                           {"t0": 5, "t1": 8, "genre": "cartes", "items": [{"t": 7, "nom": "Cessna"}, {"t": 6, "nom": "Piper"}]},
                           {"t0": 8, "t1": 9, "genre": "inconnu"}, {"t0": 9, "t1": 30, "genre": "grand"}], prep, True)
        self.assertEqual(p[0]["t0"], 0.0)
        self.assertAlmostEqual(p[-1]["t1"], prep["apres"])
        self.assertTrue(all(a["t1"] == b["t0"] for a, b in zip(p, p[1:])))
        self.assertEqual([x["genre"] for x in p], ["hote", "plan", "cartes", "plan", "grand"])   # jamais deux présentateurs
        self.assertEqual([it["nom"] for it in p[2]["items"]], ["Piper", "Cessna"])
        self.assertEqual(p[2]["items"][0]["t"], p[2]["t0"])
        self.assertTrue(p[-1]["mot"] and " " not in p[-1]["mot"])
        sans = RV.normaliser([{"t0": 0, "t1": 3, "genre": "hote"}], prep, False)
        self.assertEqual(sans[0]["genre"], "plan")
        # chaque coupe tombe une image avant un mot quand un mot est proche
        mots_t0 = [m["t0"] for m in ms]
        self.assertTrue(any(any(abs(a["t0"] - (x - 1 / 30)) < 0.002 for x in mots_t0) for a in p[1:]))

    def test_plan_simple_et_ia(self):
        ms = [{"t0": a, "t1": b, "mot": w} for a, b, w in mots_factices()]
        prep = {"mots": ms, "apres": ms[-1]["t1"] + 0.3}
        plans = RV.plan_simple(prep, hote_ok=True)
        genres = {p["genre"] for p in plans}
        self.assertEqual(plans[0]["genre"], "machine")
        self.assertIn("hote", genres)
        self.assertIn("plan", genres)
        rep = ('{"plans": [{"t0": 0, "t1": 3, "genre": "machine", "texte": "ET SI"}, {"t0": 3, "t1": 6, "genre": "plan", '
               '"plan": {"source": "rush", "rush": "m:x", "recherche": "plane"}, "liste": true, "bascules": ["avion,"]}]}')
        plans, comment = RV.planifier(prep, {}, [], False, "", demander=lambda c, t: rep)
        self.assertEqual(comment, "ia")
        self.assertEqual(plans[1]["plan"]["source"], "pexels")
        lignes = RV.tableau(plans)
        self.assertEqual(lignes[0]["texte"], "ET SI")
        RV.modifier(plans[1], "plan", "airport runway")
        self.assertEqual(plans[1]["plan"]["recherche"], "airport runway")

    def test_titres_voix_etiquette(self):
        t = {"texte": "un avion", "debut": 5.0, "fin": 6.0, "x": 0.5, "y": 0.8, "taille": 0.7, "couleur": "#E6E6E6",
             "police": "Poppins", "animation": "voix", "mots_t": [[5.0, "un", ""], [5.3, "avion", "cle"], [5.6, "piste", "bascule"]],
             "couleur2": "#FFD23F", "effet_texte": "halo", "gras": False}
        ev = T._evenements(t, 1080, 1920, 30)[0]
        self.assertIn("\\b1", ev)                         # mot-clef en gras
        self.assertIn("\\fscy0", ev)                      # bascule
        self.assertIn("&H003FD2FF", ev)                  # couleur d'accent (BGR)
        e = {"texte": "le vrai secret", "debut": 1, "fin": 2, "style": "etiquette", "effet_texte": "boite",
             "couleur2": "#E8322B", "italique": True}
        self.assertIn("\\3c&H002B32E8", T.tags_effet(e, 40, 1000))
        p = Projet("x", "9:16")
        p.ajouter_titre("a b", 10.0, 12.0, animation="voix", mots_t=[[10.5, "a", ""], [11.0, "b", ""]])
        ex = export.extrait(p, 9.0, 12.0)
        self.assertEqual([m[0] for m in ex.titres[0]["mots_t"]], [1.5, 2.0])   # les mots suivent le décalage

    def test_rendus(self):
        d = tempfile.mkdtemp(prefix="philcut-t1244r-")
        try:
            src = os.path.join(d, "b.mp4")
            moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x180:d=2:r=25", "-pix_fmt", "yuv420p", src])
            for fmt in RV.FORMATS:
                L, H = R.tailles(fmt, 0.25)
                for f, appel in (("verre", lambda s: R.plan_verre(s, src, 0.5, 0.5, L, H, coup_genre="negatif")),
                                 ("liste", lambda s: R.plan_verre(s, src, 0.0, 0.4, L, H, liste=True)),
                                 ("machine", lambda s: R.page_machine(s, 0.3, L, H)),
                                 ("grand", lambda s: R.page_grand(s, 0.3, L, H, coup_genre="stroboscope")),
                                 ("cartes", lambda s: R.page_cartes(s, 0.5, L, H, [(0, src, 0.2), (0.2, None, 0)])),
                                 ("tele", lambda s: R.plan_tele(s, src, 0.0, 0.4, L, H))):
                    s = os.path.join(d, f"{f}_{fmt[0]}.mp4")
                    appel(s)
                    info = moteur.sonder(s)
                    self.assertGreater(float(info.get("duree") or 0), 0.2, f)
        finally:
            shutil.rmtree(d, ignore_errors=True)


class Montage(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1244-")
        self.video = os.path.join(self.d, "voix.mp4")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=640x360:d=24:r=25", "-f", "lavfi", "-i",
                       "sine=f=220:d=24", "-shortest", "-pix_fmt", "yuv420p", "-c:a", "aac", self.video])
        self.broll = os.path.join(self.d, "avion.mp4")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "smptebars=s=640x360:d=4:r=25", "-pix_fmt", "yuv420p", self.broll])

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def outils(self):
        return {"chercher": lambda q: [{"url": "u" + q, "titre": "", "auteur": "x", "licence": "", "page": "", "source": "pexels"}],
                "telecharger": lambda r: {"chemin": self.broll}}

    def test_preparer_rendre_monter(self):
        prep = RV.preparer(self.video, {}, os.path.join(self.d, "travail"), transcrire=faux_transcrire)
        self.assertLess(prep["apres"], prep["avant"] - 2)
        self.assertNotIn("Euh", [m["mot"] for m in prep["mots"]])
        self.assertTrue(os.path.exists(prep["voix"]) and os.path.exists(prep["video"]))
        self.assertAlmostEqual(float(moteur.sonder(prep["voix"])["duree"]), prep["apres"], delta=0.3)
        plans = RV.plan_simple(prep, hote_ok=True)
        plans[2].update(genre="cartes", items=[{"t": plans[2]["t0"], "nom": "Cessna", "recherche": "cessna"}])
        plans = RV.normaliser(plans, prep, True)
        rem = RV.sourcer(plans, {}, [], os.path.join(self.d, "images"), False, "9:16", **self.outils())
        self.assertEqual(rem, [])
        RV.hotes(plans, prep, "video", {}, self.d)
        RV.rendre(plans, os.path.join(self.d, "travail"), "9:16", 0.25)
        self.assertTrue(all(os.path.exists(p["rendu"]) for p in plans))
        musique = os.path.join(self.d, "m.wav")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=440:d=30", musique])
        projet = Projet("Reel voix", "9:16")
        res = RV.construire(projet, prep, plans, {"musique": musique})
        self.assertEqual(res["plans"], len(plans))
        self.assertGreater(res["sons"], 2)
        self.assertTrue(any(t.get("animation") == "voix" for t in projet.titres))
        self.assertTrue(any(t.get("police") == "Courier Prime" for t in projet.titres))
        self.assertTrue(any(c.get("nom") == "Musique" for c in projet.clips))
        png = export.image_rendue(projet, plans[1]["t0"] + 0.3, os.path.join(self.d, "im.png"), largeur=270)
        self.assertGreater(os.path.getsize(png), 1000)
        n_t = len(projet.titres)
        RV.construire(projet, prep, plans, {"taille_textes": 1.2})         # reconstruire ne double rien
        self.assertLessEqual(len(projet.titres), n_t)
        n, prix, nom, s, ph = RV.devis(plans, {}, False, "photo")
        self.assertEqual(n, 0)

    def test_photo_qui_parle(self):
        prep = RV.preparer(self.video, {}, os.path.join(self.d, "travail"), transcrire=faux_transcrire)
        plans = RV.normaliser([{"t0": 0, "t1": 3, "genre": "hote"}, {"t0": 3, "t1": 60, "genre": "grand", "mot": "X"}], prep, True)
        n, prix, nom, s, ph = RV.devis(plans, {}, False, "photo")
        self.assertGreater(ph, 0)
        vus = []

        def faux_levres(params, ident, son, sortie, image=None, progression=None, arret=None):
            vus.append((ident, image))
            shutil.copy(self.broll, sortie)
            return sortie
        RV.hotes(plans, prep, "photo", {}, self.d, photo="moi.jpg", fabriquer=faux_levres)
        self.assertEqual(vus, [(RV.MOTEUR_LEVRES, "moi.jpg")])
        self.assertTrue(os.path.exists(plans[0]["hote_fichier"]))

    def test_fenetre(self):
        from app.dialogues_reel_voix import DialogueReelVoix

        class Faux:
            ajoutes = []

            def ajouter_onglet(self, p):
                self.ajoutes.append(p)
        f = Faux()
        dlg = DialogueReelVoix(None, {}, None)
        dlg.fenetre = f
        dlg._test_oui = True
        dlg.c_voix.insertItem(0, "voix", self.video)
        dlg.c_voix.setCurrentIndex(0)
        dlg.c_hote.setCurrentIndex(1)
        dlg.x_ia.setChecked(False)
        t = dlg.preparer(transcrire=faux_transcrire)
        t.wait(60000)
        t0 = time.time()
        while not dlg.prep and time.time() - t0 < 30:
            app.processEvents()
        self.assertTrue(dlg.prep)
        t = dlg.proposer(demander=lambda c, x: '{"plans": [{"t0": 0, "t1": 3, "genre": "machine", "texte": "ET SI"},'
                                                 '{"t0": 3, "t1": 6, "genre": "hote"},'
                                                 '{"t0": 6, "t1": 60, "genre": "plan", "plan": {"recherche": "plane"}}]}')
        t.wait(20000)
        t0 = time.time()
        while not dlg.plans and time.time() - t0 < 20:
            app.processEvents()
        self.assertEqual(dlg.table.rowCount(), 3)
        dlg.table.item(0, 2).setText("bonjour")
        self.assertEqual(dlg.plans[0]["texte"], "BONJOUR")
        dlg.monter(echelle=0.2, outils={"sourcer": self.outils()})
        t0 = time.time()
        while not f.ajoutes and time.time() - t0 < 120:
            app.processEvents()
            time.sleep(0.02)
        self.assertEqual(len(f.ajoutes), 1, dlg.etat.text())
        self.assertTrue(f.ajoutes[0].nom.endswith("v1"))
        self.assertTrue(any(x.get("texte") == "BONJOUR" for x in f.ajoutes[0].titres))


class Micro(unittest.TestCase):
    """1.4.152 (Philippe, 16/12) : enregistrer la voix au micro et la nettoyer dans l'Atelier son, depuis la fenêtre."""

    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1244m-")
        self.prise = os.path.join(self.d, "prise.wav")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=220:d=3", "-ar", "48000", self.prise])

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_prise_et_atelier(self):
        from app.dialogues_reel_voix import DialogueReelVoix
        dlg = DialogueReelVoix(None, {}, None)
        self.assertTrue(dlg.b_micro.isEnabled())
        # prise brute
        self.assertEqual(dlg.utiliser_prise(self.prise, []), self.prise)
        self.assertEqual(dlg.c_voix.currentData(), self.prise)
        self.assertTrue(dlg.b_nettoyer.isEnabled())
        # prise améliorée : le son est écrit à côté
        t = dlg.utiliser_prise(self.prise, ["a_narration"])
        t.wait(60000)
        t0 = time.time()
        while not dlg.c_voix.currentData().endswith("_reel.wav") and time.time() - t0 < 20:
            app.processEvents()
        sortie = dlg.c_voix.currentData()
        self.assertTrue(sortie.endswith("_reel.wav") and os.path.getsize(sortie) > 1000)
        # l'Atelier son : le son gardé remplace la voix
        vus = []

        class Faux:
            def __init__(self, parent, chemin, hote, dossier_sortie=None):
                vus.append((chemin, hote.titre))
                self.hote = hote
        d = dlg.nettoyer(ouvrir=Faux)
        self.assertEqual(vus, [(sortie, "Voix du reel")])
        net = os.path.join(self.d, "net.wav")
        shutil.copy(self.prise, net)
        d.hote.garder(net)
        self.assertEqual(dlg.c_voix.currentData(), net)
        self.assertIsNone(dlg.prep)
        # une vidéo ne s'ouvre pas dans l'Atelier son
        dlg.c_voix.insertItem(0, "v", os.path.join(self.d, "x.mp4"))
        dlg.c_voix.setCurrentIndex(0)
        self.assertFalse(dlg.b_nettoyer.isEnabled())

    def test_fenetre_enregistrement(self):
        from app.dialogues_reel_voix import DialogueReelVoix
        from PySide6.QtWidgets import QDialogButtonBox

        class Faux:
            def __init__(self, chemin):
                from PySide6.QtWidgets import QDialogButtonBox as B
                self.bb = B(B.Ok | B.Cancel)
                self.chemin, self.effets, self._apres = chemin, [], None

            def setWindowTitle(self, t):
                self.titre = t
        f = Faux(self.prise)
        dlg = DialogueReelVoix(None, {}, None)
        self.assertEqual(dlg.enregistrer(dialogue=f), self.prise)
        self.assertEqual(f.bb.button(QDialogButtonBox.Ok).text(), "Utiliser pour le reel")
        self.assertEqual(dlg.c_voix.currentData(), self.prise)


class Camera(unittest.TestCase):
    """1.4.152 (Philippe, 16/12 : « prévoir l'enregistrement par caméra ordi ») : se filmer pour les deux reels."""

    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1244c-")
        self.prise = os.path.join(self.d, "camera.mp4")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x180:d=2:r=25", "-f", "lavfi", "-i",
                       "sine=f=220:d=2", "-shortest", "-pix_fmt", "yuv420p", "-c:a", "aac", self.prise])

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_fenetre_sans_camera(self):
        from unittest import mock
        from app import dialogues_camera as DC, dialogues_voix as DV
        # sans système son (atelier de test), lister les micros plante Qt : on donne des listes vides
        with mock.patch.object(DV, "micros", lambda: ([], None)), mock.patch.object(DC, "cameras", lambda: ([], None)):
            d = DC.DialogueCamera(None, {})
        app.processEvents()
        self.assertFalse(d.b_rec.isEnabled())
        self.assertFalse(d.c_camera.isEnabled())
        self.assertEqual(d.c_amelioration.currentData(), "a_studio")
        d.reject()

    def test_amelioration_son_seul(self):
        from app.dialogues_camera import ameliorer_video
        s = ameliorer_video(self.prise, ["a_narration"], os.path.join(self.d, "net.mp4"))
        a, b = moteur.sonder(self.prise), moteur.sonder(s)
        self.assertAlmostEqual(float(b["duree"]), float(a["duree"]), delta=0.2)
        self.assertEqual((b.get("largeur"), b.get("hauteur")), (a.get("largeur"), a.get("hauteur")))

    def _faux(self, effets):
        class Faux:
            pass
        f = Faux()
        f.chemin, f.effets = self.prise, effets
        return f

    def test_reel_voix_et_face(self):
        from app.dialogues_reel_voix import DialogueReelVoix
        from app.dialogues_reel_face import DialogueReelFace
        dv = DialogueReelVoix(None, {}, None)
        self.assertIsNone(dv.filmer(dialogue=self._faux([])))
        self.assertEqual(dv.c_voix.currentData(), self.prise)
        self.assertEqual(dv.c_hote.currentData(), "video")             # la prise sert de présentateur
        self.assertFalse(dv.b_nettoyer.isEnabled())
        df = DialogueReelFace(None, {}, None)
        t = df.filmer(dialogue=self._faux(["a_narration"]))
        t.wait(60000)
        t0 = time.time()
        while not (df.c_video.currentData() or "").endswith("_reel.mp4") and time.time() - t0 < 20:
            app.processEvents()
        self.assertTrue(df.c_video.currentData().endswith("_reel.mp4"))


if __name__ == "__main__":
    unittest.main()
