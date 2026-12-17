"""Podcast wake-up after a delivery (scripts/podcast_dispatch.sh + daily_facts.yml).

Offline: the workflow's real "Deliver the document" step runs against a
temporary bare daily-facts-state repo with a fake `python` (no build, no email), then
scripts/podcast_dispatch.sh runs with a fake `gh` that records its arguments.
"""

import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "podcast_dispatch.sh"
WORKFLOW = ROOT / ".github" / "workflows" / "daily_facts.yml"
DISPATCH = ["workflow", "run", "podcast_daily.yml", "-R", "mr-j-sinclair/personal_podcast_education",
            "--ref", "main", "-f", "dry_run=false"]

FAKE_GH = """#!/bin/sh
printf '%s\\n' "$*" >> "$GH_LOG"
exit "${FAKE_GH_RC:-0}"
"""
# Stands in for `python daily_facts.py`: optionally records a delivery, then exits FAKE_RC.
FAKE_PYTHON = """#!/bin/sh
if [ "$FAKE_RECORD" = 1 ]; then echo '{"sent": {"new": 1}}' > state/daily_facts_state.json; fi
exit "${FAKE_RC:-0}"
"""


def write_exe(path: Path, text: str) -> None:
    path.write_text(text)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


def deliver_step_script() -> str:
    jobs = yaml.safe_load(WORKFLOW.read_text())["jobs"]
    return next(s["run"] for s in jobs["deliver"]["steps"] if s.get("id") == "deliver")


class DispatchFlowTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        write_exe(self.bin / "gh", FAKE_GH)
        write_exe(self.bin / "python", FAKE_PYTHON)
        self.gh_log = self.tmp / "gh.log"
        self.gh_log.touch()
        empty = self.tmp / "gitconfig"
        empty.touch()
        self.env = {
            "PATH": f"{self.bin}:{os.environ['PATH']}", "HOME": str(self.tmp), "GH_LOG": str(self.gh_log),
            "GIT_CONFIG_GLOBAL": str(empty), "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
            "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
        }
        self.assertEqual(shutil.which("gh", path=self.env["PATH"]), str(self.bin / "gh"))
        # A bare daily-facts-state remote and the job's checkout of it at state/.
        self.remote = self.tmp / "remote.git"
        self.work = self.tmp / "work"
        seed = self.tmp / "seed"
        self.git("init", "-q", "--bare", str(self.remote))
        self.git("init", "-q", "-b", "daily-facts-state", str(seed))
        (seed / "daily_facts_state.json").write_text('{"sent": {}}\n')
        self.git("-C", str(seed), "add", ".")
        self.git("-C", str(seed), "commit", "-q", "-m", "seed")
        self.git("-C", str(seed), "push", "-q", str(self.remote), "daily-facts-state")
        self.work.mkdir()
        self.git("clone", "-q", "-b", "daily-facts-state", str(self.remote), str(self.work / "state"))

    def git(self, *args):
        subprocess.run(["git", *args], check=True, env=self.env, capture_output=True)

    def reject_pushes(self, first_only=False):
        marker = self.tmp / "rejected_once"
        body = f"[ -f '{marker}' ] && exit 0; touch '{marker}'; exit 1" if first_only else "exit 1"
        write_exe(self.remote / "hooks" / "pre-receive", f"#!/bin/sh\n{body}\n")

    def deliver(self, rc=0, record=True, output_is_dir=False):
        """Run the workflow's deliver step; return (exit code, its step outputs)."""
        script = self.tmp / "deliver.sh"
        script.write_text(deliver_step_script())
        out = self.tmp / "github_output"
        if output_is_dir:  # an unwritable GITHUB_OUTPUT
            out.mkdir(exist_ok=True)
        else:
            out.write_text("")
        env = dict(self.env, FAKE_RC=str(rc), FAKE_RECORD="1" if record else "0",
                   TARGET_DATE="", GITHUB_OUTPUT=str(out),
                   GITHUB_STEP_SUMMARY=str(self.tmp / "summary"))
        p = subprocess.run(["bash", "-e", str(script)], cwd=self.work, env=env, capture_output=True, text=True)
        self.log = p.stdout + p.stderr
        text = "" if output_is_dir else out.read_text()
        outputs = dict(line.split("=", 1) for line in text.splitlines() if "=" in line)
        return p.returncode, outputs

    def dispatch(self, delivered, artifact_id="12345", preview="", token="dummy-token", gh_rc=0):
        env = dict(self.env, FAKE_GH_RC=str(gh_rc))
        if token:
            env["GH_TOKEN"] = token
        p = subprocess.run(["bash", str(SCRIPT), delivered, artifact_id, preview],
                           env=env, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return p.stdout

    def calls(self):
        return [line.split() for line in self.gh_log.read_text().splitlines()]

    def test_new_delivery_dispatches_once(self):
        rc, out = self.deliver()
        self.assertEqual((rc, out.get("delivered")), (0, "true"))
        self.dispatch(out["delivered"])
        self.assertEqual(self.calls(), [DISPATCH])

    def test_already_sent_does_not_dispatch(self):
        rc, out = self.deliver(rc=10, record=False)
        self.assertEqual((rc, out), (0, {}))
        self.dispatch(out.get("delivered", ""))
        self.assertEqual(self.calls(), [])

    def test_preview_does_not_dispatch(self):
        # The deliver step is skipped on a preview, so `delivered` is never set.
        self.dispatch("", preview="true")
        self.dispatch("true", preview="true")  # even if a delivery flag leaked through
        self.assertEqual(self.calls(), [])

    def test_failed_send_does_not_dispatch(self):
        rc, out = self.deliver(rc=2, record=False)
        self.assertEqual((rc, out), (2, {}))
        self.dispatch(out.get("delivered", ""))
        self.assertEqual(self.calls(), [])

    def test_failed_ledger_push_does_not_dispatch(self):
        self.reject_pushes()
        rc, out = self.deliver()
        self.assertEqual((rc, out), (1, {}))
        self.assertIn("state could not be pushed", self.log)
        self.dispatch(out.get("delivered", ""))
        self.assertEqual(self.calls(), [])

    def test_missing_artifact_does_not_dispatch(self):
        stdout = self.dispatch("true", artifact_id="")
        self.assertIn("::warning::", stdout)
        self.assertEqual(self.calls(), [])

    def test_missing_token_is_a_notice(self):
        stdout = self.dispatch("true", token="")
        self.assertIn("::notice::PODCAST_DISPATCH_TOKEN is not set", stdout)
        self.assertEqual(self.calls(), [])

    def test_failed_dispatch_warns_and_exits_0(self):
        stdout = self.dispatch("true", gh_rc=1)
        self.assertIn("::warning::Could not wake the podcast workflow", stdout)
        self.assertEqual(self.calls(), [DISPATCH])  # one attempt, no retry, no resend

    def test_push_retry_then_delivered(self):
        self.reject_pushes(first_only=True)
        rc, out = self.deliver()
        self.assertEqual((rc, out.get("delivered")), (0, "true"))
        self.dispatch(out["delivered"])
        self.assertEqual(self.calls(), [DISPATCH])

    def test_unwritable_output_keeps_the_delivery_result(self):
        rc, _ = self.deliver(output_is_dir=True)
        self.assertEqual(rc, 0, self.log)
        self.assertIn("::warning::Could not record podcast delivery signal.", self.log)


class WorkflowWiringTests(unittest.TestCase):
    """The dispatch step is wired to the deliver and upload steps as the tests above assume."""

    def setUp(self):
        workflow = yaml.safe_load(WORKFLOW.read_text())
        self.job = workflow["jobs"]["deliver"]
        self.steps = {s.get("id") or s.get("name"): s for s in self.job["steps"]}

    def test_dispatch_step(self):
        step = self.job["steps"][-1]
        self.assertEqual(step["name"], "Wake the podcast workflow (optional)")
        self.assertEqual(
            step["if"], "${{ always() && !inputs.preview && steps.deliver.outputs.delivered == 'true' }}")
        self.assertIs(step["continue-on-error"], True)
        self.assertEqual(step["env"], {
            "GH_TOKEN": "${{ secrets.PODCAST_DISPATCH_TOKEN }}",
            "DELIVERED": "${{ steps.deliver.outputs.delivered }}",
            "ARTIFACT_ID": "${{ steps.upload.outputs.artifact-id }}",
            "PREVIEW": "${{ inputs.preview }}",
        })
        self.assertEqual(step["run"], 'bash scripts/podcast_dispatch.sh "$DELIVERED" "$ARTIFACT_ID" "$PREVIEW"')

    def test_upload_step(self):
        self.assertEqual(self.steps["upload"]["if"], "always()")
        self.assertIn("actions/upload-artifact", self.steps["upload"]["uses"])

    def test_gmail_secrets_only_in_the_deliver_step(self):
        gmail = {"MD_TO_KINDLE_SENDER_EMAIL", "MD_TO_KINDLE_DEST_EMAIL", "MD_TO_KINDLE_APP_PASSWORD"}
        self.assertFalse(gmail & set(self.job.get("env", {})))
        for step in self.job["steps"]:
            present = gmail & set(step.get("env", {}))
            self.assertEqual(present, gmail if step.get("id") == "deliver" else set(), step.get("name"))


if __name__ == "__main__":
    unittest.main()
