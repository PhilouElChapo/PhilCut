"""1.4.156 (Philippe, 18/12 : « on fait A et C ») : série d'animations explicatives d'après ce qui est dit : plan (IA ou
règles), normalisation, calage sur les coupes, fabrication dans un même style, pose sur le film, fenêtre en 3 étapes."""
import os, shutil, sys, tempfile, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import moteur, serie_animations as S
from app.projet import Projet, fin_clip

PHRASE = ("Bonjour à tous. Premièrement le prix du brevet. Il faut compter 9000 euros en aéroclub. Deuxièmement le temps. "
          "Comptez 45 heures de vol au minimum. Voilà c'est tout pour aujourd'hui")


def mots():
    out, t = [], 0.5
    for w in PHRASE.split():
        out.append({"t0": round(t, 2), "t1": round(t + 0.3, 2), "mot": w})
        t += 0.5 + (2.5 if w.endswith(".") else 0)
    return out


class Briques(unittest.TestCase):
    def test_plan_simple(self):
        ms = mots()
        items = S.plan_simple(ms, ms[-1]["t1"] + 1, "dense")
        self.assertEqual([x["genre"] for x in items][:2], ["titre", "compteur"])     # la 2e carte, trop près, est écartée
        self.assertEqual(items[-1]["valeur"], 45.0)
        self.assertEqual(items[1]["valeur"], 9000.0)
        self.assertTrue(items[0]["titre"].startswith("le prix du brevet"))
        self.assertTrue(all(b["a"] >= a["b"] + S.ECART_MINI - 0.01 for a, b in zip(items, items[1:])))

    def test_normaliser_et_coupes(self):
        items = S.normaliser([{"a": 10.3, "b": 14.8, "genre": "liste", "titre": "T", "lignes": ["a", "b"]},
                              {"a": 12, "b": 15, "genre": "titre", "titre": "trop près"},
                              {"a": 30, "b": 31, "genre": "compteur", "titre": "sans valeur"},
                              {"a": 40, "b": 99, "genre": "citation", "titre": "Une phrase"},
                              {"a": 60, "b": 64, "genre": "inconnu", "titre": "x"}], 50, "dense", cuts=[0, 10.0, 15.0, 50])
        self.assertEqual([x["genre"] for x in items], ["liste", "citation"])
        self.assertEqual((items[0]["a"], items[0]["b"]), (10.0, 15.0))          # calée sur les deux coupes
        self.assertLessEqual(items[1]["b"], 50)
        self.assertLessEqual(items[1]["b"] - items[1]["a"], S.DUREE_MAXI + 0.01)

    def test_ia_et_tableau(self):
        ms = mots()
        rep = ('{"animations": [{"a": 4, "b": 8, "genre": "titre", "titre": "Le prix", "sous_titre": "1 / 2"},'
               '{"a": 20, "b": 25, "genre": "comparaison", "titre": "Prix", "donnees": [["Club", 9000], ["Ecole", 15000]]}]}')
        items, comment = S.planifier(ms, 60, {}, "dense", demander=lambda c, t: rep)
        self.assertEqual((comment, len(items)), ("ia", 2))
        self.assertIn("Club = ", S.contenu(items[1]))
        items[1]["fichier"] = "x"
        S.modifier(items[1], "contenu", "Club = 8000 / Ecole = 16000")
        self.assertEqual(items[1]["donnees"], [["Club", 8000.0], ["Ecole", 16000.0]])
        self.assertNotIn("fichier", items[1])
        c = {"genre": "compteur", "valeur": 45.0, "suffixe": " heures", "prefixe": ""}
        S.modifier(c, "contenu", "50 heures")
        self.assertEqual((c["valeur"], c["suffixe"]), (50.0, " heures"))
        a = S.fiche(dict(c, a=1, b=5, titre="Vol"), S.style_defaut({}), (1920, 1080))
        self.assertEqual((a["genre"], a["valeur"], a["duree"], a["suffixe"]), ("compteur", 50.0, 4.0, "\u00a0heures"))


class Film(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1247-")
        self.video = os.path.join(self.d, "v.mp4")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x180:d=30:r=25", "-f", "lavfi", "-i",
                       "sine=f=220:d=30", "-shortest", "-pix_fmt", "yuv420p", "-c:a", "aac", self.video])
        self.p = Projet("Film 1247", "16:9")
        m = self.p.ajouter_media(self.video)
        m["mots"] = [[x["t0"], x["t1"], x["mot"]] for x in mots() if x["t1"] < 29]
        self.p.ajouter_clip(m["id"], "video", 0.0, 0.0, 30.0)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_fabriquer_poser(self):
        items = S.normaliser([{"a": 3, "b": 6, "genre": "titre", "titre": "Le prix", "sous_titre": "1 / 2"},
                              {"a": 12, "b": 16, "genre": "compteur", "titre": "Euros", "valeur": 9000, "suffixe": " €"}], 30, "dense")
        st = S.style_defaut({})
        for x in items:
            S.fabriquer({}, x, st, (480, 270), os.path.join(self.d, "anim"))
            self.assertGreater(os.path.getsize(x["fichier"]), 2000)
        self.p.ajouter_titre("MOT", 3.5, 5.0)["reel"] = True          # un grand mot de reel sous la carte : dégagé
        self.p.ajouter_titre("à moi", 3.5, 5.0)
        n = S.poser(self.p, items)
        self.assertEqual(n, 2)
        clips = [c for c in self.p.clips if c.get("serie_anim") is not None and c.get("muet")]
        self.assertEqual(len(clips), 2)
        self.assertAlmostEqual(fin_clip(clips[0]) - clips[0]["debut"], 3.0, delta=0.1)
        self.assertEqual([t["texte"] for t in self.p.titres], ["à moi"])
        self.assertTrue(any("Bruitage" in (c.get("nom") or "") for c in self.p.clips))
        S.poser(self.p, items[:1])                                     # reposer ne double pas
        self.assertEqual(len([c for c in self.p.clips if c.get("serie_anim") == 3.0 and c.get("muet")]), 1)
        S.retirer(self.p)
        self.assertFalse([c for c in self.p.clips if c.get("serie_anim") is not None])

    def test_fenetre(self):
        from PySide6.QtWidgets import QWidget
        from app.dialogues_serie_animations import DialogueSerieAnimations
        ed = QWidget()
        ed.projet, ed.params, ed.vus = self.p, {}, []
        ed.aller_a = lambda t: ed.vus.append(t)
        ed.rafraichir = lambda: None
        d = DialogueSerieAnimations(ed)
        d._test_oui = True
        d._dossier = lambda: os.path.join(self.d, "serie")

        def attendre(cond, s=60):
            t0 = time.time()
            while not cond() and time.time() - t0 < s:
                app.processEvents()
                time.sleep(0.02)
        rep = ('{"animations": [{"a": 3, "b": 6, "genre": "titre", "titre": "Le prix"},'
               '{"a": 12, "b": 15, "genre": "liste", "titre": "A retenir", "lignes": ["un", "deux"]},'
               '{"a": 22, "b": 25, "genre": "citation", "titre": "Une phrase forte"}]}')
        d.c_densite.setCurrentIndex(2)
        d.proposer(demander=lambda c, t: rep)
        attendre(lambda: d.table.rowCount() == 3)
        self.assertEqual(d.table.rowCount(), 3)
        d.table.item(0, 3).setText("Le vrai prix")
        self.assertEqual(d.items[0]["titre"], "Le vrai prix")
        from PySide6.QtCore import Qt
        d.table.item(2, 0).setCheckState(Qt.Unchecked)
        faits = []

        def faux(params, anim, sortie, moteur_, progression=None, arret=None):
            faits.append((anim["genre"], anim["titre"], anim.get("variante")))
            shutil.copy(self.video, sortie)
            return sortie
        self.assertFalse(d.b_autres.isEnabled())
        d.fabriquer_premiere(fabriquer_=faux)
        attendre(lambda: d.premiere_faite)
        self.assertEqual(faits, [("titre", "Le vrai prix", 0)])
        self.assertTrue(ed.vus and d.b_autres.isEnabled())
        d.c_style.setCurrentIndex(2)                                   # autre style : tout est à refaire, la première d'abord
        d.refaire_premiere(fabriquer_=faux)
        attendre(lambda: len(faits) == 2)
        self.assertEqual(faits[1][2], 2)
        d.fabriquer_autres(fabriquer_=faux)
        attendre(lambda: "posée" in d.etat.text() and d.tache is None)
        poses = sorted(c["serie_anim"] for c in self.p.clips if c.get("serie_anim") is not None and c.get("muet"))
        self.assertEqual(poses, [3.0, 12.0])                           # la 3e est décochée
        d.retirer()
        self.assertFalse([c for c in self.p.clips if c.get("serie_anim") is not None])


if __name__ == "__main__":
    unittest.main()
