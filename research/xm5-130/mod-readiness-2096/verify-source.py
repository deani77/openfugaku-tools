"""Run against separately fetched public files pinned to PR #2096's head.
No firmware, camera data, or native Rust runtime is used."""
import json
import pathlib
import subprocess

d = pathlib.Path(__file__).parent
s = (d / "mod_loader.rs").read_text()
expected = "77655b2cde973b91cd2259710579572526619c72"
assert subprocess.check_output(["git", "hash-object", str(d / "mod_loader.rs")], text=True).strip() == expected
advance = s[s.index("    pub fn advance("):s.index("    /// Between run slices: once")]
tokens = ["read_word(machine, self.ready.0)", "self.permissions(machine)?", "for word in &self.words", "self.place(machine, &[], &[])?", "self.attach_if_ready(machine, now)"]
assert [advance.index(k) for k in tokens] == sorted(advance.index(k) for k in tokens)
xp5 = (d / "xp5-run.rs").read_text()
cli = (d / "cli.rs").read_text()
assert xp5.count("loaded.check_placement(") == xp5.count("loaded.advance(") == 1
assert cli.count("loaded.check_placement(") == cli.count("loaded.advance(") == 2
p = json.loads((d / "xm5-progress.json").read_text())
stages = {stage["id"]: stage["result"] for track in p["tracks"] for stage in track["stages"]}
expected_stages = {"mod-memory": "not-run", "mod-target": "stale", "mod-build": "not-run", "mod-effect": "not-run", "sd-boot-v1-stock-boots-in-emulator": "not-run"}
assert {k: stages[k] for k in expected_stages} == expected_stages
assert p["boot_rom"] is None
print("Pinned source ordering, three preflight/advance pairs, and X-M5 milestone assertions passed.")
