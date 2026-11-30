# Session handoff

## Hoàn thành gần nhất
- **Compare mode 2 khung (frontend) — 06 Reviewer-5a Approved** — 28/28 tests (node:test); 4 suggestions. Reports: `specs/agent-reports/20261130-152841-05-test-writer.md`, `specs/agent-reports/20261130-153119-06-reviewer-5a.md`
- **06a Reviewer-5a eval-gate.yml PR comment Approved** — perms job-level, marker update/create, continue-on-error; 4 Minor. Report: `specs/agent-reports/20261126-094258-06a-reviewer.md`
- **04a AGY Eval Gate PR Comment (.github/workflows/eval-gate.yml) Implemented**:
  - Bổ sung `permissions: contents: read, pull-requests: write` giới hạn ở cấp job `eval-gate`.
  - Thêm step `Comment report to PR` dùng `actions/github-script@v7` có `continue-on-error: true`.
  - Đọc `golden-30-offline.md` (hoặc fallback `eval-output.log`), marker `<!-- eval-gate-report -->`, cập nhật comment cũ để tránh spam.
  - YAML OK; permissions verified.
  - Báo cáo: `specs/agent-reports/20261126-094500-04a-implementer.md`.

- **06a Reviewer-5a re-review deploy.yml rollback Approved** — `steps.build.outcome == 'success'` (L93); Minor residual (SSH flake/redeploy same tag). Report: `specs/agent-reports/20261126-093941-06a-reviewer.md`
- **04a AGY Fix-only Rollback Condition (.github/workflows/deploy.yml)**:
  - Đổi điều kiện rollback sang `if: failure() && steps.build.outcome == 'success'`.
  - Phục hồi khả năng rollback tự động khi `release.sh deploy` switch container nhưng `/ready` timeout, đồng thời bảo đảm an toàn khi `build` fail.
  - YAML validation OK; diff chuẩn xác.
  - Báo cáo: `specs/agent-reports/20261126-094000-04a-implementer.md`.

- **06a Reviewer-5a deploy.yml Approved** — environment production + conditional rollback; Minor advisory re deploy-fail-after-switch. Report: `specs/agent-reports/20261126-093644-06a-reviewer.md`
- **04a AGY Deploy Safety (.github/workflows/deploy.yml) Implemented**:
  - Thêm `environment: production` trên job `deploy-ssh` (manual step cho user: cấu hình required reviewers trong Settings → Environments).
  - Tách remote deployment thành 3 steps có `id`: `build`, `deploy`, `smoke`.
  - Cập nhật điều kiện rollback: `if: failure() && steps.deploy.outcome == 'success'` (chỉ rollback khi đã deploy thành công phiên bản mới nhưng smoke test sau đó thất bại).
  - YAML validation OK qua PyYAML; actionlint không có sẵn trong runner (ghi rõ trong report).
  - Báo cáo: `specs/agent-reports/20261126-093500-04a-implementer.md`.

- **Wave 24.1 settled — Approved** (Implementer `20261125-174500-04a-implementer.md` + Reviewer `20261125-174219-06a-reviewer.md`)
  - OOS → `OUT_OF_SCOPE_REPLY`; empty vehicle echo; SPLIT trước LLM; orchestrator v2
  - Gate **33/33**; smoke `--ask` PASS `:8010` (`chatkcn:363f008`); hermetic related 12 passed

## Đang chạy
- Không có (chờ Reviewer-5a review deploy.yml).

## Next (user Explicit)
- Reviewer-5a (06a) review **deploy.yml only**.
- Task 2 (eval-gate PR comment) làm sau khi task 1 Approved.
