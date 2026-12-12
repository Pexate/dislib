import unittest

from ml_pipeline.reconcile_metadata import reconcile


class ReconcileMetadataTests(unittest.TestCase):
    def test_reconciles_tags_weights_aliases_and_split_artists(self):
        record = {
            "artist_query": "Example",
            "sources": {
                "musicbrainz": {
                    "name": "Example",
                    "artist_tags": ["crust-punk", "hardcore"],
                    "release_groups": [{"title": "Split", "tags": ["crust punk"]}],
                },
                "discogs": {
                    "id": 42,
                    "name": "Example",
                    "releases": [
                        {
                            "id": 7,
                            "title": "Example / Other Band Split",
                            "artists": [
                                {"id": 42, "name": "Example"},
                                {"id": 9, "name": "Other Band"},
                            ],
                            "genres": ["punk"],
                            "styles": [],
                        },
                        {
                            "id": 8,
                            "title": "Example Only",
                            "artists": [{"id": 42, "name": "Example"}],
                            "genres": [],
                            "styles": [],
                        },
                    ],
                },
                "lastfm": {
                    "name": "Example",
                    "tags": [{"name": "Crust Punk", "weight": 90}],
                    "releases": [
                        {"title": "Example / Other Band Split", "tags": []},
                        {"title": "Example Only", "tags": [{"name": "hardcore", "weight": 75}]},
                    ],
                    "similar_artists": [{"name": "Other Band", "match": 1}],
                },
            },
        }

        result, aliases = reconcile(record)

        self.assertEqual(aliases["crust-punk"], "Crust Punk")
        self.assertEqual(aliases["crust punk"], "Crust Punk")
        crust_punk = next(tag for tag in result["tags"] if tag["name"] == "Crust Punk")
        self.assertEqual(crust_punk["weight"], 90)
        self.assertEqual(
            [release["title"] for release in result["releases"]],
            ["Example / Other Band Split", "Example Only", "Split"],
        )

        split = result["releases"][0]
        self.assertEqual(split["other_artists"], [{"name": "Other Band", "id": None}])
        solo = result["releases"][1]
        self.assertEqual(solo["other_artists"], [])
        self.assertEqual(solo["tags"][0]["weight"], 75)

        related = next(artist for artist in result["related_artists"] if artist["name"] == "Other Band")
        self.assertEqual(related["sources"]["discogs"], 9)

    def test_tags_without_weights_default_to_fifty_and_remain_distinct(self):
        result, _ = reconcile(
            {
                "artist_query": "Example",
                "sources": {
                    "musicbrainz": {
                        "name": "Example",
                        "artist_tags": ["crust", "crust punk"],
                        "release_groups": [],
                    }
                },
            }
        )
        self.assertEqual([tag["weight"] for tag in result["tags"]], [50, 50])
        self.assertEqual({tag["name"] for tag in result["tags"]}, {"Crust", "Crust Punk"})


if __name__ == "__main__":
    unittest.main()
