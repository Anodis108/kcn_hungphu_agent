# Session / tab titles (exact)

Dùng nguyên chuỗi này khi `terminal rename` / launch / `--task-title`:

```text
01 Spec / Coordinator
02 Explorer (Antigravity)
03 Planner (Claude)
04 Implementer (Cursor)
04a Implementer (Cursor)
04b Implementer (Cursor)
04c Implementer (Cursor)
04a′ overflow (agy-fallback)   # chỉ việc viết, khi Cursor hết token — handoff rồi close
05 Test writer (Antigravity)
06 Reviewer-5a (Cursor)
06a Reviewer-5a (Cursor)
06b Reviewer-5a (Cursor)
07 Reviewer-5b (Claude)
```

`04` = lane đơn; `04a`/`04b` khi §15g fan-out. Test writer không có overflow sang Cursor. Chi tiết: `ORCA-AGENT-SETUP.md` §15d / §15g.
