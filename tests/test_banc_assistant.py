"""BANC D'ESSAI de l'assistant de création (1.4.25, décidé avec Philippe le 01/12 : « nouveautés stop », fiabiliser).

Chaque scénario joue la création de bout en bout, de l'analyse (réponse d'IA simulée, y compris les réponses bâclées d'une IA
locale) jusqu'aux images de départ et images clefs (Gemini simulé : rien n'est payé), puis vérifie les règles qui doivent
TOUJOURS être vraies : format des rushes, lieu repris à chaque plan, une fiche par personne avec sa tenue, aucun plan
inventé, personne ne disparaît, ordre du temps, un visage dessiné une seule fois, contrôle avant paiement sans défaut grave.
Un défaut trouvé par Philippe devient un scénario ici : il ne revient plus."""
import contextlib, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import assistant_creation as A, sequence_ia as Q, controle as C, ia, bibliotheque_creations as B

TAILLES = {"16:9": (1280, 720), "9:16": (720, 1280), "1:1": (1024, 1024)}


def _png(chemin, l=1280, h=720):
    from PIL import Image
    Image.new("RGB", (l, h), (120, 120, 120)).save(chemin)
    return chemin


class FauxGemini:
    """Remplace Gemini : rend une image au format demandé et note chaque demande (texte, références, format)."""
    def __init__(self):
        self.appels = []

    def _image(self, texte, refs, format_):
        import io
        from PIL import Image
        l, h = TAILLES.get(format_ or "", (1536, 768))           # une planche (4 vues) sans format imposé
        b = io.BytesIO()
        Image.new("RGB", (l, h), (90, 90, 90)).save(b, "PNG")
        self.appels.append({"texte": texte, "refs": list(refs or []), "format": format_})
        return b.getvalue()

    @contextlib.contextmanager
    def actif(self):
        anc = (ia.generer_image, ia.generer_image_refs, Q._anglais)
        ia.generer_image = lambda params, texte, format_=None, **k: self._image(texte, [], format_)
        ia.generer_image_refs = lambda params, texte, refs, format_=None, **k: self._image(texte, refs, format_)
        Q._anglais = lambda t, traduire=True: t
        try:
            yield self
        finally:
            ia.generer_image, ia.generer_image_refs, Q._anglais = anc

    def departs(self):
        return [a for a in self.appels if "first frame" in a["texte"].lower()]

    def clefs(self):
        return [a for a in self.appels if a["texte"].startswith("KEY IMAGE")]


def jouer(analyse, histoire, format_projet="16:9", rush=None, avant=None):
    """La création comme dans l'assistant : analyse → cartes et plans → relecture et « Corriger » → format des rushes →
    fiches → images (départ si le plan ne s'enchaîne pas, image clef si demandée). Rend (seq, faux Gemini)."""
    params = {"clef_gemini": "essai"}
    seq = Q.nouvelle(format_projet)
    seq.update(mode="scenes", histoire=histoire, assistant=True)
    if avant:
        avant(seq)
    lu = A.lire_analyse(analyse)
    for cle in ("personnages", "lieux"):            # les choix faits sur les cartes (bibliothèque, tenue, planche)
        for x in lu.get(cle) or []:
            src = next((y for y in analyse.get(cle) or [] if y.get("nom") == x["nom"]), {})
            for k in ("source", "biblio", "planche", "images", "tenue", "planche_tenue", "photo"):
                if k in src:
                    x[k] = src[k]
    seq = A.appliquer(seq, lu, rush)
    if rush:
        seq["image_rush"] = rush
    A.corriger_plans(seq, A.relire_plans(seq))
    if Q.format_des_rushes(seq) and Q.format_des_rushes(seq) != seq["format"]:
        seq["format"] = Q.format_des_rushes(seq)                  # réponse « Oui » à la question du format
    g = FauxGemini()
    with g.actif():
        for li in seq.get("lieux") or []:
            if not li.get("planche"):
                Q.planche_lieu(seq, li, params)
        for i, pl in enumerate(seq["plans"]):
            if i > 0 and pl.get("enchainer"):
                continue
            Q.preparer_images(seq, i, params, quoi=("depart",) + (("arrivee",) if pl.get("clef") else ()))
    return seq, g


def _defauts(seq):
    return C.texte(C.graves(seq))


class TestSecretaire(unittest.TestCase):
    """01/12 : Directrice de la bibliothèque, autre tenue, lieu de la bibliothèque écrit autrement, ordinateur sans carte,
    plans de coupe non demandés (IA locale)."""

    def setUp(self):
        d = tempfile.mkdtemp()
        self.planche_lieu = _png(os.path.join(d, "planche_bureau.png"), 1536, 768)
        self.planche_dir = _png(os.path.join(d, "planche_directrice.png"), 1536, 768)
        self.analyse = {
            "personnages": [{"nom": "Directrice", "genre": "personne", "sur_image": False, "description": "",
                             "source": "bibliotheque", "biblio": "b1", "planche": self.planche_dir, "images": [self.planche_dir],
                             "tenue": {"id": "t2", "nom": "Tenue Directrice", "description": "jupe en cuir marron",
                                       "en": "brown leather skirt"}}],
            "lieux": [{"nom": "Bureau Phimax", "description": "bureau moderne", "source": "bibliotheque",
                       "planche": self.planche_lieu, "images": [self.planche_lieu]}],
            "plans": [
                {"action": "Directrice entre dans le bureau Phimax et va jusqu'à son bureau.", "personnages": ["Directrice"],
                 "duree": 5, "lieu": "bureau", "visages": ["Directrice"]},
                {"action": "Sa main attrape le dossier du fauteuil.", "personnages": ["Directrice"], "coupe": True, "duree": 4,
                 "lieu": "Bureau Phimax"},
                {"action": "Directrice s'assoit et ouvre son ordinateur portable.", "personnages": ["Directrice",
                                                                                                    "Ordinateur portable"],
                 "duree": 5, "lieu": "", "visages": ["Directrice"]},
                {"action": "Ses mains soulèvent l'écran.", "personnages": ["Directrice", "Ordinateur portable"], "coupe": True,
                 "duree": 4, "lieu": "Bureau Phimax"},
                {"action": "Directrice lève les yeux vers la caméra et sourit.", "personnages": ["Directrice"], "duree": 6,
                 "lieu": "le bureau", "visages": ["Directrice"], "image_clef": True}]}
        self.histoire = ("Directrice Phimax entre dans le bureau Phimax et va jusqu'à son bureau. Elle s'assoit et ouvre son "
                         "ordinateur portable. Puis elle lève les yeux vers la caméra et sourit.")

    def test_bout_en_bout(self):
        seq, g = jouer(self.analyse, self.histoire)
        self.assertEqual(len(seq["plans"]), 3, "plans de coupe non demandés retirés")
        self.assertIn("ordinateur portable", {p["nom"].lower() for p in seq["personnages"]}, "objet des plans sans carte")
        for a in g.departs():
            self.assertIn(self.planche_lieu, a["refs"], "le lieu choisi sert à chaque image de départ")
            self.assertEqual(a["format"], "16:9")
            self.assertIn("EXACTLY ONCE", a["texte"])
        fiche = [a for a in g.appels if "Character model sheet" in a["texte"]]
        self.assertEqual(len(fiche), 1, "autre tenue : la fiche est refaite une fois")
        self.assertIn("brown leather skirt", fiche[0]["texte"])
        self.assertEqual(len(g.clefs()), 1)
        self.assertIn(self.planche_lieu, g.clefs()[0]["refs"], "l'image clef aussi garde le lieu")
        self.assertEqual(_defauts(seq), "")


class TestTarmac(unittest.TestCase):
    """29/11 : rushes en paysage et projet en portrait, l'hôtesse qui disparaît, la poignée de main après la montée dans l'avion,
    trop de visages."""

    def test_bout_en_bout(self):
        d = tempfile.mkdtemp()
        rush = _png(os.path.join(d, "rush.png"), 1920, 1080)
        F, C2, M, H = "Femme brune", "Femme cheveux longs", "Pilote Maxime", "Hôtesse"
        analyse = {"personnages": [{"nom": n, "genre": "personne", "sur_image": False, "description": n} for n in (F, C2, M, H)],
                   "lieux": [{"nom": "Tarmac", "sur_image": True, "description": "tarmac"}],
                   "plans": [
                       {"action": "Maxime et l'hôtesse arrivent devant les deux femmes.", "personnages": [F, C2, M, H],
                        "visages": [M, H, F], "duree": 6, "lieu": "Tarmac"},
                       {"action": "Maxime serre la main des deux femmes.", "personnages": [F, C2, M], "duree": 6,
                        "visages": [M], "lieu": "Tarmac"},
                       {"action": "Les deux femmes montent les marches et entrent dans l'avion.", "personnages": [F, C2, M, H],
                        "duree": 7, "visages": [H], "lieu": "Tarmac", "image_clef": True},
                       {"action": "Par-dessus l'épaule des deux femmes, Maxime serre la main de la femme brune.",
                        "personnages": [F, C2, M, H], "duree": 5, "visages": [M, H], "lieu": "Tarmac"}]}
        seq, g = jouer(analyse, "Sur le tarmac, le pilote accueille les deux femmes qui montent dans le Falcon.", "9:16", rush)
        self.assertEqual(seq["format"], "16:9", "le format suit les rushes")
        self.assertIn(H, seq["plans"][1]["personnages"], "l'hôtesse ne disparaît pas")
        self.assertIn("Par-dessus", seq["plans"][2]["action"], "la poignée de main passe avant la montée")
        self.assertTrue(all(len(pl.get("visages") or []) <= 2 for pl in seq["plans"]))
        self.assertTrue(all(a["format"] == "16:9" for a in g.departs() + g.clefs()))
        self.assertEqual(_defauts(seq), "")


class TestDeuxLieux(unittest.TestCase):
    def test_plan_sans_lieu_signale(self):
        analyse = {"personnages": [{"nom": "Léa", "genre": "personne", "sur_image": False, "description": "femme"}],
                   "lieux": [{"nom": "Cuisine", "description": "cuisine"}, {"nom": "Jardin", "description": "jardin"}],
                   "plans": [{"action": "Léa cuisine.", "personnages": ["Léa"], "duree": 5, "lieu": "la cuisine"},
                             {"action": "Léa sort.", "personnages": ["Léa"], "duree": 5, "lieu": ""}]}
        seq, g = jouer(analyse, "Léa cuisine. Léa sort.")
        self.assertEqual(Q.lieu_du_plan(seq, seq["plans"][0])["nom"], "Cuisine")
        self.assertIn("pas de lieu reconnu", _defauts(seq), "deux lieux et aucun nommé : le contrôle le dit avant de payer")


class TestVehiculeEtPiece(unittest.TestCase):
    def test_voiture_et_maison(self):
        analyse = {"personnages": [{"nom": "Paul", "genre": "personne", "sur_image": False, "description": "homme"}],
                   "lieux": [{"nom": "Rue", "description": "rue"}],
                   "plans": [{"action": "Paul entre dans la maison.", "personnages": ["Paul"], "duree": 5, "lieu": "Rue"},
                             {"action": "Paul salue.", "personnages": ["Paul"], "duree": 5, "lieu": "Rue"},
                             {"action": "Paul monte dans la voiture.", "personnages": ["Paul"], "duree": 5, "lieu": "Rue"},
                             {"action": "Paul ferme la porte.", "personnages": ["Paul"], "duree": 5, "lieu": "Rue"}]}
        seq = A.appliquer(Q.nouvelle("16:9"), A.lire_analyse(analyse))
        avants = [r["plan"] for r in A.relire_plans(seq) if r["correction"].get("_avant")]
        self.assertEqual(avants, [3], "monter dans une voiture compte, entrer dans une maison non")


class TestFigurantsEtVisages(unittest.TestCase):
    def test_releves(self):
        analyse = {"personnages": [{"nom": n, "genre": "personne", "sur_image": False, "description": n}
                                   for n in ("Ana", "Bob", "Cléo")],
                   "plans": [{"action": "Ana, Bob et Cléo discutent avec des passagers.", "personnages": ["Ana", "Bob", "Cléo"],
                              "visages": ["Ana", "Bob", "Cléo"], "duree": 6}]}
        seq = A.appliquer(Q.nouvelle("16:9"), A.lire_analyse(analyse))
        textes = " ".join(r["texte"] for r in C.controler(seq))
        self.assertIn("personnes sans fiche", textes)
        A.corriger_plans(seq, A.relire_plans(seq))
        self.assertEqual(seq["plans"][0]["action"], "Ana, Bob et Cléo discutent.", "seuls les passagers sont retirés")
        self.assertEqual(len(seq["plans"][0]["visages"]), 2)


class TestPortrait(unittest.TestCase):
    def test_projet_vertical_sans_rush(self):
        analyse = {"personnages": [{"nom": "Léa", "genre": "personne", "sur_image": False, "description": "femme"}],
                   "lieux": [{"nom": "Plage", "description": "plage"}],
                   "plans": [{"action": "Léa marche sur la plage.", "personnages": ["Léa"], "duree": 5, "lieu": "Plage"}]}
        seq, g = jouer(analyse, "Léa marche sur la plage.", "9:16")
        self.assertEqual(seq["format"], "9:16")
        self.assertTrue(all(a["format"] == "9:16" for a in g.departs()))
        self.assertIn("vertical 9:16", g.departs()[0]["texte"])
        self.assertEqual(_defauts(seq), "")


class TestCoupeDemandee(unittest.TestCase):
    def test_gardee(self):
        analyse = {"personnages": [{"nom": "Tom", "genre": "personne", "sur_image": False, "description": "homme"}],
                   "lieux": [{"nom": "Atelier", "description": "atelier"}],
                   "plans": [{"action": "Tom prend un marteau.", "personnages": ["Tom"], "duree": 5, "lieu": "Atelier"},
                             {"action": "Gros plan sur le marteau qui frappe.", "personnages": ["Tom"], "coupe": True, "duree": 4,
                              "lieu": "Atelier"}]}
        seq, g = jouer(analyse, "Tom prend un marteau. Un gros plan sur le marteau qui frappe.")
        self.assertEqual(len(seq["plans"]), 2)
        self.assertEqual(_defauts(seq), "")


class TestControle(unittest.TestCase):
    def test_image_au_mauvais_format_et_carte_manquante(self):
        d = tempfile.mkdtemp()
        seq = Q.nouvelle("16:9")
        seq["personnages"] = [{"nom": "Léa", "description": "femme"}]
        seq["plans"] = [{"action": "x", "personnages": ["Léa", "Chien"], "duree": 5,
                         "image": _png(os.path.join(d, "p1.png"), 720, 1280)}]
        t = _defauts(seq)
        self.assertIn("Chien", t)
        self.assertIn("format 16:9", t)


if __name__ == "__main__":
    unittest.main()


class TestControleDansLAssistant(unittest.TestCase):
    def test_bloque_avant_de_payer(self):
        from app.fenetre import Fenetre
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        dl = ed.assistant_creation(None)
        dl.seq = Q.nouvelle("16:9")
        dl.seq["plans"] = [{"action": "x", "personnages": ["Inconnu"], "duree": 5}]
        appels = []
        dl._suivant_de_la_file = lambda: appels.append(1)
        dl._test_controle = False                           # « Corriger d'abord »
        dl.fabriquer()
        self.assertEqual(appels, [])
        dl._test_controle = True                            # « Fabriquer quand même »
        dl.seq["relire"] = False
        dl.fabriquer()
        self.assertEqual(appels, [1])
        dl.close()
