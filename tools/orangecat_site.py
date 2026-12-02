#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Orange Cat: the GitHub Pages site of a build.
"""Make Orange Cat's GitHub Pages site from one built package:

  index.html                  redirect to the installer
  webapp/installer/index.html Melodee's web installer (web/index_pkg.html, made by web/make_site.py), offering this
                              build as its one release
  webapp/editor/index.html    the web editor (web/editor.html, its font and backup module)
  webapp/app/                 (0.14.2) the web app (web/app: index.html, app.css, app.js, lib/*.js, with web/fm1backup.js and
                              web/fm1oc.js beside it and files.json, the list web/mirror_site.py copies); see web/app/README.md
  firmware/                   the package and the licence files (web/make_site.py)

  tools/orangecat_site.py PACKAGE VERSION OUT_DIR [--pak FILE --manifest FILE [--ocm FILE ...]]

  (0.11.2) With --pak the installer page installs the whole set: the firmware, then the pack, then the modules. The files are served as
  firmware/melodee-VERSION.fwsc, firmware/orangecat-VERSION.pak and firmware/orangecat-NAME-VERSION.ocm. The manifest (tools/oc_manifest.py) says what the
  firmware was built with; the pack's hash and the modules' interface identifier and pack hash are checked against it before anything is written.

The Pages job of .github/workflows/build.yml runs this after each build of main. The manual is not published: its
screenshots need tools/manual_shots.py, and the manual still describes Melodee.

  tools/orangecat_site.py nightly SITE_DIR --package FILE --branch NAME --commit SHA --built-at ISO --fw-version STR [--pak FILE --manifest FILE [--ocm FILE ...]]

  (0.13.6) The second form adds a branch build to an existing copy of the published site (web/mirror_site.py) as its Nightly channel, and nothing else:
  Standard's release entry, packages, pack, modules, editor and manual stay as they are in SITE_DIR, and the installer page is made again with the
  Nightly entry (branch, commit, firmware version string, build date). The pack and modules are served as firmware/orangecat-nightly.pak and
  firmware/orangecat-NAME-nightly.ocm, the firmware as firmware/melodee-nightly.fwsc, the sets for the card as firmware/orangecat-nightly.*.set.json.

  tools/orangecat_site.py standard-modules SITE_DIR --package FILE --pak FILE --manifest FILE --ocm FILE ... [--ocp FILE]

  (Round 34) The third form adds modules to the Standard channel of a copy of the published site (web/mirror_site.py, with the Nightly), from the build that
  made that Standard (its packages artifact): the installer page is made again with Standard's kept release entry plus the given modules (and the models'
  master package), the Nightly carried forward unchanged. Before anything is written it refuses unless the given firmware is byte for byte Standard's,
  the given pack is Standard's, every module Standard offers is given and is byte for byte the site's (its entry unchanged), and the set belongs together
  (make_site.py check_set, ocp_check). Only additions: nothing of Standard is changed or dropped. The editor, the app and the manual are not written.
  It is the fix for a shipped Standard whose page did not offer a module of its own build (0.17.0: the MACRO models module, which an owner who removed
  it could not install again from the page).

Revisions:
# (Orange Cat 0.11.2) the installer page installs firmware, pack and module in one go
  0.13.6: "nightly": a branch build as the Nightly channel of the published site (workflow input publish_nightly).
  0.1.0: first version. Uses web/make_site.py in installer-only mode, then adds the editor and the redirect itself.
  0.11.2: --pak, --ocm and --manifest: the pack and the modules of the build beside the firmware; the installer page offers them.
  0.14.2: the web app (web/app) at webapp/app/ beside the installer and the editor; a Nightly publish puts the branch's app at
          webapp/nightly-app/ (Standard's app is left as it is, as the editor is).
  0.16.1: the pages' Controls link follows the published layout (link_controls): ../app/controls.html was a 404 after a Nightly publish.
  Round 34: "standard-modules": modules of Standard's own build added to the published Standard (workflow input standard_modules_run), nothing else changed.
"""
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
WEB = HERE.parent / "web"
sys.path.insert(0, str(WEB))
import make_site  # noqa: E402  (web/make_site.py)


APP = WEB / "app"
APP_SHARED = ("fm1backup.js", "fm1oc.js")       # web/'s modules the app imports (#fm1backup, #fm1oc): served beside its page


def app_files():
    """(0.14.2) the web app's published files, relative to web/app (the page, its style and script, lib/*.js); not tools/ or test/"""
    return ["index.html", "app.css", "app.js", "controls.html"] + sorted("lib/" + p.name for p in (APP / "lib").glob("*.js"))


def copy_app(dest):
    """(0.14.2) the web app into dest: its files, web/fm1backup.js and web/fm1oc.js beside the page (the import map pointed at them), and
    files.json, the list of what is there (web/mirror_site.py copies the published app by it)"""
    import json
    dest = Path(dest)
    for rel in app_files():
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(APP / rel, dest / rel)
    for f in APP_SHARED:
        shutil.copy(WEB / f, dest / f)
    page = (dest / "index.html").read_text(encoding="utf-8")
    old = '{"imports": {"#fm1backup": "../fm1backup.js", "#fm1oc": "../fm1oc.js"}}'
    if old not in page:
        raise SystemExit("web/app/index.html: the import map is not the one the site build rewrites")
    (dest / "index.html").write_text(page.replace(old, '{"imports": {"#fm1backup": "./fm1backup.js", "#fm1oc": "./fm1oc.js"}}'), encoding="utf-8")
    files = app_files() + list(APP_SHARED)
    (dest / "files.json").write_text(json.dumps(files, indent=1) + "\n", encoding="utf-8")
    return files


CTL = re.compile(r"<!--ctl-->.*?<!--/ctl-->", re.S)


def link_controls(site, pages):
    """(0.16.1) the pages' "Controls" link (between <!--ctl--> and <!--/ctl--> in web/index_pkg.html and web/editor.html) follows the published layout: the guide is
    webapp/app/controls.html (Standard) and webapp/nightly-app/controls.html (Nightly), each only once that channel's app has been published with it. Both there: both
    links; one: that one, named plain; none: no link (it was a 404 on a Nightly publish: the page pointed at Standard's guide, which Standard does not have yet).
    pages: the pages (relative to the site) to rewrite; run after the app(s) are in the site; safe to run again"""
    site = Path(site)
    std = (site / "webapp/app/controls.html").is_file()
    nig = (site / "webapp/nightly-app/controls.html").is_file()
    if std and nig:
        links = '<a href="../app/controls.html">Controls</a>\n      <a href="../nightly-app/controls.html">Controls (Nightly)</a>'
    elif std:
        links = '<a href="../app/controls.html">Controls</a>'
    elif nig:
        links = '<a href="../nightly-app/controls.html">Controls</a>'
    else:
        links = ""
    for rel in pages:
        f = site / rel
        if not f.is_file():
            continue
        text = f.read_text(encoding="utf-8")
        new, n = CTL.subn(lambda m: "<!--ctl-->" + links + "<!--/ctl-->", text)
        if n != 1:
            raise SystemExit(f"{rel}: the Controls link marker (<!--ctl-->) must occur once, found {n}")
        f.write_text(new, encoding="utf-8")


def main(pkg, version, out, pak=None, ocms=(), manifest=None, ocp=None):
    out = Path(out)
    make_site.main(pkg, version, out, installer_only=True, pak=pak, ocms=ocms, manifest=manifest, ocp=ocp)   # installer, package, set, licences (checks them)
    ed = out / "webapp" / "editor"
    ed.mkdir(parents=True, exist_ok=True)
    shutil.copy(WEB / "editor.html", ed / "index.html")
    for f in ("fukiai.ttf", "FUKIAI-LICENSE.txt", "fm1backup.js"):
        if (WEB / f).exists():
            shutil.copy(WEB / f, ed / f)
    copy_app(out / "webapp" / "app")                     # (0.14.2) the web app beside them
    link_controls(out, ("webapp/installer/index.html", "webapp/editor/index.html"))   # (0.16.1) only the guides that are there. The Nightly's editor is not
                                                                                      # touched (round 24 review): on main it is the mirrored live page, which may be
                                                                                      # older than the marker (the publish stopped) and must not change (the workflow
                                                                                      # compares webapp/nightly-* before and after a Standard publish)
    (out / "index.html").write_text(
        '<!doctype html><meta charset="utf-8"><title>Orange Cat</title>'
        '<meta http-equiv="refresh" content="0; url=webapp/installer/">'
        '<a href="webapp/installer/">Orange Cat installer</a> · <a href="webapp/app/">Orange Cat app</a> · <a href="webapp/editor/">Orange Cat editor</a>\n',
        encoding="utf-8")
    print(f"site: {out}: installer, app, editor, {version}")


def nightly(out, package, branch, commit, built_at, fw_version, pak=None, ocms=(), manifest=None, ocp=None):
    """(0.13.6) publish_nightly.publish on a mirror of the stable site: the editor and the manual are not written (installer_only)"""
    import publish_nightly
    publish_nightly.publish(Path(out), package, fw_version, commit, built_at, pak=pak, ocms=ocms, manifest=manifest, branch=branch, ocp=ocp)
    copy_app(Path(out) / "webapp" / "nightly-app")       # (0.14.2) the branch's app beside Standard's (webapp/app/ is mirrored, not rebuilt)
    link_controls(out, ("webapp/installer/index.html", "webapp/nightly-editor/index.html"))   # (0.16.1) Standard's editor is not touched
    print(f"site: {out}: Nightly {branch} {commit[:7]} {fw_version}")


MOD_NAME = re.compile(r"orangecat-([a-z0-9]+)-.*\.ocm")


def _nightly_state(site):
    """the Nightly's files (nightly.json, every file it names, its set manifests, webapp/nightly-*, the manual's nightly/) by their bytes"""
    site = Path(site)
    out = {}
    for p in sorted(site.rglob("*")):
        rel = str(p.relative_to(site))
        if p.is_file() and ("nightly" in p.name or rel.startswith(("webapp/nightly-", "webapp/manual/nightly/"))):
            out[rel] = p.read_bytes()
    return out


def _page_meta(site):
    page = Path(site) / "webapp/installer/index.html"
    m = re.search(r"^const meta = (\{.*\});$", page.read_text(encoding="utf-8"), re.M) if page.is_file() else None
    return json.loads(m[1]) if m else None


def standard_modules(out, package, pak, manifest, ocms, ocp=None):
    """(Round 34) add modules of Standard's own build to the published Standard of a mirrored site (Standard + Nightly); see the module's doc. Every check runs
    before the first write; returns the names of the added modules"""
    out = Path(out)
    fw = out / "firmware"

    def refuse(msg):
        raise SystemExit(f"standard-modules: {msg}; nothing was written")

    if not (fw / "release.json").is_file():
        refuse(f"{out} has no firmware/release.json (not a mirror of the published site)")
    rel = json.loads((fw / "release.json").read_text())
    version = rel["version"]
    v = re.sub(r"[^A-Za-z0-9.-]", "-", version)
    std_fw = fw / Path(rel["pkg"]["dual"]).name
    if not std_fw.is_file() or std_fw.read_bytes() != Path(package).read_bytes():
        refuse(f"{package} is not Standard's firmware ({std_fw.name}): the modules must come from the build that made Standard")
    if not rel.get("pak") or not (fw / Path(rel["pak"]).name).is_file():
        refuse("Standard offers no pack")
    if (fw / Path(rel["pak"]).name).read_bytes() != Path(pak).read_bytes():
        refuse(f"{pak} is not Standard's pack ({Path(rel['pak']).name})")
    given = {}
    for o in map(Path, ocms):
        m = MOD_NAME.fullmatch(o.name)
        if not m:
            refuse(f"{o}: a module package is named orangecat-NAME-VERSION[-COMMIT].ocm")
        if m[1] in given:
            refuse(f"two modules named {m[1]}")
        given[m[1]] = o
    have = {}
    for e in rel.get("ocm", []):
        m = MOD_NAME.fullmatch(Path(make_site.ocm_url(e)).name)
        if not m:
            refuse(f"Standard's module {make_site.ocm_url(e)} is not named orangecat-NAME-VERSION.ocm")
        have[m[1]] = fw / Path(make_site.ocm_url(e)).name
    for name, path in have.items():
        if name not in given:
            refuse(f"Standard's module {name} is not given (only additions: every module Standard offers is given again)")
        if not path.is_file() or path.read_bytes() != given[name].read_bytes():
            refuse(f"{given[name]} is not Standard's {path.name}")
    added = sorted(set(given) - set(have))
    if rel.get("ocp"):
        site_ocp = fw / Path(rel["ocp"]).name
        if not ocp or not site_ocp.is_file() or site_ocp.read_bytes() != Path(ocp).read_bytes():
            refuse(f"Standard offers the models' master {site_ocp.name}: give it again, byte for byte")
    models = [n for n in given if (make_site.fx_info(given[n]) or (0,))[0] == 4]
    if ocp and not models:
        refuse("a master package (--ocp) goes with the models module (orangecat-plaits-*.ocm)")
    if any(n in added for n in models) and not ocp:
        refuse("the models module goes with its master package (--ocp): the page packs the pick from it")
    if not added and (not ocp or rel.get("ocp")):
        refuse("nothing to add: every module given is offered already")
    make_site.check_set(pak, list(given.values()), manifest)            # (raises: the pack, the modules and the firmware's manifest belong together)
    if ocp:
        make_site.ocp_check(ocp, manifest)
    # the entries make_site.main will write, in its order: Standard's own must come out as they are published
    entries = [(n, make_site.ocm_entry(p, f"../../firmware/orangecat-{n}-{v}.ocm")) for n, p in
               ((MOD_NAME.fullmatch(p.name)[1], p) for p in sorted(map(Path, ocms)))]
    if [e for n, e in entries if n in have] != list(rel.get("ocm", [])):
        refuse("Standard's module entries would not be written as published (an entry or their order differs): " + json.dumps([e for n, e in entries if n in have]))
    info = json.loads(Path(manifest).read_text())
    for choice in ["pack"] + list(have):                                # Standard's set manifests are written again: they must say what they say now
        sf = fw / f"orangecat-{v}.{choice}.set.json"
        files = {"pak": f"orangecat-{v}.pak", "fwsc": std_fw.name, **({"ocm": [f"orangecat-{choice}-{v}.ocm"]} if choice != "pack" else {})}
        if sf.is_file() and json.loads(sf.read_text()) != {**info, "files": files}:
            refuse(f"{sf.name} would change (the manifest is not the one Standard's sets were made with)")
    night, night_page = _nightly_state(out), (_page_meta(out) or {}).get("nightly")
    make_site.main(std_fw, version, out, installer_only=True, keep_release=True, pak=pak, ocms=list(given.values()), manifest=manifest, ocp=ocp)
    link_controls(out, ("webapp/installer/index.html",))                # (the installer only: the editors and the apps are the published ones)
    if _nightly_state(out) != night:
        raise SystemExit("standard-modules: the Nightly's files changed (do not deploy this site)")
    if night_page is not None and _page_meta(out).get("nightly") != night_page:
        raise SystemExit("standard-modules: the page's Nightly entry changed (do not deploy this site)")
    print(f"site: {out}: Standard {version} gains " + ", ".join(added + (["the models' master package"] if ocp and not rel.get("ocp") else [])))
    return added


if __name__ == "__main__":
    import argparse
    if sys.argv[1:2] == ["standard-modules"]:
        ap = argparse.ArgumentParser(prog="orangecat_site.py standard-modules")
        ap.add_argument("out"); ap.add_argument("--package", required=True); ap.add_argument("--pak", required=True); ap.add_argument("--manifest", required=True)
        ap.add_argument("--ocm", action="append", default=[]); ap.add_argument("--ocp")
        a = ap.parse_args(sys.argv[2:])
        standard_modules(a.out, a.package, a.pak, a.manifest, a.ocm, a.ocp)
        sys.exit(0)
    if sys.argv[1:2] == ["nightly"]:
        ap = argparse.ArgumentParser(prog="orangecat_site.py nightly")
        ap.add_argument("out"); ap.add_argument("--package", required=True); ap.add_argument("--branch", required=True)
        ap.add_argument("--commit", required=True); ap.add_argument("--built-at", required=True); ap.add_argument("--fw-version", required=True)
        ap.add_argument("--pak"); ap.add_argument("--manifest"); ap.add_argument("--ocm", action="append", default=[]); ap.add_argument("--ocp")
        a = ap.parse_args(sys.argv[2:])
        nightly(a.out, a.package, a.branch, a.commit, a.built_at, a.fw_version, a.pak, a.ocm, a.manifest, a.ocp)
        sys.exit(0)
    ap = argparse.ArgumentParser(usage=__doc__)
    ap.add_argument("package"); ap.add_argument("version"); ap.add_argument("out")
    ap.add_argument("--pak"); ap.add_argument("--manifest"); ap.add_argument("--ocm", action="append", default=[]); ap.add_argument("--ocp")
    a = ap.parse_args()
    main(a.package, a.version, a.out, a.pak, a.ocm, a.manifest, a.ocp)
