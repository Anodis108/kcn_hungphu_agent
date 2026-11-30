# database `firesmoke` — Phát hiện cháy / khói (PCCC)
Dùng khi hỏi: sự kiện cháy, khói, báo động PCCC.

## fire_smoke_event  (1 dòng = 1 phát hiện cháy/khói)
`id`, `event_time` (timestamptz), `entity_type` (**FIRE** = lửa, **SMOKE** = khói),
`alert_level` (LOW/MEDIUM/HIGH…), `camera_code`, `camera_name`, `organization_id`,
`site_id`, `iam_area_id`, `iam_zone_id`. (Bỏ qua `snapshot_base64`, `payload`.)

## Ví dụ (NL → SQL)
- "Hôm nay có báo cháy/khói nào không?"
  `select entity_type, count(*) n from fire_smoke_event where (event_time at time zone 'Asia/Ho_Chi_Minh')::date = (now() at time zone 'Asia/Ho_Chi_Minh')::date group by entity_type;`
- "Camera nào báo cháy nhiều nhất tuần này?":
  `select camera_name, count(*) n from fire_smoke_event where entity_type='FIRE' and event_time >= (now() at time zone 'Asia/Ho_Chi_Minh')::date - interval '7 day' group by camera_name order by n desc limit 10;`
- "Phân bố mức cảnh báo":
  `select alert_level, count(*) n from fire_smoke_event group by alert_level order by n desc;`
