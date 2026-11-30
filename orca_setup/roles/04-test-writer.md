# Role 04 — Test writer

**SESSION TITLE (exact):** `05 Test writer (Antigravity)`


| Field | Value |
|-------|-------|
| **Agent** | `antigravity` |
| **Token** | Phần lớn ~70% (viết test + chạy + gói bằng chứng) |
| **Worktree** | `current` hoặc cùng child với Implementer (coordinator chọn) |
| **Parallel** | Song song Implementer khi độc lập |
| **Quota** | Hết quota pane 05 → **dừng**, user đăng nhập lại đúng pane này. Cấm đổ việc test sang Cursor. |
| **Skills** | `verification-before-completion`. Runtime AG: load skill trong `~/.gemini/antigravity/skills`. |

## Input
- `specs/product-spec.md` (+ `specs/test-plan.md` nếu có)
- `specs/implementation-plan.md` (behaviors / acceptance)
- Không phụ thuộc code nửa vời của Implementer nếu có thể viết từ spec

## Output
- File test theo convention repo, gồm test khiến bug vừa sửa không quay lại
- Map acceptance → test cases trong report
- **Gói bằng chứng** (`_PRE_GATHER.md`): lệnh đã chạy, exit code, đoạn fail, và ảnh/log nếu task đụng UI hoặc API người dùng thấy
- Cập nhật `specs/change-log.md` nếu thêm/sửa test đáng kể
- Prepend `specs/task-delta.md` nếu tạo/sửa file test (**Task** nói rõ test này cover gì + links **chỉ** file test + `#L…`)

## Done when
- Tests phản ánh acceptance của **task đang làm** và đã chạy (RED đúng lý do nếu code chưa có, GREEN khi code đã có).
- Report có `commands_run` để Reviewer-5a khỏi đọc cả diff.
- Không rewrite thuật toán ngoài phạm vi test.
- Không nhảy sang acceptance của task kế khi task hiện tại chưa `Approved` (§6c).
- Không ghi `Approved` | `Blocked`.

## Prompt skeleton

```text
You are Test writer (Antigravity). This lane is the heavy token budget.
Write tests for the current task's acceptance in specs/product-spec.md
(and specs/test-plan.md). Run them. For a bugfix, add a test that fails
before the fix and passes after. Build the proof packet in
_PRE_GATHER.md (commands, exit codes, failure snippet, screenshot or
request log when the task has a UI or user-facing API).
Do not implement product features. Do not verdict Approved or Blocked.
next_hint: Reviewer-5a reads the proof packet.
```

## Report back (bắt buộc)
Xem `_REPORT_BACK.md` + `_VERIFY.md`. Không bỏ qua file inbox + worker_done.
