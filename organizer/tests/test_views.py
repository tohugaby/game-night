import copy
import json
from datetime import timedelta
from unittest import mock

import requests
from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from organizer.models import PartyRequest
from organizer.vocabulary import DEFAULT_VOCABULARY, get_vocabulary

VALID = {
    "party": {"date": "2026-12-12", "start_time": "20:00", "end_time": "01:00", "organizer_note": "Chez Régis"},
    "players": [
        {
            "nickname": "Giao",
            "text": "Je veux bien refaire un Cthulhu",
            "player_info": {
                "age": 34, "experience": "expert", "preferred_mode": "cooperative",
                "preferred_types": ["thematic"], "preferred_themes": ["horror"],
                "complexity": "medium", "luck": "low", "max_game_duration_min": 90,
                "owned_games": [{"bgg_id": 13, "name": "Catan"}],
                "games_to_replay": [{"bgg_id": 205059, "name": "Mansions of Madness: Second Edition"}],
                "games_to_try": [], "games_to_avoid": [],
            },
        },
        {"nickname": "Cédric", "text": "m'en fous, j'aime tout", "player_info": {"age": 9}},
    ],
}


def payload(**changes):
    data = copy.deepcopy(VALID)
    for path, value in changes.items():
        target = data
        keys = path.split("__")
        for key in keys[:-1]:
            target = target[int(key)] if key.isdigit() else target[key]
        target[keys[-1]] = value
    return data


class PageTests(TestCase):
    def test_index(self):
        resp = self.client.get(reverse("organizer:index"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'id="submit-btn"')
        self.assertContains(resp, 'id="vocabulary-data"')
        self.assertContains(resp, "\"value\": \"casual\"")  # valeurs anglaises, libellés français

    def test_dice_animation_is_available(self):
        # L'adresse du fichier des dés 3D est donnée à toutes les pages ; le fichier compilé est bien servi.
        from django.contrib.staticfiles import finders
        resp = self.client.get(reverse("organizer:index"))
        self.assertContains(resp, 'data-dice-url="/static/organizer/dice.bundle.js?v=')
        self.assertIsNotNone(finders.find("organizer/dice.bundle.js"))

    def test_site_name_and_logo(self):
        # Le site s'appelle Game Night : logo dans l'en-tête, nom dans l'onglet, plus aucune trace de l'ancien nom.
        from django.contrib.staticfiles import finders
        for theme in ("jdr", "ludique"):
            with self.subTest(theme=theme), self.settings(SITE_THEME=theme):
                resp = self.client.get(reverse("organizer:index"))
                self.assertContains(resp, "· Game Night</title>", html=False)
                self.assertContains(resp, 'class="brand-logo" src="/static/organizer/img/logo-game-night.png')
                self.assertNotContains(resp, "Taverne")
                self.assertNotContains(resp, "brand-dice")
        self.assertIsNotNone(finders.find("organizer/img/logo-game-night.png"))
        self.assertIsNotNone(finders.find("organizer/img/favicon.png"))

    def test_dice_in_front_of_each_page_title(self):
        # Le dé (2D, puis 3D via pending.js) est devant le titre de chaque page, une seule fois.
        user = User.objects.create_user("equipe", password="secret")
        record = PartyRequest.objects.create(
            party_id="titre-de", party_date=timezone.localdate(), player_count=1, nicknames="Giao",
            request_payload={}, status=PartyRequest.Status.SUCCESS, response_payload={},
        )
        pages = [reverse("organizer:index"), reverse("login")]
        self.client.force_login(user)
        pages += [reverse("organizer:archive"), reverse("organizer:archive_detail", args=[record.pk]),
                  reverse("organizer:result", args=[record.pk])]
        for url in pages:
            with self.subTest(url=url):
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 200)
                self.assertContains(resp, '<h1 class="page-title"><span class="title-dice"', count=1)


@override_settings(N8N_WEBHOOK_URL="mock", SUPABASE_DB_URL="", WORKFLOW_ASYNC=False)
class PlanApiTests(TestCase):
    def post(self, data):
        return self.client.post(reverse("organizer:plan"), json.dumps(data), content_type="application/json")

    @override_settings(MOCK_DELAY_SECONDS=2.5)
    def test_mock_delay(self):
        # MOCK_DELAY_SECONDS simule la durée du vrai workflow (pour voir l'attente et les dés en démo).
        with mock.patch("organizer.services.time.sleep") as sleep:
            resp = self.post(VALID)
        self.assertEqual(resp.status_code, 200, resp.content)
        sleep.assert_called_once_with(2.5)

    def test_contract_v1_payload(self):
        resp = self.post(VALID)
        self.assertEqual(resp.status_code, 200, resp.content)
        req = resp.json()["request"]
        self.assertEqual(set(req), {"party", "players"})
        self.assertTrue(req["party"]["party_id"].startswith("soiree-2026-12-12-"))
        self.assertEqual(req["party"]["end_time"], "01:00")
        self.assertEqual(req["party"]["organizer_note"], "Chez Régis")
        giao, cedric = req["players"]
        self.assertEqual(giao["player_info_source"], "formulaire")
        self.assertEqual(giao["player_info"]["owned_games"], [{"bgg_id": 13, "name": "Catan"}])
        self.assertEqual(list(giao["player_info"]), [
            "age", "experience", "preferred_mode", "preferred_types", "preferred_themes", "complexity",
            "luck", "max_game_duration_min", "owned_games", "games_to_replay", "games_to_try", "games_to_avoid"])
        # Tout ce qui n'est pas rempli = indifférent (null), listes de jeux vides
        info = cedric["player_info"]
        self.assertEqual(info["age"], 9)
        for key in ("experience", "preferred_mode", "preferred_types", "preferred_themes", "complexity", "luck",
                    "max_game_duration_min"):
            self.assertIsNone(info[key], key)
        self.assertEqual(info["games_to_try"], [])

    def test_age_required(self):
        resp = self.post(payload(players__1__player_info={}))
        self.assertEqual(resp.status_code, 400)
        self.assertIn("Cédric : l'âge est obligatoire.", resp.json()["errors"])

    def test_age_invalid(self):
        self.assertIn("Cédric : âge invalide.", self.post(payload(players__1__player_info={"age": 0})).json()["errors"])
        self.assertEqual(self.post(payload(players__1__player_info={"age": "abc"})).status_code, 400)

    def test_unknown_enum_value_rejected(self):
        resp = self.post(payload(players__0__player_info__luck="faible"))  # valeurs françaises refusées
        self.assertEqual(resp.status_code, 400)
        self.assertIn("Giao : valeur inconnue pour luck.", resp.json()["errors"])
        resp = self.post(payload(players__0__player_info__preferred_themes=["horror", "pirates"]))
        self.assertIn("Giao : valeur inconnue pour preferred_themes.", resp.json()["errors"])

    def test_games_need_bgg_id(self):
        resp = self.post(payload(players__0__player_info__games_to_try=[{"name": "Jeu inventé"}]))
        self.assertEqual(resp.status_code, 400)

    def test_duplicate_games_removed(self):
        games = [{"bgg_id": 13, "name": "Catan"}, {"bgg_id": "13", "name": "Catan"}]
        resp = self.post(payload(players__0__player_info__owned_games=games))
        self.assertEqual(resp.json()["request"]["players"][0]["player_info"]["owned_games"], [{"bgg_id": 13, "name": "Catan"}])

    def test_times(self):
        self.assertIn("Indiquez l'heure de fin.", self.post(payload(party__end_time="")).json()["errors"])
        errors = self.post(payload(party__end_time="20:00")).json()["errors"]
        self.assertIn("L'heure de fin doit être différente de l'heure de début.", errors)

    def test_players_rules(self):
        self.assertIn("Ajoutez au moins 2 joueurs.", self.post(payload(players=VALID["players"][:1])).json()["errors"])
        errors = self.post(payload(players__1__nickname="giao")).json()["errors"]
        self.assertIn("Deux joueurs ont le même pseudo.", errors)
        errors = self.post(payload(players__1__nickname="")).json()["errors"]
        self.assertIn("Joueur 2 : le pseudo est obligatoire.", errors)

    def test_duration_bounds(self):
        resp = self.post(payload(players__0__player_info__max_game_duration_min=2))
        self.assertEqual(resp.status_code, 400)


@override_settings(SUPABASE_DB_URL="")
class GamesSearchTests(TestCase):
    def test_demo_catalog(self):
        resp = self.client.get(reverse("organizer:games_search"), {"q": "cat"})
        names = [g["name"] for g in resp.json()["results"]]
        self.assertEqual(names[0], "Catan")  # commence par la saisie -> en premier
        self.assertIn("Carcassonne", [g["name"] for g in self.client.get(reverse("organizer:games_search"), {"q": "carc"}).json()["results"]])

    def test_too_short(self):
        self.assertEqual(self.client.get(reverse("organizer:games_search"), {"q": "c"}).json()["results"], [])

    @override_settings(SUPABASE_DB_URL="postgresql://site_reader.x:pw@host:5432/postgres")
    @mock.patch("organizer.vocabulary._connect")
    def test_supabase_function(self, connect):
        conn = connect.return_value.__enter__.return_value
        conn.execute.return_value.fetchall.return_value = [(13, "Catan", 1995)]
        resp = self.client.get(reverse("organizer:games_search"), {"q": "Catan"})
        self.assertEqual(resp.json()["results"], [{"bgg_id": 13, "name": "Catan", "year": 1995}])
        sql, params = conn.execute.call_args[0]
        self.assertIn("find_games_by_name", sql)
        self.assertEqual(params, ("Catan", 8))

    @override_settings(SUPABASE_DB_URL="postgresql://x")
    @mock.patch("organizer.vocabulary._connect", side_effect=OSError("down"))
    def test_supabase_down(self, connect):
        resp = self.client.get(reverse("organizer:games_search"), {"q": "Catan"})
        self.assertEqual(resp.status_code, 503)


class VocabularyTests(TestCase):
    def setUp(self):
        cache.clear()

    def tearDown(self):
        cache.clear()

    @override_settings(SUPABASE_DB_URL="")
    def test_default_without_supabase(self):
        self.assertEqual(get_vocabulary()["luck"], DEFAULT_VOCABULARY["luck"])

    @override_settings(SUPABASE_DB_URL="postgresql://x")
    @mock.patch("organizer.vocabulary._connect")
    def test_reads_table_and_maps_mode(self, connect):
        conn = connect.return_value.__enter__.return_value
        conn.execute.return_value.fetchall.return_value = [
            ("mode", "cooperative", "Coopératif"), ("themes", "pirates", "Pirates"), ("themes", "horror", "Horreur"),
        ]
        vocab = get_vocabulary()
        self.assertEqual(vocab["preferred_mode"], [("cooperative", "Coopératif")])
        self.assertEqual(vocab["themes"], [("pirates", "Pirates"), ("horror", "Horreur")])
        self.assertEqual(vocab["luck"], DEFAULT_VOCABULARY["luck"])  # absent de la table : valeur par défaut
        get_vocabulary()
        self.assertEqual(connect.call_count, 1)  # mis en cache

    @override_settings(SUPABASE_DB_URL="postgresql://x")
    @mock.patch("organizer.vocabulary._connect", side_effect=OSError("down"))
    def test_fallback_when_down(self, connect):
        self.assertEqual(get_vocabulary()["types"], DEFAULT_VOCABULARY["types"])


@override_settings(N8N_WEBHOOK_URL="https://n8n.example/webhook/soiree", N8N_WEBHOOK_TOKEN="secret",
                   SUPABASE_DB_URL="", WORKFLOW_ASYNC=False)
class N8nCallTests(TestCase):
    def post(self):
        return self.client.post(reverse("organizer:plan"), json.dumps(VALID), content_type="application/json")

    @mock.patch("organizer.services.requests.post")
    def test_forwards_and_unwraps_n8n_list(self, post):
        post.return_value = mock.Mock(status_code=200, json=lambda: [{"proposals": [{"rank": 1}]}])
        resp = self.post()
        self.assertEqual(resp.json()["response"], {"proposals": [{"rank": 1}]})
        _, kwargs = post.call_args
        self.assertEqual(kwargs["headers"]["X-Webhook-Token"], "secret")
        self.assertEqual(kwargs["json"]["players"][0]["player_info"]["age"], 34)

    @mock.patch("organizer.services.requests.post", side_effect=requests.Timeout)
    def test_timeout(self, post):
        resp = self.post()
        self.assertEqual(resp.status_code, 502)
        self.assertIn("n'a pas répondu", resp.json()["errors"][0])

    @mock.patch("organizer.services.requests.post")
    def test_http_error(self, post):
        post.return_value = mock.Mock(status_code=500, text="boom")
        self.assertEqual(self.post().status_code, 502)

    @mock.patch("organizer.services.requests.post")
    def test_error_branch_message_shown(self, post):
        body = {"status": "error", "error": {"step": "3c. Recherche des jeux", "message": "relation games does not exist"}}
        post.return_value = mock.Mock(status_code=500, text=json.dumps(body), json=lambda: body)
        with self.assertLogs("organizer.services", level="ERROR"):
            resp = self.post()
        self.assertEqual(resp.status_code, 502)
        error = resp.json()["errors"][0]
        self.assertIn("« 3c. Recherche des jeux »", error)
        self.assertIn("relation games does not exist", error)
        record = PartyRequest.objects.get()
        self.assertEqual(record.status, PartyRequest.Status.ERROR)
        self.assertIn("3c. Recherche des jeux", record.error_message)

    @mock.patch("organizer.services.requests.post")
    def test_error_branch_with_http_200(self, post):
        body = [{"status": "error", "error": {"step": "6b. Planning de la soirée", "message": "division by zero"}}]
        post.return_value = mock.Mock(status_code=200, json=lambda: body)
        with self.assertLogs("organizer.services", level="ERROR"):
            resp = self.post()
        self.assertEqual(resp.status_code, 502)
        self.assertIn("« 6b. Planning de la soirée »", resp.json()["errors"][0])

    @mock.patch("organizer.services.requests.post")
    def test_generic_n8n_error_message(self, post):
        body = {"code": 0, "message": "Error in workflow"}
        post.return_value = mock.Mock(status_code=500, text=json.dumps(body), json=lambda: body)
        with self.assertLogs("organizer.services", level="ERROR"):
            resp = self.post()
        self.assertIn("Error in workflow", resp.json()["errors"][0])

    @override_settings(N8N_WEBHOOK_TOKEN="")
    @mock.patch("organizer.services.requests.post")
    def test_no_token_no_header(self, post):
        post.return_value = mock.Mock(status_code=200, json=lambda: {"proposals": []})
        self.post()
        _, kwargs = post.call_args
        self.assertNotIn("X-Webhook-Token", kwargs["headers"])

    @override_settings(N8N_WEBHOOK_TOKEN="")
    @mock.patch("organizer.services.requests.post")
    def test_403_without_token(self, post):
        post.return_value = mock.Mock(status_code=403, text="Authorization data is wrong!")
        resp = self.post()
        self.assertEqual(resp.status_code, 502)
        self.assertIn("renseignez N8N_WEBHOOK_TOKEN", resp.json()["errors"][0])

    @mock.patch("organizer.services.requests.post")
    def test_401_wrong_token_not_logged(self, post):
        post.return_value = mock.Mock(status_code=401, text="Authorization is required!")
        with self.assertLogs("organizer.services", level="ERROR") as logs:
            resp = self.post()
        self.assertIn("ne correspond pas", resp.json()["errors"][0])
        self.assertNotIn("secret", "\n".join(logs.output))
        self.assertNotIn("secret", json.dumps(resp.json()))


@override_settings(N8N_WEBHOOK_URL="mock", SUPABASE_DB_URL="", WORKFLOW_ASYNC=False)
class ArchiveTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("equipe", password="motdepasse-test")

    def post(self, data=VALID):
        return self.client.post(reverse("organizer:plan"), json.dumps(data), content_type="application/json")

    def test_successful_request_is_archived(self):
        record = PartyRequest.objects.get(pk=self.post().json()["archive_id"])
        self.assertEqual(record.status, PartyRequest.Status.SUCCESS)
        self.assertEqual(record.nicknames, "Giao, Cédric")
        self.assertEqual(str(record.end_time), "01:00:00")
        self.assertIn("RoboRally", record.game_names)
        self.assertIn("Catan", record.search_text)  # jeux choisis cherchables

    @override_settings(N8N_WEBHOOK_URL="https://n8n.example/webhook/soiree")
    @mock.patch("organizer.services.requests.post", side_effect=requests.ConnectionError)
    def test_failed_request_is_archived_as_error(self, post):
        self.assertEqual(self.post().status_code, 502)
        self.assertEqual(PartyRequest.objects.get().status, PartyRequest.Status.ERROR)

    def test_invalid_request_not_archived(self):
        self.post(payload(players=[]))
        self.assertFalse(PartyRequest.objects.exists())

    def test_archive_requires_login(self):
        record_id = self.post().json()["archive_id"]
        for url in (reverse("organizer:archive"), reverse("organizer:archive_detail", args=[record_id])):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 302)
            self.assertIn(reverse("login"), resp["Location"])

    def test_archive_search_and_detail(self):
        self.post()
        other = payload(players__0__nickname="Luc", players__0__text="un jeu court", players__1__nickname="Tom",
                        players__0__player_info__owned_games=[], players__0__player_info__games_to_replay=[])
        self.post(other)
        self.client.force_login(self.user)
        resp = self.client.get(reverse("organizer:archive"), {"q": "cthulhu"})
        self.assertContains(resp, "Giao")
        self.assertNotContains(resp, "Luc")
        self.assertContains(self.client.get(reverse("organizer:archive"), {"q": "Mansions"}), "1 demande trouvée")
        record = PartyRequest.objects.get(nicknames__contains="Giao")
        resp = self.client.get(reverse("organizer:archive_detail", args=[record.pk]))
        self.assertContains(resp, "Relancer cette demande")
        self.assertContains(resp, "Expérience : Confirmé")
        self.assertContains(resp, "Possède : Catan")
        self.assertContains(resp, "De 20:00 à 01:00")
        # Libellés FR des caractéristiques des jeux proposés, lus par render.js.
        self.assertContains(resp, 'id="game-labels-data"')
        self.assertContains(resp, '"cooperative": "Coop\\u00e9ratif"')

    def test_archive_detail_shows_ai_cost(self):
        """Le coût IA calculé par n8n (metrics.ai_cost) s'affiche dans le détail ; absent = rien d'affiché."""
        record = PartyRequest.objects.get(pk=self.post().json()["archive_id"])
        self.client.force_login(self.user)
        url = reverse("organizer:archive_detail", args=[record.pk])
        resp = self.client.get(url)
        self.assertContains(resp, "Coût IA de la préparation")
        self.assertContains(resp, "5a. IA : notes en tags")
        self.assertContains(resp, "2a. IA : profil depuis le texte · Giao")
        record.response_payload.pop("metrics")
        record.save()
        self.assertNotContains(self.client.get(url), "Coût IA de la préparation")

    def test_mock_games_have_traits(self):
        """Chaque jeu de la réponse d'exemple porte mode, types et univers (valeurs anglaises)."""
        record = PartyRequest.objects.get(pk=self.post().json()["archive_id"])
        games = [game for proposal in record.response_payload["proposals"] for game in proposal["games"]]
        self.assertEqual([game["mode"] for game in games], ["competitive", "cooperative", "mixed"])
        self.assertTrue(all(isinstance(game["types"], list) and isinstance(game["themes"], list) for game in games))

    def test_result_page_sends_game_labels(self):
        record_id = self.post().json()["archive_id"]
        resp = self.client.get(reverse("organizer:result", args=[record_id]))
        self.assertContains(resp, 'id="game-labels-data"')
        self.assertContains(resp, '"science_fiction": "Science-fiction"')
        self.assertContains(resp, "family=Creepster")  # polices des univers pour les cartes de jeu

    def test_archive_filters_by_date_and_status(self):
        self.post()
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse("organizer:archive"), {"from": "2026-12-13"}), "0 demande")
        self.assertContains(self.client.get(reverse("organizer:archive"), {"status": "success"}), "1 demande")

    def test_relaunch_prefills_form(self):
        record_id = self.post().json()["archive_id"]
        self.client.force_login(self.user)
        resp = self.client.get(reverse("organizer:index"), {"from": record_id})
        self.assertContains(resp, 'id="prefill-data"')

    def test_old_archived_request_still_displays(self):
        """Demande archivée avant le contrat V1 (durée en liste, pas de player_info)."""
        old = PartyRequest.objects.create(
            party_id="soiree-old", party_date="2026-12-07", total_duration_min=180, input_mode="A", player_count=2,
            nicknames="A, B", request_payload={"party": {"date": "2026-12-07"}, "players": [
                {"nickname": "A", "text": "x"}, {"nickname": "B", "text": "y"}]},
            status=PartyRequest.Status.SUCCESS)
        self.client.force_login(self.user)
        resp = self.client.get(reverse("organizer:archive_detail", args=[old.pk]))
        self.assertContains(resp, "3 h de jeu")

    def test_login_page(self):
        resp = self.client.post(reverse("login"), {"username": "equipe", "password": "motdepasse-test"})
        self.assertRedirects(resp, reverse("organizer:archive"))

    @override_settings(ARCHIVE_PAGE_SIZE=10)
    def test_archive_pagination(self):
        # 35 soirées, 10 par page : numéros de pages, page courante marquée, filtres gardés dans les liens.
        for i in range(35):
            PartyRequest.objects.create(
                party_id=f"page-{i}", party_date=timezone.localdate(), player_count=1, nicknames=f"Joueur{i}",
                request_payload={}, status=PartyRequest.Status.SUCCESS,
            )
        self.client.force_login(self.user)
        resp = self.client.get(reverse("organizer:archive"), {"status": "success", "page": 2})
        self.assertEqual(len(resp.context["page"].object_list), 10)
        self.assertContains(resp, "11 à 20 affichées (page 2 sur 4)")
        self.assertContains(resp, '<span class="pager-num current" aria-current="page">2</span>', html=False)
        for n in (1, 3, 4):
            self.assertContains(resp, f'href="?status=success&amp;page={n}"')
        last = self.client.get(reverse("organizer:archive"), {"page": 4})
        self.assertEqual(len(last.context["page"].object_list), 5)
        self.assertContains(last, '<span class="pager-step disabled" aria-hidden="true">Suivant →</span>', html=False)
        # Une seule page : pas de pagination.
        few = self.client.get(reverse("organizer:archive"), {"q": "Joueur34"})
        self.assertNotContains(few, 'class="pager"')


class SyncThread:
    """Remplace threading.Thread dans les tests : exécute la cible tout de suite, sans vrai thread."""

    def __init__(self, target, **kwargs):
        self.target = target

    def start(self):
        self.target()


@override_settings(N8N_WEBHOOK_URL="mock", SUPABASE_DB_URL="", WORKFLOW_ASYNC=True)
@mock.patch("organizer.views.connection")  # le thread ferme sa connexion : à ne pas faire sur celle du test
@mock.patch("organizer.views.threading.Thread", SyncThread)
class AsyncWorkflowTests(TestCase):
    def post(self, client=None):
        client = client or self.client
        return client.post(reverse("organizer:plan"), json.dumps(VALID), content_type="application/json")

    def status(self, record_id, client=None):
        return (client or self.client).get(reverse("organizer:plan_status", args=[record_id]))

    def test_answers_at_once_then_result_by_polling(self, connection):
        with self.captureOnCommitCallbacks(execute=False) as callbacks:
            resp = self.post()
        self.assertEqual(resp.status_code, 202)
        data = resp.json()
        self.assertEqual(data["status"], "pending")
        self.assertNotIn("response", data)
        self.assertEqual(self.status(data["archive_id"]).json()["status"], "pending")
        for callback in callbacks:  # le thread ne part qu'après l'enregistrement en base
            callback()
        data = self.status(data["archive_id"]).json()
        self.assertEqual(data["status"], "success")
        self.assertTrue(data["response"]["proposals"])
        self.assertEqual(data["request"]["players"][0]["nickname"], "Giao")
        connection.close.assert_called_once()

    @override_settings(N8N_WEBHOOK_URL="https://n8n.example/webhook/soiree")
    @mock.patch("organizer.services.requests.post", side_effect=requests.Timeout)
    def test_workflow_error_reported_by_status(self, post, connection):
        with self.captureOnCommitCallbacks(execute=True):
            record_id = self.post().json()["archive_id"]
        data = self.status(record_id).json()
        self.assertEqual(data["status"], "error")
        self.assertIn("n'a pas répondu", data["errors"][0])

    @mock.patch("organizer.views.call_workflow", side_effect=RuntimeError("bug"))
    def test_unexpected_crash_marks_error(self, call, connection):
        with self.captureOnCommitCallbacks(execute=True):
            record_id = self.post().json()["archive_id"]
        self.assertEqual(PartyRequest.objects.get(pk=record_id).status, PartyRequest.Status.ERROR)

    def test_status_only_for_same_browser_or_team(self, connection):
        record_id = self.post().json()["archive_id"]
        other = self.client_class()
        self.assertEqual(self.status(record_id, other).status_code, 404)
        other.force_login(User.objects.create_user("equipe", password="motdepasse-test"))
        self.assertEqual(self.status(record_id, other).status_code, 200)

    def test_result_page_for_same_browser_or_team(self, connection):
        record_id = self.post().json()["archive_id"]
        url = reverse("organizer:result", args=[record_id])
        self.assertEqual(url, f"/soiree/{record_id}/")
        resp = self.client.get(url)
        self.assertContains(resp, f'data-archive-id="{record_id}"')
        self.assertContains(resp, "organizer/result.js")
        self.assertContains(resp, "Giao, Cédric")
        self.assertContains(resp, 'href="/"')  # bouton « Préparer une autre soirée »
        self.assertContains(resp, "quitter cette page")
        other = self.client_class()
        self.assertEqual(other.get(url).status_code, 404)
        other.force_login(User.objects.create_user("equipe2", password="motdepasse-test"))
        self.assertEqual(other.get(url).status_code, 200)

    def test_old_result_link_redirects_to_result_page(self, connection):
        record_id = self.post().json()["archive_id"]
        resp = self.client.get(reverse("organizer:index"), {"result": record_id})
        self.assertRedirects(resp, reverse("organizer:result", args=[record_id]))

    def test_form_page_has_no_result_area(self, connection):
        resp = self.client.get(reverse("organizer:index"))
        self.assertNotContains(resp, 'id="result"')
        self.assertContains(resp, 'data-result-url="/soiree/0/"')

    def test_stale_pending_request_expires(self, connection):
        record_id = self.post().json()["archive_id"]
        PartyRequest.objects.filter(pk=record_id).update(created_at=timezone.now() - timedelta(hours=1))
        data = self.status(record_id).json()
        self.assertEqual(data["status"], "error")
        self.assertIn("n'a pas abouti", data["errors"][0])

    def cancel(self, record_id, client=None):
        return (client or self.client).post(reverse("organizer:plan_cancel", args=[record_id]))

    def test_cancel_from_header_stops_polling(self, connection):
        record_id = self.post().json()["archive_id"]
        resp = self.cancel(record_id)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "cancelled")
        data = self.status(record_id).json()
        self.assertEqual(data["status"], "cancelled")
        self.assertIn("annulée", data["message"])
        self.assertEqual(self.cancel(record_id).status_code, 409)  # déjà annulée

    def test_cancel_only_for_same_browser_or_team(self, connection):
        record_id = self.post().json()["archive_id"]
        self.assertEqual(self.cancel(record_id, self.client_class()).status_code, 404)
        self.assertEqual(PartyRequest.objects.get(pk=record_id).status, PartyRequest.Status.PENDING)

    def test_finished_request_cannot_be_cancelled(self, connection):
        with self.captureOnCommitCallbacks(execute=True):
            record_id = self.post().json()["archive_id"]
        resp = self.cancel(record_id)
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json()["status"], "success")

    def test_late_n8n_answer_keeps_cancelled_status(self, connection):
        with self.captureOnCommitCallbacks(execute=False) as callbacks:
            record_id = self.post().json()["archive_id"]
        self.cancel(record_id)
        for callback in callbacks:  # n8n répond après l'annulation
            callback()
        record = PartyRequest.objects.get(pk=record_id)
        self.assertEqual(record.status, PartyRequest.Status.CANCELLED)
        self.assertIn("annulée", record.error_message)
        self.assertTrue(record.response_payload["proposals"])  # gardée pour information
        self.assertIn("RoboRally", record.game_names)
        self.assertNotIn("response", self.status(record_id).json())

    def test_late_n8n_answer_repairs_expired_request(self, connection):
        with self.captureOnCommitCallbacks(execute=False) as callbacks:
            record_id = self.post().json()["archive_id"]
        PartyRequest.objects.filter(pk=record_id).update(created_at=timezone.now() - timedelta(hours=1))
        PartyRequest.expire_stale()
        for callback in callbacks:
            callback()
        record = PartyRequest.objects.get(pk=record_id)
        self.assertEqual(record.status, PartyRequest.Status.SUCCESS)
        self.assertEqual(record.error_message, "")

    def test_archive_cancel_button(self, connection):
        record_id = self.post().json()["archive_id"]
        team = self.client_class()
        url = reverse("organizer:archive_cancel", args=[record_id])
        self.assertEqual(team.post(url).status_code, 302)  # pas connecté : page de connexion
        self.assertEqual(PartyRequest.objects.get(pk=record_id).status, PartyRequest.Status.PENDING)
        team.force_login(User.objects.create_user("equipe", password="motdepasse-test"))
        archive_url = reverse("organizer:archive")
        self.assertContains(team.get(archive_url), url)  # bouton affiché pour une demande en cours
        self.assertContains(team.get(reverse("organizer:archive_detail", args=[record_id])), url)
        resp = team.post(url, {"next": archive_url + "?status=pending"})
        self.assertRedirects(resp, archive_url + "?status=pending")
        self.assertEqual(PartyRequest.objects.get(pk=record_id).status, PartyRequest.Status.CANCELLED)
        self.assertNotContains(team.get(archive_url), url)  # plus de bouton une fois annulée
        self.assertContains(team.get(archive_url + "?status=cancelled"), "Annulée")
        resp = team.post(url, {"next": "https://ailleurs.example/"})  # pas de redirection externe
        self.assertRedirects(resp, reverse("organizer:archive_detail", args=[record_id]))

    def test_pages_load_tracking_script(self, connection):
        resp = self.client.get(reverse("organizer:index"))
        self.assertContains(resp, "organizer/pending.js")
        self.assertContains(resp, 'data-status-url="/api/plan/"')
        self.assertContains(resp, 'id="notif"')  # pastille de l'en-tête
        self.assertContains(resp, 'id="notif-cancel"')  # son bouton « Annuler »
        self.assertContains(resp, 'data-notify-icon="/static/organizer/img/favicon.png')  # icône de la notification

    @override_settings(STATIC_VERSION="12345")
    def test_static_files_versioned_against_stale_cache(self, connection):
        resp = self.client.get(reverse("organizer:index"))
        for name in ("app.js", "render.js", "pending.js", "style.css"):
            self.assertContains(resp, f"organizer/{name}?v=12345")


class SearchPathTests(TestCase):
    """Sur Postgres (Supabase), les tables Django vont dans le schéma dédié."""

    def _connection(self, vendor):
        conn = mock.MagicMock(vendor=vendor)
        return conn, conn.cursor.return_value.__enter__.return_value

    @override_settings(DATABASE_SCHEMA="site")
    def test_postgres_sets_schema(self):
        from organizer.apps import set_search_path

        conn, cursor = self._connection("postgresql")
        set_search_path(sender=None, connection=conn)
        cursor.execute.assert_called_once_with("select set_config('search_path', %s, false)", ["site"])

    @override_settings(DATABASE_SCHEMA="site")
    def test_sqlite_untouched(self):
        from organizer.apps import set_search_path

        conn, cursor = self._connection("sqlite")
        set_search_path(sender=None, connection=conn)
        conn.cursor.assert_not_called()


class DemoScenarioTests(TestCase):
    def test_button_shown_by_default(self):
        resp = self.client.get(reverse("organizer:index"))
        self.assertContains(resp, 'id="demo-fill"')
        self.assertContains(resp, 'id="demo-scenarios-data"')

    @override_settings(DEMO_SCENARIOS_ENABLED=False)
    def test_button_hidden_when_disabled(self):
        resp = self.client.get(reverse("organizer:index"))
        self.assertNotContains(resp, 'id="demo-fill"')
        self.assertNotContains(resp, 'id="demo-scenarios-data"')

    @override_settings(N8N_WEBHOOK_URL="mock", SUPABASE_DB_URL="", WORKFLOW_ASYNC=False)
    def test_every_scenario_is_a_valid_request(self):
        """Chaque scénario passe la validation du serveur, sans perdre aucune valeur ni aucun jeu."""
        from organizer.demo_scenarios import SCENARIOS
        from organizer.services import GAME_LISTS
        from organizer.vocabulary import DEMO_GAMES

        known_games = {(i, n) for i, n, _ in DEMO_GAMES}
        self.assertEqual(len(SCENARIOS), 16)
        self.assertEqual(len({s["id"] for s in SCENARIOS}), len(SCENARIOS), "identifiants en double")
        for scenario in SCENARIOS:
            with self.subTest(scenario=scenario["id"]):
                data = {"party": dict(scenario["party"], date="2026-12-12"), "players": scenario["players"]}
                resp = self.client.post(reverse("organizer:plan"), json.dumps(data), content_type="application/json")
                self.assertEqual(resp.status_code, 200, resp.content)
                sent = resp.json()["request"]["players"]
                for original, cleaned in zip(scenario["players"], sent):
                    for key, value in original["player_info"].items():
                        self.assertEqual(cleaned["player_info"][key], value, (original["nickname"], key))
                        if key in GAME_LISTS:
                            for g in value:
                                self.assertIn((g["bgg_id"], g["name"]), known_games)

    def test_scenarios_cover_every_kind_of_player_and_party(self):
        """Les scénarios couvrent les cas utiles à la démo (profils, âges, horaires, tailles de groupe)."""
        from organizer.demo_scenarios import SCENARIOS
        from organizer.services import GAME_LISTS

        players = [p for s in SCENARIOS for p in s["players"]]
        prefs = lambda p: {k: v for k, v in p["player_info"].items() if k != "age"}  # noqa: E731
        self.assertTrue(any(not p["text"] and not prefs(p) for p in players), "profil vide (âge seul)")
        self.assertTrue(any(p["text"] and not prefs(p) for p in players), "texte libre seul")
        self.assertTrue(any(not p["text"] and prefs(p) for p in players), "formulaire seul")
        self.assertTrue(any(p["player_info"]["age"] <= 6 for p in players), "jeune enfant")
        self.assertTrue(any(p["player_info"]["age"] >= 70 for p in players), "joueur âgé")
        for key in GAME_LISTS:
            self.assertTrue(any(p["player_info"].get(key) for p in players), key)
        sizes = [len(s["players"]) for s in SCENARIOS]
        self.assertIn(2, sizes)
        self.assertGreaterEqual(max(sizes), 10)
        self.assertTrue(any(s["party"]["end_time"] < s["party"]["start_time"] for s in SCENARIOS), "minuit")
        self.assertTrue(any(s["party"]["start_time"] < "13:00" for s in SCENARIOS), "en journée")
        values = {k: set() for k in ("experience", "preferred_mode", "complexity", "luck")}
        for p in players:
            for k in values:
                if p["player_info"].get(k):
                    values[k].add(p["player_info"][k])
        self.assertEqual(values["experience"], {"beginner", "casual", "expert"})
        self.assertEqual(values["preferred_mode"], {"competitive", "cooperative", "mixed"})
        self.assertEqual(values["complexity"], {"easy", "medium", "hard"})
        self.assertEqual(values["luck"], {"low", "medium", "high"})
