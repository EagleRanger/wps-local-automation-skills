"""Read-only RA-v4 receipt checks; never certify visual quality or grant authority."""
from __future__ import annotations

import argparse
import hashlib
import json
import posixpath
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

POLICY = "RA-20260905-v4"
BATCH_CHECKS = {"source_scope", "editability", "geometry", "protected_content", "preview_fidelity"}
DELIVERY_CHECKS = BATCH_CHECKS | {"content_inventory", "toc_pagination", "reference_fidelity", "cross_object_consistency", "reopen"}
OPTIONAL = {"toc_pagination", "reference_fidelity", "cross_object_consistency"}


class ReceiptError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise ReceiptError(message)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def file_ref(value, label, cache=None):
    require(isinstance(value, dict), f"{label}: missing file reference")
    raw, expected = value.get("path"), value.get("sha256")
    require(nonempty(raw), f"{label}: missing path")
    path = Path(raw)
    require(path.is_absolute() and not raw.startswith(("\\\\", "//")), f"{label}: absolute local path required")
    require(isinstance(expected, str) and re.fullmatch(r"[0-9a-fA-F]{64}", expected), f"{label}: invalid SHA256")
    require(path.is_file(), f"{label}: file missing")
    # A shared inspection file can serve many checks, but every pin must match.
    before = path.stat()
    if cache is None or raw not in cache:
        actual = digest(path)
        if cache is not None:
            cache[raw] = (before, actual)
    else:
        before, actual = cache[raw]
    after = path.stat()
    require((before.st_ino, before.st_size, before.st_mtime_ns) ==
            (after.st_ino, after.st_size, after.st_mtime_ns), f"{label}: file changed during validation")
    require(actual == expected.lower(), f"{label}: stale file fingerprint")
    return actual


def slide_paths(package):
    """Physical pages in show order, not ZIP order, stale app metadata or orphans."""
    names = package.namelist()
    indexed = set(names)
    require(len(indexed) == len(names), "artifact: duplicate ZIP member")
    root = ET.fromstring(package.read("ppt/presentation.xml"))
    entries = root.findall("./{*}sldIdLst/{*}sldId")
    rels = ET.fromstring(package.read("ppt/_rels/presentation.xml.rels"))
    targets = {rel.get("Id"): rel for rel in rels}
    require(len(rels) == len(targets), "artifact: duplicate relationship")
    paths, seen, ids = [], set(), set()
    for number, entry in enumerate(entries, 1):
        label = f"artifact page {number}"
        rid = next((v for k, v in entry.items() if k.endswith("}id")), None)
        rel = targets.get(rid)
        require(rid and rel is not None and rel.get("Type", "").endswith("/slide")
                and rel.get("TargetMode", "Internal") == "Internal", f"{label}: invalid slide reference")
        path = posixpath.normpath(posixpath.join("ppt", rel.get("Target", ""))).lstrip("/")
        require(path in indexed and path.startswith("ppt/"), f"{label}: missing slide {path}")
        require(path not in seen and entry.get("id") and entry.get("id") not in ids,
                f"{label}: duplicate slide or id")
        seen.add(path)
        ids.add(entry.get("id"))
        paths.append(path)
    require(paths, "artifact: no slides")
    return paths


def read_json(path):
    def distinct(pairs):
        result = dict(pairs)
        require(len(pairs) == len(result), f"{path.name}: duplicate JSON key")
        return result
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=distinct)


def unique_list(value, label, integers=False, allow_empty=False):
    require(isinstance(value, list), f"{label}: list required")
    require(allow_empty or len(value) > 0, f"{label}: empty list")
    valid = all(type(v) is int and v > 0 for v in value) if integers else all(nonempty(v) for v in value)
    require(valid, f"{label}: invalid item")
    require(len(value) == len(set(value)), f"{label}: duplicate items")
    return set(value)


def check_count(path, pages, label):
    if path.suffix.lower() in {".pptx", ".pptm", ".ppsx", ".ppsm"}:
        try:
            with zipfile.ZipFile(path) as package:
                total = len(slide_paths(package))
        except (zipfile.BadZipFile, ET.ParseError, KeyError, RuntimeError) as exc:
            raise ReceiptError(f"{label}: unreadable slide inventory: {exc}") from exc
    elif path.suffix.lower() == ".pdf":
        try:
            try:
                from pypdf import PdfReader
            except ImportError:
                import fitz
                with fitz.open(path) as pdf:
                    total = len(pdf)
            else:
                with path.open("rb") as stream:
                    total = len(PdfReader(stream).pages)
        except Exception as exc:
            raise ReceiptError(f"{label}: cannot verify PDF page_count: {exc}") from exc
    else:
        return None
    require(total == pages, f"{label}: actual page_count={total}, declared={pages}")
    return total


def check_reuse(current, reviewed, cache):
    """Only carry forward exact whole-page exports under the same review conditions."""
    if "inherited_pages" not in current and "direct_pages" not in current:
        require("previous_review" not in current, "visual: reuse partition missing")
        return
    reused = unique_list(current.get("inherited_pages", []), "visual.inherited_pages",
                         integers=True, allow_empty=True)
    direct = unique_list(current.get("direct_pages"), "visual.direct_pages", integers=True, allow_empty=True)
    require(not direct & reused and direct | reused == reviewed, "visual: invalid reuse partition")
    if not reused:
        return
    previous = current.get("previous_review")
    file_ref(previous, "visual.previous_review", cache)
    prior = read_json(Path(previous["path"]))
    require(isinstance(prior, dict) and prior.get("normal_reading_size") is True,
            "visual: prior normal-size review missing")
    old_hash = file_ref(current.get("previous_artifact"), "visual.previous_artifact", cache)
    require(str(prior.get("input_sha256", "")).lower() == old_hash
            and old_hash != str(current.get("input_sha256", "")).lower(),
            "visual: wrong prior version")
    require(re.fullmatch(r"[0-9a-fA-F]{64}", str(current.get("conditions_sha256", "")))
            and current["conditions_sha256"] == prior.get("conditions_sha256"),
            "visual: reuse conditions changed")
    covered = unique_list(prior.get("pages"), "visual.previous_review.pages", integers=True)
    if "inherited_pages" in prior or "direct_pages" in prior:
        covered &= unique_list(prior.get("direct_pages"), "visual.previous_review.direct_pages",
                               integers=True, allow_empty=True)
    require(reused <= covered, "visual: prior reading does not cover inherited pages")
    for number in sorted(reused):
        label = f"visual: page {number}"
        hashes = []
        for data in (prior, current):
            page = data.get("full_pages", {}).get(str(number))
            hashes.append(file_ref(page, label, cache))
            require(page.get("input_sha256") == data.get("input_sha256")
                    and type(page.get("page")) is int and page["page"] == number
                    and page.get("full_resolution") is True, f"{label}: page export not bound")
        require(hashes[0] == hashes[1], f"{label}: whole page changed; review again")


def validate(receipt, stage):
    require(stage in {"batch", "delivery"}, "invalid stage")
    require(isinstance(receipt, dict), "receipt must be an object")
    require(receipt.get("policy_version") == POLICY, "policy_version: obsolete or missing")
    require(nonempty(receipt.get("method_id")), "method_id: required")
    require(receipt.get("open_findings") == [], "open_findings: missing or unresolved")
    cache, records = {}, {}
    artifact_hash = file_ref(receipt.get("artifact"), "artifact", cache)
    artifact = Path(receipt["artifact"]["path"])
    snapshot = receipt.get("snapshot")
    require(isinstance(snapshot, dict), "snapshot: missing")
    require(str(snapshot.get("input_sha256", "")).lower() == artifact_hash, "snapshot: not bound to current artifact")
    pages = snapshot.get("page_count")
    require(type(pages) is int and 0 < pages <= 100000, "snapshot: invalid page_count")
    require(nonempty(snapshot.get("renderer")), "snapshot: renderer required")
    total = check_count(artifact, pages, "artifact")
    all_pages = set(range(1, pages + 1))

    def evidence(ref, label, scope=None, mandatory=False):
        file_ref(ref, label, cache)
        path = Path(ref["path"])
        raw = ref["path"]
        if raw not in records:
            records[raw] = read_json(path) if path.suffix.lower() == ".json" else None
        record = records[raw]
        if path.suffix.lower() == ".json" and (mandatory or scope is not None):
            require(isinstance(record, dict), f"{label}: JSON object required")
        if not isinstance(record, dict):
            record = None
        for data in (ref, record or {}):
            if "input_sha256" in data:
                require(str(data["input_sha256"]).lower() == artifact_hash,
                        f"{label}: input_sha256 not bound to current artifact")
            if "page_count" in data:
                require(type(data["page_count"]) is int and data["page_count"] == pages,
                        f"{label}: page_count conflicts with snapshot")
            if "pages" in data and scope is not None:
                covered = unique_list(data["pages"], label + ".pages", integers=True)
                require(scope <= covered <= all_pages, f"{label}: inconsistent page coverage")
        if mandatory:
            binding = record if record is not None else ref
            require("input_sha256" in binding, f"{label}: missing input_sha256 binding")
            if scope and record is not None:
                require("pages" in record, f"{label}: page coverage missing")
        return record or {}

    evidence(snapshot, "snapshot", all_pages if stage == "delivery" else None)
    rendered_count = check_count(Path(snapshot["path"]), pages, "snapshot")
    needs_binding = total is not None or rendered_count is not None
    file_ref(receipt.get("sources"), "sources", cache)
    reviewer = receipt.get("reviewer")
    require(isinstance(reviewer, dict) and nonempty(reviewer.get("identity")), "reviewer: identity required")
    require(reviewer.get("mode") in {"self_review", "independent_review"}, "reviewer: invalid mode")

    checks = receipt.get("checks")
    require(isinstance(checks, dict), "checks: missing")
    for key in sorted(DELIVERY_CHECKS if stage == "delivery" else BATCH_CHECKS):
        item = checks.get(key)
        require(isinstance(item, dict), f"checks.{key}: missing")
        status = item.get("status")
        if status == "not_applicable":
            require(key in OPTIONAL and nonempty(item.get("reason")), f"checks.{key}: unsupported exemption")
        else:
            require(status == "pass", f"checks.{key}: not passed")
        evidence(item.get("evidence"), f"checks.{key}.evidence",
                 all_pages if stage == "delivery" and key == "geometry" else None,
                 needs_binding and key == "geometry")

    samples = receipt.get("samples")
    require(isinstance(samples, dict), "samples: missing")
    required = unique_list(samples.get("required_types"), "samples.required_types")
    passed = unique_list(samples.get("passed_types"), "samples.passed_types")
    require(required == passed, "samples: incomplete or inconsistent type coverage")
    evidence(samples.get("evidence"), "samples.evidence")

    if stage == "delivery":
        visual = receipt.get("visual")
        require(isinstance(visual, dict), "visual: missing")
        require(visual.get("normal_reading_size") is True, "visual: thumbnails cannot establish reading quality")
        reviewed = unique_list(visual.get("reviewed_pages"), "visual.reviewed_pages", integers=True)
        require(reviewed == all_pages, "visual: incomplete or out-of-range page coverage")
        visual_data = evidence(visual.get("evidence"), "visual.evidence", reviewed, needs_binding)
        require(visual_data.get("normal_reading_size", True) is True, "visual: thumbnail evidence")
        require(not ({"direct_pages", "inherited_pages"} & visual.keys()),
                "visual: record reuse inside the pinned evidence")
        check_reuse(visual_data, reviewed, cache)

        materials = receipt.get("materials")
        require(isinstance(materials, dict), "materials: missing")
        expected = unique_list(materials.get("expected_ids"), "materials.expected_ids")
        items = materials.get("items")
        require(isinstance(items, list) and all(isinstance(item, dict) for item in items), "materials.items: invalid")
        actual = unique_list([item.get("id") for item in items], "materials.items.ids")
        require(expected == actual, "materials: source inventory not fully reconciled")
        for item in items:
            label = f"materials.{item['id']}"
            require(item.get("source_checked") is True, f"{label}: source not checked")
            evidence(item.get("evidence"), f"{label}.evidence")
            state = item.get("disposition")
            if state == "user_removed":
                require(nonempty(item.get("removal_instruction")), f"{label}: deletion instruction missing")
                require(item.get("output_pages") == [], f"{label}: removed item has output pages")
            else:
                require(state == "retained", f"{label}: unresolved disposition")
                for field in ("first_checked", "last_checked", "next_boundary_checked"):
                    require(item.get(field) is True, f"{label}: {field} missing")
                output = unique_list(item.get("output_pages"), f"{label}.output_pages", integers=True)
                require(output <= all_pages, f"{label}: output page out of range")

    for name, (stat, _) in cache.items():
        end = Path(name).stat()
        require((stat.st_ino, stat.st_size, stat.st_mtime_ns) ==
                (end.st_ino, end.st_size, end.st_mtime_ns), "evidence or artifact changed; rerun validation")
    return {"status": "receipt_consistent", "stage": stage, "policy_version": POLICY,
            "artifact_sha256": artifact_hash, "page_count": pages,
            "limitation": "Checks recorded evidence consistency only; not visual truth, authority, or user acceptance."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--stage", choices=("batch", "delivery"), required=True)
    args = parser.parse_args()
    try:
        result = validate(read_json(args.receipt), args.stage)
    except (OSError, ValueError, TypeError, AttributeError, ImportError) as error:
        reason = str(error)
        action = ("Reconcile the indicated page/object with its baseline; correct only authorized changes."
                  if reason.startswith("atlas ") else
                  "Read the actual page order, reconcile all pages and rebuild the affected coverage."
                  if "page_count" in reason or "coverage" in reason else
                  "Recheck the named item on the current revision. Do not relabel an old result.")
        print(json.dumps({"status": "blocked", "reason": reason, "next": action}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
