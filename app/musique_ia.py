"""Fabrique musique (0.9.37) : le cœur de la création musicale, sans dépendre du montage vidéo, pour PhilCut et
PhilMusic.

- Une **fiche musicale** (style, ambiance, tempo, tonalité, mesure, instruments, structure, voix, époque, durée,
  paroles) devient une **consigne solide** en anglais pour le moteur (ACE-Step, sur ce poste) ; l'IA peut l'améliorer
  (locale, rien ne sort ; ou cloud avec votre clef, coût annoncé).
- **S'inspirer d'un morceau** : analyse sur ce poste (tempo, tonalité, mesure, énergie, brillance, basses, percussions,
  déroulé ; et, si le moteur le permet, genre, instruments et voix décrits par « ace-understand »). Rien n'est envoyé ;
  seul le **style** est gardé (jamais la mélodie, les paroles ni le nom de l'artiste).
- **Partir d'un morceau** (le réorchestrer) et **voix de référence** : seulement pour un fichier libre de droits ou à
  vous, et une voix qui est la vôtre ou celle d'une personne d'accord ; déclaré et gardé à côté du fichier
  (« <fichier>.droits.json »). Jamais la voix d'un chanteur ou d'une personne connue : son style se décrit.
"""
import json
import os
import re
import subprocess
import tempfile

from .langue import _

# ------------------------------------------------------------------ styles
# (clef, nom, famille, consigne anglaise, tempo, tonalité, mesure, instruments proposés)
FAMILLES = {"pop": _("Pop, rock, électro"), "calme": _("Calme, ambiance"), "cinema": _("Cinéma"), "classique": _("Classique, opéra, sacré"),
            "jazz": _("Jazz, blues, swing"), "monde": _("Musiques du monde"), "retro": _("Rétro, époques"),
            "country": _("Country, folk, Amérique"), "chanson": _("Chanson, voix")}
STYLES = [
    ("pop_aerienne", _("Pop aérienne"), "pop", "airy uplifting pop, bright synths, soft drums, positive, travel vlog", 112, "", "4/4", "synths, soft drums, bass"),
    ("rock", _("Rock dynamique"), "pop", "driving rock, electric guitars, powerful drums, adventure", 128, "E minor", "4/4", "electric guitars, bass, drums"),
    ("electro", _("Electro énergique"), "pop", "energetic electronic dance, punchy kick, synth bass, festival", 126, "", "4/4", "synth bass, kick, leads"),
    ("hiphop", _("Hip-hop"), "pop", "boom bap hip hop beat, dusty drums, deep bass, sampled keys", 90, "", "4/4", "drums, bass, keys"),
    ("funk", _("Funk"), "pop", "tight funk groove, slap bass, wah guitar, brass stabs", 108, "", "4/4", "slap bass, guitar, brass"),
    ("metal", _("Métal"), "pop", "heavy metal, distorted guitars, double kick drums, aggressive", 150, "E minor", "4/4", "distorted guitars, drums"),
    ("synthwave", _("Synthwave années 80"), "retro", "80s synthwave, analog synths, gated reverb drums, neon night drive", 100, "A minor", "4/4", "analog synths, drum machine"),
    ("lofi", _("Lo-fi calme"), "calme", "lofi hip hop, chill, mellow piano, vinyl crackle, relaxed", 80, "", "4/4", "piano, soft drums"),
    ("piano", _("Piano doux"), "calme", "gentle solo piano, emotional, calm, ambient", 72, "", "4/4", "piano"),
    ("ambient", _("Ambiance planante"), "calme", "ambient soundscape, pads, slow evolving, atmospheric", 70, "", "4/4", "pads, textures"),
    ("acoustique", _("Acoustique guitare"), "calme", "warm acoustic guitar, folk, light percussion, sunny", 100, "G major", "4/4", "acoustic guitar, percussion"),
    ("cinema", _("Cinématique épique"), "cinema", "epic cinematic orchestral, strings, big drums, inspiring, film trailer", 90, "D minor", "4/4",
     "strings, brass, taiko drums, choir"),
    ("suspense", _("Suspense"), "cinema", "dark suspense underscore, low strings, pulsing synth, tension", 85, "C minor", "4/4", "low strings, synth pulse"),
    ("aventure", _("Aventure"), "cinema", "adventurous orchestral score, heroic brass, soaring strings", 110, "D major", "4/4", "brass, strings, percussion"),
    ("symphonie", _("Symphonie (grand orchestre)"), "classique", "romantic symphony, large symphony orchestra of ninety player"
     "s, sweeping violins, warm cellos, double basses, flutes, oboes, clarinets, four horns, trumpets, trombones, timpani, themes passed between sections, from quiet woodwind solo to full orchestral climax, concert hall", 96, "C minor", "4/4", "strings, horns, woodwinds, timpani"),
    ("classique", _("Classique (musique de chambre)"), "classique", "classical chamber music, string quartet, two violins, viola "
     "and cello in conversation, elegant, refined, Classical period, natural room acoustics", 104, "G major", "4/4", "violins, viola, cello"),
    ("baroque", _("Baroque"), "classique", "baroque concerto, string orchestra, oboes, harpsichord and c"
     "ello continuo, counterpoint, ornamented melody, Baroque period, church acoustics", 100, "D major", "4/4",
     "harpsichord, strings, continuo"),
    ("opera", _("Opéra (air)"), "classique", "operatic aria, orchestra accompaniment, dramatic lyrical vocals, bel canto, opera house",
     72, "A minor", "4/4", "orchestra, voice"),
    ("piano_romantique", _("Piano romantique"), "classique", "romantic piano solo, expressive rubato, virtuosic, nocturne", 66, "C# minor", "4/4",
     "grand piano"),
    ("valse", _("Valse"), "classique", "Viennese waltz, orchestra, elegant ballroom", 168, "D major", "3/4", "strings, woodwinds"),
    ("sacre", _("Chœur sacré"), "classique", "sacred choral music, large mixed choir, cathedral reverb, solemn, requiem", 60, "D minor", "4/4",
     "choir, organ"),
    ("gregorien", _("Chant grégorien"), "classique", "gregorian chant, male monks choir in unison, monophonic plainchant, abbey reverb",
     60, "D dorian", "4/4", "male choir"),
    ("marche", _("Marche, fanfare"), "classique", "military march, brass band, snare drums, proud", 116, "B♭ major", "2/4", "brass, snare drums"),
    ("jazz", _("Jazz piano bar"), "jazz", "smooth jazz trio, piano, upright bass, brushed drums, late night bar", 92, "", "4/4",
     "piano, double bass, brushes"),
    ("swing", _("Swing big band"), "jazz", "1940s big band swing, brass section, walking bass, swing drums", 160, "", "4/4", "trumpets, saxophones, trombones"),
    ("blues", _("Blues"), "jazz", "slow electric blues, expressive guitar bends, shuffle", 70, "E major", "12/8", "electric guitar, harmonica"),
    ("bossa", _("Bossa nova"), "jazz", "bossa nova, nylon guitar, soft percussion, relaxed Brazilian", 128, "", "4/4", "nylon guitar, shaker"),
    ("flamenco", _("Flamenco"), "monde", "flamenco, Spanish guitar, palmas hand claps, passionate", 120, "A phrygian", "3/4", "Spanish guitar, claps"),
    ("celtique", _("Celtique"), "monde", "celtic folk, tin whistle, fiddle, bodhran, joyful", 112, "D major", "6/8", "fiddle, tin whistle, bodhran"),
    ("reggae", _("Reggae"), "monde", "roots reggae, offbeat guitar skank, deep bass, one drop drums", 76, "", "4/4", "guitar, bass, drums"),
    ("afrique", _("Afro"), "monde", "afrobeat, polyrhythmic percussion, highlife guitar, horns", 110, "", "4/4", "percussion, guitar, horns"),
    ("orient", _("Orientale"), "monde", "middle eastern music, oud, darbuka, qanun, maqam scales", 96, "D phrygian", "4/4", "oud, darbuka"),
    ("tango", _("Tango"), "monde", "Argentine tango, bandoneon, violin, piano, dramatic", 116, "A minor", "4/4", "bandoneon, violin, piano"),
    ("annees30", _("Années 30 (swing, musette)"), "retro", "1930s vintage dance band, old gramophone sound, clarinet, muted trumpet",
     132, "", "4/4", "clarinet, trumpet, banjo"),
    ("musette", _("Musette (accordéon)"), "retro", "French bal musette, accordion waltz, Parisian guinguette", 160, "", "3/4", "accordion"),
    ("rocknroll", _("Rock'n'roll années 50"), "retro", "1950s rock and roll, slapback echo, upright bass, boogie piano", 168, "", "4/4",
     "electric guitar, upright bass, piano"),
    ("disco", _("Disco années 70"), "retro", "1970s disco, four on the floor, strings, funky bass", 120, "", "4/4", "strings, bass, guitar"),
    ("chiptune", _("Chiptune 8 bits"), "retro", "8-bit chiptune, video game, square waves, arpeggios", 140, "", "4/4", "square waves"),
    ("chanson", _("Chanson française"), "chanson", "French chanson, accordion, piano, intimate storytelling", 100, "", "4/4", "accordion, piano"),
    ("ballade", _("Ballade"), "chanson", "heartfelt pop ballad, piano and strings, emotional build", 72, "", "4/4", "piano, strings"),
    # 1.4.197 (Philippe, 25/12 : « on n'a même pas country » : il était caché dans « Chanson, voix »)
    ("country", _("Country"), "country", "country song, acoustic guitar, pedal steel, fiddle", 104, "G major", "4/4", "acoustic guitar, pedal steel"),
    ("bluegrass", _("Bluegrass"), "country", "bluegrass, fast banjo picking, fiddle, mandolin, upright bass, acoustic string band", 140, "G major", "4/4",
     "banjo, fiddle, mandolin, upright bass"),
    ("folk_us", _("Folk américain traditionnel"), "country", "traditional American folk, acoustic guitar, banjo, harmonica, simple and warm, old-time",
     108, "G major", "4/4", "acoustic guitar, banjo, harmonica"),
    ("western", _("Western"), "country", "western film score, twangy baritone guitar, whistling, harmonica, wide open desert, galloping rhythm", 112,
     "E minor", "4/4", "twangy guitar, harmonica, whistling"),
    ("honkytonk", _("Honky-tonk"), "country", "honky-tonk country, saloon piano, pedal steel, fiddle, shuffle rhythm, 1950s dance hall", 124, "C major", "4/4",
     "saloon piano, pedal steel, fiddle"),
    ("country_rock", _("Country rock"), "country", "country rock, twangy electric guitars, slide guitar, driving drums, road trip", 124, "A major", "4/4",
     "electric guitars, slide guitar, drums"),
    ("gospel", _("Gospel"), "chanson", "gospel, choir, Hammond organ, clapping, uplifting", 96, "", "4/4", "choir, organ"),
]
# 1.4.197 (Philippe, 25/12 : « être le plus proche de l'original ») : aucun style ajouté, l'écoute du morceau choisi fait la consigne.
# Hors de STYLES : il n'a de sens qu'avec un morceau (la Fabrique ne le montre que là).
ORIGINE = ("origine", _("Le même que le morceau d'origine"), "country", "", 0, "", "4/4", "")
_STYLE = {s[0]: s for s in STYLES + [ORIGINE]}

AMBIANCES = [("", _("Ambiance au choix")), ("joyeuse", _("Joyeuse")), ("energique", _("Energique")), ("calme", _("Calme")),
             ("romantique", _("Romantique")), ("melancolique", _("Mélancolique")), ("epique", _("Epique")), ("tendue", _("Tendue")),
             ("mysterieuse", _("Mystérieuse")), ("solennelle", _("Solennelle")), ("festive", _("Festive")), ("nostalgique", _("Nostalgique"))]
AMBIANCES_EN = {"joyeuse": "joyful, happy", "energique": "energetic", "calme": "calm, peaceful", "romantique": "romantic, tender",
                "melancolique": "melancholic, bittersweet", "epique": "epic, triumphant", "tendue": "tense, suspenseful",
                "mysterieuse": "mysterious", "solennelle": "solemn, majestic", "festive": "festive, celebratory", "nostalgique": "nostalgic"}
STRUCTURES = [("", _("Déroulé au choix du moteur")), ("chanson", _("Intro, couplet, refrain, couplet, refrain, final")),
              ("montee", _("Montée progressive jusqu'au final")), ("calme_final", _("Calme puis grand final")),
              ("fond", _("Régulier (fond sous une voix)")), ("court", _("Court et percutant (jingle)"))]
STRUCTURES_EN = {"chanson": "song structure: intro, verse, chorus, verse, chorus, outro", "montee": "gradual build-up to a powerful climax",
                 "calme_final": "quiet beginning, grand finale", "fond": "steady and even, background music under narration",
                 "court": "short punchy jingle"}
TONALITES = ["", "C major", "G major", "D major", "A major", "E major", "F major", "B♭ major", "E♭ major",
             "A minor", "E minor", "B minor", "D minor", "G minor", "C minor", "F minor", "C# minor", "D dorian", "A phrygian"]
MESURES = ["", "4/4", "3/4", "6/8", "2/4", "12/8"]
VOIX_EN_PLUS = {"tenor": (_("Ténor lyrique"), "operatic tenor male vocals, bel canto"),
                "mezzo": (_("Mezzo-soprano"), "mezzo-soprano female vocals, warm classical"),
                "gregorien": (_("Chœur de moines (grégorien)"), "male monks choir singing in unison")}


def voix_disponibles():
    from . import paroles as PA
    d = dict(PA.VOIX)
    d.update(VOIX_EN_PLUS)
    return d


def fiche_vide():
    return {"style": "pop_aerienne", "ambiance": "", "phrase": "", "tempo": 0, "tonalite": "", "mesure": "", "instruments": "", "sans": "",
            "structure": "", "voix": "auto", "epoque": "", "duree": 60.0, "instrumental": True, "paroles": "", "langue": "fr",
            "inspiration": None, "consigne_ia": "", "utiliser_ia": False, "source": None, "voix_reference": None, "voix_decrite": None}


# ------------------------------------------------------------------ consigne
def _propre(t):
    t = re.sub(r"\s+", " ", t or "").strip(" ,;")
    return re.sub(r"(,\s*){2,}", ", ", t)


# 1.4.194 (Philippe, 24/12 : « ça ne respecte pas trop les styles demandés ») : « à la manière de Beethoven » avec le style « Pop aérienne »
# de la liste envoyait les deux au moteur. Le style de la liste ne reste que s'il va avec la référence.
_VA_AVEC = {"rock_metal": r"rock|metal|punk", "pop": r"\bpop\b", "electro": r"electronic|synth", "rap": r"hip hop", "jazz_soul": r"jazz|blues|swing|funk|soul",
            "folk_country": r"folk|country", "chanson": r"chanson|ballad"}
_FAMILLE_DE = {"classique": "classique", "film": "cinema", "monde": "monde"}


def _voix_seule(phrase):
    from . import styles_ia as S
    return bool(S._VOIX.search(phrase)) and not S._ORCH.search(phrase)


def garder_style(st, styles, phrase):
    """Le style de la liste accompagne-t-il la référence citée ? Une référence de voix seule ou inconnue de la liste ne le remplace pas."""
    if not styles or _voix_seule(phrase):
        return True
    from . import styles_ia as S
    g = S.genre(styles[0][0])
    if g in _FAMILLE_DE:
        return st[2] == _FAMILLE_DE[g]
    return bool(re.search(_VA_AVEC[g], st[3], re.I)) if g in _VA_AVEC else st[0] != "pop_aerienne"


def styles_a_moi(params):
    """1.4.197 (Philippe, 25/12 : « le style musique aussi, on pouvait créer ; as-tu mixé cela ») : mes styles musicaux de la bibliothèque, au
    même rang que les styles livrés : [{id, nom, en, bpm, tonalite, mesure}]."""
    from . import bibliotheque_creations as B, styles_ia as S
    try:
        entrees = B.lister(params, "style_musical")
    except Exception:      # noqa: BLE001 : bibliothèque illisible : les styles livrés suffisent
        return []
    out = []
    for e in entrees:
        i = (e.get("donnees") or {}).get("inspiration") or {}
        en = S.description_biblio(e)
        if en:
            out.append({"id": e["id"], "nom": e["nom"], "en": en, "bpm": int(i.get("bpm") or 0), "tonalite": i.get("tonalite") or "",
                        "mesure": i.get("mesure") or ""})
    return out


def style_perso(f):
    """Un de mes styles choisi dans la liste, sous la forme d'un style livré ; sinon None."""
    p = f.get("style_perso") or {}
    if not str(f.get("style") or "").startswith("perso:") or not p.get("en"):
        return None
    en = sans_voix(p["en"]) if f.get("instrumental") or voix_voulue(f) else p["en"]
    return (f["style"], p.get("nom", ""), "perso", en, int(p.get("bpm") or 0), p.get("tonalite") or "", p.get("mesure") or "4/4", "")


def consigne(fiche, params=None, traduire=None):
    """La consigne pour le moteur : {"caption", "bpm", "keyscale", "timesignature", "noms": [styles transposés], "inconnus": [...]}.
    traduire(texte) -> anglais (None : le texte est gardé tel quel, pour l'aperçu sans réseau)."""
    f = dict(fiche_vide(), **(fiche or {}))
    st = style_perso(f) or _STYLE.get(f["style"]) or _STYLE["pop_aerienne"]
    if st is ORIGINE and not (f.get("inspiration") or {}).get("caption_en"):
        st = _STYLE["pop_aerienne"]
    parties = []
    from . import styles_ia as S
    tr = S.transposer(f.get("phrase") or "", "musique", params, instrumental=bool(f.get("instrumental")))      # sans chant : pas la voix du groupe
    garde = garder_style(st, tr["styles"], f.get("phrase") or "")
    if f.get("utiliser_ia") and f.get("consigne_ia"):
        parties.append(f["consigne_ia"])
    else:
        if tr["ajout"] and not _voix_seule(f.get("phrase") or ""):      # 1.4.194 : la référence d'abord, elle donne le genre
            parties.append(tr["ajout"])
        if garde:
            parties.append(st[3])
        if f.get("ambiance"):
            parties.append(AMBIANCES_EN.get(f["ambiance"], f["ambiance"]))
        if f.get("structure"):
            parties.append(STRUCTURES_EN.get(f["structure"], f["structure"]))
        insp = f.get("inspiration") or {}
        if insp.get("caption_en"):
            cap_insp = insp["caption_en"]
            if f.get("instrumental") or voix_voulue(f):          # 1.4.197 : « all-male choir » du morceau contre la voix demandée
                cap_insp = sans_voix(cap_insp)
            parties.append(cap_insp)
    reste = re.sub(r"(?i)\b(chant[ée]e?s?|jou[ée]e?s?|interpr[ée]t[ée]e?s?|sung|played|performed)\b", "", tr["texte"] or "")
    libres = [x for x in (reste, f.get("instruments"), f.get("epoque")) if len(re.sub(r"[\W_]+", "", x or "")) > 1]
    for x in libres:
        parties.append(traduire(x) if traduire else x)
    if tr["ajout"] and tr["ajout"] not in parties:
        parties.append(tr["ajout"])
    sans = (f.get("sans") or "").strip()            # 1.4.69 : instruments à enlever
    if len(re.sub(r"[\W_]+", "", sans)) > 1:
        # 1.4.161 (Philippe : sans négation) : avec les instruments écrits, on dit « seulement ceux-là » ; sinon, faute de
        # mieux, « without » reste (les modèles de musique lisent les étiquettes d'instruments)
        if (f.get("instruments") or "").strip():
            parties.append("arrangement played only by " + (traduire(f["instruments"]) if traduire else f["instruments"]))
        else:
            parties.append("without " + (traduire(sans) if traduire else sans))
    if not f.get("instrumental"):
        from . import voix_familles as VF
        vd = VF.completer(params, f["voix_decrite"], f.get("voix_choisie")).get("en") if (f.get("voix_decrite") or {}).get("en") else ""
        v = vd or voix_disponibles().get(f.get("voix") or "auto", ("", ""))[1]      # la voix décrite d'un morceau passe avant
        if v:
            parties.append(v)
    else:
        parties.append("instrumental")
    cap = _propre(", ".join(p for p in parties if p))
    if f.get("voix_force") and not f.get("instrumental"):     # 1.4.143 : homme, femme ou duo choisi par l'utilisateur
        cap = forcer_voix(cap, f["voix_force"])
    elif not f.get("instrumental") and VF.DUO_EN in vd:       # 1.4.216 : « Duo homme / femme » choisi dans la fiche de la voix
        cap = forcer_voix(cap, "duo")
    elif not f.get("instrumental") and (f.get("voix_decrite") or {}).get("en") and not re.search(_DUO, vd.lower()):
        g = VF.genre_du_texte(vd)                             # 1.4.200 : dit d'abord et à la fin, la description du morceau est longue
        if g:
            cap = _propre(("female" if g == "femme" else "male") + " lead vocals, " + forcer_voix(cap, g))
    insp = f.get("inspiration") or {}
    m = re.search(r"(\d{2,3})(?:\s*-\s*(\d{2,3}))?\s*bpm", tr["ajout"] or "")
    ref = (int(m.group(1)) + int(m.group(2) or m.group(1))) // 2 if m else 0          # le tempo de la référence, s'il est connu
    bpm = int(f.get("tempo") or insp.get("bpm") or ref or st[4] or 0)
    key = f.get("tonalite") or insp.get("tonalite") or (st[5] if garde else "") or ""
    autre = "minor" if "major" in key else "major" if "minor" in key else ""       # « minor key » du morceau contre une tonalité majeure
    if autre:
        cap = _propre(re.sub(r"\b" + autre + r" key,?\s*", "", cap, flags=re.I))
    mesure = f.get("mesure") or insp.get("mesure") or st[6] or "4/4"
    return {"caption": cap, "bpm": bpm, "keyscale": key.replace("♭", "b"),
            "timesignature": mesure.split("/")[0], "mesure": mesure, "styles": tr["styles"], "inconnus": tr["inconnus"]}


# ------------------------------------------------------------------ 1.4.197 : la voix demandée contre celle du morceau
# Philippe, 25/12 : « Archangel est déclaré comme féminin, je me retrouve avec une voix d'homme ». Le morceau d'origine (un choeur d'hommes)
# arrivait trois fois au moteur : dans le son réorchestré, comme modèle de timbre, et dans la description écoutée (« all-male choir »).
_CHANT_EN = r"(?:choirs?|choral|chorale|singers?|singing|sung|vocals?|vocalists?|voices?|duet|baritone|tenor|soprano|alto)"
_AVANT_EN = r"(?:(?:driven|led|sung|performed|carried|delivered|fronted|dominated|featuring|features|with)\s+(?:(?!and\b)[\w'-]+,?\s+){0,6}?" \
            r"|(?:(?!(?:and|the|of|by|with)\b)[\w'-]+\s+){0,3}?)"


def sans_voix(caption):
    """La description d'un morceau sans ce qui parle de ses chanteurs (le reste, instruments et ambiance, est gardé)."""
    c = re.sub(r"\b" + _AVANT_EN + r"(?:(?:all-)?(?:fe)?male\s+)?" + _CHANT_EN + r"\b[^.,;]*", "", caption or "", flags=re.I)
    c = re.sub(r"(?:\b(?:and|with|by|the|a|an|of)\b\s*)+(?=[.,;]|$)", "", c, flags=re.I)
    c = re.sub(r"\s+([.,;])", r"\1", c)
    return _propre(re.sub(r"(?:[.,;]\s*){2,}", ", ", c))


def voix_voulue(fiche):
    """L'utilisateur a demandé une voix précise (décrite, choisie dans la liste, ou de référence)."""
    f = fiche or {}
    return not f.get("instrumental") and bool((f.get("voix_decrite") or {}).get("en") or (f.get("voix") or "auto") != "auto"
                                              or (f.get("voix_reference") or {}).get("chemin"))


def chant_retire(fiche):
    """Le chanteur du morceau d'origine est-il retiré avant la réorchestration ? source["chant"] : "retirer", "garder" ou "" (automatique :
    retiré seulement si le morceau voulu est sans paroles). 1.4.214 : essai réel du 26/12 (outils_dev/essai_reorchestration.py, 30 s, mots des
    paroles reconnus) : chanteur retiré, 0 à 6 mots sur 23 ; gardé, 14 à 16, avec la voix de femme demandée. Le moteur suit un morceau sans
    voix en laissant la voix de côté."""
    f = fiche or {}
    src = f.get("source") or {}
    if not src.get("chemin"):
        return False
    if src.get("chant") in ("retirer", "garder"):
        return src["chant"] == "retirer"
    return not src.get("rechante") and (bool(f.get("instrumental")) or not (f.get("paroles") or "").strip() and voix_voulue(f))


FORCE_CHANT = 0.55                     # en dessous, le moteur perd les paroles (3 mots sur 23 à 0,3 ; 14 à 0,55)


# ------------------------------------------------------------------ 1.4.143 : voix d'homme ET de femme dans la consigne
# Philippe, 15/12 : une chanson sortie en duo homme / femme alors qu'il voulait une seule voix. Cause probable : la voix
# décrite d'un fichier (« voix d'homme ») et le descriptif (« chanteuse ») partent ensemble au moteur, qui fait un duo.
_HOMME = r"\b(male|man|men|boys?|baritone|tenor|bass voice|basso|homme|hommes|chanteur|chanteurs|masculine?|masculin)\b"
_FEMME = r"\b(female|woman|women|girls?|soprano|mezzo(?:-soprano)?|alto|contralto|femme|femmes|chanteuse|chanteuses|" \
         r"f[ée]minine?|diva)\b"
_DUO = r"\b(duet|duo|duos|duets|choir|ch[oœ]ur|chorale|chorus vocals|group vocals)\b"


def genres_voix(texte):
    """{"homme", "femme"} trouvés dans le texte (anglais ou français)."""
    t = (texte or "").lower()
    return {g for g, rx in (("homme", _HOMME), ("femme", _FEMME)) if re.search(rx, t)}


def contradiction_voix(fiche, params=None):
    """Les deux genres demandés en même temps, sans duo voulu : renvoie le texte où on les a trouvés, sinon None."""
    f = dict(fiche_vide(), **(fiche or {}))
    if f.get("instrumental") or f.get("voix_force"):
        return None
    f2 = dict(f)
    f2.pop("voix_force", None)
    texte = " ".join([consigne(f2, params, None)["caption"], f.get("phrase") or "", f.get("consigne_ia") or ""])
    if re.search(_DUO, texte.lower()):
        return None
    return texte if genres_voix(texte) == {"homme", "femme"} else None


def forcer_voix(caption, choix):
    """La consigne nettoyée : « homme » enlève les mots de voix de femme (et l'inverse) et le dit clairement au moteur ;
    « duo » demande un duo homme / femme."""
    if choix == "duo":
        return _propre(caption + ", male and female duet vocals, alternating verses, harmonies together on the chorus")
    enlever = _FEMME if choix == "homme" else _HOMME
    c = re.sub(enlever, "", caption, flags=re.I)
    c = re.sub(r"\b(vocals?)\s*,\s*(?:to\s+)?range\b", r"\1", c)
    c = re.sub(r"\s{2,}", " ", re.sub(r"(,\s*){2,}", ", ", c)).strip(" ,")
    fin = "solo male lead vocals only, a single male voice" if choix == "homme" else "solo female lead vocals only, a single female voice"
    return _propre(c + ", " + fin)


# ------------------------------------------------------------------ amélioration par l'IA
CONSIGNE_AMELIORER = """You are a music producer writing the prompt for an AI music generator (ACE-Step) that only understands English
and does not know any artist, band, song or composer names.
Improve this music brief into ONE rich prompt of 40 to 90 words: genre and sub-genre, era, instrumentation with the role of each
instrument, rhythm and groove, harmony and mode, mood and its evolution, structure, production and mix, vocal type if any.
Keep every intention of the user. Never write a name of a person, band, song, work or brand.
Answer only with JSON: {{"caption": "...", "bpm": number, "keyscale": "C major", "time_signature": "4/4"}}
Brief: {brief}"""


def ameliorer(fiche, params=None, niveau="locale", traduire=None):
    """L'IA réécrit la consigne en un prompt de producteur ; renvoie {"caption", "bpm", "keyscale", "mesure"} (sans aucun nom)."""
    c = consigne(dict(fiche, utiliser_ia=False), params, traduire)
    brief = json.dumps({"prompt": c["caption"], "bpm": c["bpm"], "key": c["keyscale"], "time_signature": c["mesure"],
                        "duration_seconds": (fiche or {}).get("duree", 60)}, ensure_ascii=False)
    texte = CONSIGNE_AMELIORER.format(brief=brief)
    systeme = "You write precise prompts for music generation, without naming or copying anyone."
    if niveau == "locale":
        from . import ia_locale
        modele = ia_locale.modele_actif(params)
        if not modele:
            raise RuntimeError(_("Aucun modèle d'IA locale pour écrire : installez « Vision et texte » dans Préférences › IA locale, "
                                 "ou choisissez l'IA cloud."))
        r = ia_locale.generer(modele, texte, [], systeme=systeme, params=params)
    else:
        from . import ia
        r = ia.demander(params or {}, systeme, texte, max_jetons=700)
    return lire_amelioration(r if isinstance(r, str) else str(r), [n for n, _d in c["styles"]] + c["inconnus"])


def lire_amelioration(r, noms=()):
    m = re.search(r"\{.*\}", r or "", re.S)
    try:
        d = json.loads(m.group(0)) if m else {}
    except ValueError:
        d = {}
    cap = d.get("caption") if isinstance(d.get("caption"), str) else (r or "").strip()
    for n in noms:
        for mot in str(n).split():
            if len(mot) > 2:
                cap = re.sub(r"\b" + re.escape(mot) + r"\b", "", cap, flags=re.I)
    try:
        bpm = int(float(d.get("bpm") or 0))
    except (TypeError, ValueError):
        bpm = 0
    return {"caption": _propre(cap)[:900], "bpm": bpm if 40 <= bpm <= 220 else 0, "keyscale": str(d.get("keyscale") or "")[:20],
            "mesure": str(d.get("time_signature") or "")[:5]}


# ------------------------------------------------------------------ droits d'un fichier (libre, à moi, voix d'accord)
def chemin_droits(fichier):
    return f"{fichier}.droits.json"


def droits(fichier):
    try:
        with open(chemin_droits(fichier), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def declarer(fichier, **infos):
    """Garde à côté du fichier ce que l'utilisateur a déclaré (libre de droits, à lui, voix d'une personne d'accord)."""
    import time
    d = droits(fichier)
    d.update(infos)
    d["declare_le"] = time.strftime("%Y-%m-%d %H:%M")
    try:
        with open(chemin_droits(fichier), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
    except OSError:
        pass
    return d


def peut_partir_de(fichier):
    d = droits(fichier)
    return bool(d.get("libre") or d.get("a_moi"))


# ------------------------------------------------------------------ analyse d'un morceau (sur ce poste)
NOTES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
_MAJ = [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
_MIN = [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]


def _lire_audio(chemin, sr=22050, max_s=360):
    import numpy as np
    from . import moteur
    cmd = [moteur.ffmpeg(), "-v", "error", "-i", chemin, "-t", str(max_s), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    try:
        from .packs_ia import _options_processus
        opts = {k: v for k, v in _options_processus().items() if k != "preexec_fn"}
    except Exception:      # noqa: BLE001
        opts = {}
    r = subprocess.run(cmd, capture_output=True, timeout=300, **opts)
    if r.returncode != 0 or not r.stdout:
        raise RuntimeError(_("Ce fichier ne se lit pas comme un son : {e}", e=r.stderr.decode("utf-8", "replace")[-200:]))
    return np.frombuffer(r.stdout, np.float32).copy(), sr


def mesurer(x, sr):
    """Mesures objectives d'un son : tempo, tonalité, mesure, énergie, brillance, basses, percussions, déroulé."""
    import numpy as np
    n_fft, hop = 2048, 512
    if len(x) < n_fft * 4:
        raise RuntimeError(_("Morceau trop court pour être analysé."))
    fen = np.hanning(n_fft).astype(np.float32)
    nb = 1 + (len(x) - n_fft) // hop
    idx = np.arange(n_fft)[None, :] + hop * np.arange(nb)[:, None]
    S = np.abs(np.fft.rfft(x[idx] * fen, axis=1)).astype(np.float32)          # trames × fréquences
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
    # --- tempo : flux spectral (attaques), autocorrélation entre 50 et 210 battements par minute
    logS = np.log1p(S * 10)
    flux = np.maximum(0, np.diff(logS, axis=0)).sum(axis=1)
    flux = flux - np.convolve(flux, np.ones(16) / 16, mode="same")
    flux = np.maximum(flux, 0)
    ips = sr / hop
    ac = np.correlate(flux, flux, mode="full")[len(flux) - 1:]
    lags = np.arange(len(ac))
    bpm_l = 60.0 * ips / np.maximum(lags, 1)
    ok = (bpm_l >= 50) & (bpm_l <= 210)
    poids = np.exp(-0.5 * (np.log2(np.maximum(bpm_l, 1) / 115.0) / 0.9) ** 2)        # préférence douce autour de 115
    score = np.where(ok, ac * poids, 0)
    lag = int(np.argmax(score)) or 1
    if 2 < lag < len(ac) - 2:                                            # précision au-delà de la trame
        a, b, c = ac[lag - 1], ac[lag], ac[lag + 1]
        d = (a - c) / (2 * (a - 2 * b + c)) if (a - 2 * b + c) else 0
        lag_f = lag + max(-0.5, min(0.5, d))
    else:
        lag_f = lag
    bpm = 60.0 * ips / lag_f
    # mesure : 3 ou 4 temps, d'après les temps forts. L'énergie des graves de chaque battement, mesurée à l'endroit
    # des attaques, est regroupée par 3 et par 4 : le regroupement qui fait ressortir un temps fort l'emporte.
    grave = (S[:, freqs < 250] ** 2).sum(axis=1)
    seuil = np.percentile(flux, 90)
    pics = [i for i in range(1, len(flux) - 1) if flux[i] >= seuil and flux[i] >= flux[i - 1] and flux[i] >= flux[i + 1]]
    mesure = "4/4"
    if len(pics) >= 12:
        t0 = pics[0]
        forces = {}
        for i in pics:
            k = int(round((i - t0) / lag_f))
            forces[k] = max(forces.get(k, 0.0), float(grave[min(len(grave) - 1, i + 1)]))
        if len(forces) >= 12:
            ks = np.array(sorted(forces))
            vs = np.array([forces[k] for k in ks])

            def contraste(n):
                g = [vs[ks % n == o].mean() for o in range(n) if (ks % n == o).any()]
                return float(max(g) / (np.mean(g) + 1e-9)) if len(g) == n else 0.0
            if contraste(3) > 1.25 and contraste(3) > 1.05 * contraste(4):
                mesure = "3/4"
    regularite = float(score[lag] / (ac[0] + 1e-9))
    # --- tonalité : chroma (60 Hz à 5 kHz), profils de Krumhansl
    sel = (freqs >= 60) & (freqs <= 5000)
    midi = 69 + 12 * np.log2(freqs[sel] / 440.0)
    classes = np.mod(np.round(midi).astype(int), 12)
    energie_bins = (S[:, sel] ** 2).mean(axis=0)
    chroma = np.bincount(classes, weights=energie_bins, minlength=12)
    chroma = chroma / (chroma.max() + 1e-12)
    meilleur = (-2.0, 0, "major")
    for k in range(12):
        for mode, prof in (("major", _MAJ), ("minor", _MIN)):
            r = float(np.corrcoef(chroma, np.roll(prof, k))[0, 1])
            if r > meilleur[0]:
                meilleur = (r, k, mode)
    tonalite = f"{NOTES[meilleur[1]]} {meilleur[2]}"
    # --- timbre, énergie, déroulé
    p = (S ** 2).sum(axis=1) + 1e-12
    centroide = float(((S ** 2) @ freqs / p).mean())
    basses = float((S[:, freqs < 150] ** 2).sum() / p.sum())
    rms = np.sqrt((x[: len(x) // sr * sr].reshape(-1, sr) ** 2).mean(axis=1)) if len(x) >= sr else np.array([np.sqrt((x ** 2).mean())])
    db = 20 * np.log10(rms + 1e-6)
    percussif = float(np.mean(flux) / (np.mean(logS.sum(axis=1)) + 1e-9) * 100)
    morceaux = np.array_split(db, min(6, len(db))) if len(db) >= 6 else [db]
    deroule = [round(float(m.mean()), 1) for m in morceaux]
    return {"duree": round(len(x) / sr, 1), "bpm": int(round(bpm)), "regularite": round(regularite, 3), "mesure": mesure,
            "tonalite": tonalite, "certitude_tonalite": round(meilleur[0], 2), "brillance": int(centroide), "basses": round(basses, 3),
            "percussif": round(percussif, 2), "volume_db": round(float(np.median(db)), 1), "dynamique_db": round(float(np.percentile(db, 95) - np.percentile(db, 10)), 1),
            "deroule_db": deroule}


NOTES_FR = {"C": "do", "D": "ré", "E": "mi", "F": "fa", "G": "sol", "A": "la", "B": "si"}


def tonalite_fr(t):
    """« A minor » → « la mineur », « C# minor » → « do dièse mineur », « B♭ major » → « si bémol majeur »."""
    m = re.match(r"^\s*([A-G])\s*([#♯b♭]?)\s*(\w*)", t or "")
    if not m:
        return t or ""
    from . import langue as L
    lg = (L.LANGUE or "fr")[:2]
    base = NOTES_FR[m.group(1)] if lg in ("fr", "es", "it") else ("H" if lg == "de" and m.group(1) == "B" else m.group(1))
    if lg == "es":
        base = {"ré": "re"}.get(base, base)
    note = base + {"#": _(" dièse"), "♯": _(" dièse"), "b": _(" bémol"), "♭": _(" bémol")}.get(m.group(2), "")
    mode = {"major": _("majeur"), "minor": _("mineur"), "dorian": _("dorien"), "phrygian": _("phrygien")}.get(m.group(3).lower(), m.group(3))
    return f"{note} {mode}".strip()


def decrire(m):
    """Mesures → description anglaise (pour le moteur) et résumé français (pour l'utilisateur)."""
    en, fr = [], []
    tempo = m["bpm"]
    en.append({True: "slow tempo", False: "moderate tempo"}[tempo < 80] if tempo < 110 else "fast tempo" if tempo > 135 else "upbeat tempo")
    fr.append(_("tempo {b} battements par minute", b=tempo))
    fr.append(_("tonalité {t}", t=tonalite_fr(m["tonalite"])))
    fr.append(_("mesure {m}", m=m["mesure"]))
    if m["mesure"] == "3/4":
        en.append("waltz feel in 3/4")
    en.append("minor key, emotional" if "minor" in m["tonalite"] else "major key, bright harmony")
    if m["brillance"] < 1400:
        en.append("warm dark timbre"); fr.append(_("son chaud et sombre"))
    elif m["brillance"] > 2800:
        en.append("bright crisp sound"); fr.append(_("son brillant"))
    if m["basses"] > 0.35:
        en.append("heavy deep bass"); fr.append(_("basses très présentes"))
    if m["percussif"] > 1.8 and m["regularite"] > 0.25:
        en.append("strong steady beat, prominent drums"); fr.append(_("rythme marqué, percussions présentes"))
    elif m["percussif"] < 0.8:
        en.append("no drums, flowing, rubato"); fr.append(_("peu ou pas de percussions"))
    d = m["deroule_db"]
    if len(d) >= 3:
        if d[-1] - d[0] > 6 and max(d) == d[-1] or d[-2] - d[0] > 6:
            en.append("gradual build-up to a powerful climax"); fr.append(_("monte en puissance"))
        elif d[0] - d[-1] > 6:
            en.append("starts strong, fades into calm"); fr.append(_("finit plus calme"))
        elif max(d) - min(d) < 3:
            en.append("steady even dynamics"); fr.append(_("régulier du début à la fin"))
    if m["dynamique_db"] > 18:
        en.append("wide dynamic range, orchestral contrasts"); fr.append(_("grands contrastes de volume"))
    return ", ".join(en), " ; ".join(fr)


def _ace_understand(chemin, params=None, progression=None, arret=lambda: False):
    """Genre, instruments, voix décrits par ace-understand (moteur de musique de ce poste), si sa version le permet."""
    from . import creatif as C, packs_ia as P
    try:
        cle, m, e = C.modele_pour("musique", params)
    except Exception:      # noqa: BLE001
        return None
    for genre in ("musique_gpu", "musique"):
        exe = os.path.join(P.dossier_moteur(genre), P._exe("ace-understand"))
        if os.path.exists(exe):
            break
    else:
        return None
    sortie = os.path.join(tempfile.mkdtemp(prefix="philcut-comprendre-"), "compris.json")
    roles = (e or {}).get("roles") or {}
    req = os.path.join(os.path.dirname(sortie), "demande.json")
    with open(req, "w", encoding="utf-8") as f:
        json.dump({"lm_model": roles.get("lm", ""), "synth_model": roles.get("dit", "")}, f)
    C._lancer(genre, ["--models", P.dossier_modele(cle), "--src-audio", chemin, "--request", req, "-o", sortie], progression, arret,
              journal="musique_comprendre", exe=exe, etape=_("Le moteur de musique écoute le morceau (genre, instruments, voix)"))
    try:
        with open(sortie, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def analyser(chemin, params=None, progression=None, arret=lambda: False, ecouter=True):
    """Analyse sur ce poste ; rien n'est envoyé. Renvoie {"mesures", "caption_en", "resume", "bpm", "tonalite", "mesure",
    "compris": bool}. Les paroles et les noms éventuels ne sont jamais gardés : seulement le style."""
    if progression:
        progression(0.05, _("Lecture du morceau…"))
    x, sr = _lire_audio(chemin)
    if arret():
        raise InterruptedError()
    if progression:
        progression(0.2, _("Mesure du tempo, de la tonalité et du déroulé…"))
    m = mesurer(x, sr)
    en, fr = decrire(m)
    res = {"mesures": m, "caption_en": en, "resume": fr, "bpm": m["bpm"], "tonalite": m["tonalite"], "mesure": m["mesure"], "compris": False,
           "fichier": os.path.basename(chemin)}
    if ecouter:
        try:
            u = _ace_understand(chemin, params, (lambda f, t="": progression(0.3 + 0.65 * f, t)) if progression else None, arret)
        except InterruptedError:
            raise
        except Exception:      # noqa: BLE001 : l'écoute fine est un plus, jamais un blocage
            u = None
        if u:
            cap = str(u.get("caption") or "")
            cap = re.sub(r"\b(by|from|like|inspired by)\s+[A-Z][\w'\-]+(\s+[A-Z][\w'\-]+)*", "", cap)      # pas de nom
            if cap:
                res["caption_en"] = _propre(f"{cap}, {en}")
                res["compris"] = True
            try:
                b = int(float(u.get("bpm") or 0))
                if 40 <= b <= 220:
                    res["bpm"] = b
            except (TypeError, ValueError):
                pass
            if u.get("keyscale"):
                res["tonalite"] = str(u["keyscale"])[:20]
    if progression:
        progression(1.0, _("Analyse terminée."))
    return res


# ------------------------------------------------------------------ un style fait de plusieurs morceaux (1.4.115)
# Philippe (13/12 10h07) : « pour trouver le vrai style il faut plusieurs fichiers … cela permet de faire le style pour un
# type de compo ». Les points communs (présents dans la moitié des morceaux au moins) et les plages (tempo de … à …) ; un
# écart trop grand est signalé (une ballade et un rock ne font pas un style).
def _morceau_de(r, chemin=""):
    """Ce qui est gardé d'une analyse dans un style : jamais les paroles ni le son, seulement le style."""
    out = {k: r[k] for k in ("caption_en", "resume", "bpm", "tonalite", "mesure") if r.get(k) not in (None, "")}
    out["fichier"] = r.get("fichier") or os.path.basename(chemin or "")
    if chemin:
        out["chemin"] = chemin
    return out


def _termes(cap):
    return [t.strip().lower() for t in re.split(r"[,;]", cap or "") if t.strip()]


def fusionner(morceaux):
    """[analyses] → {"caption_en", "resume", "bpm", "bpm_min", "bpm_max", "tonalite", "mesure", "ecart", "n"}."""
    from collections import Counter
    ms = [m for m in (morceaux or []) if m.get("caption_en") or m.get("bpm")]
    n = len(ms)
    if not n:
        return {}
    if n == 1:
        m = dict(ms[0])
        m.update(n=1, ecart="", bpm_min=m.get("bpm") or 0, bpm_max=m.get("bpm") or 0)
        return m
    seuil = (n + 1) // 2                                   # la moitié au moins
    compte = Counter(t for m in ms for t in dict.fromkeys(_termes(m.get("caption_en"))))
    communs = [t for t, c in compte.most_common() if c >= seuil]
    bpms = sorted(int(m["bpm"]) for m in ms if m.get("bpm"))
    bpm = bpms[len(bpms) // 2] if bpms else 0
    tons = Counter(m.get("tonalite") for m in ms if m.get("tonalite"))
    mineur = sum(1 for m in ms if "minor" in str(m.get("tonalite") or ""))
    ton = tons.most_common(1)[0][0] if tons else ""
    mes = Counter(m.get("mesure") for m in ms if m.get("mesure"))
    mesure = mes.most_common(1)[0][0] if mes else ""
    en = list(communs)
    if bpms and bpms[-1] - bpms[0] >= 8:
        en.append(f"tempo around {bpms[0]}-{bpms[-1]} bpm")
    fr_communs = Counter(t.strip() for m in ms for t in dict.fromkeys((m.get("resume") or "").split(" ; "))
                         if t.strip() and not re.match(r"^(tempo|tonalit|mesure)", t.strip(), re.I))
    fr = [_("{n} morceaux écoutés", n=n)]
    if bpms:
        fr.append(_("tempo {a} à {b} (le plus souvent {m})", a=bpms[0], b=bpms[-1], m=bpm) if bpms[-1] != bpms[0] else
                  _("tempo {b} battements par minute", b=bpm))
    if ton:
        fr.append(_("tonalité la plus fréquente : {t}", t=tonalite_fr(ton)) + (" " + _("(mineur dans {k} sur {n})", k=mineur, n=n)
                                                                               if 0 < mineur < n else ""))
    if mesure:
        fr.append(_("mesure {m}", m=mesure))
    fr += [t for t, c in fr_communs.most_common() if c >= seuil]
    # écart : tempos très éloignés, ou peu de points communs entre les morceaux
    ecart = ""
    tous = [set(_termes(m.get("caption_en"))) for m in ms]
    moyen = sum(len(x) for x in tous) / n if n else 0
    if bpms and bpms[-1] - bpms[0] > 45:
        ecart = _("Les tempos vont de {a} à {b} : ces morceaux ne sont peut-être pas du même type. Un style par type de compo "
                  "(ballades, rock…) sera plus juste.", a=bpms[0], b=bpms[-1])
    elif moyen >= 4 and len(communs) < max(2, moyen * 0.25):
        ecart = _("Ces morceaux ont peu de points communs : le style risque d'être flou. Un style par type de compo sera plus juste.")
    return {"caption_en": _propre(", ".join(en))[:900], "resume": " ; ".join(fr), "bpm": bpm, "bpm_min": bpms[0] if bpms else 0,
            "bpm_max": bpms[-1] if bpms else 0, "tonalite": ton, "mesure": mesure, "ecart": ecart, "n": n}


CONSIGNE_STYLE = """Several songs by the same composer were analysed. Write ONE music style description in English for an AI music
generator: genre, era, instrumentation, tempo range, mood, harmony, production. Keep only what the songs share. 25 to 45 words,
comma-separated, no names, no song titles, no lyrics. Answer only with the description.
Common points measured: {communs}
Each song: {chacun}"""


def rediger_style(fusion, morceaux, params=None):
    """L'IA de ce poste rédige la description d'après les points communs ; rien ne sort. Renvoie le texte, ou "" ."""
    from . import ia_locale
    modele = ia_locale.modele_actif(params)
    if not modele:
        return ""
    chacun = " | ".join(f"{m.get('bpm', '?')} bpm, {m.get('tonalite', '')}, {m.get('caption_en', '')[:200]}" for m in morceaux[:8])
    r = ia_locale.generer(modele, CONSIGNE_STYLE.format(communs=fusion.get("caption_en", ""), chacun=chacun), [],
                          systeme="You describe musical styles without naming anyone.", params=params)
    t = _propre(re.sub(r"[\"\n]+", " ", r if isinstance(r, str) else str(r or "")))
    t = re.sub(r"\b(by|from|like|inspired by)\s+[A-Z][\w'\-]+(\s+[A-Z][\w'\-]+)*", "", t)
    return t[:600] if len(t.split()) >= 6 else ""

# ------------------------------------------------------------------ passage, voix d'un morceau (0.9.63)
def extraire_passage(chemin, debut, fin, sortie=None):
    """Le passage choisi d'un morceau (WAV), pour s'en inspirer ou en décrire la voix ; la déclaration de droits suit.
    Tout le morceau : le fichier d'origine, sans copie."""
    from . import moteur
    duree = float((moteur.sonder(chemin) or {}).get("duree") or 0)
    debut, fin = max(0.0, float(debut or 0)), float(fin or 0)
    if debut < 0.2 and (not fin or (duree and fin >= duree - 0.2)):
        return chemin
    if fin <= debut + 2:
        raise RuntimeError(_("Passage trop court : gardez au moins quelques secondes."))
    if not sortie:
        base = os.path.splitext(os.path.basename(chemin))[0][:60]
        sortie = os.path.join(tempfile.gettempdir(), "philcut-passages", f"{base}_{int(debut)}-{int(fin)}s.wav")
    os.makedirs(os.path.dirname(sortie), exist_ok=True)
    cmd = [moteur.ffmpeg(), "-v", "error", "-y", "-ss", f"{debut:.2f}", "-t", f"{fin - debut:.2f}", "-i", chemin, "-vn", "-ac", "2",
           "-ar", "44100", sortie]
    try:
        from .packs_ia import _options_processus
        opts = {k: v for k, v in _options_processus().items() if k != "preexec_fn"}
    except Exception:      # noqa: BLE001
        opts = {}
    r = subprocess.run(cmd, capture_output=True, timeout=300, **opts)
    if r.returncode != 0 or not os.path.exists(sortie):
        raise RuntimeError(_("Passage non extrait : {e}", e=r.stderr.decode("utf-8", "replace")[-200:]))
    d = droits(chemin)
    if d:
        declarer(sortie, **{k: v for k, v in d.items() if k != "declare_le"})
    return sortie


def mesurer_voix(x, sr):
    """Mesures d'une voix seule : hauteur médiane, étendue, vibrato, brillance, souffle, grain. Rien n'est gardé de la
    mélodie ni des paroles : seulement la manière de chanter."""
    import numpy as np
    n, hop = 2048, 256
    if len(x) < n * 8:
        raise RuntimeError(_("Passage trop court pour décrire la voix."))
    nb = 1 + (len(x) - n) // hop
    idx = np.arange(n)[None, :] + hop * np.arange(nb)[:, None]
    tr = x[idx] * np.hanning(n).astype(np.float32)
    rms = np.sqrt((tr ** 2).mean(axis=1)) + 1e-9
    db = 20 * np.log10(rms / rms.max())
    actives = db > -30
    F = np.fft.rfft(tr, 2 * n, axis=1)
    ac = np.fft.irfft(np.abs(F) ** 2, axis=1)[:, :n]
    ac = ac / (ac[:, :1] + 1e-12)
    lmin, lmax = int(sr / 1000), int(sr / 70)
    lag = lmin + np.argmax(ac[:, lmin:lmax], axis=1)
    force = ac[np.arange(nb), lag]
    voisees = actives & (force > 0.45)
    if voisees.sum() < 20:
        raise RuntimeError(_("Pas assez de chant dans ce passage : choisissez un passage où la voix chante."))
    f0 = sr / lag[voisees].astype(np.float32)
    cents = 1200 * np.log2(f0 / 440.0)
    med = float(np.median(f0))
    p10, p90 = np.percentile(f0, [10, 90])
    etendue = float(12 * np.log2(p90 / p10))
    # vibrato : petites oscillations autour de la note tenue (écart à la médiane glissante, 0,3 s)
    k = max(3, int(0.3 * sr / hop) | 1)
    pad = np.pad(cents, k // 2, mode="edge")
    lisse = np.array([np.median(pad[i:i + k]) for i in range(len(cents))])
    ecart = np.abs(cents - lisse)
    vibrato = float(np.median(ecart[ecart < 150])) if (ecart < 150).any() else 0.0
    S = np.abs(np.fft.rfft(tr[actives], axis=1)) ** 2
    fr = np.fft.rfftfreq(n, 1.0 / sr)
    p = S.sum(axis=1) + 1e-12
    centroide = float((S @ fr / p).mean())
    souffle = float((S[:, fr > 4000].sum(axis=1) / p).mean())
    return {"f0": round(med, 1), "etendue": round(etendue, 1), "vibrato": round(vibrato, 1), "brillance": int(centroide),
            "souffle": round(souffle, 3), "nettete": round(float(np.median(force[voisees])), 2)}


def decrire_voix_mesures(m, deviner=True):
    """Mesures → (description anglaise pour le moteur, résumé dans la langue de PhilCut). deviner=False : la hauteur dit seulement grave ou
    aigu, jamais homme ou femme (1.4.216, Philippe : « en rock un chanteur peut chanter haut »)."""
    en, fr = [], []
    f0 = m["f0"]
    if not deviner:
        from . import voix_familles as VF
        x, y = VF.decrire({"hauteur": VF.reglages_depuis_mesures({"f0": f0})["hauteur"]})
        en.append(x[:x.index("vocals") + 6] + (", alto to tenor range" if "alto to tenor" in x else "")); fr.append(y.split(",")[0])
    elif f0 < 130:
        en.append("deep low male vocals"); fr.append(_("voix d'homme grave"))
    elif f0 < 175:
        en.append("male vocals, tenor range"); fr.append(_("voix d'homme, registre de ténor"))
    elif f0 < 210:
        en.append("androgynous mid-range vocals"); fr.append(_("voix médium, entre homme et femme"))
    elif f0 < 300:
        en.append("female vocals, alto to mezzo range"); fr.append(_("voix de femme, registre d'alto"))
    else:
        en.append("high female vocals, soprano range"); fr.append(_("voix de femme aiguë, registre de soprano"))
    if m["etendue"] > 14:
        en.append("wide vocal range with big leaps"); fr.append(_("grande étendue, grands sauts"))
    elif m["etendue"] < 6:
        en.append("narrow melody close to speech"); fr.append(_("mélodie resserrée, proche de la parole"))
    if m["vibrato"] > 25:
        en.append("pronounced vibrato"); fr.append(_("vibrato marqué"))
    elif m["vibrato"] > 10:
        en.append("light vibrato"); fr.append(_("léger vibrato"))
    else:
        en.append("straight tone"); fr.append(_("voix droite, sans vibrato"))
    if m["brillance"] > 2600:
        en.append("bright clear timbre"); fr.append(_("timbre clair et brillant"))
    elif m["brillance"] < 1500:
        en.append("warm dark timbre"); fr.append(_("timbre chaud et sombre"))
    if m["souffle"] > 0.12:
        en.append("airy breathy delivery"); fr.append(_("voix soufflée"))
    if m["nettete"] < 0.6:
        en.append("raspy gritty tone"); fr.append(_("grain rauque"))
    elif m["nettete"] > 0.85:
        en.append("smooth clean tone"); fr.append(_("son lisse et net"))
    return ", ".join(en), ", ".join(fr)


def decrire_voix(chemin_voix, progression=None, arret=lambda: False):
    """Description de la manière de chanter d'une voix SEULE (déjà séparée de la musique) ; jamais un clone."""
    if progression:
        progression(0.1, _("Lecture de la voix…"))
    x, sr = _lire_audio(chemin_voix, sr=16000, max_s=120)
    if arret():
        raise InterruptedError()
    if progression:
        progression(0.4, _("Mesure de la hauteur, de l'étendue, du vibrato et du timbre…"))
    m = mesurer_voix(x, sr)
    en, fr = decrire_voix_mesures(m, deviner=False)
    if progression:
        progression(1.0, _("Voix décrite."))
    return {"en": en, "fr": fr, "mesures": m}


# ------------------------------------------------------------------ création
def creer(fiche, sortie, params=None, progression=None, arret=lambda: False, traduire=None):
    """Fabrique le morceau (MP3) d'après la fiche ; renvoie (chemin, consigne envoyée)."""
    from . import creatif as C
    f = dict(fiche_vide(), **(fiche or {}))
    c = consigne(f, params, traduire)
    options = {"keyscale": c["keyscale"], "timesignature": c["timesignature"]}
    src = f.get("source") or {}
    if src.get("chemin"):
        if not peut_partir_de(src["chemin"]):
            raise RuntimeError(_("Ce morceau n'est pas déclaré libre de droits ou à vous : PhilCut peut seulement s'inspirer de son style."))
        options.update(source=src["chemin"], force_source=float(src.get("force", 0.5)), fidele=bool(src.get("fidele")))
        if not f["instrumental"] and (f.get("paroles") or "").strip() and not chant_retire(f):
            options["force_source"] = max(FORCE_CHANT, options["force_source"])
        if chant_retire(f):
            from . import separation as S
            manque = S.manquant(params)
            if manque and src.get("chant") == "retirer":
                raise RuntimeError(_("Pour retirer le chanteur d'origine : {m}", m=manque))
            if not manque:
                import tempfile
                entier = progression
                pistes = S.separer(src["chemin"], tempfile.mkdtemp(prefix="philcut-sans-chant-"), 0.0, float(f["duree"]), params,
                                   (lambda x, t="": entier(0.3 * x, _("Chanteur d'origine retiré (sur ce poste)…"))) if entier else None, arret)
                options["source"] = pistes["musique"]
                if entier:
                    progression = lambda x, t="": entier(0.3 + 0.7 * x, t)
        if options["source"] == src["chemin"] and voix_voulue(f):
            options["timbre_source"] = False              # la mélodie du morceau, pas le timbre de son chanteur
    ref = f.get("voix_reference") or {}
    if ref.get("chemin"):
        d = droits(ref["chemin"])
        if not (d.get("voix_a_moi") or d.get("voix_accord")):
            raise RuntimeError(_("La voix de référence doit être la vôtre ou celle d'une personne qui a donné son accord (à déclarer)."))
        options["reference"] = ref["chemin"]
    if f.get("moteur") in ("lyria", "lyria4"):              # 1.4.194 : au choix, prix sur le bouton ; 1.4.244 : Lyria 4 à part
        if src.get("chemin") or ref.get("chemin"):
            raise RuntimeError(_("Lyria ne part ni d'un morceau ni d'une voix de référence : retirez-les, ou choisissez le moteur de ce poste."))
        from . import musique_cloud as MC
        return MC.musique(c["caption"], sortie, float(f["duree"]), params, bool(f["instrumental"]), f.get("paroles") or "",
                          f.get("langue") or "fr", c["bpm"], c["keyscale"], progression, arret, quatre=f.get("moteur") == "lyria4"), c
    r = C.musique(c["caption"], sortie, float(f["duree"]), params, bool(f["instrumental"]), f.get("paroles") or "", langue=f.get("langue") or "fr",
                  bpm=c["bpm"], progression=progression, arret=arret, voix="", options=options)
    c["genre_voulu"], c["genre_entendu"], c["sans_chant"] = genre_voulu(f, params), "", False
    if not f["instrumental"] and (f.get("paroles") or "").strip():
        # 1.4.213 (Philippe, 26/12 22h15 : « musique ok mais pas de voix, les versets ne sont plus lus ») : PhilCut écoute ce qu'il a fait
        if progression:
            progression(0.98, _("PhilCut écoute si les paroles sont chantées…"))
        c["genre_entendu"], c["sans_chant"] = ecouter_chant(r, params, arret)
    return r, c


def genre_voulu(f, params=None):
    """"femme" ou "homme" si la fiche le dit, sinon ""."""
    from . import voix_familles as VF
    if (f or {}).get("instrumental"):
        return ""
    if f.get("voix_force"):
        return f["voix_force"] if f["voix_force"] in ("femme", "homme") else ""
    if not (f.get("voix_decrite") or {}).get("en"):
        return ""
    return VF.genre_du_texte(VF.completer(params, f["voix_decrite"], f.get("voix_choisie")).get("en"))


def ecouter_chant(chemin, params=None, arret=lambda: False):
    """(« homme », « femme » ou "" si ce n'est pas net, True si on n'entend aucun chant), d'après la voix du morceau créé, isolée sur ce poste."""
    import shutil
    import tempfile
    from . import labo_local as LL, separation as S
    if S.manquant(params):
        return "", False
    d = tempfile.mkdtemp(prefix="philcut-ecoute-")
    try:
        p = S.separer(chemin, d, 0.0, 90.0, params, None, arret)
        if LL.sans_chant(p["voix"], p.get("musique", "")):
            return "", True
        f0 = LL.hauteur_mediane(p["voix"], 60)
        return "homme" if 0 < f0 < 175 else "femme" if f0 > 215 else "", False
    except InterruptedError:
        raise
    except Exception:      # noqa: BLE001 : ce contrôle n'empêche jamais d'avoir son morceau
        return "", False
    finally:
        shutil.rmtree(d, ignore_errors=True)


def genre_entendu(chemin, params=None, arret=lambda: False):
    """1.4.200 : le chant du morceau créé semble d'un homme ou d'une femme (sa hauteur) ; "" si ce n'est pas net."""
    return ecouter_chant(chemin, params, arret)[0]


def recette(fiche, c):
    """Ce qui est gardé à côté du morceau (« .ia.json ») pour le refaire ou le modifier, ici ou sur un autre appareil."""
    f = dict(fiche)
    lyria = f.pop("moteur", "")                              # jamais dans la recette : « refaire » relancerait un moteur payant
    insp = f.get("inspiration") or {}
    if insp:                                                 # le style du morceau d'inspiration, jamais le morceau
        f["inspiration"] = {k: insp[k] for k in ("caption_en", "resume", "bpm", "tonalite", "mesure", "fichier") if k in insp}
    r = {"famille": "musique", "intention": "musique", "fiche": f, "anglais": c.get("caption", ""),
         "prompt": f.get("phrase", ""), "duree": f.get("duree"), "instrumental": f.get("instrumental"), "paroles": f.get("paroles", ""),
         "voix": f.get("voix"), "langue": f.get("langue")}
    from .recettes_ia import empreinte
    import time
    r.update(empreinte=empreinte(r), moteur=f"gemini:{lyria}" if lyria else "locale:ace-step", date=time.strftime("%Y-%m-%d %H:%M"))
    return r
