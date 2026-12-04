#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Kerem Kilic (Ellic Studio)
# Revisions:
# (Orange Cat 0.13.6) first version: a branch build published as the Nightly channel of the stable site, Standard untouched
# (Round 34) StandardModules: tools/orangecat_site.py standard-modules and web/site_check.py --compare-added (Standard gains modules of its own build, nothing else)
"""Orange Cat 0.13.6: the workflow input publish_nightly. A fake artifact (a firmware, a pack, two modules, a manifest) is published as the Nightly channel
of a copy of the stable site, the way the pages job does it (web/mirror_site.py, tools/orangecat_site.py nightly, web/site_check.py):

  both channels are there; every Standard file is byte for byte what the mirror took (release.json, releases.json, packages, pack, modules, set manifests,
  editor, manual); the Nightly files have the names the installer page's set flow reads (meta.nightly.pak and .ocm; the module kind comes from the file name);
  the set manifests name the nightly's own files and carry the manifest's numbers; a set that does not belong together writes nothing; a second nightly
  replaces the first; a stable (main) publish from scratch carries no nightly; --list names both channels and fails on a missing file.
"""
import functools
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "web"))
sys.path.insert(0, str(ROOT / "tools"))
import orangecat_site  # noqa: E402
import orangecat_site_test as fake  # noqa: E402  (package(), pak(), ocm(), manifest())
import mirror_site  # noqa: E402
import site_check  # noqa: E402
from make_site import manual_figures  # noqa: E402

SHA = "a6c6d6b" + "0" * 33
BRANCH, FWV, BUILT = "sonnet-work", "v0.6.2-a6c6d6", "2026-10-24T12:00:00Z"


class BranchNightly(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        r = cls.r = Path(cls._tmp.name)
        # the live stable site: a main build with its pack and modules, an older release, an editor and a manual
        cls.live = r / "live"
        stable = r / "stable"
        stable.mkdir()
        fw = fake.package(stable / "orangecat-0.6.2-abc1234.fwsc", "FM-1_90112")
        pk = fake.pak(stable / "orangecat-0.6.2-abc1234.pak")
        sh = fake.ocm(stable / "orangecat-shapes-0.6.2-abc1234.ocm")
        pr = fake.ocm(stable / "orangecat-prophet-0.6.2-abc1234.ocm", engine=19)
        mf = fake.manifest(stable / "orangecat-0.6.2-abc1234.manifest.json")
        (cls.live / "firmware").mkdir(parents=True)
        fake.package(cls.live / "firmware/melodee-1.0.0.fwsc", "FM-1_91000")      # an older release the site keeps in its list
        orangecat_site.main(fw, "0.6.2", cls.live, pk, [sh, pr], mf)
        manual = cls.live / "webapp/manual"
        manual.mkdir(parents=True)
        shutil.copy(ROOT / "web/manual/index.html", manual / "index.html")
        for name in manual_figures(manual):
            (manual / name).write_bytes(b"png " + name.encode())
        # the branch's artifact: another build of the same source (same numbers), identity FM-1_900
        cls.art = r / "art"
        cls.art.mkdir()
        cls.bfw = fake.package(cls.art / "orangecat-0.6.2-a6c6d6b.fwsc", "FM-1_900")
        cls.bpak = fake.pak(cls.art / "orangecat-0.6.2-a6c6d6b.pak")
        cls.bsh = fake.ocm(cls.art / "orangecat-shapes-0.6.2-a6c6d6b.ocm")
        cls.bpr = fake.ocm(cls.art / "orangecat-prophet-0.6.2-a6c6d6b.ocm", engine=19)
        cls.bmf = fake.manifest(cls.art / "orangecat-0.6.2-a6c6d6b.manifest.json")
        # serve it, to run the mirror as the job does
        os.environ["no_proxy"] = os.environ["NO_PROXY"] = "127.0.0.1,localhost"
        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass
        handler = functools.partial(Quiet, directory=str(cls.live))
        cls.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.httpd.server_address[1]}/"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls._tmp.cleanup()

    def setUp(self):
        self.site = self.r / "site"
        shutil.rmtree(self.site, ignore_errors=True)
        mirror_site.mirror(self.url, self.site)
        site_check.Path(self.r / "base.json").write_text(json.dumps(site_check.snapshot(self.site)))

    def publish(self, **kw):
        a = dict(package=self.bfw, branch=BRANCH, commit=SHA, built_at=BUILT, fw_version=FWV, pak=self.bpak, ocms=[self.bsh, self.bpr], manifest=self.bmf)
        a.update(kw)
        orangecat_site.nightly(self.site, a["package"], a["branch"], a["commit"], a["built_at"], a["fw_version"], a["pak"], a["ocms"], a["manifest"])

    def meta(self):
        html = (self.site / "webapp/installer/index.html").read_text()
        return json.loads(re.search(r"^const meta = (\{.*\});$", html, re.M)[1])

    def test_the_mirror_is_the_live_site(self):
        for rel in site_check.stable_files(self.live):
            self.assertEqual((self.live / rel).read_bytes(), (self.site / rel).read_bytes(), rel)
        self.assertTrue((self.site / "firmware/orangecat-0.6.2.pak").is_file())
        self.assertTrue((self.site / "webapp/editor/index.html").is_file())
        self.assertTrue((self.site / "webapp/manual/index.html").is_file())
        self.assertFalse((self.site / "firmware/nightly.json").exists())

    def test_standard_is_unchanged(self):
        before = {rel: (self.site / rel).read_bytes() for rel in site_check.stable_files(self.site)}
        self.assertIn("firmware/release.json", before)
        self.publish()
        self.assertEqual(site_check.compare(self.site, json.loads((self.r / "base.json").read_text())), [])
        for rel, data in before.items():
            self.assertEqual((self.site / rel).read_bytes(), data, rel)
        rel = json.loads((self.site / "firmware/release.json").read_text())
        self.assertEqual((rel["version"], rel["pak"], len(rel["ocm"])), ("0.6.2", "../../firmware/orangecat-0.6.2.pak", 2))
        m = self.meta()
        for key in ("version", "product", "pkg", "pak", "ocm"):
            self.assertEqual(m[key], rel[key], key)               # the page's Standard entry is the live release, pack and modules included
        self.assertEqual([r["version"] for r in m["releases"]], ["0.6.2", "1.0.0"])
        self.assertEqual(m["releases"][0]["pak"], rel["pak"])

    def test_the_branch_editor_is_beside_the_stable_one(self):
        # (0.13.6) the Audio readout is in the branch's editor only: webapp/nightly-editor/ is the branch's editor.html, webapp/editor/ stays the live one
        stable = (self.site / "webapp/editor/index.html").read_bytes()
        self.publish()
        self.assertEqual((self.site / "webapp/editor/index.html").read_bytes(), stable)
        import re
        ctl = lambda b: re.sub(rb"<!--ctl-->.*?<!--/ctl-->", b"<!--ctl-->", b, flags=re.S)     # (0.16.1) only the Controls link differs: it follows the published layout
        self.assertEqual(ctl((self.site / "webapp/nightly-editor/index.html").read_bytes()), ctl((ROOT / "web/editor.html").read_bytes()))
        self.assertNotIn("webapp/nightly-editor/index.html", site_check.stable_files(self.site))

    def test_nightly_files_are_named_as_the_page_reads_them(self):
        self.publish()
        fw = self.site / "firmware"
        n = self.meta()["nightly"]
        self.assertEqual(n, json.loads((fw / "nightly.json").read_text()))
        self.assertEqual((n["branchName"], n["commit"], n["version"], n["builtAt"], n["product"]), (BRANCH, SHA, FWV, BUILT, "FM-1_900"))
        self.assertEqual(n["pkg"], {"dual": "../../firmware/melodee-nightly.fwsc"})
        self.assertEqual(n["pak"], "../../firmware/orangecat-nightly.pak")
        self.assertEqual(n["ocm"], ["../../firmware/orangecat-prophet-nightly.ocm", "../../firmware/orangecat-shapes-nightly.ocm"])
        for ref in [n["pkg"]["dual"], n["pak"]] + n["ocm"]:
            self.assertTrue((fw / Path(ref).name).is_file(), ref)
        self.assertEqual((fw / "orangecat-nightly.pak").read_bytes(), self.bpak.read_bytes())
        self.assertEqual((fw / "orangecat-shapes-nightly.ocm").read_bytes(), self.bsh.read_bytes())
        self.assertEqual((fw / "melodee-nightly.fwsc").read_bytes(), self.bfw.read_bytes())
        for ref in n["ocm"]:                                       # index_pkg.html: ocmKind(u) = /orangecat-prophet-/ ? "prophet" : "shapes"
            self.assertRegex(ref, r"orangecat-(shapes|prophet)-nightly\.ocm$")
        self.assertEqual(sorted(p.name for p in fw.glob("orangecat-nightly.*.set.json")),
                         ["orangecat-nightly.pack.set.json", "orangecat-nightly.prophet.set.json", "orangecat-nightly.shapes.set.json"])

    def test_the_set_manifests_are_consistent(self):
        self.publish()
        fw = self.site / "firmware"
        info = json.loads(self.bmf.read_text())
        for choice, ocm in (("pack", None), ("shapes", "orangecat-shapes-nightly.ocm"), ("prophet", "orangecat-prophet-nightly.ocm")):
            sj = json.loads((fw / f"orangecat-nightly.{choice}.set.json").read_text())
            for key, value in info.items():
                self.assertEqual(sj[key], value, key)               # the manifest's numbers
            self.assertEqual(sj["files"]["pak"], "orangecat-nightly.pak")
            self.assertEqual(sj["files"]["fwsc"], "melodee-nightly.fwsc")
            self.assertEqual(sj["files"].get("ocm"), [ocm] if ocm else None)
            for name in [sj["files"]["pak"], sj["files"]["fwsc"]] + sj["files"].get("ocm", []):
                self.assertTrue((fw / name).is_file(), name)        # every named file is in the same folder
        self.assertEqual(sorted(self.meta()["nightly"]["sets"]), sorted(p.name for p in fw.glob("orangecat-nightly.*.set.json")))

    def test_a_set_that_does_not_belong_together_writes_nothing(self):
        before = {p.relative_to(self.site): p.read_bytes() for p in self.site.rglob("*") if p.is_file()}
        bad = fake.pak(self.art / "bad.pak", phash=0x11111111)
        with self.assertRaises(SystemExit):
            self.publish(pak=bad)
        with self.assertRaises(SystemExit):
            self.publish(package=fake.package(self.art / "stable-identity.fwsc", "FM-1_90112"))   # not the development identity
        with self.assertRaises(SystemExit):
            self.publish(commit="short")
        self.assertEqual(before, {p.relative_to(self.site): p.read_bytes() for p in self.site.rglob("*") if p.is_file()})

    def test_dub_tapes_effect_module_is_in_the_nightly_set(self):
        """(Release 3 step 6) the build's DUB TAPE package (kind 1) is the Nightly's effect module: an entry {url, kind, module_id, name} the page's effects box offers (ticked by default),
        its file and its set manifest are in the site, the engine modules stay names, Standard is unchanged, and the Nightly carried forward by a main build (mirror --only-nightly) keeps it"""
        dub = fake.fx_ocm(self.art / "orangecat-dub-0.6.2-a6c6d6b.ocm")
        self.publish(ocms=[self.bsh, self.bpr, dub])
        fw = self.site / "firmware"
        n = self.meta()["nightly"]
        self.assertEqual(n["ocm"], [{"url": "../../firmware/orangecat-dub-nightly.ocm", "kind": 1, "module_id": 1, "sectors": 3, "name": "DUB TAPE", "ticked": True},   # (Round 34) of the default set
                                    "../../firmware/orangecat-prophet-nightly.ocm", "../../firmware/orangecat-shapes-nightly.ocm"])
        self.assertEqual((fw / "orangecat-dub-nightly.ocm").read_bytes(), dub.read_bytes())
        sj = json.loads((fw / "orangecat-nightly.dub.set.json").read_text())
        self.assertEqual(sj["files"], {"pak": "orangecat-nightly.pak", "fwsc": "melodee-nightly.fwsc", "ocm": ["orangecat-dub-nightly.ocm"]})
        self.assertIn("orangecat-nightly.dub.set.json", n["sets"])
        self.assertEqual(site_check.compare(self.site, json.loads((self.r / "base.json").read_text())), [])
        out = self.r / "carried"
        shutil.rmtree(out, ignore_errors=True)
        mirror_site.mirror(self.serve(self.site), out, nightly=True)
        for name in ("orangecat-dub-nightly.ocm", "orangecat-nightly.dub.set.json", "orangecat-shapes-nightly.ocm"):
            self.assertTrue((out / "firmware" / name).is_file(), name)

    def test_the_nightly_says_its_default_set_and_standard_is_unchanged(self):
        """(Round 34, the owner's decision 1: make_site.py NIGHTLY_DEFAULT) the Nightly's release list marks every object entry "ticked": DUB TAPE, the FX layer, WAVE, SUPERSAW,
        FMBELL, MIXTUR, X0X303, AETHER and DDDD true (Round 35: the owner's nine); the reverb modes, BRASS, ARC and the models module false; SHAPES and the Prophet stay URLs
        (unticked on the page). The site build names the modules of the default set the build does not carry. Standard's files are byte for byte the mirror's (no "ticked"
        anywhere in Standard's list), and a later Standard publish carries nightly.json byte for byte"""
        import contextlib
        import io
        a = self.art
        mods = [self.bsh, self.bpr, fake.fx_ocm(a / "orangecat-dub-0.6.2-a6c6d6b.ocm"), fake.fx_ocm(a / "orangecat-fxlayer-0.6.2-a6c6d6b.ocm", module_id=3, kind=3, name=b"FXL"),
                fake.fx_ocm(a / "orangecat-reverb-0.6.2-a6c6d6b.ocm", module_id=2, kind=2, name=b"REV"),
                fake.fx_ocm(a / "orangecat-plaits-0.6.2-a6c6d6b.ocm", module_id=8, name=b"PLAITS", engine_word=8 | 4 << 8)]
        mods += [fake.ocm(a / f"orangecat-{n}-0.6.2-a6c6d6b.ocm", engine=e) for n, e in (("wave", 32), ("supersaw", 25), ("mixtur", 29), ("x0x303", 23), ("brassophone", 28), ("arc", 30), ("fmbell", 24), ("aether", 27), ("dddd", 26))]
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.publish(ocms=mods)
        n = self.meta()["nightly"]
        ticks = {(o.get("name")): o["ticked"] for o in n["ocm"] if isinstance(o, dict)}
        self.assertEqual(ticks, {"DUB TAPE": True, "FX LAYER": True, "REVERB MODES": False, "MACRO MODELS": False, "WAVE": True, "SUPERSAW": True, "MIXTUR": True,
                                 "X0X303": True, "BRASS": False, "ARC": False, "FMBELL": True, "AETHER": True, "DDDD": True})
        self.assertEqual(sorted(o for o in n["ocm"] if isinstance(o, str)), ["../../firmware/orangecat-prophet-nightly.ocm", "../../firmware/orangecat-shapes-nightly.ocm"])
        self.assertNotIn("::notice", err.getvalue(), "the build carries the whole default set")
        self.assertEqual(json.loads((self.site / "firmware/nightly.json").read_text())["ocm"], n["ocm"])
        self.assertEqual(site_check.compare(self.site, json.loads((self.r / "base.json").read_text())), [], "Standard is unchanged")
        std = self.meta()
        self.assertFalse(any(isinstance(o, dict) and "ticked" in o for r in [std] + std["releases"] for o in r.get("ocm", [])), "no default marks in Standard's list")
        nj = self.site / "firmware/nightly.json"
        before = nj.read_bytes()
        from make_site import main
        main(self.site / "firmware/melodee-0.6.2.fwsc", "0.6.2", self.site, installer_only=True, keep_release=True)
        self.assertEqual(nj.read_bytes(), before, "a Standard publish carries the marks forward byte for byte")
        self.assertEqual(self.meta()["nightly"]["ocm"], n["ocm"])
        # a build without DDDD: the notice names it, the rest of the default set ticked
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.publish(ocms=[m for m in mods if "dddd" not in str(m)])
        on = sorted(o["name"] for o in self.meta()["nightly"]["ocm"] if isinstance(o, dict) and o["ticked"])
        self.assertEqual(on, sorted(["DUB TAPE", "FX LAYER", "WAVE", "SUPERSAW", "FMBELL", "MIXTUR", "X0X303", "AETHER"]))
        self.assertIn("::notice title=Nightly default set::the default set names DDDD, which this build does not carry", err.getvalue())

    def test_a_second_nightly_replaces_the_first(self):
        self.publish()
        sha2 = "b" * 40
        self.publish(commit=sha2, branch="other", ocms=[self.bsh])
        n = self.meta()["nightly"]
        self.assertEqual((n["branchName"], n["commit"], len(n["ocm"])), ("other", sha2, 1))
        fw = self.site / "firmware"
        self.assertFalse((fw / "orangecat-prophet-nightly.ocm").exists())
        self.assertFalse((fw / "orangecat-nightly.prophet.set.json").exists())
        self.assertEqual(site_check.compare(self.site, json.loads((self.r / "base.json").read_text())), [])

    def serve(self, directory):
        """(0.13.8) another live site, served as the job reads it"""
        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass
        httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(directory)))
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(httpd.shutdown)
        return f"http://127.0.0.1:{httpd.server_address[1]}/"

    def test_the_new_nightly_wins_over_the_one_the_live_site_serves(self):
        # (0.13.8) the live site already serves a Nightly (an older commit, with a Prophet module the new one lacks): the copy the run publishes beside
        # does not take it, the run's Nightly is the only one in the deployed site, and the check after the deploy (mirror --nightly) sees this commit
        old_live = self.r / "live-old-nightly"
        shutil.rmtree(old_live, ignore_errors=True)
        shutil.copytree(self.live, old_live)
        old_sha = "8" * 40
        orangecat_site.nightly(old_live, self.bfw, "sonnet-work", old_sha, BUILT, "v0.6.2-888888", self.bpak, [self.bsh, self.bpr], self.bmf)
        url = self.serve(old_live)
        before = self.r / "before-deploy"
        shutil.rmtree(before, ignore_errors=True)
        mirror_site.mirror(url, before)                       # the pages job's copy, before the deploy
        self.assertFalse((before / "firmware/nightly.json").exists())
        self.assertFalse(any(p.name.startswith("orangecat-") and "nightly" in p.name for p in (before / "firmware").iterdir()))
        orangecat_site.nightly(before, self.bfw, BRANCH, SHA, BUILT, FWV, self.bpak, [self.bsh], self.bmf)
        n = json.loads((before / "firmware/nightly.json").read_text())
        self.assertEqual(n["commit"], SHA)
        self.assertNotIn(old_sha, (before / "webapp/installer/index.html").read_text())
        self.assertFalse((before / "firmware/orangecat-prophet-nightly.ocm").exists())
        # deployed: the live site is the run's site; the check's mirror takes the live Nightly and finds the commit
        after = self.r / "after-deploy"
        shutil.rmtree(after, ignore_errors=True)
        mirror_site.mirror(self.serve(before), after, nightly=True)
        self.assertIn(SHA, (after / "firmware/nightly.json").read_text())
        for name in ("melodee-nightly.fwsc", "orangecat-nightly.pak", "orangecat-shapes-nightly.ocm"):
            self.assertEqual((after / "firmware" / name).read_bytes(), (before / "firmware" / name).read_bytes())
        # without --nightly (the check before rev 18) the copy has no nightly.json: the grep for the commit could never match
        plain = self.r / "after-plain"
        shutil.rmtree(plain, ignore_errors=True)
        mirror_site.mirror(self.serve(before), plain)
        self.assertFalse((plain / "firmware/nightly.json").exists())

    def test_a_later_stable_publish_over_the_site_keeps_the_nightly_set(self):
        self.publish()
        from make_site import main
        main(self.site / "firmware/melodee-0.6.2.fwsc", "0.6.2", self.site, installer_only=True, keep_release=True)
        n = self.meta()["nightly"]
        self.assertTrue((self.site / "firmware/orangecat-nightly.pak").is_file())
        self.assertEqual(n["pak"], "../../firmware/orangecat-nightly.pak")
        self.assertEqual(len(n["ocm"]), 2)

    def test_a_stable_publish_carries_nightly_json_byte_for_byte(self):
        # (Round 33) the pages job compares the Nightly's files before and after a Standard publish byte for byte; 0.17.0's deploy failed because the
        # carried-forward nightly.json wrote "ocp" (the models' master package) after "sets" while a fresh publish writes it before
        self.publish()
        nj = self.site / "firmware/nightly.json"
        d = json.loads(nj.read_text())
        out = {}
        for k, v in d.items():
            if k == "sets":
                out["ocp"] = "../../firmware/orangecat-plaits-nightly.ocp"
            out[k] = v
        self.assertIn("ocp", out)
        nj.write_text(json.dumps(out, indent=2) + "\n")
        (self.site / "firmware/orangecat-plaits-nightly.ocp").write_bytes(b"ocp")
        before = nj.read_bytes()
        from make_site import main
        main(self.site / "firmware/melodee-0.6.2.fwsc", "0.6.2", self.site, installer_only=True, keep_release=True)
        self.assertEqual(nj.read_bytes(), before)

    def test_a_main_publish_from_scratch_has_no_nightly(self):
        fresh = self.r / "fresh"
        shutil.rmtree(fresh, ignore_errors=True)
        orangecat_site.main(self.live / "firmware/melodee-0.6.2.fwsc", "0.6.2", fresh,
                            self.live / "firmware/orangecat-0.6.2.pak", sorted((self.live / "firmware").glob("orangecat-*-0.6.2.ocm")),
                            self.r / "stable/orangecat-0.6.2-abc1234.manifest.json")
        self.assertFalse((fresh / "firmware/nightly.json").exists())
        self.assertIsNone(self.meta_of(fresh)["nightly"])

    def meta_of(self, site):
        html = (site / "webapp/installer/index.html").read_text()
        return json.loads(re.search(r"^const meta = (\{.*\});$", html, re.M)[1])

    def test_list_names_both_channels_and_fails_on_a_missing_file(self):
        self.publish()
        text = site_check.listing(self.site)
        self.assertIn("STANDARD  v0.6.2", text)
        self.assertIn(f"NIGHTLY  {BRANCH} · a6c6d6b · {FWV} · {BUILT}", text)
        for name in ("melodee-0.6.2.fwsc", "orangecat-0.6.2.pak", "orangecat-shapes-0.6.2.ocm", "melodee-nightly.fwsc", "orangecat-nightly.pak",
                     "orangecat-prophet-nightly.ocm", "orangecat-nightly.shapes.set.json", "webapp/installer/index.html"):
            self.assertRegex(text, rf"\d+ B  .*{re.escape(name)}")
        self.assertNotIn("MISSING", text)
        cli = [sys.executable, str(ROOT / "web/site_check.py"), str(self.site), "--list"]
        self.assertEqual(subprocess.run(cli, capture_output=True).returncode, 0)
        (self.site / "firmware/orangecat-nightly.pak").unlink()
        self.assertEqual(subprocess.run(cli, capture_output=True).returncode, 1)

    def test_compare_names_a_changed_standard_file(self):
        self.publish()
        (self.site / "firmware/orangecat-0.6.2.pak").write_bytes(b"x")
        self.assertEqual(site_check.compare(self.site, json.loads((self.r / "base.json").read_text())), ["changed: firmware/orangecat-0.6.2.pak"])


class StandardModules(unittest.TestCase):
    """(Round 34) Standard 0.17.0's page did not offer its own build's MACRO models module. The published site (Standard with SHAPES and the Prophet, and a Nightly) gains
    the models module and its master package of the build that made Standard: the given firmware, pack and modules must be Standard's byte for byte, nothing of Standard
    or of the Nightly changes, and site_check --compare-added takes exactly that addition and refuses anything else"""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        r = cls.r = Path(cls._tmp.name)
        cls.art = art = r / "art"                       # the packages artifact of the main run that built Standard
        art.mkdir()
        cls.fw = fake.package(art / "orangecat-0.6.2-abc1234.fwsc", "FM-1_900")
        cls.pak = fake.pak(art / "orangecat-0.6.2-abc1234.pak")
        cls.sh = fake.ocm(art / "orangecat-shapes-0.6.2-abc1234.ocm")
        cls.pr = fake.ocm(art / "orangecat-prophet-0.6.2-abc1234.ocm", engine=19)
        cls.mdl = fake.fx_ocm(art / "orangecat-plaits-0.6.2-abc1234.ocm", engine_word=8 | 4 << 8, name=b"MODELS")
        cls.dub = fake.fx_ocm(art / "orangecat-dub-0.6.2-abc1234.ocm")
        cls.ocp = fake.ocp(art / "orangecat-plaits-0.6.2-abc1234.ocp")
        cls.mf = fake.manifest(art / "orangecat-0.6.2-abc1234.manifest.json")
        cls.live = r / "live"                           # the published site: Standard (no models), then a branch's Nightly beside it
        orangecat_site.main(cls.fw, "0.6.2", cls.live, cls.pak, [cls.sh, cls.pr], cls.mf)
        b = r / "branch"
        b.mkdir()
        orangecat_site.nightly(cls.live, fake.package(b / "orangecat-0.6.3-a6c6d6b.fwsc", "FM-1_900"), BRANCH, SHA, BUILT, FWV,
                               fake.pak(b / "orangecat-0.6.3-a6c6d6b.pak"), [fake.ocm(b / "orangecat-shapes-0.6.3-a6c6d6b.ocm"),
                               fake.fx_ocm(b / "orangecat-plaits-0.6.3-a6c6d6b.ocm", engine_word=8 | 4 << 8, name=b"MODELS")],
                               fake.manifest(b / "orangecat-0.6.3-a6c6d6b.manifest.json"), fake.ocp(b / "orangecat-plaits-0.6.3-a6c6d6b.ocp"))

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def setUp(self):
        self.site = self.r / "site"
        shutil.rmtree(self.site, ignore_errors=True)
        shutil.copytree(self.live, self.site)
        self.base = site_check.snapshot(self.site)

    def files(self):
        return {str(p.relative_to(self.site)): p.read_bytes() for p in sorted(self.site.rglob("*")) if p.is_file()}

    def add(self, **kw):
        a = dict(package=self.fw, pak=self.pak, manifest=self.mf, ocms=[self.sh, self.pr, self.mdl], ocp=self.ocp)
        a.update(kw)
        return orangecat_site.standard_modules(self.site, a["package"], a["pak"], a["manifest"], a["ocms"], a["ocp"])

    def meta(self):
        return json.loads(re.search(r"^const meta = (\{.*\});$", (self.site / "webapp/installer/index.html").read_text(), re.M)[1])

    def test_standard_gains_the_models_and_nothing_else_changes(self):
        before, page = self.files(), self.meta()
        self.assertEqual(self.add(), ["plaits"])
        after = self.files()
        new = sorted(set(after) - set(before))
        self.assertEqual(new, ["firmware/orangecat-0.6.2.plaits.set.json", "firmware/orangecat-plaits-0.6.2.ocm", "firmware/orangecat-plaits-0.6.2.ocp"])
        self.assertEqual(sorted(set(before) - set(after)), [], "nothing gone")
        changed = sorted(k for k in before if before[k] != after[k])
        self.assertEqual(changed, ["firmware/release.json", "firmware/releases.json", "webapp/installer/index.html"], "Standard's files, the Nightly's, the editors and apps are byte for byte")
        self.assertEqual(after["firmware/orangecat-plaits-0.6.2.ocm"], self.mdl.read_bytes())
        self.assertEqual(after["firmware/orangecat-plaits-0.6.2.ocp"], self.ocp.read_bytes())
        old, rel = json.loads(before["firmware/release.json"]), json.loads(after["firmware/release.json"])
        self.assertEqual(rel["ocp"], "../../firmware/orangecat-plaits-0.6.2.ocp")
        self.assertEqual(rel["ocm"][0], {"url": "../../firmware/orangecat-plaits-0.6.2.ocm", "kind": 4, "module_id": 0x4D08, "sectors": 3, "name": "MACRO MODELS"})
        self.assertEqual({k: v for k, v in rel.items() if k != "ocp"} | {"ocm": rel["ocm"][1:]}, old)
        m = self.meta()
        self.assertEqual(m["nightly"], page["nightly"], "the page's Nightly entry is the one it was")
        self.assertEqual((m["ocp"], m["ocm"], m["releases"][0]["ocp"]), (rel["ocp"], rel["ocm"], rel["ocp"]), "the page's Standard entry has the models' master and module")
        bad, added = site_check.compare_added(self.site, self.base)
        self.assertEqual((bad, added), ([], ["orangecat-plaits-0.6.2.ocm", "orangecat-plaits-0.6.2.ocp"]))
        self.assertNotEqual(site_check.compare(self.site, self.base), [], "--compare (unchanged) still names the change")

    def refused(self, **kw):
        before = self.files()
        with self.assertRaises(SystemExit) as e:
            self.add(**kw)
        self.assertEqual(self.files(), before, "nothing written")
        return str(e.exception)

    def test_another_firmware_is_refused(self):
        other = fake.package(self.r / "orangecat-0.6.2-fff0000.fwsc", "FM-1_901")
        self.assertIn("not Standard's firmware", self.refused(package=other))

    def test_another_pack_is_refused(self):
        raw = bytearray(self.pak.read_bytes())
        raw[-1] ^= 1
        (self.r / "changed.pak").write_bytes(raw)
        self.assertIn("not Standard's pack", self.refused(pak=self.r / "changed.pak"))

    def test_a_dropped_or_changed_module_of_standard_is_refused(self):
        self.assertIn("prophet is not given", self.refused(ocms=[self.sh, self.mdl]))
        d = self.r / "chg"
        d.mkdir(exist_ok=True)
        chg = fake.ocm(d / "orangecat-shapes-0.6.2-abc1234.ocm", engine=15)
        self.assertIn("is not Standard's", self.refused(ocms=[chg, self.pr, self.mdl]))

    def test_a_set_that_does_not_belong_together_is_refused(self):
        d = self.r / "bad"
        d.mkdir(exist_ok=True)
        bad = fake.fx_ocm(d / "orangecat-plaits-0.6.2-abc1234.ocm", engine_word=8 | 4 << 8, iface=0x1234)
        self.refused(ocms=[self.sh, self.pr, bad])
        self.refused(ocp=fake.ocp(d / "orangecat-plaits-0.6.2-abc1234.ocp", phash=0x1111))
        self.assertIn("goes with its master", self.refused(ocp=None))
        self.assertIn("nothing to add", self.refused(ocms=[self.sh, self.pr], ocp=None))

    def test_dub_tape_is_taken_the_same_way(self):
        self.assertEqual(self.add(ocms=[self.sh, self.pr, self.dub], ocp=None), ["dub"])
        rel = json.loads((self.site / "firmware/release.json").read_text())
        self.assertEqual(rel["ocm"][0], {"url": "../../firmware/orangecat-dub-0.6.2.ocm", "kind": 1, "module_id": 1, "sectors": 3, "name": "DUB TAPE"})
        self.assertEqual(site_check.compare_added(self.site, self.base), ([], ["orangecat-dub-0.6.2.ocm"]))

    def test_compare_added_refuses_any_other_change(self):
        self.add()
        rj, rs = self.site / "firmware/release.json", self.site / "firmware/releases.json"
        good, good_rs = rj.read_text(), rs.read_text()
        for change in (lambda d: d.update(product="FM-1_901"), lambda d: d.update(pak="../../firmware/orangecat-0.6.2.pak?x"),
                       lambda d: d["ocm"].pop(1), lambda d: d["ocm"].reverse(), lambda d: d.update(extra=1)):
            for both in (False, True):                  # release.json alone, and release.json with the same entry in releases.json (each check on its own)
                d = json.loads(good)
                change(d)
                rj.write_text(json.dumps(d))
                if both:
                    rs.write_text(json.dumps([d] + json.loads(good_rs)[1:]))
                self.assertNotEqual(site_check.compare_added(self.site, self.base)[0], [], d)
                rs.write_text(good_rs)
        rj.write_text(good)
        self.assertEqual(site_check.compare_added(self.site, self.base)[0], [])
        d = json.loads(good_rs)
        d[0]["ocm"] = d[0]["ocm"][:1]
        rs.write_text(json.dumps(d))
        self.assertNotEqual(site_check.compare_added(self.site, self.base)[0], [], "releases.json's Standard entry lost a module")
        d = json.loads(good_rs) + [{"version": "0.5.0", "product": "FM-1_900", "pkg": {"dual": "../../firmware/melodee-0.5.0.fwsc"}}]
        rs.write_text(json.dumps(d))
        self.assertNotEqual(site_check.compare_added(self.site, self.base)[0], [], "releases.json gained another release")
        rs.write_text(good_rs)
        for rel in ("firmware/orangecat-shapes-0.6.2.ocm", "firmware/orangecat-0.6.2.pak", "firmware/melodee-0.6.2.fwsc", "firmware/orangecat-0.6.2.shapes.set.json",
                    "webapp/editor/index.html", "webapp/app/app.js"):
            f = self.site / rel
            data = f.read_bytes()
            f.write_bytes(b'{"x": 1}' if f.suffix == ".json" else data + b" ")     # (a .json file is hashed by its content)
            self.assertIn(f"changed: {rel}", site_check.compare_added(self.site, self.base)[0])
            f.unlink()
            self.assertIn(f"gone: {rel}", site_check.compare_added(self.site, self.base)[0])
            f.write_bytes(data)
        (self.site / "firmware/orangecat-0.6.2.stray.set.json").write_text("{}")
        self.assertNotEqual(site_check.compare_added(self.site, self.base)[0], [], "a new Standard file that no added module names")
        (self.site / "firmware/orangecat-0.6.2.stray.set.json").unlink()
        self.assertEqual(site_check.compare_added(self.site, self.base)[0], [])

    def test_the_command_line(self):
        a = [sys.executable, str(ROOT / "tools/orangecat_site.py"), "standard-modules", str(self.site), "--package", str(self.fw), "--pak", str(self.pak),
             "--manifest", str(self.mf), "--ocm", str(self.sh), "--ocm", str(self.pr), "--ocm", str(self.mdl), "--ocp", str(self.ocp)]
        r = subprocess.run(a, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        snap = self.r / "snap.json"
        snap.write_text(json.dumps(self.base))
        r = subprocess.run([sys.executable, str(ROOT / "web/site_check.py"), str(self.site), "--compare-added", str(snap)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("orangecat-plaits-0.6.2.ocm, orangecat-plaits-0.6.2.ocp", r.stdout)
        r = subprocess.run([sys.executable, str(ROOT / "web/site_check.py"), str(self.site), "--compare", str(snap)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, "--compare is as it was")


if __name__ == "__main__":
    unittest.main()
