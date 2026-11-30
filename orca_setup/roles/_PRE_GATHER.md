# Gói bằng chứng — Test writer (Antigravity) gom, Reviewer-5a đọc

Hop pre-gather riêng đã gộp vào **05 Test writer (Antigravity)**. Không dispatch thêm một pane Antigravity chỉ để nén diff.

**Mục tiêu:** Reviewer-5a (Cursor) đọc artifact ngắn, không đọc cả repo.  
**Cấm:** Test writer **không** ghi `Approved` / `Blocked`.

## Trong report Test writer

```markdown
# Proof — <task>
- scope: paths from task-delta / plan
- commands_run: <cmd> → exit N ; PASS|FAIL (+ 5–30 dòng failure nếu có)
- ui_or_api: screenshot path hoặc request log, nếu task đụng UI / API người dùng thấy; nếu không thì `n/a`
- mechanical_checks:
  - [PASS|FAIL] …
- next_hint: Reviewer-5a Cursor — đọc gói này
```

## Reviewer-5a

- Đọc gói + `task-delta` + product-spec/test-plan.
- Tin `commands_run` khi có exit code và snippet. Chạy lại khi nghi hoặc thiếu bằng chứng.
- Verdict chỉ từ 5a (hoặc 5b).
