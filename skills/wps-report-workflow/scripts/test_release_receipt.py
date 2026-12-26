"""Synthetic contract tests, not a real document or visual acceptance run."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from check_release_receipt import DELIVERY_CHECKS, POLICY, ReceiptError, digest, validate


class ReleaseReceiptTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="report-gate-test-")
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        refs = {}
        for name in ("artifact", "snapshot", "evidence"):
            path = root / f"{name}.txt"
            path.write_text(f"SYNTHETIC FIXTURE ONLY: {name}", encoding="utf8")
            refs[name] = {"path": str(path), "sha256": digest(path)}
        evidence = refs["evidence"]
        self.receipt = {
            "policy_version": POLICY, "method_id": "synthetic-test-only", "open_findings": [],
            "artifact": refs["artifact"], "sources": evidence,
            "snapshot": dict(refs["snapshot"], input_sha256=refs["artifact"]["sha256"], page_count=2, renderer="fixture"),
            "reviewer": {"identity": "test-not-human", "mode": "self_review"},
            "checks": {key: {"status": "pass", "evidence": evidence} for key in DELIVERY_CHECKS},
            "samples": {"required_types": ["long_title", "landscape"], "passed_types": ["long_title", "landscape"], "evidence": evidence},
            "visual": {"normal_reading_size": True, "reviewed_pages": [1, 2], "evidence": evidence},
            "materials": {"expected_ids": ["A"], "items": [
                {"id": "A", "disposition": "retained", "source_checked": True, "first_checked": True,
                 "last_checked": True, "next_boundary_checked": True, "output_pages": [1, 2], "evidence": evidence}]}}

    def reject(self, mutate, expected, stage="delivery"):
        value = copy.deepcopy(self.receipt)
        mutate(value)
        with self.assertRaisesRegex(ReceiptError, expected):
            validate(value, stage)

    def test_good_delivery_is_receipt_only(self):
        result = validate(self.receipt, "delivery")
        self.assertEqual(result["status"], "receipt_consistent")
        self.assertIn("not visual truth", result["limitation"])

    def test_batch_is_not_delivery(self):
        del self.receipt["materials"]
        del self.receipt["visual"]
        self.assertEqual(validate(self.receipt, "batch")["status"], "receipt_consistent")
        with self.assertRaisesRegex(ReceiptError, "visual: missing"):
            validate(self.receipt, "delivery")

    def test_old_policy(self):
        self.reject(lambda r: r.update(policy_version="RA-20260905-v3"), "policy_version")

    def test_stale_artifact(self):
        self.reject(lambda r: r["artifact"].update(sha256="0" * 64), "artifact: stale")

    def test_stale_snapshot(self):
        self.reject(lambda r: r["snapshot"].update(sha256="0" * 64), "snapshot: stale")

    def test_snapshot_bound_to_other_file(self):
        self.reject(lambda r: r["snapshot"].update(input_sha256="0" * 64), "not bound")

    def test_missing_source_evidence(self):
        self.reject(lambda r: r["sources"].update(path=str(Path(self.temp.name) / "absent")), "file missing")

    def test_missing_editability_check(self):
        self.reject(lambda r: r["checks"].pop("editability"), "editability: missing", "batch")

    def test_unpassed_sample_blocks_batch(self):
        self.reject(lambda r: r["samples"].update(passed_types=["long_title"]), "type coverage", "batch")

    def test_thumbnails_not_normal_reading(self):
        self.reject(lambda r: r["visual"].update(normal_reading_size=False), "thumbnails")

    def test_missing_visual_page(self):
        self.reject(lambda r: r["visual"].update(reviewed_pages=[1]), "page coverage")

    def test_duplicate_visual_page(self):
        self.reject(lambda r: r["visual"].update(reviewed_pages=[1, 1, 2]), "duplicate")

    def test_unreconciled_material(self):
        self.reject(lambda r: r["materials"].update(expected_ids=["A", "B"]), "not fully reconciled")

    def test_last_page_unchecked(self):
        self.reject(lambda r: r["materials"]["items"][0].update(last_checked=False), "last_checked")

    def test_next_boundary_unchecked(self):
        self.reject(lambda r: r["materials"]["items"][0].update(next_boundary_checked=False), "next_boundary_checked")

    def test_user_deletion_without_instruction(self):
        self.reject(lambda r: r["materials"]["items"][0].update(disposition="user_removed", output_pages=[]), "deletion instruction missing")

    def test_explicit_user_deletion_record(self):
        self.receipt["materials"]["items"][0].update(disposition="user_removed", output_pages=[], removal_instruction="synthetic instruction")
        self.assertEqual(validate(self.receipt, "delivery")["status"], "receipt_consistent")

    def test_open_findings(self):
        self.reject(lambda r: r.update(open_findings=["red_head_hidden"]), "unresolved")

    def test_unexplained_not_applicable(self):
        self.reject(lambda r: r["checks"]["toc_pagination"].update(status="not_applicable"), "unsupported exemption")

    def test_geometry_cannot_be_exempted(self):
        self.reject(lambda r: r["checks"]["geometry"].update(status="not_applicable", reason="want to pass"), "unsupported exemption")

    def run_cli(self, path):
        return subprocess.run([sys.executable, "-B", str(Path(__file__).with_name("check_release_receipt.py")),
                               str(path), "--stage", "delivery"], capture_output=True, text=True, encoding="utf8")

    def test_cli_valid_receipt(self):
        path = Path(self.temp.name) / "receipt.json"
        path.write_text(json.dumps(self.receipt), encoding="utf8")
        result = self.run_cli(path)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"], "receipt_consistent")

    def test_cli_missing_file(self):
        result = self.run_cli(Path(self.temp.name) / "absent.json")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["status"], "blocked")

    def test_cli_malformed_json(self):
        path = Path(self.temp.name) / "receipt.json"
        path.write_text("not json", encoding="utf8")
        result = self.run_cli(path)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["status"], "blocked")

    def test_cli_unchecked_last_page(self):
        self.receipt["materials"]["items"][0]["last_checked"] = False
        path = Path(self.temp.name) / "receipt.json"
        path.write_text(json.dumps(self.receipt), encoding="utf8")
        result = self.run_cli(path)
        self.assertEqual(result.returncode, 2)
        self.assertIn("last_checked", json.loads(result.stdout)["reason"])


class BoundEvidenceTests(unittest.TestCase):
    """Small OOXML fixtures, not software renders. No installed application needed."""
    setUp = ReleaseReceiptTests.setUp
    run_cli = ReleaseReceiptTests.run_cli

    def pin(self, name, data):
        p = Path(self.temp.name) / name
        p.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
        return {"path": str(p), "sha256": digest(p)}

    def deck(self, name, caption, target="slide2.xml"):
        p = Path(self.temp.name) / name
        with zipfile.ZipFile(p, "x") as z:
            z.writestr("ppt/presentation.xml",
                       '<presentation xmlns:r="urn:test"><sldIdLst><sldId id="256" r:id="r1"/>'
                       '<sldId id="257" r:id="r2"/></sldIdLst></presentation>')
            z.writestr("ppt/_rels/presentation.xml.rels",
                       '<Relationships><Relationship Type="test/slide" Id="r1" Target="slides/slide1.xml"/>'
                       f'<Relationship Type="test/slide" Id="r2" Target="slides/{target}"/></Relationships>')
            z.writestr("ppt/slides/slide1.xml", "<sld>first</sld>")
            z.writestr("ppt/slides/slide2.xml", f"<sld>{caption}</sld>")
            z.writestr("ppt/slides/slide99.xml", "<sld>orphan</sld>")
        return {"path": str(p), "sha256": digest(p)}

    def current(self, target="slide2.xml"):
        self.old = self.deck("previous.pptx", "old")
        new = self.deck("current.pptx", "revised", target)
        self.data = dict(input_sha256=new["sha256"], pages=[1, 2])
        self.prior = dict(self.data, input_sha256=self.old["sha256"])
        self.receipt.update(artifact=new, sources=self.old,
                            snapshot=dict(self.pin("snapshot.json", self.data), page_count=2,
                                          renderer="synthetic", input_sha256=new["sha256"]))
        ev = self.pin("shared.json", self.data)
        for check in self.receipt["checks"].values():
            check["evidence"] = ev
        self.receipt["visual"]["evidence"] = self.pin("visual.json", self.data)
        return self.receipt

    def cli(self, expected, reason=""):
        r = self.run_cli(Path(self.pin("receipt.json", self.receipt)["path"]))
        self.assertEqual(r.returncode, expected, r.stdout + r.stderr)
        self.assertIn(reason, json.loads(r.stdout).get("reason", ""))

    def test_current_and_orphan(self):
        self.current()
        self.cli(0)

    def test_stale_visual(self):
        r = self.current()
        r["visual"]["evidence"] = dict(self.pin("stale.json", self.prior), input_sha256=self.data["input_sha256"])
        self.cli(2, "visual.evidence: input_sha256")

    def test_stale_geometry_both_stages(self):
        r = self.current()
        r["checks"]["geometry"]["evidence"] = self.pin("stale.json", self.prior)
        with self.assertRaisesRegex(ReceiptError, "geometry.evidence: input_sha256"):
            validate(r, "batch")
        self.cli(2, "geometry.evidence: input_sha256")

    def test_all_records_undercount_including_snapshot_body(self):
        r = self.current()
        r["snapshot"]["page_count"] = 1
        r["visual"]["reviewed_pages"] = [1]
        r["materials"]["items"][0]["output_pages"] = [1]
        for v in (r["snapshot"], r["visual"]["evidence"], r["checks"]["geometry"]["evidence"]):
            v.update(self.pin(Path(v["path"]).name, dict(self.data, pages=[1])))
        self.cli(2, "actual page_count=2")

    def test_duplicate_physical_page(self):
        self.current("slide1.xml")
        self.cli(2, "duplicate slide")

    def test_broken_relation(self):
        self.current("missing.xml")
        self.cli(2, "missing slide")

    def test_incomplete_inner_pages(self):
        r = self.current()
        r["visual"]["evidence"] = self.pin("incomplete.json", dict(self.data, pages=[1]))
        self.cli(2, "visual.evidence: inconsistent page coverage")

    def test_old_snapshot_body(self):
        r = self.current()
        r["snapshot"].update(self.pin("stale.json", self.prior))
        self.cli(2, "snapshot: input_sha256")

    def test_shared_ref_conflicting_digest(self):
        r = self.current()
        r["checks"]["protected_content"]["evidence"] = dict(r["checks"]["geometry"]["evidence"], sha256="0"*64)
        self.cli(2, "protected_content.evidence: stale")

    def test_missing_geometry_binding(self):
        r = self.current()
        r["checks"]["geometry"]["evidence"] = self.pin("unbound.json", {"pages": [1, 2]})
        self.cli(2, "missing input_sha256")

    def reuse(self, number, conditions="a"*64, prior_pages=None, full=True):
        r = self.current()
        previous = {str(i): self.pin(f"old{i}.bin", data) for i, data in [(1,b"first"), (2,b"old")]}
        exports = {str(i): self.pin(f"new{i}.bin", data) for i, data in [(1,b"first"), (2,b"revised")]}
        for frames, version in [(previous,self.prior), (exports,self.data)]:
            for index, frame in frames.items():
                frame.update(page=int(index), input_sha256=version["input_sha256"], full_resolution=full)
        old = self.pin("old_review.json",dict(self.prior, full_pages=previous, normal_reading_size=True,
                                             conditions_sha256="a"*64, pages=prior_pages or [1,2]))
        v = dict(self.data, full_pages=exports, conditions_sha256=conditions, previous_review=old,
                 previous_artifact=self.old, direct_pages=[3-number], inherited_pages=[number])
        r["visual"]["evidence"] = self.pin("reuse.json", v)

    def test_reuse_unchanged_first_page(self):
        self.reuse(1)
        self.cli(0)

    def test_reuse_changed_page(self):
        self.reuse(2)
        self.cli(2, "page 2: whole page changed")

    def test_reuse_changed_environment(self):
        self.reuse(1, "b"*64)
        self.cli(2, "reuse conditions changed")

    def test_reuse_thumbnail(self):
        self.reuse(1, full=False)
        self.cli(2, "page export not bound")

    def test_reuse_unread_page(self):
        self.reuse(1, prior_pages=[2])
        self.cli(2, "prior reading does not cover")

    def test_reuse_wrong_previous_version(self):
        self.reuse(1)
        self.receipt["sources"] = self.pin("authority.txt", b"stable sources")
        path = Path(self.old["path"])
        path.write_bytes(b"changed")
        self.cli(2, "previous_artifact: stale")

    def test_no_reuse_shortcut(self):
        r = self.current()
        r["visual"]["evidence"] = self.pin("partial.json", dict(self.data, direct_pages=[2]))
        self.cli(2, "invalid reuse partition")


if __name__ == "__main__":
    unittest.main(verbosity=2)
