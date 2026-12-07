import json
from unittest import mock

import requests
from django.test import SimpleTestCase, override_settings
from django.urls import reverse

VALID = {
    "party": {"date": "2026-12-12", "start_time": "20:00", "total_duration_min": 180},
    "input_mode": "A",
    "players": [
        {"nickname": "Giao", "text": "Je veux bien refaire un Cthulhu"},
        {"nickname": "Cédric", "text": "m'en fous, j'aime tout"},
    ],
    "organizer_text": None,
}


class PageTests(SimpleTestCase):
    def test_index(self):
        resp = self.client.get(reverse("organizer:index"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Trouver nos jeux")


@override_settings(N8N_WEBHOOK_URL="mock")
class PlanApiTests(SimpleTestCase):
    def post(self, data):
        return self.client.post(reverse("organizer:plan"), json.dumps(data), content_type="application/json")

    def test_mock_ok(self):
        resp = self.post(VALID)
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertTrue(body["request"]["party"]["party_id"].startswith("soiree-2026-12-12-"))
        self.assertEqual(len(body["response"]["proposals"]), 2)

    def test_validation_errors(self):
        data = {**VALID, "players": [{"nickname": "Giao", "text": ""}]}
        resp = self.post(data)
        self.assertEqual(resp.status_code, 400)
        self.assertIn("Ajoutez au moins 2 joueurs.", resp.json()["errors"])

    def test_duplicate_nickname(self):
        data = {**VALID, "players": [{"nickname": "Giao", "text": "a"}, {"nickname": "giao", "text": "b"}]}
        self.assertIn("Deux joueurs ont le même pseudo.", self.post(data).json()["errors"])

    def test_duration_must_be_in_list(self):
        data = {**VALID, "party": {**VALID["party"], "total_duration_min": 7}}
        self.assertEqual(self.post(data).status_code, 400)

    def test_mode_b_disabled_by_default(self):
        self.assertEqual(self.post({**VALID, "input_mode": "B", "organizer_text": "x"}).status_code, 400)

    @override_settings(ENABLED_INPUT_MODES=["A", "B"])
    def test_mode_b_enabled(self):
        data = {**VALID, "input_mode": "B", "organizer_text": "Giao veut du Cthulhu",
                "players": [{"nickname": "Giao"}, {"nickname": "Cédric"}]}
        resp = self.post(data)
        self.assertEqual(resp.status_code, 200)
        self.assertIsNone(resp.json()["request"]["players"][0]["text"])


@override_settings(N8N_WEBHOOK_URL="https://n8n.example/webhook/soiree", N8N_WEBHOOK_AUTH_HEADER="X-Api-Key",
                   N8N_WEBHOOK_AUTH_VALUE="secret")
class N8nCallTests(SimpleTestCase):
    def post(self):
        return self.client.post(reverse("organizer:plan"), json.dumps(VALID), content_type="application/json")

    @mock.patch("organizer.services.requests.post")
    def test_forwards_and_unwraps_n8n_list(self, post):
        post.return_value = mock.Mock(status_code=200, json=lambda: [{"proposals": [{"rank": 1}]}])
        resp = self.post()
        self.assertEqual(resp.json()["response"], {"proposals": [{"rank": 1}]})
        _, kwargs = post.call_args
        self.assertEqual(kwargs["headers"]["X-Api-Key"], "secret")
        self.assertEqual(kwargs["json"]["players"][0]["nickname"], "Giao")

    @mock.patch("organizer.services.requests.post", side_effect=requests.Timeout)
    def test_timeout(self, post):
        resp = self.post()
        self.assertEqual(resp.status_code, 502)
        self.assertIn("n'a pas répondu", resp.json()["errors"][0])

    @mock.patch("organizer.services.requests.post")
    def test_http_error(self, post):
        post.return_value = mock.Mock(status_code=500, text="boom")
        self.assertEqual(self.post().status_code, 502)
