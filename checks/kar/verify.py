"""Verify the signed Maven file repository before compiling the isolated consumer."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

GROUP = "pl.mareklangiewicz"
KMP = {"uwidgets", "uwidgets-demo"}
EXPECTED = {name + suffix for name in KMP for suffix in ("", "-jvm", "-android")}
EXTERNAL = {name + suffix: version for name, version in (("uspek", "0.0.46"), ("kground", "0.1.39"))
            for suffix in ("", "-jvm")}
CHECKSUMS = {".md5", ".sha1", ".sha256", ".sha512"}


def check_dependency(source, group, name, requested, version):
    if group == GROUP and (not requested or requested != (version if name in EXPECTED else EXTERNAL.get(name))):
        raise ValueError(f"{source}: unexpected internal dependency {name}:{requested}")
    if group == "org.jetbrains.kotlin" and not re.fullmatch(r"\d+\.\d+\.\d+", requested or ""):
        raise ValueError(f"{source}: expected stable Kotlin, found {name}:{requested}")


def check_module(base, name, version):
    stem = f"{name}-{version}"
    pom = base / f"{stem}.pom"
    for dep in ET.parse(pom).iterfind(".//{*}dependency"):
        check_dependency(pom, dep.findtext("{*}groupId"), dep.findtext("{*}artifactId"),
                         dep.findtext("{*}version"), version)

    metadata = base / f"{stem}.module"
    variants = {v["name"]: v for v in json.loads(metadata.read_text())["variants"]}
    for variant in variants.values():
        for dep in variant.get("dependencies", []):
            check_dependency(metadata, dep["group"], dep["module"],
                             dep.get("version", {}).get("requires"), version)
        for file in variant.get("files", []):
            path = base / file["url"]
            if path.parent != base or sha256(path.read_bytes()).hexdigest() != file["sha256"]:
                raise ValueError(f"{metadata}: invalid file or checksum for {path}")
        if "available-at" in variant:
            link = variant["available-at"]
            check_dependency(metadata, link["group"], link["module"], link["version"], version)
            module = link["module"]
            target = base.parents[1] / module / version / f"{module}-{version}.module"
            if (link["group"] != GROUP or name not in KMP or module not in {f"{name}-jvm", f"{name}-android"}
                    or (base / link["url"]).resolve() != target.resolve() or not target.is_file()):
                raise ValueError(f"{metadata}: bad target link {link}")

    binary = ".kar.xz" if name in KMP else ".aar" if name.endswith("-android") else ".jar"
    for suffix in ("-sources.jar", binary):
        if not (base / f"{stem}{suffix}").is_file():
            raise ValueError(f"Missing {base / (stem + suffix)}")
    if name in KMP:
        for target in ("jvm", "android"):
            link = variants[f"{target}ApiElements-published"].get("available-at", {})
            if link.get("module") != f"{name}-{target}":
                raise ValueError(f"{metadata}: missing {target} redirect")
        files = variants["jsApiElements-published"]["files"]
        if [f["url"] for f in files] != [f"{stem}.kar.xz"]:
            raise ValueError(f"{metadata}: bad JS archive {files}")


def verify(repo, version):
    root = repo / GROUP.replace(".", "/")
    expected = {root / name / version for name in EXPECTED}
    actual = {p.parent for p in repo.rglob("*") if p.is_file()
              and not p.name.startswith("maven-metadata.xml")}
    if actual != expected:
        raise ValueError(f"Missing {expected - actual}, unexpected {actual - expected}")

    bundle = repo.parent / "signed-publications.zip"
    count = size = 0
    with ZipFile(bundle, "w", ZIP_DEFLATED) as output:
        for base in sorted(expected):
            check_module(base, base.parent.name, version)
            files = {p for p in base.iterdir() if p.suffix not in CHECKSUMS}
            payload = {p for p in files if p.suffix != ".asc"}
            if files - payload != {Path(f"{p}.asc") for p in payload}:
                raise ValueError(f"{base}: missing or orphaned signatures")
            for path in sorted(payload):
                subprocess.run(["gpg", "--batch", "--quiet", "--verify", f"{path}.asc", path], check=True)
            for path in sorted(files):
                output.write(path, path.relative_to(repo))
                size += path.stat().st_size
            count += len(files)
            print(f"{base.parent.name}: {len(payload)} signed files")
    print(f"{len(expected)} coordinates, {count} files including signatures, "
          f"{size} bytes, {bundle.stat().st_size} bytes zipped (excluding checksums)")


if __name__ == "__main__":
    verify(Path(sys.argv[1]), sys.argv[2])
