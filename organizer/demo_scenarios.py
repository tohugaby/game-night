"""Scénarios de démo : remplissent tout le formulaire en un clic (réglage DEMO_SCENARIOS_ENABLED).

Même forme que le contrat JSON V1 (party + players), sans party_id ni date (la date reste celle
du formulaire). Les valeurs viennent du vocabulaire anglais (organizer/vocabulary.py) et les jeux
cités sont de vrais identifiants BGG, tous présents dans le catalogue de démo (DEMO_GAMES) et dans
les jeux classés de la base. Un test vérifie ces deux points.

Les textes libres contredisent parfois le formulaire ou restent vagues (« pas trop long ») :
c'est voulu, pour montrer la fusion formulaire + texte faite par n8n.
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


def _player(nickname, age, text, **prefs):
    info = {"age": age}
    info.update(prefs)
    return {"nickname": nickname, "text": text, "player_info": info}


SCENARIOS = [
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
]


def scenarios_for_page():
    """Liste envoyée à la page (json_script) : id, libellé et données du formulaire."""
    return [{"id": s["id"], "label": s["label"], "party": s["party"], "players": s["players"]} for s in SCENARIOS]
