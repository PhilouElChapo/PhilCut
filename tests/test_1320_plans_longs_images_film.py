"""1.4.245 (Philippe, 01/01/2027) : plans à leur vraie durée, vidéo longue automatique, images du film rangées d'après le texte."""
import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from PySide6.QtWidgets import QWidget
from app import assistant_creation as A, controle as C, generateurs_video as GV, ia, images_film as IF, sequence_ia as Q, trace_plan as TP
from app.widgets import debordements
from test_1276_trace_deplacements import image

HISTOIRE = ("Une limousine arrive par la droite et s'arrête, la caméra recule. Le chauffeur descend et ouvre la porte. Laura descend avec grâce. "
            "La caméra se retourne sur l'entrée du restaurant, Laura y entre, vue de dos.")
LONG = {"personnages": [{"nom": "Chauffeur", "genre": "personne", "description": "costume noir"}, {"nom": "Laura", "genre": "personne", "description": "robe"},
                        {"nom": "Limousine", "genre": "objet", "description": "noire"}], "lieux": [{"nom": "Rue", "description": "soir"}],
        "plans": [{"action": "[0-8 s] La Limousine arrive par la droite. [8-16 s] Le Chauffeur ouvre la porte. [16-40 s] Laura entre dans le restaurant.",
                   "personnages": ["Chauffeur", "Laura", "Limousine"], "lieu": "Rue", "duree": 40, "image_clef": True, "coupe": False}]}
P = {"clef_fal": "f", "clef_gemini": "g", "clef_xai": "x"}


def seq_longue(d):
    s = Q.nouvelle("16:9")
    s.update(histoire=HISTOIRE, longue=True, moteur=A.moteur_long(P), essai_petit=True, pas_a_pas=False)
    with mock.patch.object(ia, "demander", return_value=LONG) as dem:
        r = A.analyser(P, HISTOIRE, longue=True, duree_max=Q.duree_max(s, P))
    return A.appliquer(s, r), dem


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1310-")
        for cible, nom, par in ((Q, "dossier", lambda s: self.d), (Q, "_anglais", lambda t, *a, **k: t)):
            m = mock.patch.object(cible, nom, par)
            m.start()
            self.addCleanup(m.stop)


class Longs(Base):
    def test_moteur_et_duree(self):
        self.assertEqual(A.moteur_long(P), "happywan-ref")
        self.assertEqual(A.moteur_long({"clef_xai": "x"}), "")
        self.assertEqual([Q.duree_max({"moteur": m}) for m in ("locale", "muse-2-ref", "grok-15-ref", "happywan-ref")], [15, 30, 15, 45])

    def test_consigne_d_analyse(self):
        with mock.patch.object(ia, "demander", return_value=LONG) as dem:
            r = A.analyser(P, HISTOIRE, duree_max=15)
        t = dem.call_args[0][1]
        self.assertIn("DUREE VRAIE", t)
        self.assertNotIn("UNE VIDEO LONGUE", t)
        self.assertNotIn("5 à\n  8 secondes", t)
        self.assertEqual(r["plans"][0]["duree"], 15)                 # jamais plus que le moteur

    def test_vidéo_longue(self):
        s, dem = seq_longue(self.d)
        self.assertIn("UNE VIDEO LONGUE", dem.call_args[0][1])
        pl = s["plans"][0]
        self.assertEqual((pl["duree"], pl["clef"], pl["sans_fin"], s["image_auto"]), (40, False, True, False))
        self.assertEqual(A.a_preparer(s, P)[1:], (0, 0))
        self.assertFalse([x for x in C.controler(s) if "urée" in x["texte"]])
        self.assertAlmostEqual(A.prix_plan(s, 0, s["moteur"], P), 2.0)           # 40 s à 0,05 $
        vu = {}
        with mock.patch.object(GV, "generer", side_effect=lambda *a, **k: vu.update(a=a, k=k)):
            Q.fabriquer_plan(s, 0, P, s["moteur"])
        self.assertEqual((vu["a"][4], vu["k"]["resolution"], vu["k"]["son"]), (40, "480p", True))
        for x in ("0-8s:", "8-16s:", "16-40s:"):
            self.assertIn(x, vu["a"][2])

    def test_les_temps_suivent_la_duree(self):
        self.assertEqual(Q.minutes_ecrites("[0-10 s] a. [10-20s] b.", 30), [(0.0, 15.0, "a."), (15.0, 30.0, "b.")])
        self.assertEqual(Q.minutes_ecrites("Elle marche.", 8), [])
        self.assertEqual(len(Q.moments_muse("Elle marche. Elle sourit.", 8)), 2)


class Images(Base):
    def film(self):
        s, _d = seq_longue(self.d)
        a = IF.ajouter(s, image(), "restau", dit="l'entrée où elle arrive")
        b = IF.ajouter(s, image(), "photo2", dit="la limousine")
        c = IF.ajouter(s, image(), "laura", "personne")
        return s, a, b, c

    def test_ranger(self):
        s, a, b, c = self.film()
        rep = {"images": [{"n": 1, "nom": "Entrée du restaurant", "role": "lieu", "en": "the restaurant entrance at night", "plans": [1, 9], "carte": "Rue"},
                          {"n": 2, "nom": "Limousine", "role": "vehicule", "en": "a black limousine", "plans": [], "carte": "limousine"}, {"n": 7}, "?"],
               "manque": [{"nom": "Trottoir", "role": "lune", "phrase": "un trottoir", "pourquoi": "elle y marche"}, {"nom": ""}]}
        with mock.patch.object(ia, "demander", return_value=rep):
            L, manque = IF.ranger(P, s)
        self.assertEqual((a["role"], a["plans"], a["carte"]), ("lieu", [0], ""))
        self.assertEqual((b["plans"], b["carte"]), (None, "Limousine"))
        self.assertEqual([(m["nom"], m["role"]) for m in manque], [("Trottoir", "lieu")])
        refs = dict(Q.references_du_plan(s, s["plans"][0]))
        self.assertEqual(refs["Place: the restaurant entrance at night"], [a["image"]])
        self.assertNotIn(b["image"], [x for v in refs.values() for x in v])       # c'est la carte qui la porte
        self.assertNotIn(c["image"], [x for v in refs.values() for x in v])       # sans accord, sa photo ne part pas
        s["accord_images_film"] = True
        self.assertIn(c["image"], [x for v in Q.references_du_plan(s, s["plans"][0]) for x in v[1]])

    def test_ce_que_le_moteur_lit(self):
        m = GV.modele("happywan-ref")
        corps = GV.corps_happywan("k", m, "She walks.", 40, "16:9", None, [("Character A", [image()]), ("Place: the restaurant entrance", [image()])],
                                  envoyer=lambda c: "u")
        self.assertIn("Image 2 shows the place “the restaurant entrance”", corps["prompt"])
        self.assertIn("Keep Character A exactly", corps["prompt"])
        g = GV.corps_xai(dict(GV.modele("grok-15-ref")), "x", 5, "16:9", None, None, [("Vehicle: a car", "u", "fiche"), ("Path: a road", "u", "fiche")])
        self.assertIn("Vehicle: a car: this exact person or object", g["prompt"])
        self.assertIn("Path: a road: this exact place", g["prompt"])

    def test_creer_corriger_revenir(self):
        s, *_r = self.film()
        with open(image(), "rb") as f, mock.patch.object(ia, "generer_image_refs", return_value=f.read()) as g:
            e = IF.creer(P, s, "un chemin de gravier", [image()], "grok", role="chemin")
        self.assertEqual((g.call_args[1]["moteur"], e["role"], e["origine"]), ("grok", "chemin", "ia"))
        avant = e["image"]
        IF.remplacer(s, e["id"], image())
        self.assertNotEqual(e["image"], avant)
        IF.revenir(s, e["id"])
        self.assertEqual(e["image"], avant)

    def test_plan_trace(self):
        s, a, *_r = self.film()
        t = TP.nouveau([{"nom": "Laura", "genre": "personne", "couleur": "#3b82f6", "boite": [.2, .25, .3, .95]}], (1280, 720), 6)
        _p, images = TP.preparer(s, 0, t, image(), (1280, 720))
        self.assertIn(a["image"], [x["chemin"] for x in images.values()])

    def test_fenetre(self):
        from app.dialogues_images_film import DialogueCreerImage, DialogueImagesFilm
        s, a, b, c = self.film()
        s["images_manquent"] = [{"nom": "Chemin", "role": "chemin", "phrase": "un chemin", "pourquoi": "elle y roule"}]
        s["plans"].append(dict(s["plans"][0]))
        w = QWidget()
        d = DialogueImagesFilm(w, s, P, ed=None)
        d.show()
        app.processEvents()
        self.assertFalse(d.accord.isHidden())
        d.liste.setCurrentRow(0)
        d.dit.setText("la porte du restaurant")
        d._lire()
        self.assertEqual((a["dit"], a["en"]), ("la porte du restaurant", ""))
        d._plan(1, False)
        self.assertEqual(a["plans"], [0])
        d._test_atelier = lambda x: x.hote.garder(image())
        d.corriger()
        self.assertEqual(len(a["avant"]), 1)
        self.assertFalse(debordements(d))
        self.assertLessEqual(d.width(), 1024)
        k = DialogueCreerImage(d, P, s, "Chemin", "un chemin", "chemin")
        k.joindre([image()])
        k.show()
        app.processEvents()
        self.assertEqual(k.demande()["role"], "chemin")
        self.assertFalse(debordements(k))
        if os.environ.get("PHILCUT_VUE"):
            d.grab().save(os.environ["PHILCUT_VUE"])
            k.grab().save(os.environ["PHILCUT_VUE"] + "2.png")
        k.hide()
        d.hide()


if __name__ == "__main__":
    unittest.main()
