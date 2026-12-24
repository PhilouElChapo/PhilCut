"""Styles « à la manière de » (0.9.20). On écrit dans l'Atelier IA « chanté à la manière de Sinatra, orchestre façon
Liza Minnelli » ou « un cow-boy à la John Wayne, look Star Wars » ; les moteurs ne connaissent pas les noms (et ne
doivent pas copier une personne ou une œuvre), alors PhilCut remplace chaque nom par la DESCRIPTION de son style :
pour la musique, le grain et la manière de chanter, l'orchestre, l'époque ; pour l'image et la vidéo, la lumière, la
pellicule, les décors, les costumes et le jeu d'acteur (attitude, démarche, manière de parler). Un style, une époque,
un genre ne sont à personne ; le visage, la voix exacte d'une personne et les personnages, logos et noms d'une œuvre,
si : la description n'en reprend aucun.

Les références connues sont ci-dessous (hors ligne, rien n'est envoyé). Un nom inconnu peut être transposé par l'IA,
locale ou cloud, sur votre clic ; la réponse est gardée dans « Mes styles » (Préférences › Assistant et IA), modifiable.
"""
import json
import re
import unicodedata

from .langue import _

# (noms reconnus, {voix, musique, image, jeu}) — descriptions en anglais, la langue des moteurs ; aucune ne décrit un visage.
_R = [
    # ---- chanteurs et chanteuses
    (["sinatra", "frank sinatra"], {
        "voix": "smooth baritone crooner vocals, relaxed behind-the-beat phrasing, warm legato, confident swing delivery",
        "musique": "1950s swing big band, lush strings, brass stabs, walking upright bass, brushed drums",
        "jeu": "suave 1950s crooner archetype, sharp tailored suit and fedora, relaxed confident swagger, wry charm"}),
    (["liza minnelli", "minnelli"], {
        "voix": "powerful theatrical belting female vocals, dramatic vibrato, Broadway showstopper energy",
        "musique": "Broadway cabaret show tune, brassy pit orchestra, vamping piano, big dramatic finale, 1970s showbiz",
        "jeu": "cabaret performer archetype, sequins, bowler hat, jazz hands, dazzling stage presence"}),
    (["edith piaf", "piaf*"], {
        "voix": "intense French chanson female vocals, rolling r's, fierce vibrato, heartbreaking emotion",
        "musique": "1940s Parisian chanson, accordion, waltz rhythm, small café orchestra",
        "jeu": "small fragile singer in a simple black dress, intense emotional gestures"}),
    (["jacques brel", "brel*"], {
        "voix": "impassioned French chanson male vocals, theatrical crescendos, intense spoken-sung delivery",
        "musique": "1960s French chanson, accordion, swelling orchestra, building waltz", "jeu": "sweating, intense, theatrical singer with expansive gestures"}),
    (["aznavour", "charles aznavour"], {
        "voix": "tender nasal French crooner male vocals, intimate and melancholic", "musique": "1960s French ballad, strings, piano, soft orchestra"}),
    (["gainsbourg", "serge gainsbourg"], {
        "voix": "low whispered half-spoken male vocals, ironic and sensual, cigarette-smoky",
        "musique": "late 1960s French pop, funky bass, orchestral strings, cool and sultry",
        "jeu": "nonchalant provocative dandy, unshaven, crumpled jacket, half-smile"}),
    (["johnny hallyday", "johnny*", "hallyday"], {
        "voix": "raspy powerful French rock male vocals, roaring stadium delivery",
        "musique": "French stadium rock, big electric guitars, harmonica, anthemic chorus",
        "jeu": "leather-clad rock idol, biker attitude, arms raised to the crowd"}),
    (["elvis", "elvis presley"], {
        "voix": "deep rockabilly male vocals, hiccuping, velvet baritone", "musique": "1950s rock and roll, slapback echo, twangy guitar, upright bass",
        "jeu": "1950s rock and roll idol archetype, quiff, swiveling hips, high-collared jumpsuit"}),
    (["louis armstrong", "armstrong*"], {
        "voix": "gravelly warm jazz male vocals, joyful scat", "musique": "New Orleans jazz, trumpet solos, clarinet, banjo, swing"}),
    (["ella fitzgerald", "ella*"], {"voix": "clear agile jazz female vocals, playful scat, perfect diction", "musique": "swing jazz, big band, piano trio"}),
    (["ray charles"], {"voix": "soulful raspy male vocals, gospel shouts", "musique": "1960s soul and R&B, electric piano, gospel backing singers"}),
    (["johnny cash", "cash*"], {"voix": "deep resonant country male baritone, plain storytelling", "musique": "boom-chicka-boom country, train beat, acoustic guitar",
                                "jeu": "man in black archetype, black clothes, guitar slung low, stern gaze"}),
    (["michael jackson"], {"voix": "high energetic pop male vocals, hiccups and yelps", "musique": "1980s funk pop, tight drum machine, slap bass, synth stabs",
                           "jeu": "sharp pop dancer, sequined glove, moonwalk-like glides, crisp spins"}),
    (["madonna*"], {"voix": "bright confident pop female vocals", "musique": "1980s dance pop, synth bass, drum machine, catchy hooks"}),
    (["whitney houston", "whitney"], {"voix": "soaring powerful female R&B vocals, gospel melisma", "musique": "1990s power ballad, piano, strings, key change"}),
    (["adele*"], {"voix": "rich soulful female vocals, powerful chest voice, emotional", "musique": "piano soul ballad, strings, big drums"}),
    (["amy winehouse", "winehouse"], {"voix": "smoky retro soul female vocals, jazzy phrasing", "musique": "1960s retro soul, horn section, Motown drums"}),
    (["david bowie", "bowie"], {"voix": "theatrical androgynous male vocals, wide range", "musique": "glam rock, art rock, saxophone, synths",
                                "jeu": "glam rock star archetype, glitter, bold makeup, alien elegance"}),
    (["freddie mercury", "mercury*"], {"voix": "operatic powerful male rock vocals, huge range, theatrical", "musique": "arena rock with operatic choirs and piano"}),
    (["queen*"], {"voix": "operatic multitracked rock harmonies", "musique": "1970s arena rock, layered vocal harmonies, piano, stacked guitar orchestra, stomping beat"}),
    (["beatles", "les beatles", "the beatles"], {"voix": "bright male vocal harmonies, Liverpool pop", "musique": "1960s British pop rock, jangly guitars, bass, catchy melodies"}),
    (["abba"], {"voix": "bright female pop harmonies", "musique": "1970s Europop, disco piano, glossy strings, catchy chorus"}),
    (["bob marley", "marley*"], {"voix": "relaxed soulful Jamaican male vocals", "musique": "roots reggae, offbeat skank guitar, deep bass, one-drop drums"}),
    (["ac/dc", "acdc", "ac dc"], {"voix": "high screeching hard rock male vocals", "musique": "1970s blues-based hard rock, two overdriven electric guitars playing punchy open power-chord riffs with stops, bluesy pentatonic lead guitar solo, solid eighth-note bass, dry hard-hitting drums, raw live band sound, swaggering, 125 bpm"}),
    (["pink floyd"], {"voix": "dreamy detached male vocals", "musique": "psychedelic progressive rock, long guitar solos, synth pads, spacey"}),
    (["nirvana", "kurt cobain"], {"voix": "raw raspy grunge male vocals, quiet-loud", "musique": "1990s grunge, distorted guitars, heavy drums"}),
    (["daft punk"], {"voix": "vocoder robot vocals", "musique": "French house, filtered disco samples, four-on-the-floor, funky bass",
                     "jeu": "two robot-helmeted performers archetype, chrome, glowing visors"}),
    (["jean-michel jarre", "jarre*"], {"musique": "1970s electronic synth symphony, analog arpeggios, spacey pads, laser show grandeur"}),
    (["vangelis"], {"musique": "lush analog synth score, Yamaha CS-80 brass, melancholic and epic"}),
    (["hans zimmer", "zimmer*"], {"musique": "epic modern film score, huge low brass, pounding taiko percussion, relentless string ostinato, deep synth bass, slow build to a massive climax"}),
    (["john williams"], {"musique": "grand symphonic adventure film score, full orchestra, heroic trumpet and horn fanfares, soaring violins, swirling woodwinds, timpani and cymbals, march rhythm, concert hall"}),
    (["ennio morricone", "morricone"], {"musique": "spaghetti western score, whistling, twangy guitar, choir, trumpet, whip cracks"}),
    (["mozart"], {"musique": "classical era symphony, light transparent orchestra, singing first violins, lively second violins and violas, cellos and basses, pairs of oboes, bassoons and horns answering, graceful balanced phrases, sparkling allegro, concert hall, 126 bpm"}),
    (["vivaldi"], {"musique": "Italian baroque concerto, virtuosic solo violin over a string orchestra, driving repeated sixteenth notes, harpsichord and cello continuo, echo effects between soloist and ensemble, bright church acoustics, 112 bpm"}),
    # 1.4.112 (Philippe, 13/12 01h10 : « à la manière de Debussy, Ravel, Tchaïkovski ») : compositeurs (le style seulement)
    (["debussy", "claude debussy"], {"musique": "French impressionist piano and orchestra, whole-tone and pentatonic colours, floating parallel chords, harp and flute shimmer, watery hazy textures"}),
    (["ravel", "maurice ravel"], {"musique": "French orchestral colour, precise jewel-like orchestration, Spanish and jazz touches, slow hypnotic crescendo, lush harmonies"}),
    (["tchaikovsky", "tchaïkovski", "tchaikovski"], {"musique": "Russian romantic ballet, large symphony orchestra, sweeping violin and cello melodies, harp arpeggios, celesta sparkle, flutes and clarinets, broad brass climaxes, timpani and cymbals, concert hall"}),
    (["chopin"], {"musique": "romantic solo piano, singing rubato melodies, nocturne and waltz, delicate ornaments, melancholy"}),
    (["satie", "erik satie"], {"musique": "sparse minimalist piano, slow gentle repeated chords, simple floating melody, quiet and dreamy"}),
    (["bach", "jean-sébastien bach", "j.s. bach"], {"musique": "German baroque orchestral suite, interweaving counterpoint, violins, oboes, baroque trumpets and timpani, harpsichord and cello continuo, steady walking bass, fugal entries, church acoustics, 92 bpm"}),
    (["beethoven"], {"musique": "early romantic symphony, full symphony orchestra, short insistent rhythmic motif passed between strings, woodwinds and horns, sudden loud and soft contrasts, stormy tremolo strings, trumpets and timpani in heroic climaxes, concert hall, 108 bpm"}),
    (["rachmaninov", "rachmaninoff"], {"musique": "late romantic piano concerto, huge rich chords, passionate sweeping strings, bell-like low notes"}),
    (["grieg"], {"musique": "Nordic romantic orchestra, folk-like melodies, morning pastoral flute, trolls march"}),
    (["saint-saëns", "saint-saens"], {"musique": "French romantic, playful elegant orchestra, organ grandeur, descriptive animal-like motifs"}),
    (["bizet"], {"musique": "French opera orchestra, Spanish rhythms, castanets, catchy bold melodies"}),
    (["stravinsky", "stravinski"], {"musique": "modern orchestral ballet, driving irregular rhythms, bold dissonant brass, folk fragments"}),
    (["dvořák", "dvorak"], {"musique": "Bohemian romantic symphony, folk-inspired melodies, warm horns, wide landscapes"}),
    (["mahler"], {"musique": "vast late romantic symphony, huge orchestra, intimate songs, march and Ländler, cosmic climaxes"}),
    (["wagner"], {"musique": "monumental romantic opera orchestra, leitmotifs, heroic brass, rising endless chromatic tension"}),
    (["puccini"], {"musique": "Italian romantic opera, soaring lyrical melodies, lush strings, emotional climaxes"}),
    (["verdi"], {"musique": "Italian opera, rousing choruses, dramatic orchestra, oom-pah accompaniments, big arias"}),
    (["schubert"], {"musique": "early romantic lieder and chamber music, songlike melodies, gentle piano, bittersweet modulations"}),
    (["liszt"], {"musique": "virtuosic romantic piano, thunderous octaves, rhapsodic Hungarian flair"}),
    (["brahms"], {"musique": "dense warm romantic orchestra, rich horns and cellos, lyrical and noble"}),
    (["fauré", "faure"], {"musique": "French late romantic, refined gentle piano and strings, elegant modal harmonies, serene"}),
    (["prokofiev", "prokofiev"], {"musique": "20th-century Russian, playful sarcastic melodies, sharp rhythms, bright woodwinds, storybook orchestra"}),
    (["holst"], {"musique": "epic orchestral suite, majestic brass, driving 5/4 ostinato, cosmic grandeur"}),
    (["moussorgski", "mussorgsky"], {"musique": "Russian orchestral colour, bold heavy chords, folk modes, dark and grand pictures"}),
    (["einaudi", "ludovico einaudi"], {"musique": "modern minimalist piano, repetitive gentle patterns, emotional cinematic swells"}),
    (["philip glass", "glass*"], {"musique": "minimalist repetitive arpeggios, pulsing ensemble, slow harmonic shifts, hypnotic"}),
    # ---- acteurs, actrices : le jeu, jamais le visage
    (["john wayne", "wayne*"], {
        "jeu": "classic Hollywood cowboy archetype, slow rolling walk, laconic drawl, wide-brimmed hat, leather vest, steady unflinching gaze",
        "image": "1950s Technicolor western, Monument Valley-like desert buttes, warm saturated colors"}),
    (["clint eastwood", "eastwood*"], {
        "jeu": "taciturn gunslinger archetype, squinting eyes, poncho, cigarillo, few words, menacing calm",
        "image": "spaghetti western, extreme close-ups, dusty sun-bleached tones, wide desert vistas"}),
    (["alain delon", "delon"], {
        "jeu": "cool impassive 1960s French gangster archetype, trench coat and fedora, minimal gestures, icy silence, elegant poise",
        "image": "1960s French policier, cold blue-grey palette, rain-wet Paris streets, neon at night"}),
    (["simon templar", "le saint*", "templar*"], {
        "jeu": "suave 1960s British gentleman-adventurer archetype, tailored light suit, raised eyebrow, wry half-smile, unhurried elegance, "
               "witty and charming under pressure",
        "image": "1960s British TV adventure series look, glossy colors, Riviera sunshine, vintage white sports car"}),
    (["roger moore"], {
        "jeu": "debonair British gentleman archetype, polished manners, ironic raised eyebrow, light humor, impeccable suit",
        "image": "1970s glamorous spy-adventure look, jet-set locations, warm sunny tones"}),
    (["cary grant"], {"jeu": "urbane charming leading man archetype, effortless poise, playful wit, sharp tailoring",
                      "image": "1950s Hollywood romantic thriller, Technicolor, elegant Riviera"}),
    (["belmondo", "jean-paul belmondo", "bebel*"], {
        "jeu": "charming roguish French adventurer archetype, cheeky grin, nonchalant swagger, does his own stunts, quick banter",
        "image": "1970s French action comedy, rooftop chases, sunny Riviera, vintage cars"}),
    (["jean gabin", "gabin*"], {"jeu": "gruff working-class patriarch, heavy calm presence, sparing words", "image": "1950s French black and white film, Parisian bistro"}),
    (["louis de funes", "de funes", "funes"], {"jeu": "hyperactive irascible comic, frantic grimaces, explosive tantrums, fast gestures",
                                               "image": "1960s French comedy, bright colors, slapstick"}),
    (["bourvil"], {"jeu": "naive good-natured simpleton, gentle befuddled smile, clumsy kindness"}),
    (["lino ventura", "ventura*"], {"jeu": "tough taciturn hard man, contained anger, stocky stillness"}),
    (["charlie chaplin", "chaplin", "charlot*"], {"jeu": "silent film tramp archetype, bowler hat, cane, baggy trousers, waddling walk, pantomime",
                                                 "image": "1920s silent film, black and white, film scratches, iris transitions, intertitles"}),
    (["humphrey bogart", "bogart"], {"jeu": "hard-boiled detective archetype, trench coat, fedora, cigarette, world-weary lisp",
                                     "image": "1940s film noir, high-contrast black and white, venetian blind shadows"}),
    (["marilyn monroe", "marilyn*"], {"jeu": "1950s Hollywood glamour archetype, breathy voice, playful innocence, white halter dress",
                                     "image": "1950s Technicolor glamour, soft focus, studio lighting"}),
    (["audrey hepburn", "hepburn*"], {"jeu": "elegant gamine archetype, little black dress, pearls, graceful poise"}),
    (["james dean"], {"jeu": "rebellious 1950s youth archetype, red jacket, slouch, brooding"}),
    (["bruce lee"], {"jeu": "martial arts master archetype, lightning-fast strikes, intense focus, battle cries", "image": "1970s kung fu film, crash zooms"}),
    (["schwarzenegger", "arnold*"], {"jeu": "muscular action hero archetype, stoic one-liners, heavy machine gun", "image": "1980s action movie, explosions, neon and smoke"}),
    # ---- films, sagas, réalisateurs : le look, jamais les personnages ni les logos
    (["star wars", "la guerre des etoiles"], {
        "image": "1970s space opera look, anamorphic widescreen, film grain, used and weathered spaceships, twin-sun desert planets, "
                 "glowing energy blades, practical models, sweeping starfields",
        "jeu": "space opera heroes and villains archetypes, flowing robes, armored helmets, laser blasters", "musique": "grand symphonic space adventure score"}),
    (["indiana jones"], {"image": "1930s pulp adventure look, golden desert light, ancient temples, jungle ruins",
                         "jeu": "rugged adventurer archetype, fedora, leather jacket, bullwhip"}),
    (["james bond", "007"], {"image": "1960s spy thriller look, glamorous casinos, exotic locations, gadgets",
                             "jeu": "suave secret agent archetype, tuxedo, raised eyebrow, cool under fire", "musique": "1960s spy jazz, brass, surf guitar"}),
    (["matrix*"], {"image": "green-tinted cyberpunk, rain, black leather coats, slow-motion bullet time, digital rain code"}),
    (["mad max"], {"image": "post-apocalyptic desert, rusted spiked vehicles, orange and teal, dust storms"}),
    (["blade runner"], {"image": "neon noir cyberpunk city, rain, smoke, towering billboards, night", "musique": "melancholic analog synth score"}),
    (["harry potter"], {"image": "gothic magical school look, candlelit stone halls, floating candles, misty castle"}),
    (["seigneur des anneaux", "lord of the rings"], {"image": "epic high fantasy, misty mountains, medieval villages, golden hour, sweeping aerial shots"}),
    (["wes anderson"], {"image": "symmetrical pastel compositions, centered framing, whimsical dollhouse sets, flat lay"}),
    (["tarantino"], {"image": "1970s grindhouse look, saturated colors, trunk shots, bold title cards", "jeu": "witty violent banter, cool characters in black suits"}),
    (["tim burton", "burton*"], {"image": "gothic whimsical, twisted curly shapes, pale faces, striped patterns, moonlit"}),
    (["kubrick"], {"image": "cold symmetrical one-point perspective, wide-angle, clinical lighting"}),
    (["spielberg"], {"image": "1980s family adventure look, lens flares, suburban streets, bikes, warm wonder"}),
    (["sergio leone", "leone*"], {"image": "spaghetti western, extreme close-ups of eyes, wide desert, long tense standoffs"}),
    (["hitchcock"], {"image": "1950s suspense thriller, dramatic shadows, vertigo zoom, saturated Technicolor"}),
    (["miyazaki", "ghibli"], {"image": "hand-painted anime look, soft watercolor skies, lush countryside, gentle whimsical creatures"}),
    (["pixar"], {"image": "polished 3D animated family film look, soft global illumination, expressive cartoon characters"}),
    (["disney"], {"image": "classic hand-drawn animated fairy tale look, vibrant colors, storybook castles"}),
    (["amelie poulain", "amelie*"], {"image": "whimsical Montmartre, saturated green and red, warm golden glow, quirky close-ups"}),
    (["tontons flingueurs"], {"image": "1960s French black and white crime comedy, smoky kitchens", "jeu": "gangsters in suits trading sharp witty insults"}),
    (["grande vadrouille"], {"image": "1960s French wartime comedy, countryside chases, bright colors"}),
    (["film noir"], {"image": "1940s film noir, high contrast black and white, rain, venetian blind shadows"}),
    # 1.4.118 (Philippe, 13/12 20h55) : styles graphiques pour logos, intros, miniatures (une manière de dessiner, jamais une marque)
    (["saul bass"], {"graphisme": "mid-century cut-paper graphic style, bold flat silhouettes, two or three colors, jagged hand-cut edges, strong negative space"}),
    (["bauhaus"], {"graphisme": "Bauhaus graphic design, primary colors, circles squares and triangles, geometric sans-serif lettering, strict grid"}),
    (["art deco", "art déco"], {"graphisme": "Art Deco emblem, symmetrical geometric ornaments, sunburst rays, gold and black, elegant tall lettering"}),
    (["style suisse", "swiss style"], {"graphisme": "Swiss international typographic style, clean grid, bold sans-serif, flat color blocks, lots of white space"}),
    (["art nouveau", "mucha"], {"graphisme": "Art Nouveau poster style, flowing organic lines, floral frames, ornate curved lettering, soft muted colors"}),
    (["memphis", "style memphis"], {"graphisme": "1980s Memphis design, playful squiggles and confetti shapes, bright pastel and neon colors, bold black outlines"}),
    (["pop art"], {"graphisme": "pop art print, halftone dots, bold black outlines, flat saturated primary colors, comic punch"}),
    (["constructivisme", "constructivisme russe", "constructivism"], {"graphisme": "Russian constructivist poster, diagonal composition, red black and cream, bold geometric blocks, heavy sans-serif"}),
    (["écusson américain", "ecusson americain", "americana"], {"graphisme": "vintage Americana patch, arched lettering, stars and banners, distressed print texture, limited retro palette"}),
    (["minimalisme japonais"], {"graphisme": "Japanese minimalist logo, single bold brush stroke or simple geometric mark, red and black on off-white, calm balance"}),
    (["paul rand"], {"graphisme": "playful modernist corporate logo, simple geometric shapes, witty visual pun, few flat colors"}),
    (["vignelli", "massimo vignelli"], {"graphisme": "rigorous modernist identity, Helvetica-like sans-serif, black white and one accent color, strict grid"}),
    (["flat design"], {"graphisme": "flat vector design, simple shapes, no gradients, long subtle shadow, friendly bright colors"}),
    # 1.4.127 (Philippe, 14/12 : « cartoon type Warner des années 60 ») : des manières de dessiner, jamais un studio ni un personnage
    (["cartoon américain années 60", "cartoon americain annees 60", "cartoon années 60", "cartoon des années 60"],
     {"graphisme": "classic 1960s American theatrical cartoon style, thick black ink outlines, flat saturated colours, exaggerated "
                   "friendly features, simple shapes", "image": "classic 1960s American theatrical cartoon style, thick black ink "
                   "outlines, flat saturated colours, painted backgrounds, exaggerated friendly features"}),
    (["cartoon rubber hose", "cartoon années 30", "rubber hose"],
     {"graphisme": "1930s rubber-hose cartoon style, black and white with one accent colour, bendy limbs, pie-cut eyes, round shapes",
      "image": "1930s rubber-hose cartoon style, bendy limbs, pie-cut eyes, grainy vintage film look"}),
    (["ligne claire", "bd franco-belge"], {"graphisme": "Franco-Belgian clear-line comic style, even thin black outlines, flat colours, "
                                                        "no hatching", "image": "Franco-Belgian clear-line comic style, even thin black "
                                                                                "outlines, flat colours, detailed clean backgrounds"}),
    (["line art", "trait fin"], {"graphisme": "monoline line art logo, single continuous thin stroke, minimal, one color on plain background"}),
]
GRAPHISME = ("saul bass", "bauhaus", "art deco", "art déco", "style suisse", "swiss style", "art nouveau", "mucha", "memphis",
             "style memphis", "pop art", "constructivisme", "constructivisme russe", "constructivism", "écusson américain",
             "ecusson americain", "americana", "minimalisme japonais", "paul rand", "vignelli", "massimo vignelli", "flat design",
             "line art", "trait fin", "cartoon américain années 60", "cartoon americain annees 60", "cartoon années 60",
             "cartoon des années 60", "cartoon rubber hose", "cartoon années 30", "rubber hose", "ligne claire", "bd franco-belge")

REFERENCES = {}
AVEC_LIEN = set()          # noms courants ailleurs (« une jarre », « queen », « cash ») : reconnus seulement après « comme », « à la manière de »…
for noms, d in _R:
    for n in noms:
        if n.endswith("*"):
            n = n[:-1]
            AVEC_LIEN.add(n)
        REFERENCES[n] = (noms[0].rstrip("*"), d)

# mots qui annoncent un style : ils partent avec le nom
LIENS = (r"(?:(?:dans\s+le\s+)?style\s+(?:de\s+|d'|du\s+)?|(?:à\s+la\s+)?manière\s+(?:de\s+|d'|du\s+|des\s+)|façon\s+|comme\s+(?:dans\s+)?|"
         r"à\s+la\s+|(?:(?:dans|avec)\s+(?:un|le)\s+)?look\s+(?:de\s+|d'|du\s+)?|genre\s+|inspiré\s+(?:de\s+|d'|du\s+|par\s+))")
_ASPECTS = {"musique": ("voix", "musique"), "image": ("image", "jeu", "graphisme"), "logo": ("graphisme", "image"),
            "video": ("image", "jeu", "graphisme")}
_VOIX = re.compile(r"chant|voix|vocal|sing|interpr", re.I)
_ORCH = re.compile(r"musique|orchestr|arrange|instrument|style\s+musical|accompagn", re.I)


def _net(t):
    return unicodedata.normalize("NFKD", t.lower()).encode("ascii", "ignore").decode()


# 0.9.63 : familles pour ranger et filtrer la liste (ordre de sens : annoncé tel quel dans la fenêtre)
GENRES = {"chanson": _("Chanson française"), "classique": _("Classique"), "cinema": _("Cinéma : acteurs, films (image, vidéo)"),
          "electro": _("Electro"), "film": _("Musiques de film, de série, de jeu"), "folk_country": _("Folk, country"),
          "jazz_soul": _("Jazz, soul, funk, blues"), "monde": _("Musiques du monde"), "pop": _("Pop"), "rap": _("Rap"),
          "rock_metal": _("Rock, metal, punk"), "chant": _("Chanteurs d'hier"), "graphisme": _("Graphisme : logos, affiches")}
_GENRE_R = {"hans zimmer": "film", "john williams": "film", "ennio morricone": "film", "vangelis": "film", "jean-michel jarre": "electro",
            "mozart": "classique", "vivaldi": "classique", "debussy": "classique", "claude debussy": "classique", "ravel": "classique", "maurice ravel": "classique", "tchaikovsky": "classique", "tchaïkovski": "classique", "tchaikovski": "classique", "chopin": "classique", "satie": "classique", "erik satie": "classique", "bach": "classique", "jean-sébastien bach": "classique", "j.s. bach": "classique", "beethoven": "classique", "rachmaninov": "classique", "rachmaninoff": "classique", "grieg": "classique", "saint-saëns": "classique", "saint-saens": "classique", "bizet": "classique", "stravinsky": "classique", "stravinski": "classique", "dvořák": "classique", "dvorak": "classique", "mahler": "classique", "wagner": "classique", "puccini": "classique", "verdi": "classique", "schubert": "classique", "liszt": "classique", "brahms": "classique", "fauré": "classique", "faure": "classique", "prokofiev": "classique", "prokofiev": "classique", "holst": "classique", "moussorgski": "classique", "mussorgsky": "classique", "einaudi": "classique", "ludovico einaudi": "classique", "philip glass": "classique", "daft punk": "electro", "ac/dc": "rock_metal", "pink floyd": "rock_metal",
            "nirvana": "rock_metal", "queen": "rock_metal", "beatles": "rock_metal", "abba": "pop", "bob marley": "monde",
            "david bowie": "rock_metal", "freddie mercury": "rock_metal", "madonna": "pop", "michael jackson": "pop",
            "whitney houston": "pop", "adele": "pop", "amy winehouse": "jazz_soul", "ray charles": "jazz_soul",
            "louis armstrong": "jazz_soul", "ella fitzgerald": "jazz_soul", "johnny cash": "folk_country", "elvis": "rock_metal",
            "edith piaf": "chanson", "jacques brel": "chanson", "aznavour": "chanson", "gainsbourg": "chanson", "johnny hallyday": "chanson",
            "sinatra": "jazz_soul", "liza minnelli": "jazz_soul"}
_CATALOGUE = {"refs": None, "genres": {}, "nouveaux": set()}


def genre(nom):
    """Famille d'une référence (pour le filtre de la fenêtre)."""
    n = _net(nom)
    _catalogue()
    if n in _CATALOGUE["genres"]:
        return _CATALOGUE["genres"][n]
    if n in _GENRE_R:
        return _GENRE_R[n]
    if n in GRAPHISME:
        return "graphisme"
    d = REFERENCES.get(n, ("", {}))[1]
    return "cinema" if not (d.get("voix") or d.get("musique")) else "chant"


def mots_cles(nom):
    _catalogue()
    return _CATALOGUE.get("mots", {}).get(_net(nom), "")


def _catalogue():
    """Références du catalogue en ligne (catalogue/styles.json, 0.9.63) : la liste s'enrichit et suit la mode sans nouvelle
    version de PhilCut. Même règle que la liste livrée : des descriptions de style, jamais de nom ni de visage."""
    if _CATALOGUE["refs"] is not None:
        return _CATALOGUE["refs"]
    refs, genres, mots, variantes = {}, {}, {}, {}
    try:
        from . import catalogue_ligne as CL
        lst = CL.charger("styles.json").get("styles") or []
    except Exception:      # noqa: BLE001
        lst = []
    for e in lst:
        try:
            noms = [str(n).lower() for n in e.get("noms") or [] if n]
            d = {k: str(e[k]) for k in ("voix", "musique", "image", "jeu") if e.get(k)}
            if not noms or not d:
                continue
            principal = noms[0].rstrip("*")
            for n in noms:
                if n.endswith("*"):
                    n = n[:-1]
                    AVEC_LIEN.add(_net(n))
                refs[_net(n)] = (principal, d)
            genres[_net(principal)] = e.get("genre") if e.get("genre") in GENRES else "chant"
            if isinstance(e.get("variantes"), list):           # 1.2.1 : variantes de la voix (« Mes voix… »)
                variantes[_net(principal)] = [v for v in e["variantes"] if isinstance(v, dict) and v.get("id") and v.get("en")]
            mots[_net(principal)] = str(e.get("mots") or "")
        except (TypeError, AttributeError):
            continue                                   # une entrée mal formée ne gêne pas les autres
    _CATALOGUE.update(refs=refs, genres=genres, mots=mots, variantes=variantes)
    return refs


def recharger_catalogue():
    _CATALOGUE["refs"] = None


def correspond(requete, texte):
    """Recherche tolérante (0.9.63) : chaque mot tapé doit se retrouver, entier, par son début (« metallic » trouve
    « Metallica », « metal »), ou à une lettre près ; sans accents ni majuscules."""
    import difflib
    cible = _net(texte)
    mots_c = re.findall(r"[\w/&'-]+", cible)
    for m in _net(requete).split():
        if m in cible:
            continue
        if len(m) >= 4 and any(w.startswith(m) or (len(w) >= 4 and m.startswith(w)) for w in mots_c):
            continue
        if len(m) >= 4 and difflib.get_close_matches(m, mots_c, 1, 0.8):
            continue
        return False
    return True


# 1.4.115 (Philippe, 13/12 10h07 : un seul rangement) : « Mes styles » = les styles de la bibliothèque (Style musical, Style
# visuel). Les anciens « Mes styles » des préférences restent lus.
GENRE_STYLE = {"musique": "style_musical", "voix": "style_musical", "video": "style_visuel", "image": "style_visuel"}


def description_biblio(e):
    """Ce que le moteur reçoit d'un style de la bibliothèque : la description pour le moteur (anglais), ses instruments
    en plus ou en moins ; sinon la description écrite."""
    d = e.get("donnees") or {}
    insp = d.get("inspiration") or {}
    desc = insp.get("caption_en") or e.get("description") or insp.get("resume") or ""
    if d.get("instruments"):
        desc += f", featuring {d['instruments']}"
    if d.get("sans"):
        desc += f", without {d['sans']}"
    return desc.strip(" ,")


def _biblio(params):
    if params is None:
        return {}
    try:
        from . import bibliotheque_creations as B
        entrees = B.lister(params, ("style_musical", "style_visuel"))
    except Exception:      # noqa: BLE001 : bibliothèque illisible : les styles livrés suffisent
        return {}
    out = {}
    for e in entrees:
        desc = description_biblio(e)
        if desc:
            out[_net(e["nom"]).strip()] = (e["nom"], {"perso": desc, "biblio": (e["genre"], e["id"]),
                                                       "famille": "musique" if e["genre"] == "style_musical" else "video"})
    return out


def _toutes(params=None):
    refs = dict(_catalogue())
    refs.update(REFERENCES)                            # la liste livrée garde la main sur ses propres noms
    for k, v in ((params or {}).get("styles_perso") or {}).items():
        refs[_net(k).strip()] = (k, {"perso": v})
    refs.update(_biblio(params))                       # vos styles de la bibliothèque passent avant tout
    return refs


def _de_la_famille(d, famille):
    f = d.get("famille")
    return not f or f == ("musique" if famille in ("musique", "voix") else "video")


def _description(d, famille, avant=""):
    if "perso" in d:
        return d["perso"]
    aspects = _ASPECTS.get(famille, ("image", "jeu"))
    if famille == "musique" and _VOIX.search(avant) and not _ORCH.search(avant) and d.get("voix"):
        aspects = ("voix",)                       # « chanté à la manière de … » : la voix seulement
    elif famille == "musique" and _ORCH.search(avant) and d.get("musique"):
        aspects = ("musique",)                    # « musique façon … » : l'orchestre seulement
    morceaux = [d[a] for a in aspects if d.get(a)]
    if len(morceaux) > 1:                         # 1.4.173 : « image » et « graphisme » se répètent presque mot pour mot : chaque bout une fois
        vus, uniques = set(), []
        for bout in ", ".join(morceaux).split(", "):
            if bout.strip().lower() not in vus:
                vus.add(bout.strip().lower())
                uniques.append(bout.strip())
        morceaux = [", ".join(uniques)]
    if not morceaux:                              # rien pour cette famille : ce qui existe (ex. un chanteur dans une vidéo)
        morceaux = [v for v in d.values() if v][:1]
    return ", ".join(morceaux)


def transposer(texte, famille="musique", params=None, instrumental=False):
    """{"texte": la phrase sans les noms, "styles": [(nom, description anglaise)], "inconnus": [noms annoncés par
    « à la manière de », « comme »… mais pas connus], "ajout": descriptions jointes}. Hors ligne."""
    refs = _toutes(params)
    net = _net(texte)
    trouves, a_retirer = [], []
    for cle in sorted(refs, key=len, reverse=True):
        for m in re.finditer(r"(?<![\w])" + re.escape(cle) + r"(?![\w])", net):
            if any(a <= m.start() < b for a, b in a_retirer):
                continue
            debut = m.start()
            lien = re.search(_net(LIENS) + r"$", net[max(0, debut - 40):debut])
            if lien:
                debut = max(0, debut - 40) + lien.start()
            elif cle in AVEC_LIEN:
                continue
            a_retirer.append((debut, m.end()))
            nom, d = refs[cle]
            if not _de_la_famille(d, famille):
                continue
            desc = _description(d, famille, "orchestre" if instrumental else net[max(0, debut - 50):debut])
            if desc and all(desc != x[2] for x in trouves):
                trouves.append((debut, nom, desc))
    trouves = [(n, d) for _p, n, d in sorted(trouves)]           # dans l'ordre de la phrase
    # le texte d'origine garde ses accents : on retire les mêmes positions (la normalisation garde la longueur sauf
    # lettres combinées, rares en français tapé au clavier)
    reste = texte
    if len(net) == len(texte):
        for a, b in sorted(a_retirer, reverse=True):
            reste = reste[:a] + reste[b:]
    else:
        reste = net
        for a, b in sorted(a_retirer, reverse=True):
            reste = reste[:a] + reste[b:]
    inconnus = []
    for m in re.finditer(LIENS + r"((?:[A-ZÉÈ][\w\-']+(?:\s+|$)){1,3})", reste):
        nom = m.group(1).strip()
        if nom and _net(nom) not in refs:
            inconnus.append(nom)
    reste = re.sub(r"\s+([,.;])", r"\1", re.sub(r"\s{2,}", " ", reste)).strip(" ,;")
    reste = re.sub(r"(,\s*){2,}", ", ", reste)
    return {"texte": reste, "styles": trouves, "inconnus": list(dict.fromkeys(inconnus)), "ajout": ", ".join(d for _n, d in trouves)}


CONSIGNE_IA = """Transpose each name into a STYLE DESCRIPTION in English, for an AI {quoi} generator that does not know names.
Describe only style: {aspects}. Never describe the face or exact physical likeness of a real person, never mention names,
characters, logos or trademarks. 10 to 25 words each.
Answer only with JSON: {{"name": "description", ...}}
Names: {noms}
Context of the request: {contexte}"""


def demande_ia(noms, famille, contexte=""):
    if famille == "musique":
        quoi, aspects = "music", "vocal timbre and phrasing, genre, era, instrumentation, tempo, production"
    else:
        quoi, aspects = "image and video", ("visual look (era, film stock, lighting, colors, sets, costumes) and, for an actor, the acting "
                                            "archetype (attitude, walk, way of speaking, gestures)")
    return CONSIGNE_IA.format(quoi=quoi, aspects=aspects, noms=", ".join(noms), contexte=contexte[:300])


MOTS_COURANTS = {"the", "and", "les", "des", "une", "with", "for", "from", "los", "las", "der", "die", "das"}


def _sans_noms(v, noms):
    """La description sans les noms demandés. 1.4.193 : mots entiers seulement (« The Offspring » abîmait « synthesizer » et « anthemic »)."""
    for n in noms:
        v = re.sub(r"(?<!\w)" + re.escape(n) + r"(?!\w)", "", v, flags=re.I)
        for mot in n.split():
            if len(mot) > 2 and mot.lower() not in MOTS_COURANTS:
                v = re.sub(r"(?<!\w)" + re.escape(mot) + r"(?!\w)", "", v, flags=re.I)
    return re.sub(r"\s+([,.;])", r"\1", re.sub(r"\s{2,}", " ", v)).strip(" ,.;:-*\"'`")


def _en_texte(v):
    """Une petite IA range parfois la description dans une liste ou un sous-objet."""
    if isinstance(v, str):
        return v
    if isinstance(v, dict):
        v = list(v.values())
    return ", ".join(x for x in (_en_texte(y) for y in v) if x) if isinstance(v, list) else ""


def lire_reponse(r, noms):
    """Réponse de l'IA → {nom: description} ; les noms restés dans une description sont retirés. 1.4.193 : JSON presque juste, clef
    différente ou simple phrase acceptés pour un seul nom (tout était jeté, sans rien dire)."""
    r = re.sub(r"<think>.*?</think>", "", r or "", flags=re.S).strip()
    m = re.search(r"\{.*\}", r, re.S)
    d = {}
    if m:
        try:
            d = json.loads(m.group(0))
        except ValueError:
            from .ia import reparer_json
            d = reparer_json(m.group(0))
    d = d if isinstance(d, dict) else {}
    out = {}
    for k, v in d.items():
        v = _sans_noms(_en_texte(v), noms)
        nom = next((n for n in noms if _net(n) == _net(str(k))), noms[0] if len(noms) == 1 and len(d) == 1 else None)
        if v and nom:
            out[nom] = v
    if not out and len(noms) == 1 and d and "{" in r:            # un seul nom, plusieurs rubriques (« genre », « tempo »…) : réunies
        v = _sans_noms(_en_texte(d), noms)
        if v:
            out[noms[0]] = v
    if not out and len(noms) == 1 and r and "{" not in r:
        v = _phrase(r, noms)
        if v:
            out[noms[0]] = v
    return out


REFUS = ("i can't", "i cannot", "i'm sorry", "i am sorry", "i don't know", "i'm not familiar", "as an ai", "unable to")


def _phrase(r, noms):
    """Une réponse en clair (sans JSON) : la description, ou rien si l'IA s'excuse ou bavarde."""
    v = " ".join(re.sub(r"```\w*|[*#>]", " ", r).split())
    if any(x in v.lower().replace("’", "'") for x in REFUS):
        return ""
    v = _sans_noms(v, noms)
    return " ".join(v.split()[:60]).strip(" ,.;:") if len(v.split()) >= 3 else ""


CONSIGNE_SIMPLE = """Style to describe: {nom}
Write ONE line in English, 12 to 25 words, separated by commas: {aspects}.
Do not write the name. No introduction, no list, no explanation. Example of a good line for another style:
{exemple}"""


def transposer_ia(noms, famille, contexte="", params=None, niveau="locale"):
    """Demande à l'IA (locale : rien ne sort ; cloud : votre clef) la description des noms inconnus ; renvoie {nom: description}."""
    texte = demande_ia(noms, famille, contexte)
    systeme = "You describe artistic styles without naming or copying anyone."
    if niveau == "locale":
        from . import ia_locale
        modele = ia_locale.modele_actif(params)
        if not modele:
            raise RuntimeError(_("Aucun modèle d'IA locale pour écrire : installez « Vision et texte » dans Préférences › IA locale, "
                                 "ou choisissez l'IA cloud."))
        r = ia_locale.generer(modele, texte, [], systeme=systeme, params=params)
    else:
        from . import ia
        r = ia.demander(params or {}, systeme, texte, max_jetons=600)
    r = r if isinstance(r, str) else str(r)
    out = lire_reponse(r, noms)
    if niveau != "locale":
        return out
    from .journal import ecrire
    for n in [n for n in noms if n not in out]:          # 1.4.193 : une question plus simple, un nom à la fois, sans JSON
        ecrire("IA locale", f"style illisible ({modele}) : {r[:300]!r}")
        aspects = demande_ia([n], famille).split("Describe only style: ")[1].split(". Never")[0]
        exemple = ("1970s disco pop, layered bright female harmonies, piano and strings, four-on-the-floor drums, glossy production, joyful, 120 bpm"
                   if famille == "musique" else "1970s warm film stock, soft backlight, muted earth tones, wide desert sets, slow confident gestures")
        r = ia_locale.generer(modele, CONSIGNE_SIMPLE.format(nom=n, aspects=aspects, exemple=exemple), [], systeme=systeme, params=params)
        v = lire_reponse(r, [n]).get(n)
        if v:
            out[n] = v
        else:
            ecrire("IA locale", f"style toujours illisible ({modele}) : {str(r)[:300]!r}")
    return out


def retenir(params, styles, famille="musique"):
    """Garde des styles (nom → description pour le moteur) dans la bibliothèque (1.4.115 : un seul rangement) ; un style du
    même nom est mis à jour."""
    from . import bibliotheque_creations as B
    genre = GENRE_STYLE.get(famille, "style_musical")
    for nom, desc in styles.items():
        e = trouver(params, nom, genre)
        insp = dict(((e or {}).get("donnees") or {}).get("inspiration") or {})
        insp.update(caption_en=desc)
        insp.setdefault("resume", desc)
        B.garder(params, genre, nom, (e or {}).get("description") or desc, None, {"inspiration": insp}, (e or {}).get("id"))


def trouver(params, nom, genre=None):
    """Le style de la bibliothèque qui porte ce nom (accents et majuscules ignorés), ou None."""
    from . import bibliotheque_creations as B
    for e in B.lister(params, genre or ("style_musical", "style_visuel")):
        if _net(e["nom"]).strip() == _net(nom).strip():
            return e
    return None


def oublier(params, nom):
    """Retire un style : de la bibliothèque (il part dans sa corbeille) et des anciens « Mes styles »."""
    from . import bibliotheque_creations as B
    e = trouver(params, nom)
    if e:
        B.retirer(params, e)
    perso = dict(params.get("styles_perso") or {})
    for k in [k for k in perso if _net(k).strip() == _net(nom).strip()]:
        perso.pop(k)
    if perso != (params.get("styles_perso") or {}):
        params["styles_perso"] = perso
        try:
            params.enregistrer()
        except AttributeError:
            pass
