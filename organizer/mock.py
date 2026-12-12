"""Réponse d'exemple utilisée quand N8N_WEBHOOK_URL vaut "mock" (démo sans n8n).

HYPOTHÈSE : format de sortie du bloc 5 (encore « à trancher en équipe »).
Les jeux ci-dessous servent à tester l'affichage, ce ne sont pas des recommandations.
"""


def mock_response(request: dict) -> dict:
    names = [p["nickname"] for p in request.get("players", [])] or ["Joueur 1"]
    return {
        "party_id": request["party"]["party_id"],
        "status": "ok",
        "proposals": [
            {
                "rank": 1,
                "title": "Course de robots puis coopératif",
                "reason": "Respecte le plafond de 90 min par partie et contente la majorité du groupe.",
                "games": [
                    {
                        "bgg_id": "18",
                        "name": "RoboRally",
                        "pitch": "Programmez vos robots en secret, puis regardez-les foncer (ou se percuter) sur l'usine.",
                        # Caractéristiques (valeurs anglaises de la table vocabulary, libellés FR à l'affichage).
                        "mode": "competitive",
                        "types": ["family"],
                        "themes": ["science_fiction"],
                        "duration_min": 90,
                        "rules_explanation_min": 15,
                        "players_satisfied": names[:2],
                        "bgg_url": "https://boardgamegeek.com/boardgame/18",
                        "buy_url": None,
                    },
                    {
                        "bgg_id": "30549",
                        "name": "Pandemic",
                        "pitch": "Tous ensemble contre quatre épidémies : on gagne ou on perd en équipe.",
                        "mode": "cooperative",
                        "types": ["strategy"],
                        "themes": [],
                        "duration_min": 45,
                        "rules_explanation_min": 10,
                        "players_satisfied": names,
                        "bgg_url": "https://boardgamegeek.com/boardgame/30549",
                        "buy_url": None,
                    },
                ],
                "schedule": [
                    {"start": "20:00", "end": "20:15", "label": "Explication des règles : RoboRally"},
                    {"start": "20:15", "end": "21:45", "label": "Partie de RoboRally"},
                    {"start": "21:45", "end": "22:00", "label": "Pause"},
                    {"start": "22:00", "end": "22:55", "label": "Pandemic (règles + partie)"},
                ],
            },
            {
                "rank": 2,
                "title": "Une seule grosse partie",
                "reason": "Moins de changements de jeu, mais plus long que souhaité par certains.",
                "games": [
                    {
                        "bgg_id": "XXXX",
                        "name": "Jeu d'exemple",
                        "mode": "mixed",
                        "types": ["party", "thematic"],
                        "themes": ["fantasy", "dragons_inconnus"],  # valeur hors vocabulaire : ignorée à l'affichage
                        "duration_min": 150,
                        "rules_explanation_min": 20,
                        "players_satisfied": names[-1:],
                        "bgg_url": None,
                        "buy_url": None,
                    }
                ],
                "schedule": [],
            },
        ],
        "rejected_requests": [
            {"nickname": names[-1], "message": "Désolé, pas de Cthulhu ce soir : trop long pour le plafond de 90 min."}
        ],
        # Profils compris par le LLM (bloc 2), affichés dans un bloc repliable.
        "player_profiles": [
            {
                "nickname": p["nickname"],
                **{k: v for k, v in (p.get("player_info") or {}).items() if k != "owned_games"},
                "personal_note": None,
                "source_text": p.get("text"),
            }
            for p in request.get("players", [])
        ],
    }
