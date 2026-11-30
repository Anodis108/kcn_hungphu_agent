# database `virtual_fence` — Hàng rào ảo / vùng cấm
Dùng khi hỏi: người-xe ra vào vùng, xâm nhập vùng cấm, đối tượng đang hiện diện trong vùng.

## zone_event  (1 dòng = 1 lượt đối tượng ra/vào một vùng)
`id`, `zone_id` (uuid, FK→restricted_zones.id), `event_time` (timestamptz), `entity_type`
(PERSON/VEHICLE), `entity_id`, `direction` (IN/OUT), `person_name`, `person_identity`,
`license_plate`, `zone_name_cached` (tên vùng, tiện dùng trực tiếp), `camera_code`,
`camera_name`, `organization_id`. (Bỏ qua `snapshot_base64`, `payload`.)

## zone_presence  (trạng thái hiện diện MỚI NHẤT theo vùng × đối tượng)
`zone_id`, `entity_type`, `entity_key`, `last_in_event_id`, `last_in_time`, `last_camera_id`.
→ "đang có ai trong vùng" thì dùng bảng này.

## restricted_zones  (danh mục vùng cấm — 3 dòng)
`id` (uuid), `zone_code`, `name`, `camera_id`, `is_active`, `config` (jsonb).

## zone_access_policy / zone_incident  (chính sách & sự cố — hiện trống)

## Ví dụ (NL → SQL)
- "Hôm nay có bao nhiêu lượt vào vùng cấm?"
  `select count(*) from zone_event where direction='IN' and (event_time at time zone 'Asia/Ho_Chi_Minh')::date = (now() at time zone 'Asia/Ho_Chi_Minh')::date;`
- "Vùng nào nhiều lượt vào nhất?":
  `select zone_name_cached, count(*) n from zone_event where direction='IN' group by zone_name_cached order by n desc limit 10;`
- "Hiện có bao nhiêu người đang trong các vùng?":
  `select count(*) from zone_presence where entity_type='PERSON';`
