#!/usr/bin/env python3
"""Consistency tests of the OMNeT++ IDE project metadata (.project, .oppbuildspec, .nedexclusions, .nedfolders,
.cproject) for nascTime 2.0 on INET 4.7.0 and Simu5G 1.8.1. No simulator, no build.

    python3 -B test_project_metadata.py

Checks that the IDE project references INET and Simu5G by the names those projects declare in their own .project
files (inet, simu5G) and not by an obsolete or version-suffixed name, that the IDE build excludes the legacy v1 nodes
as the command-line build does, that the IDE NED path excludes the legacy NED packages that bin/nasctime excludes,
that every NED folder exists, and that .cproject refreshes this project rather than another one. Each check also runs
on a deliberately broken copy (negative control), which must fail.
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
EXPECTED_REFERENCES = {"inet", "simu5G"}            # the <name> in INET 4.7.0's and Simu5G 1.8.1's .project
LEGACY_EXCLUDE = "-Xnasctime/nodes"
RESULTS = []


def read(name):
    """the file's text; a missing file reads as empty, so the checks that need it fail instead of crashing"""
    try:
        return open(os.path.join(ROOT, name)).read()
    except OSError:
        return ""


def check(name, ok, detail=""):
    RESULTS.append(ok)
    print(f"{'PASS' if ok else 'FAIL'} | {name}" + ("" if ok or not detail else f" | {detail}"))


# ----------------------------------------------------------------------------------------------- the checks -----
def project_problems(text):
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        return [f".project is not valid XML: {e}"]
    name = root.findtext("name")
    refs = [p.text for p in root.findall("./projects/project")]
    out = []
    if name != "nascTime":
        out.append(f"project name {name!r}")
    if set(refs) != EXPECTED_REFERENCES or len(refs) != len(EXPECTED_REFERENCES):
        out.append(f"references {refs} (expected {sorted(EXPECTED_REFERENCES)})")
    out += [f"version-suffixed reference {r!r}" for r in refs if re.search(r"[-_.]?\d+(\.\d+)+$", r or "")]
    return out


def oppbuildspec_problems(text):
    opts = re.findall(r'makemake-options="([^"]*)"\s+path="src"', text)
    if len(opts) != 1:
        return [f"{len(opts)} makemake entries for src"]
    return [] if LEGACY_EXCLUDE in opts[0].split() else [f"{LEGACY_EXCLUDE} missing from the src makemake options"]


def launcher_exclusions(text):
    m = re.search(r'NASCTIME_NED_EXCLUDE-"([^"]*)"', text)
    return set(m.group(1).split(";")) if m else set()


def nedexclusions_problems(text, launcher):
    listed = {l.strip() for l in text.splitlines() if l.strip()}
    out = []
    if not launcher:
        out.append("the launcher's default exclusion list was not found")
    if listed != launcher:
        out.append(f".nedexclusions {sorted(listed)} differs from bin/nasctime {sorted(launcher)}")
    return out


def nedfolders_problems(text):
    return [f"NED folder {d!r} does not exist" for d in text.split() if not os.path.isdir(os.path.join(ROOT, d))]


def cproject_problems(text, project):
    paths = re.findall(r'<resource resourceType="PROJECT" workspacePath="([^"]*)"/>', text)
    return [f"refresh scope {p!r} is not /{project}" for p in paths if p != "/" + project]


# --------------------------------------------------------------------------------------------------- run -----
def main():
    project, spec = read(".project"), read(".oppbuildspec")
    nedex, nedf, cproj = read(".nedexclusions"), read(".nedfolders"), read(".cproject")
    launcher = launcher_exclusions(read("bin/nasctime"))

    p = project_problems(project)
    check(".project: name nascTime; references exactly inet and simu5G, no versioned project names", not p, "; ".join(p))
    p = oppbuildspec_problems(spec)
    check(".oppbuildspec: the IDE build of src excludes the legacy v1 nodes (-Xnasctime/nodes)", not p, "; ".join(p))
    p = nedexclusions_problems(nedex, launcher)
    check(".nedexclusions: the same legacy NED packages as bin/nasctime", not p, "; ".join(p))
    p = nedfolders_problems(nedf)
    check(".nedfolders: every NED folder exists", not p, "; ".join(p))
    p = cproject_problems(cproj, "nascTime")
    check(".cproject: the refresh scope is this project", not p, "; ".join(p))

    # negative controls: each check must reject a broken copy
    bad = {
        "obsolete references inet-4.6.0 / simu5g-1.5.0":
            project_problems(project.replace("<project>inet</project>", "<project>inet-4.6.0</project>")
                             .replace("<project>simu5G</project>", "<project>simu5g-1.5.0</project>")),
        "version-suffixed reference inet-4.7.0": project_problems(project.replace("<project>inet</project>",
                                                                                  "<project>inet-4.7.0</project>")),
        "missing Simu5G reference": project_problems(project.replace("<project>simu5G</project>", "")),
        "legacy exclusion removed from .oppbuildspec": oppbuildspec_problems(spec.replace(" " + LEGACY_EXCLUDE, "")),
        "a legacy package missing from .nedexclusions": nedexclusions_problems(nedex.replace("nasctime.tests", ""), launcher),
        "a missing NED folder": nedfolders_problems(nedf + "\nno-such-folder\n"),
        "refresh scope of another project (/simu5G)": cproject_problems(
            cproj.replace('workspacePath="/nascTime"', 'workspacePath="/simu5G"'), "nascTime"),
    }
    for what, problems in bad.items():
        check(f"negative control: {what} is detected", bool(problems), "not detected")

    n = sum(RESULTS)
    print(f"project metadata tests: {n} / {len(RESULTS)} PASS, {len(RESULTS) - n} FAIL")
    return 0 if n == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
