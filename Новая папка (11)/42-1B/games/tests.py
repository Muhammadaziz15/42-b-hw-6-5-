from django.contrib.auth.models import Group, User
from rest_framework.test import APITestCase

from .permissions import EDITOR_GROUP, READER_GROUP
from .models import Game


class GameRolePermissionTests(APITestCase):
    def setUp(self):
        self.editor = User.objects.create_user(username="editor", password="pass")
        self.editor.groups.add(Group.objects.get_or_create(name=EDITOR_GROUP)[0])
        self.reader = User.objects.create_user(username="reader", password="pass")
        self.reader.groups.add(Group.objects.get_or_create(name=READER_GROUP)[0])
        self.game = Game.objects.create(title="Existing Game")

    def test_anonymous_users_can_read_but_cannot_write(self):
        self.assertEqual(self.client.get("/api/games/").status_code, 200)

        write_requests = (
            (self.client.post, "/api/games/", {"title": "New Game"}),
            (self.client.patch, f"/api/games/{self.game.pk}/", {"title": "Updated"}),
            (self.client.delete, f"/api/games/{self.game.pk}/", {}),
        )
        for method, url, data in write_requests:
            with self.subTest(method=method.__name__):
                self.assertEqual(method(url, data, format="json").status_code, 401)

    def test_readers_can_read_but_cannot_write(self):
        self.client.force_authenticate(self.reader)
        self.assertEqual(self.client.get("/api/games/").status_code, 200)

        for method, url, data in (
            (self.client.post, "/api/games/", {"title": "New Game"}),
            (self.client.patch, f"/api/games/{self.game.pk}/", {"title": "Updated"}),
            (self.client.delete, f"/api/games/{self.game.pk}/", {}),
        ):
            with self.subTest(method=method.__name__):
                self.assertEqual(
                    method(url, data, format="json").status_code,
                    403,
                )

    def test_editors_can_create_update_and_delete_games(self):
        self.client.force_authenticate(self.editor)
        self.assertEqual(
            self.client.post(
                "/api/games/",
                {"title": "New Game"},
                format="json",
            ).status_code,
            201,
        )
        self.assertEqual(
            self.client.patch(
                f"/api/games/{self.game.pk}/",
                {"title": "Updated"},
                format="json",
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.delete(f"/api/games/{self.game.pk}/").status_code,
            204,
        )


class GameRatingFilterTests(APITestCase):
    def setUp(self):
        Game.objects.bulk_create(
            [
                Game(title="Alpha Quest", genre="action", rating="8.5"),
                Game(title="Alpha Runner", genre="action", rating="6.9"),
                Game(title="Alpha Tactics", genre="action", rating="9.6"),
                Game(title="Alpha Strategy", genre="strategy", rating="8.5"),
                Game(title="Beta Quest", genre="action", rating="8.5"),
            ]
        )

    def get_titles(self, url):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        return {game["title"] for game in response.data["results"]}

    def test_rating_filters_combine_with_search_and_genre(self):
        self.assertEqual(
            self.get_titles(
                "/api/games/?search=Alpha&genre=action&min_rating=7&max_rating=9.5"
            ),
            {"Alpha Quest"},
        )

    def test_minimum_and_maximum_can_be_used_independently(self):
        self.assertEqual(
            self.get_titles("/api/games/?min_rating=9"),
            {"Alpha Tactics"},
        )
        self.assertEqual(
            self.get_titles("/api/games/?max_rating=7"),
            {"Alpha Runner"},
        )

    def test_invalid_rating_filters_return_field_errors(self):
        invalid_queries = [
            ("min_rating=not-a-number", "min_rating"),
            ("max_rating=not-a-number", "max_rating"),
            ("min_rating=-0.1", "min_rating"),
            ("max_rating=10.1", "max_rating"),
            ("min_rating=9&max_rating=8", "min_rating"),
            ("min_rating=NaN", "min_rating"),
        ]
        for query, error_field in invalid_queries:
            with self.subTest(query=query):
                response = self.client.get(f"/api/games/?{query}")
                self.assertEqual(response.status_code, 400)
                self.assertIn(error_field, response.data)