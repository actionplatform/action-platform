import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.route_cache import frozen, memoized


class FrozenTest(unittest.TestCase):
    def test_containers_become_hashable(self):
        value = frozen({"a": [1, 2], "b": {"c", "d"}, "e": ({"f": [3]},)})

        self.assertEqual(
            hash(value),
            hash(frozen({"b": {"d", "c"}, "e": ({"f": [3]},), "a": [1, 2]})),
        )

    def test_equal_inputs_freeze_equal(self):
        self.assertEqual(frozen([1, [2, 3]]), frozen((1, (2, 3))))


class MemoizedTest(unittest.TestCase):
    def setUp(self):
        self.calls = []

        def build(*args, **kwargs):
            self.calls.append((args, kwargs))

            return object()

        self.build = memoized(build)

    def test_the_same_arguments_build_once(self):
        first = self.build("/a", scopes=["x"])
        second = self.build("/a", scopes=["x"])

        self.assertIs(first, second)
        self.assertEqual(len(self.calls), 1)

    def test_other_arguments_build_again(self):
        first = self.build("/a", scopes=["x"])
        second = self.build("/a", scopes=["y"])

        self.assertIsNot(first, second)
        self.assertEqual(len(self.calls), 2)

    def test_an_unhashable_argument_is_never_cached(self):
        class Unhashable:
            __hash__ = None

        marker = Unhashable()
        first = self.build(marker)
        second = self.build(marker)

        self.assertEqual(len(self.calls), 2)
        self.assertIsNot(first, second)


class SharedBuildingTest(unittest.TestCase):
    def test_two_apps_serve_the_same_routes(self):
        def make() -> FastAPI:
            app = FastAPI()

            @app.get("/items/{item_id}")
            def read(item_id: int, q: str | None = None):
                return {"id": item_id, "q": q}

            return app

        first, second = TestClient(make()), TestClient(make())

        self.assertEqual(first.get("/items/3?q=x").json(), {"id": 3, "q": "x"})
        self.assertEqual(second.get("/items/4").json(), {"id": 4, "q": None})
        self.assertEqual(second.get("/items/nope").status_code, 422)
