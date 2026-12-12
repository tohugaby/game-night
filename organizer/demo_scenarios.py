"""Scénarios de démo : remplissent tout le formulaire en un clic (réglage DEMO_SCENARIOS_ENABLED).

Même forme que le contrat JSON V1 (party + players), sans party_id ni date (la date reste celle
du formulaire). Les valeurs viennent du vocabulaire anglais (organizer/vocabulary.py) et les jeux
cités sont de vrais identifiants BGG, tous présents dans le catalogue de démo (DEMO_GAMES) et dans
les jeux classés de la base. Un test vérifie ces deux points.

Les textes libres contredisent parfois le formulaire ou restent vagues (« pas trop long ») :
c'est voulu, pour montrer la fusion formulaire + texte faite par n8n.

16 scénarios. « Notre soirée » (12 déc. 2026, en premier) reprend les vrais souhaits de l'équipe,
écrits en texte libre seul, pour la démo et la saynète du pitch. Les 15 autres (11 déc. 2026) : famille, experts, ambiance, horreur, duo, enfants, aventure façon
jeu de rôle, grands débutants (formulaire seul), pause déjeuner, grand groupe de bluff, enquête,
wargame, marathon, réveillon sur trois générations, texte libre seul. On y trouve aussi des
profils vides (âge seul), des soirées qui passent minuit et des contraintes de durée.
"""


def _game(bgg_id, name):
    return {"bgg_id": bgg_id, "name": name}


CATAN = _game(13, "Catan")
CARCASSONNE = _game(822, "Carcassonne")
PANDEMIC = _game(30549, "Pandemic")
TICKET_TO_RIDE = _game(9209, "Ticket to Ride")
SEVEN_WONDERS = _game(68448, "7 Wonders")
DOMINION = _game(36218, "Dominion")
CODENAMES = _game(178900, "Codenames")
WINGSPAN = _game(266192, "Wingspan")
GLOOMHAVEN = _game(174430, "Gloomhaven")
MANSIONS_2E = _game(205059, "Mansions of Madness: Second Edition")
POWER_GRID = _game(2651, "Power Grid")
AGRICOLA = _game(31260, "Agricola")
TERRAFORMING_MARS = _game(167791, "Terraforming Mars")
DIXIT = _game(39856, "Dixit")
JAIPUR = _game(54043, "Jaipur")
AZUL = _game(230802, "Azul")
SPLENDOR = _game(148228, "Splendor")
OUTFOXED = _game(172931, "Outfoxed!")
RHINO_HERO = _game(91514, "Rhino Hero")
ANIMAL_UPON_ANIMAL = _game(17329, "Animal Upon Animal")
SPOT_IT = _game(63268, "Spot it!")
HEY_FISH = _game(8203, "Hey, That's My Fish!")
KINGDOMINO = _game(204583, "Kingdomino")
SUSHI_GO = _game(133473, "Sushi Go!")
TAKENOKO = _game(70919, "Takenoko")
GLOOMHAVEN_JOTL = _game(291457, "Gloomhaven: Jaws of the Lion")
DESCENT_2E = _game(104162, "Descent: Journeys in the Dark (Second Edition)")
MICE_AND_MYSTICS = _game(124708, "Mice and Mystics")
CLANK = _game(201808, "Clank!: A Deck-Building Adventure")
LOVE_LETTER = _game(129622, "Love Letter")
SKULL = _game(92415, "Skull")
SIX_NIMMT = _game(432, "6 nimmt!")
HANABI = _game(98778, "Hanabi")
COUP = _game(131357, "Coup")
AVALON = _game(128882, "The Resistance: Avalon")
WEREWOLVES = _game(25821, "The Werewolves of Miller's Hollow")
ONE_NIGHT = _game(147949, "One Night Ultimate Werewolf")
MAGIC = _game(463, "Magic: The Gathering")
SHERLOCK = _game(2511, "Sherlock Holmes Consulting Detective")
CHRONICLES_OF_CRIME = _game(239188, "Chronicles of Crime")
EXIT_CABIN = _game(203420, "Exit: The Game – The Abandoned Cabin")
MYSTERIUM = _game(181304, "Mysterium")
TWILIGHT_STRUGGLE = _game(12333, "Twilight Struggle")
MEMOIR_44 = _game(10630, "Memoir '44")
ROOT = _game(237182, "Root")
BLOOD_RAGE = _game(170216, "Blood Rage")
TWILIGHT_IMPERIUM = _game(233078, "Twilight Imperium: Fourth Edition")
BRASS = _game(224517, "Brass: Birmingham")
ARK_NOVA = _game(342942, "Ark Nova")
SPIRIT_ISLAND = _game(162886, "Spirit Island")
JUST_ONE = _game(254640, "Just One")
TELESTRATIONS = _game(46213, "Telestrations")
CASCADIA = _game(295947, "Cascadia")
KING_OF_TOKYO = _game(70323, "King of Tokyo")
SEVEN_WONDERS_DUEL = _game(173346, "7 Wonders Duel")
PATCHWORK = _game(163412, "Patchwork")
DEAD_OF_WINTER = _game(150376, "Dead of Winter: A Crossroads Game")


def _player(nickname, age, text, **prefs):
    info = {"age": age}
    info.update(prefs)
    return {"nickname": nickname, "text": text, "player_info": info}


SCENARIOS = [
    {
        "id": "equipe",
        "label": "Notre soirée : l'équipe Game Night",
        "party": {
            "start_time": "20:30", "end_time": "00:00",
            "organizer_note": "",
        },
        "players": [
            _player("Tom", 44,
                    "J'ai joué à Horreur à Arkham, j'adore Eternal Decks, et Arigato. J'adore les jeux de rôle, "
                    "l'héroïc fantasy, la magie. J'aime également les univers cyberpunk."),
            _player("Luc", 41,
                    "J'ai très envie de jouer à Dune Imperium (avec l'extension Immortality), ou un jeu aussi "
                    "complexe et équilibré où le hasard n'est pas trop présent. J'adore l'héroïc fantasy et la "
                    "science-fiction."),
            _player("Alexis", 33,
                    "Je suis fatigué ce soir, j'aimerais éviter un jeu trop complexe avec stratégie et gestion "
                    "de ressources. J'aimerais bien un jeu un peu dirigiste mais fun quand même. Idéalement "
                    "heroic fantasy ou science-fiction. Max 2h svp."),
            _player("Giao", 50,
                    "J'adore les jeux à thématique historique où on s'amuse et apprend en même temps, où la "
                    "mécanique de jeu nous donne un semblant de libre arbitre mais à la fin on reproduit "
                    "l'histoire en s'amusant à incarner William le Conquérant, Napoléon. Sinon les jeux "
                    "dans une ambiance angoissante, un univers dystopique ou un thème « fin du monde » sont "
                    "sympas aussi, comme This War of Mine."),
        ],
    },
    {
        "id": "famille",
        "label": "Soirée en famille avec un enfant de 8 ans",
        "party": {
            "start_time": "18:30", "end_time": "21:00",
            "organizer_note": "Léa se couche à 21 h, on s'arrête là. Pas de jeu où on élimine un joueur.",
        },
        "players": [
            _player("Sophie", 39,
                    "J'aime les jeux où tout le monde joue en même temps, et pas trop longs pour que Léa "
                    "ne décroche pas.",
                    experience="casual", preferred_types=["family"], complexity="easy",
                    owned_games=[CARCASSONNE, DIXIT, TICKET_TO_RIDE]),
            _player("Marc", 42,
                    "Moi je suis partant pour un peu de stratégie, mais ce soir c'est la soirée de Léa. "
                    "Pas Catan, on y a trop joué.",
                    experience="expert", luck="low",
                    games_to_avoid=[CATAN]),
            _player("Léa", 8,
                    "J'adore les animaux et les jolies cartes avec des dessins. Je veux gagner !",
                    preferred_types=["children", "family"], preferred_themes=["nature"],
                    games_to_replay=[DIXIT]),
        ],
    },
    {
        "id": "experts",
        "label": "Soirée stratégie entre joueurs confirmés",
        "party": {
            "start_time": "20:00", "end_time": "01:00",
            "organizer_note": "On a toute la soirée : un gros jeu, puis un plus court pour finir.",
        },
        "players": [
            _player("Bastien", 31,
                    "Je veux un vrai jeu de gestion où on optimise tout, zéro hasard si possible. "
                    "Ça fait longtemps que je veux essayer Agricola.",
                    experience="expert", preferred_mode="competitive", preferred_types=["strategy"],
                    preferred_themes=["economy", "civilization"], complexity="hard", luck="low",
                    owned_games=[TERRAFORMING_MARS, POWER_GRID], games_to_try=[AGRICOLA]),
            _player("Mathilde", 34,
                    "Partant pour du lourd, mais pas plus de 2 heures par partie sinon je fatigue. "
                    "J'ai adoré Terraforming Mars.",
                    experience="expert", preferred_types=["strategy"], preferred_themes=["science_fiction"],
                    complexity="hard", max_game_duration_min=120,
                    games_to_replay=[TERRAFORMING_MARS]),
            _player("Nadia", 28,
                    "Je joue souvent à Dominion et 7 Wonders. Les jeux de deck building me plaisent beaucoup.",
                    experience="casual", preferred_mode="competitive", complexity="medium",
                    owned_games=[DOMINION, SEVEN_WONDERS]),
        ],
    },
    {
        "id": "ambiance",
        "label": "Grande tablée d'ambiance",
        "party": {
            "start_time": "21:00", "end_time": "00:30",
            "organizer_note": "Anniversaire de Karim : on veut rire, des parties rapides, des équipes.",
        },
        "players": [
            _player("Karim", 30, "C'est mon anniv, je veux qu'on rigole ! Des jeux rapides, en équipes.",
                    preferred_types=["party"], preferred_themes=["humor"], owned_games=[CODENAMES]),
            _player("Julie", 29, "Je ne connais pas grand-chose, il faut que les règles s'expliquent en 5 minutes.",
                    experience="beginner", complexity="easy"),
            _player("Antoine", 38, "Codenames, toujours partant. Dixit aussi.",
                    experience="expert", preferred_types=["party"],
                    games_to_replay=[CODENAMES, DIXIT], owned_games=[DIXIT]),
            _player("Paul", 33, "Un truc avec de la musique ou des dessins, ce serait top. Pas de jeu de guerre.",
                    preferred_types=["party", "family"], luck="high"),
            _player("Inès", 27, "Je suis plutôt jeux coopératifs, je n'aime pas trop quand on se tape dessus.",
                    preferred_mode="cooperative"),
            _player("Hugo", 35, "Quelque chose de rapide, pas plus d'une demi-heure par partie.",
                    max_game_duration_min=30),
            _player("Camille", 31, "M'en fous, j'aime tout !"),
        ],
    },
    {
        "id": "horreur",
        "label": "Coopération et frissons",
        "party": {
            "start_time": "20:30", "end_time": "00:00",
            "organizer_note": "Lumière tamisée prévue. On veut gagner ou perdre tous ensemble.",
        },
        "players": [
            _player("Régis", 45,
                    "Je veux bien refaire un Cthulhu, sinon un jeu de plateau pas linéaire avec une histoire.",
                    experience="expert", preferred_mode="cooperative", preferred_types=["thematic"],
                    preferred_themes=["horror", "mystery"], owned_games=[MANSIONS_2E, PANDEMIC],
                    games_to_replay=[MANSIONS_2E]),
            _player("Emma", 36,
                    "J'ai peur facilement mais j'adore ça. Par contre, pas plus d'une heure et demie par jeu.",
                    preferred_mode="cooperative", preferred_themes=["horror", "adventure"],
                    max_game_duration_min=90),
            _player("Yanis", 24,
                    "Gloomhaven me tente depuis longtemps mais c'est peut-être trop long pour un soir. "
                    "Pandemic, j'y ai trop joué.",
                    experience="casual", preferred_types=["thematic"], preferred_themes=["fantasy"],
                    games_to_try=[GLOOMHAVEN], games_to_avoid=[PANDEMIC]),
            _player("Chloé", 15,
                    "Je veux un jeu avec des dés et des monstres. Pas trop compliqué s'il vous plaît.",
                    experience="beginner", complexity="medium", luck="high",
                    preferred_themes=["fantasy", "horror"]),
        ],
    },
    {
        "id": "duo",
        "label": "Tête-à-tête rapide en semaine",
        "party": {
            "start_time": "20:30", "end_time": "22:30",
            "organizer_note": "Soir de semaine : deux ou trois parties courtes.",
        },
        "players": [
            _player("Aurélie", 32,
                    "Des jeux jolis et rapides, pas trop de hasard. J'aimerais découvrir Wingspan.",
                    experience="casual", preferred_types=["family", "abstract"], preferred_themes=["nature"],
                    luck="low", max_game_duration_min=45,
                    owned_games=[AZUL, JAIPUR], games_to_try=[WINGSPAN]),
            _player("Samir", 34,
                    "Un peu de confrontation à deux, ça me va. Jaipur, je ne m'en lasse pas !",
                    experience="casual", preferred_mode="competitive", complexity="medium",
                    owned_games=[SPLENDOR], games_to_replay=[JAIPUR]),
        ],
    },
    {
        "id": "enfants",
        "label": "Goûter d'anniversaire avec de jeunes enfants",
        "party": {
            "start_time": "14:30", "end_time": "17:00",
            "organizer_note": "Anniversaire des 7 ans de Noé. Les plus petits ne savent pas lire : "
                              "pas de cartes avec du texte. Des parties de 15 minutes maximum.",
        },
        "players": [
            _player("Noé", 7, "Je veux le jeu du renard ! Et des jeux où on construit des tours.",
                    experience="casual", preferred_types=["children"], preferred_themes=["nature"],
                    owned_games=[OUTFOXED], games_to_replay=[OUTFOXED]),
            _player("Jade", 5, "",
                    experience="beginner", preferred_types=["children"], complexity="easy", luck="high",
                    max_game_duration_min=15),
            _player("Malo", 6, "Il adore les animaux et il est très mauvais perdant.",
                    preferred_themes=["nature"], preferred_mode="cooperative"),
            _player("Ambre", 9, "Je suis trop forte au Dobble, personne ne me bat.",
                    experience="expert", preferred_mode="competitive", games_to_replay=[SPOT_IT]),
            _player("Valérie", 41,
                    "Je suis la maman de Noé. On a déjà Rhino Hero et Animal Upon Animal à la maison.",
                    experience="casual", owned_games=[RHINO_HERO, ANIMAL_UPON_ANIMAL, HEY_FISH]),
        ],
    },
    {
        "id": "jdr",
        "label": "Aventure façon jeu de rôle jusqu'au bout de la nuit",
        "party": {
            "start_time": "19:30", "end_time": "02:00",
            "organizer_note": "On veut vivre une aventure : héros, donjons, histoire qui se raconte. "
                              "Pause pizza vers 21 h.",
        },
        "players": [
            _player("Gaspard", 37,
                    "MJ de D&D depuis 15 ans. Un dungeon crawler avec une campagne, c'est mon rêve. "
                    "J'ai Descent mais on n'y a jamais joué.",
                    experience="expert", preferred_mode="cooperative", preferred_types=["thematic"],
                    preferred_themes=["fantasy", "adventure"], complexity="hard",
                    owned_games=[DESCENT_2E, GLOOMHAVEN_JOTL], games_to_try=[DESCENT_2E]),
            _player("Lou", 26,
                    "J'aime incarner un personnage et prendre des décisions pour l'histoire. "
                    "Gloomhaven en entier, c'est trop long pour moi.",
                    experience="casual", preferred_types=["thematic", "family"], preferred_themes=["adventure"],
                    games_to_avoid=[GLOOMHAVEN]),
            _player("Thibault", 30, "Clank! m'a beaucoup plu, j'aimerais y rejouer.",
                    experience="casual", preferred_mode="competitive", luck="medium",
                    games_to_replay=[CLANK]),
            _player("Maëlys", 12,
                    "C'est ma première soirée avec les grands. J'aime les souris et les histoires.",
                    experience="beginner", complexity="medium", owned_games=[MICE_AND_MYSTICS]),
        ],
    },
    {
        "id": "decouverte",
        "label": "Première soirée jeux pour grands débutants (formulaire seul)",
        "party": {
            "start_time": "19:00", "end_time": "22:00",
            "organizer_note": "Nouveaux collègues qui n'ont jamais joué qu'au Monopoly.",
        },
        "players": [
            _player("Clément", 29, "", experience="beginner", complexity="easy", luck="medium",
                    preferred_types=["family"]),
            _player("Sarah", 33, "", experience="beginner", complexity="easy", preferred_mode="cooperative",
                    max_game_duration_min=45),
            _player("Bilal", 27, "", experience="beginner", preferred_mode="competitive",
                    preferred_themes=["nature", "historical"]),
            _player("Océane", 24, "", experience="casual", complexity="medium",
                    owned_games=[TICKET_TO_RIDE, KINGDOMINO], games_to_try=[TAKENOKO]),
        ],
    },
    {
        "id": "pause_dej",
        "label": "Pause déjeuner express au bureau",
        "party": {
            "start_time": "12:15", "end_time": "13:15",
            "organizer_note": "On mange en même temps : jeux de cartes, peu de matériel, 20 minutes maximum.",
        },
        "players": [
            _player("Damien", 35, "Un truc rapide, on doit être revenus à 13 h 15 pétantes.",
                    max_game_duration_min=20, owned_games=[SIX_NIMMT, SKULL]),
            _player("Fatou", 31, "J'adore bluffer. Love Letter, quand vous voulez.",
                    preferred_mode="competitive", games_to_replay=[LOVE_LETTER], owned_games=[LOVE_LETTER]),
            _player("Kevin", 28, "Pas de jeu où il faut parler fort, il y a des gens qui travaillent à côté.",
                    luck="low"),
            _player("Pauline", 45, "Hanabi, j'ai essayé une fois, je n'ai rien compris. Plus jamais.",
                    experience="beginner", games_to_avoid=[HANABI]),
            _player("Romain", 39, "", experience="casual", games_to_try=[COUP]),
        ],
    },
    {
        "id": "bluff",
        "label": "Grand groupe : bluff et rôles cachés",
        "party": {
            "start_time": "21:00", "end_time": "01:00",
            "organizer_note": "Week-end entre amis dans un gîte : 10 personnes, tout le monde joue ensemble.",
        },
        "players": [
            _player("Quentin", 32, "Avalon ! Avalon ! Avalon !",
                    experience="expert", preferred_mode="mixed", preferred_types=["party"],
                    owned_games=[AVALON, ONE_NIGHT], games_to_replay=[AVALON]),
            _player("Lucie", 30, "Le Loup-Garou classique, j'en ai fait une overdose en colo.",
                    games_to_avoid=[WEREWOLVES]),
            _player("Mehdi", 34, "Moi je joue surtout à Magic, mais je veux bien tester un jeu de traître.",
                    experience="expert", preferred_types=["customizable_card_game"], owned_games=[MAGIC],
                    preferred_mode="mixed"),
            _player("Elsa", 29, "", experience="casual"),
            _player("Victor", 41, "Je mens très mal, je préfère les jeux d'équipe classiques.",
                    preferred_mode="competitive", preferred_types=["party"], preferred_themes=["humor"]),
            _player("Manon", 27, "Pas trop long, on est nombreux et ça traîne vite.",
                    max_game_duration_min=40),
            _player("Arthur", 36, ""),
            _player("Zoé", 23, "Codenames ou Skull, je suis partante.",
                    games_to_replay=[CODENAMES, SKULL]),
            _player("Florian", 38, "", experience="beginner", complexity="easy"),
            _player("Laura", 31, "Je ramène Coup et Skull.", owned_games=[COUP, SKULL]),
        ],
    },
    {
        "id": "enquete",
        "label": "Enquête et escape game à trois",
        "party": {
            "start_time": "20:00", "end_time": "23:30",
            "organizer_note": "On veut se creuser la tête ensemble, comme dans un escape game.",
        },
        "players": [
            _player("Margaux", 33,
                    "Fan de romans policiers. Sherlock Holmes Détective Conseil me fait de l'œil.",
                    experience="casual", preferred_mode="cooperative", preferred_themes=["mystery"],
                    games_to_try=[SHERLOCK], owned_games=[EXIT_CABIN]),
            _player("Olivier", 47, "J'ai déjà fait l'Exit de la cabane abandonnée. Mysterium, ça me tente.",
                    experience="casual", preferred_themes=["mystery", "horror"],
                    games_to_avoid=[EXIT_CABIN], games_to_try=[MYSTERIUM]),
            _player("Anaïs", 22, "J'ai Chronicles of Crime mais il faut l'appli sur le téléphone.",
                    experience="expert", complexity="hard", luck="low",
                    owned_games=[CHRONICLES_OF_CRIME, MYSTERIUM]),
        ],
    },
    {
        "id": "conflit",
        "label": "Duel de stratèges : conflit et wargame",
        "party": {
            "start_time": "14:00", "end_time": "19:00",
            "organizer_note": "Dimanche après-midi : deux joueurs qui aiment s'affronter, un troisième "
                              "qui arrive vers 16 h.",
        },
        "players": [
            _player("Hector", 52,
                    "Twilight Struggle est mon jeu préféré. Je déteste quand les dés décident à ma place.",
                    experience="expert", preferred_mode="competitive", preferred_types=["wargame", "strategy"],
                    preferred_themes=["war", "historical"], complexity="hard", luck="low",
                    owned_games=[TWILIGHT_STRUGGLE, MEMOIR_44], games_to_replay=[TWILIGHT_STRUGGLE]),
            _player("Basile", 44,
                    "Un peu de dés, ça ne me gêne pas, au contraire. Root me tente depuis sa sortie.",
                    experience="casual", preferred_types=["wargame"], luck="high",
                    games_to_try=[ROOT], owned_games=[BLOOD_RAGE]),
            _player("Ysée", 19, "J'arrive plus tard. Rien de trop guerrier pour moi, plutôt des animaux.",
                    experience="beginner", preferred_themes=["nature", "fantasy"], max_game_duration_min=90),
        ],
    },
    {
        "id": "marathon",
        "label": "Marathon de gros jeux, du goûter à 2 h du matin",
        "party": {
            "start_time": "15:00", "end_time": "02:00",
            "organizer_note": "Journée spéciale : on veut enfin sortir les très gros jeux de l'étagère.",
        },
        "players": [
            _player("Gabriel", 35,
                    "Twilight Imperium, c'est maintenant ou jamais ! On a toute la journée.",
                    experience="expert", preferred_types=["strategy"], preferred_themes=["science_fiction"],
                    complexity="hard", owned_games=[TWILIGHT_IMPERIUM, SPIRIT_ISLAND],
                    games_to_try=[TWILIGHT_IMPERIUM]),
            _player("Céleste", 40,
                    "Brass Birmingham et Ark Nova, ce sont mes deux chouchous. Par contre je dois partir vers 22 h.",
                    experience="expert", preferred_mode="competitive", preferred_themes=["economy", "nature"],
                    luck="low", games_to_replay=[BRASS, ARK_NOVA], owned_games=[BRASS]),
            _player("Diego", 29, "Spirit Island en coop, ça repose entre deux jeux compétitifs.",
                    experience="expert", preferred_mode="cooperative", games_to_replay=[SPIRIT_ISLAND]),
            _player("Nina", 33, "Je suis là pour tout, mais pas plus de 3 heures par partie.",
                    experience="casual", complexity="hard", max_game_duration_min=180),
        ],
    },
    {
        "id": "generations",
        "label": "Réveillon en famille sur trois générations",
        "party": {
            "start_time": "21:00", "end_time": "00:30",
            "organizer_note": "Réveillon du 24 : de 6 à 78 ans. Il faut des jeux où mamie et le petit "
                              "peuvent jouer ensemble, et passer minuit sans s'en rendre compte.",
        },
        "players": [
            _player("Josiane", 78, "Je n'ai pas de bons yeux, il faut des grosses cartes. J'aime bien dessiner.",
                    experience="beginner", complexity="easy", preferred_types=["party", "family"]),
            _player("Gérard", 75, "", experience="beginner", preferred_mode="cooperative"),
            _player("Isabelle", 48, "On a Carcassonne mais on y a joué à chaque Noël, on change cette année.",
                    experience="casual", owned_games=[CARCASSONNE, DIXIT, KINGDOMINO],
                    games_to_avoid=[CARCASSONNE]),
            _player("Enzo", 14, "Un jeu où on peut se taper dessus avec des monstres, genre King of Tokyo.",
                    experience="casual", preferred_mode="competitive", luck="high",
                    games_to_replay=[KING_OF_TOKYO], owned_games=[KING_OF_TOKYO]),
            _player("Rose", 6, "", preferred_types=["children"], max_game_duration_min=20),
            _player("Fabrice", 50, "Just One et Télestrations, succès garanti à chaque fois.",
                    preferred_types=["party"], games_to_replay=[JUST_ONE, TELESTRATIONS],
                    owned_games=[JUST_ONE, TELESTRATIONS, CASCADIA]),
        ],
    },
    {
        "id": "texte_seul",
        "label": "Colocs indécis (texte libre seul, sans formulaire)",
        "party": {
            "start_time": "20:00", "end_time": "23:00",
            "organizer_note": "Un truc chill après le boulot.",
        },
        "players": [
            _player("Romy", 26,
                    "Un jeu pas trop long, pas trop prise de tête. J'ai bien aimé Patchwork chez ma sœur. "
                    "Rien avec des zombies, j'ai encore des cauchemars de Dead of Winter."),
            _player("Sacha", 28,
                    "Moi je suis plutôt jeux de stratégie, mais ce soir je suis crevé. On a 7 Wonders Duel "
                    "et Sushi Go! à l'appart."),
            _player("Lison", 25,
                    "Je débute, je veux juste passer un bon moment. Si c'est coopératif, c'est encore mieux. "
                    "Je ne veux pas de hasard qui fait tout perdre à la fin."),
        ],
    },
]


def scenarios_for_page():
    """Liste envoyée à la page (json_script) : id, libellé et données du formulaire."""
    return [{"id": s["id"], "label": s["label"], "party": s["party"], "players": s["players"]} for s in SCENARIOS]
