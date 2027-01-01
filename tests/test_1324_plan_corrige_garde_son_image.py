"""1.4.247 (Philippe, 01/01 : « il m'a planté l'image de départ sans rien refaire », « le départ est revenu à l'ancien », « œuf par défaut si que
mouvement, sinon pantin ») : un plan dont le texte change reste le même plan ; on revient à un départ déjà fait ; les essais payés se retrouvent."""
import copy
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.abspath(__file__))]
import commun                                                   # noqa: E402

app_ = commun.application()
from PySide6.QtGui import QImage                                # noqa: E402

from app import assistant_creation as A, semi_pro as SP, sequence_ia as Q, trace_plan as T      # noqa: E402

UN = "La Manager, assise sur le meuble, se lève et marche jusqu'au bureau puis en fait le tour par la droite."
DEUX = "La Manager, assise sur le meuble, se lève et marche jusqu'au bureau puis en fait le tour par la droite dans un large passage dégagé."


def image(nom):
    ch = os.path.join(tempfile.mkdtemp(), nom)
    QImage(160, 90, QImage.Format_RGB32).save(ch, "PNG")
    return ch


def seq():
    s = {"cree": 1767290000 + os.getpid(), "personnages": [Q.personnage("Manager", "M", "")], "lieux": [],
         "plans": [dict(Q.plan(UN, ["Manager"])), dict(Q.plan("La Manager s'assoit et pose ses mains.", ["Manager"]))]}
    v = image("video.mp4")
    s["plans"][0].update(image=image("bonne.png"), trace={"duree": 5}, semi_pro={"essais": [{"fichier": v}]}, fichier=v, consigne="ancienne", dit={"texte": "x"})
    return s


def corriger(s, *actions):
    an = {**copy.deepcopy(A.etat(s)), "_cartes": True}
    for pl, a in zip(an["plans"], actions):
        pl["action"] = a
    n = copy.deepcopy(s)
    A.appliquer(n, an, image("rush.png"))
    return n


class PlanCorrige(unittest.TestCase):
    def test_texte_corrige(self):
        s = seq()
        a, p = s["plans"][0], corriger(s, DEUX)["plans"][0]
        self.assertEqual((p["image"], p["trace"], p["semi_pro"], p["dit"]), (a["image"], a["trace"], a["semi_pro"], a["dit"]))
        self.assertEqual((p["action"], p["fichier"], p["consigne"]), (DEUX, "", ""))
        self.assertIn(a["fichier"], p["prises"])                     # la vidéo payée reste dans « Prise »
        self.assertEqual(p["depart_a_revoir"], a["image"])

    def test_rien_change(self):
        s = seq()
        p = corriger(s)["plans"][0]
        self.assertEqual((p["image"], p["semi_pro"], p["fichier"]), (s["plans"][0]["image"], s["plans"][0]["semi_pro"], s["plans"][0]["fichier"]))
        self.assertNotIn("depart_a_revoir", p)

    def test_tout_autre_texte(self):
        s = seq()
        p = corriger(s, "Un avion décolle sous la pluie.")["plans"][0]
        self.assertEqual(p["image"], s["plans"][0]["image"])           # jamais celle du rush à la place de la vôtre
        self.assertNotIn("semi_pro", p)

    def test_histoire_neuve(self):
        s, rush = seq(), image("rush.png")
        an = copy.deepcopy(A.etat(s))
        an["plans"][0]["action"] = DEUX
        A.appliquer(s, an, rush)
        self.assertEqual(s["plans"][0]["image"], rush)

    def test_assistant(self):
        s = seq()
        r = copy.deepcopy(A.etat(s))
        r["plans"][0]["action"] = DEUX
        r["remarques"] = ""
        with mock.patch.object(A, "demander", return_value={}), mock.patch.object(A, "lire_analyse", return_value=r):
            n, _m = A.modifier({}, s, "éloigne le bureau", image=image("rush.png"))
        self.assertEqual(n["plans"][0]["image"], s["plans"][0]["image"])

    def test_un_plan_insere_ne_prend_rien(self):
        self.assertIsNone(A.meme_plan("Un avion décolle sous la pluie.", 0, [(0, {"action": UN})]))
        self.assertEqual(A.meme_plan(DEUX, 1, [(0, {"action": UN}), (1, {"action": "Il pleut."})]), 0)


class Retrouver(unittest.TestCase):
    def test_departs(self):
        s = seq()
        d = Q.dossier(s)
        for n in ("plan01_depart_123.png", "plan01_depart_enchaine.png", "plan02_depart_1.png", "plan01_casting.png"):
            QImage(16, 9, QImage.Format_RGB32).save(os.path.join(d, n))
        self.assertEqual([os.path.basename(x) for x in Q.departs_faits(s, 0)], ["plan01_depart_123.png"])

    def test_essais(self):
        s = seq()
        s["plans"][0]["semi_pro"] = {"essais": []}
        SP.donnees(s["plans"][0])
        with open(os.path.join(SP.dossier(s, 0), "essai_1767290000123.mp4"), "wb") as f:
            f.write(b"x")
        with mock.patch("app.moteur.sonder", return_value={"duree": 8}):
            self.assertEqual(SP.retrouver(s, 0, {"duree": 8}), 1)
            self.assertEqual(SP.retrouver(s, 0, {"duree": 8}), 0)
        self.assertEqual(len(SP.essais(s["plans"][0])), 1)


class OeufOuPantin(unittest.TestCase):
    def test_automatique(self):
        t = T.nouveau([{"nom": "Anna", "genre": "personne", "couleur": "#3b82f6", "boite": [.2, .2, .4, .9]}], (1280, 720), 6)
        f = lambda: next(o["forme"] for o in T.scene(t, (1280, 720))["objets"] if o["id"] == "anna")      # noqa: E731
        self.assertEqual(f(), "mannequin")                             # immobile
        P = t["sujets"][0]["points"]
        P.append(T.point(1, 4))
        self.assertEqual(f(), "oeuf")
        P[0]["geste"] = "assis"
        self.assertEqual(f(), "mannequin")
        P[0]["geste"], t["sujets"][0]["forme"] = "", "mannequin"
        self.assertEqual(f(), "mannequin")                             # votre choix l'emporte


class Fenetre(unittest.TestCase):
    def test_boutons_et_retour(self):
        from PySide6.QtWidgets import QPushButton
        from app.dialogues_assistant_creation import DialogueAssistant
        from app.fenetre import Fenetre as F
        f = F()
        f.bienvenue = lambda *a, **k: None
        dl = DialogueAssistant(f.nouveau_projet("16:9"), None)
        s = seq()
        dl.seq.update(personnages=s["personnages"], plans=s["plans"], cree=s["cree"] + 7)
        dl.seq["image_rush"] = image("rush.png")
        bonne = dl.seq["plans"][0]["image"]
        self.assertFalse(dl._image_du_rush(0))
        dl.seq["plans"][0]["image"] = dl.seq["image_rush"]             # ce qu'il avait : l'image du rush à la place de la sienne
        dl.seq["plans"][0]["images_avant"] = [bonne]
        self.assertTrue(dl._image_du_rush(0))
        for pas in (True, False):
            dl.seq["pas_a_pas"] = pas
            dl._remplir_images()
            textes = [b.text() for b in dl.zone_images.widget().findChildren(QPushButton)]
            self.assertIn("Corriger le départ…", textes)
            self.assertIn("Autres départs (1)…", textes)
            self.assertIn("Composer un départ neuf…", textes)
        vu = []
        dl._test_departs = vu.append
        dl.autres_departs(0)
        self.assertEqual(len(vu), 1)
        dl.poser_depart(0, bonne)
        self.assertEqual(dl.seq["plans"][0]["image"], bonne)
        self.assertEqual(Q.departs_faits(dl.seq, 0), [dl.seq["image_rush"]])


if __name__ == "__main__":
    unittest.main()
