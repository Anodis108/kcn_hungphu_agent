# AGENTS.md

## Setup máy mới / thiếu playbook

Đọc và làm theo:

**[ORCA-AGENT-SETUP.md](ORCA-AGENT-SETUP.md)**

Probe máy → cài `$HOME/orca/playbooks` (roles từ `orca_setup/roles/`, scripts từ `orca-playbook/bin/` hoặc §12) → symlink → smoke → marker `.orca-playbook-installed`.

Nếu `.orca-playbook-installed` đã có: bỏ qua setup trừ khi user bảo cập nhật.

## Vận hành sau setup

- Fallback: `claude → cursor → antigravity` (`agent-fallback`)
- Claude xong task: `orca-claude-after-task --run <id>`
- Mở Orca: `orca-open`
- DAG: `orca-roles-run --brief "..."`
- **Đúng role (§15b):** Explorer đọc/tổng kết · Planner spec/plan (cả sau Approve) · Implementer code · Test writer test + proof · Reviewer đọc proof · Coordinator chỉ điều phối (+ grill fallback). **Hotfix/ops cũng Implementer → Test → Reviewer (§6c)** — Coord cấm tự patch trừ user Explicit.
- **Ngân sách token:** ~30% viết = **04 Implementer (Cursor)** + `ponytail`; ~70% kiểm = **05 Test writer (Antigravity)** chạy test và gom gói bằng chứng (`_PRE_GATHER.md`); **06 Reviewer-5a (Cursor)** chỉ đọc gói đó rồi `Approved`|`Blocked`.
- **Skill matrix (§15g):** Coord=`using-superpowers`+orchestration (+grill **fallback**); **Planner Claude=`grill-me` rồi plan**; Implementer Cursor=`ponytail`; Test AG=chạy kiểm; Reviewer-5a Cursor=đọc proof.
- **Quota:** Test pane 05 hết Antigravity → dừng, đăng nhập lại **đúng pane 05**, cấm đổ test sang Cursor. Implementer Cursor hết token → được overflow Antigravity chỉ cho việc viết, rồi đóng pane thừa.
- **SDD loop (§6c):** Plan → **tự review plan §6d** (`plan_self_review: pass`; mỗi `[ ]` là lát dọc có `layers`, `demo`, `depends`) → Implement (1 lát, Cursor) → Test writer (Antigravity) chạy và ghi proof → Reviewer-5a đọc proof → `Approved` → user bấm `demo` (hoặc Explicit bỏ qua) rồi lát kế. Hotfix đi cùng vòng.
- **Auto-wake (§15e):** sau mỗi `worker-start` → `orca-coord-watch`. Khi `[ORCA auto-wake]` → drain + đọc report + **dispatch tiếp** (không chờ nhắc).
- **Đến hết mission (§15f):** lặp wake→tóm tắt→dispatch đến hết checklist / user dừng; bỏ qua wake trùng.
- **Lane song song (§15g):** nhân bản Implementer (04a/04b/04c) chỉ khi `parallel_ok` + `touches` không giao; mỗi lane vẫn Review→Approved. Pane overflow (quota/retry) → handoff log → canonical → **close**.

Chi tiết: `ORCA-AGENT-SETUP.md` — không nhân bản quy tắc ở đây.
