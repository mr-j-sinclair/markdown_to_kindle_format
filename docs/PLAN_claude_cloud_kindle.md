# Markdown to Kindle from Claude Code Cloud

Author: Codex  
Created: 2026-12-05  
Modified: 2026-12-05

> **Superseded (2026-12-05):** a simpler version was built instead. Cloud sessions push `kindle_outbox/<name>.md` to the private `kindle_outbox` repo (or ISLP), and a push-triggered `send_to_kindle.yml` sends only newly added files. There is no dispatch step, receipt ledger or deployment environment. This brief is kept for its reasoning.

## Goal

Prepare a document in Claude Code Cloud from an iPad and deliver it to Kindle while the Mac is off. Start with a manual GitHub Actions send. Add an automatic trigger later if the manual handoff proves useful.

```text
iPad → Claude Code Cloud
  → Private document branch
  → GitHub Actions on trusted main
  → Gmail SMTP → Amazon Kindle
```

## Evidence and limitations

- Anthropic-hosted cloud sessions clone the connected repository into Ubuntu 24.04. A saved environment such as `md_to_kindle` configures new sessions. Mac Keychain, ignored files and user-local skills need their own cloud alternatives. [Cloud sessions](https://code.claude.com/docs/en/claude-code-on-the-web) · [Cloud environment setup](https://code.claude.com/docs/en/cloud-environments)
- Your private ISLP repo records an iPad rehearsal that ran Python, captured a dictated answer and pushed a session branch. Its theory protocol installs pinned Python dependencies and fetches the state branch. The separate daily Actions workflow handles Kindle email. [ISLP rehearsal](https://github.com/mr-j-sinclair/ISLP_Kindle_Daily/blob/3cb7fec/docs/state_branch_setup.md#4-claude-github-app-for-cloud-theory-sessions) · [ISLP theory protocol](https://github.com/mr-j-sinclair/ISLP_Kindle_Daily/blob/3cb7fec/CLAUDE.md) · [ISLP delivery workflow](https://github.com/mr-j-sinclair/ISLP_Kindle_Daily/blob/3cb7fec/.github/workflows/islp_daily.yml)
- The Markdown-to-Kindle NTIY runner logged Gmail acceptance and recorded delivery on 4 December. Reuse its Linux configuration and existing sender. Gmail acceptance precedes Amazon's separate library import. [Verified run](https://github.com/mr-j-sinclair/markdown_to_kindle_format/actions/runs/47300444624)
- The sender uses direct TLS SMTP to `smtp.gmail.com:465`. Anthropic documents an HTTP/HTTPS proxy. Network-secret injection into HTTP requests cannot provide this SMTP login. Codex and Claude Code both identified the issue in read-only research. Direct SMTP from the hosted VM and this proposed ad hoc workflow remain untested. [Sender source](https://github.com/mr-j-sinclair/markdown_to_kindle_format/blob/3cc8ca1/kindle_delivery.py) · [Anthropic proxy](https://code.claude.com/docs/en/cloud-environments#security-proxy)

## Build the first version

1. **Set up the private handoff.** Attach a private job repository to Claude Code Cloud. Give it a small repository-level `CLAUDE.md` protocol for preparing and pushing a job branch with a unique job ID, one Markdown file and its referenced assets. Protect `main`. Keep the existing converter as a separately pinned public checkout on the Actions runner. The Claude environment only needs preparation tools. If a cloud preview is added later, start with the repo's Linux test setup and verify the VM's Python version and Graphviz rendering.
2. **Add a manual preview and send workflow.** Run `workflow_dispatch` from the private repo's trusted `main`. Accept the job branch, expected commit SHA and a preview/send choice that defaults to preview. Verify that the branch resolves to that SHA, then read the validated job files at the approved SHA as data. Run only trusted workflow code and the pinned converter. Constrain paths to the job directory, reject symlinks and path traversal, and pass inputs as data rather than interpolating them into shell code. Install Python 3.14, `requirements.txt`, Graphviz and the Linux fonts used in CI. Preview with `--no-send-to-kindle` and make the EPUB available privately with short retention. [Linux test setup](https://github.com/mr-j-sinclair/markdown_to_kindle_format/blob/3cc8ca1/.github/workflows/tests.yml) · [Manual dispatch](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow)
3. **Restrict the sending credential.** Use the existing `MD_TO_KINDLE_SENDER_EMAIL`, `MD_TO_KINDLE_DEST_EMAIL` and `MD_TO_KINDLE_APP_PASSWORD` settings, with `PYTHON_KEYRING_BACKEND=keyring.backends.null.Keyring`, on the delivery job. Keep the credential outside the Claude environment and out of repo-wide secrets in a repo where Claude can push branches. Use a GitHub Actions environment restricted to trusted `main`, then verify the private repo's plan supports that control. If unavailable, use a separate private delivery repo with workflow write access reserved for the maintainer and a scoped read credential to retrieve jobs. [GitHub deployment controls](https://docs.github.com/en/actions/concepts/workflows-and-actions/deployment-environments)
4. **Protect against duplicate sends.** Serialize sends per job ID and record the job ID, content revision and send state durably. Persist a sending state before SMTP and an accepted state after the sender confirms Gmail acceptance. A retry of an accepted job should skip the send. If a run dies after submission may have started, reconcile the uncertain job before retrying. Reuse the existing delivery and ledger patterns where practical.

## Keep documents private

The converter repo is public. Keep personal Markdown, email bodies, attachments, images and EPUBs in the private workflow only. Apply the same rule to Actions logs and artifacts. Access to a private repository is limited to its authorised users and integrations. Git history retains committed content after ordinary file deletion, so use a private file store with a defined retention policy if you need shorter retention. When using Claude Cloud to prepare a document, its contents are processed in Anthropic's hosted environment.

## Verify before relying on it

1. From an iPad cloud session, push a non-sensitive sample containing an image and a Mermaid diagram. Confirm it is visible only in the private repo and that the session branch cannot access the delivery credential or deploy its own sending workflow.
2. Dispatch preview from `main`. Inspect the EPUB, including the image and diagram. Check that no email was sent.
3. Dispatch one live send of the same revision. Check Gmail acceptance, the durable receipt, and arrival in Kindle. Verify that a repeat dispatch skips delivery and that an uncertain receipt requires reconciliation.

If the manual flow works, consider a trusted scheduled sweep for jobs explicitly marked ready. Keep the same revision checks and receipt rules. There is no need to investigate direct SMTP from Anthropic's VM to ship the Actions path.
