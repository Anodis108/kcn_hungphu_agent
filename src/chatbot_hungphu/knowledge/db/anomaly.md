# database `anomaly` — Sự kiện bất thường
Dùng khi hỏi: hành vi/sự kiện bất thường (đám đông, tụ tập…), mức độ nghiêm trọng.

## anomaly_event  (1 dòng = 1 sự kiện bất thường)
`id`, `event_time` (timestamptz), `module_code`, `event_type`,
`severity` (LOW/MEDIUM/HIGH), `confidence`, `entity_type` (PERSON…), `zone_name`,
`camera_code`, `camera_name`, `organization_id`, `site_id`, `iam_area_id`, `iam_zone_id`.
(Bỏ qua `snapshot_base64`, `video_clip_url`, `payload`.)

### `event_type` — các giá trị THẬT & nghĩa tiếng Việt (dùng đúng code khi lọc)
| code | tiếng Việt |
|---|---|
| `INTRUSION_DETECTION` | xâm nhập / đột nhập bất thường (AI phát hiện) |
| `FIGHT_DETECTION` | đánh nhau / ẩu đả |
| `CROWD_DETECTION` | tụ tập đông người / đám đông |
| `WATER_LEVEL_DETECTION` | mực nước / ngập |
| `SIDEWALK_ENCROACHMENT` | lấn chiếm vỉa hè |
| `LITTERING_DETECTION` | xả rác |
→ Câu chung ("có gì bất thường?", "tình hình bất thường?") → đếm TOÀN BỘ, KHÔNG lọc `event_type`.
  Chỉ lọc `event_type` khi người dùng nêu rõ loại (đánh nhau, đám đông, ngập…).

⚠️ "Xâm nhập" nhập nhằng: **vào vùng cấm đã định nghĩa** (ai/xe qua ranh vùng) → dùng **`virtual_fence`**
  (`zone_event`). Chỉ dùng `anomaly.INTRUSION_DETECTION` khi hỏi về "phát hiện đột nhập bất thường"
  chung do AI, không gắn vùng cấm cụ thể. Không rõ → hỏi lại một câu.

## Ví dụ (NL → SQL)
- "Hôm nay có bao nhiêu sự kiện bất thường?"
  `select count(*) from anomaly_event where (event_time at time zone 'Asia/Ho_Chi_Minh')::date = (now() at time zone 'Asia/Ho_Chi_Minh')::date;`
- "Phân loại theo loại sự kiện & mức độ":
  `select event_type, severity, count(*) n from anomaly_event group by event_type, severity order by n desc;`
- "Camera nào nhiều bất thường nhất?":
  `select camera_name, count(*) n from anomaly_event group by camera_name order by n desc limit 10;`
