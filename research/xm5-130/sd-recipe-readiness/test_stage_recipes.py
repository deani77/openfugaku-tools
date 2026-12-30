import json
import tempfile
import unittest
from pathlib import Path

from stage_recipes import MAX_RECIPE_BYTES, stage_bundle, validate_library


class StageRecipes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def recipe(self, name, **fields):
        p = self.root / name
        p.write_bytes(json.dumps({
            "name": name,
            "film_simulation": "Classic Chrome",
            "highlight": -0.5,
            "sharpness": 0,
            "author": "Synthetic example",
            "overrides": {"xp5": {"unknown": 7}},
            **fields,
        }, ensure_ascii=False).encode("utf-8"))
        return p

    def test_eight_preserve_bytes_and_unknown_settings(self):
        inputs = [self.recipe(f"LOOK{i}.JSN") for i in range(1, 9)]
        output = self.root / "bundle"
        dest = stage_bundle(inputs, output)
        self.assertEqual(len(list(dest.iterdir())), 8)
        for p in inputs:
            self.assertEqual((dest / p.name).read_bytes(), p.read_bytes())
            self.assertEqual(json.loads((dest / p.name).read_bytes())["sharpness"], 0)

    def test_255_boundary_and_256_rejected(self):
        inputs = [self.recipe(f"R{i:03}.JSN") for i in range(256)]
        self.assertEqual(len(validate_library(inputs[:255])), 255)
        with self.assertRaises(ValueError):
            validate_library(inputs)
        self.assertFalse((self.root / "bundle").exists())

    def test_duplicate_name_ignoring_case(self):
        p = self.recipe("LOOK.JSN")
        before = p.read_bytes()
        other = self.root / "other"
        other.mkdir()
        q = other / "look.jsn"
        q.write_bytes(before)
        with self.assertRaises(ValueError):
            validate_library([p, q])
        self.assertEqual(p.read_bytes(), before)
        self.assertEqual(q.read_bytes(), before)

    def test_bad_extension_and_filename(self):
        for name in ("TOOLONG09.JSN", "FWUP0034.DAT", "has space.JSN", "é.JSN"):
            with self.assertRaises(ValueError):
                validate_library([self.recipe(name)])

    def test_invalid_json_no_output(self):
        p = self.root / "BAD.JSN"
        for text in (
            b"{",
            b'{"name":"A","name":"B","film_simulation":"Provia"}',
            b'{"name":"A","film_simulation":"Provia","overrides":{"x":1,"x":2}}',
            b'{"name":"A","film_simulation":"Provia","color":NaN}',
            b'["not an object"]',
            b'{"name":"A","film_simulation":""}',
            b'{"name":"A","base":"Provia"}',
        ):
            p.write_bytes(text)
            dest = self.root / "bad"
            with self.assertRaises(ValueError):
                stage_bundle([p], dest)
            self.assertFalse(dest.exists())
            self.assertEqual(p.read_bytes(), text)

    def test_existing_output_is_untouched(self):
        p = self.recipe("ONE.JSN")
        dest = self.root / "existing"
        dest.mkdir()
        marker = dest / "keep"
        marker.write_bytes(b"untouched")
        with self.assertRaises(FileExistsError):
            stage_bundle([p], dest)
        self.assertEqual(list(dest.iterdir()), [marker])
        self.assertEqual(marker.read_bytes(), b"untouched")

    def test_host_file_limit(self):
        p = self.root / "BIG.JSN"
        p.write_bytes(b" " * (MAX_RECIPE_BYTES + 1))
        with self.assertRaises(ValueError):
            validate_library([p])



    def test_ready_fixture_contains_eight_distinct_looks(self):
        sources = sorted((Path(__file__).parent / "fixtures").glob("*.JSN"))
        output = self.root / "fixture_bundle"
        dest = stage_bundle(sources, output)
        self.assertEqual(len(sources), 8)
        original_names = {json.loads(p.read_bytes())["film_simulation"] for p in sources}
        self.assertEqual(len(original_names), 8)
        for p in sources:
            self.assertEqual((dest / p.name).read_bytes(), p.read_bytes())

    def test_empty_and_reserved_names_are_rejected(self):
        with self.assertRaises(ValueError):
            validate_library([])
        for name in ("CON.JSN", "LPT1.JSN", "NUL.JSN"):
            with self.assertRaisesRegex(ValueError, "invalid 8.3 recipe filename"):
                validate_library([self.root / name])


    def test_lowercase_and_eight_character_stem_stage_canonically(self):
        source = self.recipe("abcdefgh.jsn")
        output = self.root / "canonical"
        dest = stage_bundle([source], output)
        self.assertEqual(dest, output / "FUJIMOD" / "RECIPES")
        self.assertEqual([p.name for p in dest.iterdir()], ["ABCDEFGH.JSN"])
        self.assertEqual((dest / "ABCDEFGH.JSN").read_bytes(), source.read_bytes())

if __name__ == "__main__":
    unittest.main()
