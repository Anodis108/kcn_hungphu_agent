# database `smart_face` — Nhận diện khuôn mặt / chấm công / ra vào
Dùng khi hỏi: lượt nhận diện, chấm công, nhân viên, phòng ban, khách/người lạ.

## smf_face_events  (1 dòng = 1 lần nhận diện khuôn mặt / ra vào)
`id`, `access_time` (timestamptz), `user_code`, `user_name`, `department_name`, `area_name`,
`device_name`, `person_type` (int), `person_type_name`, `gender` (int), `age`, `score_match`,
`direction` (IN/OUT), `person_id`, `department_id`, `organization_id`. (Bỏ qua `image`, `face_feature`.)

## smf_employees  (danh mục nhân viên — 62 dòng)
`id`, `code`, `full_name`, `department_id` (FK→smf_departments.id), `position`, `gender`,
`status`, `person_type`, `start_time`, `end_time` (ca), `organization_id`, `is_delete`.
→ Lọc `is_delete = false` khi đếm nhân viên.

## smf_departments  (phòng ban — 4 dòng)
`id`, `code`, `name` (vd "Trí tuệ nhân tạo"), `parent_id`, `organization_id`.

## smf_work_shifts (ca làm), smf_customer_groups (nhóm khách)
`name`, `start_time`, `end_time`, `late_threshold_minutes`, `early_threshold_minutes`.

## Ví dụ (NL → SQL)
- "Hôm nay có bao nhiêu lượt nhận diện?"
  `select count(*) from smf_face_events where (access_time at time zone 'Asia/Ho_Chi_Minh')::date = (now() at time zone 'Asia/Ho_Chi_Minh')::date;`
- "Mỗi phòng ban có bao nhiêu nhân viên?":
  `select d.name, count(*) n from smf_employees e join smf_departments d on d.id=e.department_id where not e.is_delete group by d.name order by n desc;`
- "Lượt ra vào theo giờ hôm nay":
  `select extract(hour from access_time at time zone 'Asia/Ho_Chi_Minh')::int gio, count(*) n from smf_face_events where (access_time at time zone 'Asia/Ho_Chi_Minh')::date = (now() at time zone 'Asia/Ho_Chi_Minh')::date group by gio order by gio;`
