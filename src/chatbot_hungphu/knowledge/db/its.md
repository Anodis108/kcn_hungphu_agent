# database `its` — ANPR / Giao thông (nhận diện biển số & vi phạm)
Dùng khi hỏi: lượt xe, loại xe/hãng, biển số, vi phạm giao thông, mức phạt, blacklist/whitelist.

## plate_event  (1 dòng = 1 lần đọc biển số)
Cột chính: `id`, `event_time` (timestamptz), `direction` (IN/OUT), `license_plate_text`,
`normalized_license_plate`, `vehicle_type` (`MOTORCYCLE`=xe máy, `CAR`=ô tô con, `TRUCK`=xe tải,
`BUS`=xe khách; có thể NULL=chưa xác định), `manufacturer` (hãng),
`total_number_of_seats` (**số chỗ ngồi**, số nguyên: 5/7/9/16/29/40… — có thể NULL nếu chưa xác định),
`vehicle_color`, `camera_code`, `camera_name`, `is_blacklisted` (bool), `is_whitelisted` (bool),
`organization_id`, `site_id`, `iam_area_id`, `iam_zone_id`. (Bỏ qua `snapshot_base64`, `payload`.)

⚠️ **"Xe N chỗ" → lọc `total_number_of_seats = N`** (KHÔNG phải `vehicle_type`). Ví dụ "xe 5 chỗ"
→ `total_number_of_seats=5`; "xe 16 chỗ" → `=16`. Nếu giá trị N không có dữ liệu → trả về **0**
(đừng bịa). Phân biệt: `vehicle_type` = loại xe (máy/ô tô/tải/khách); `total_number_of_seats` = số ghế.

## plate_violation_event  (1 dòng = 1 vi phạm được phát hiện)
`id`, `plate_event_id` (FK→plate_event.id), `violation_type_code`, `created_at`.

## plate_violation_case  (1 dòng = 1 hồ sơ xử phạt)
`id`, `plate_event_id`, `violation_event_id`, `violation_type_code`, `status` (PENDING…),
`deadline_at`, `fine_min`, `fine_max`, `fine_amount`, `legal_ref`. Dùng khi hỏi về **xử lý/tiền phạt**.

## violation_type_catalog  (bảng TRA CỨU loại vi phạm — 14 dòng)
`code` (khoá, vd RED_LIGHT, NO_HELMET, OVERLOAD_PASSENGER) → `title` (tên tiếng Việt),
`fine_min`, `fine_max`, `violation_level`, `gplx_points`, `legal_ref`.
→ Luôn JOIN bảng này để hiện **tên vi phạm tiếng Việt** thay vì code.

## plate_whitelist / plate_blacklist
Danh sách biển số ưu tiên / cấm: `license_plate_text`, `organization_id`, `reason`, `is_active`.

## Ví dụ (NL → SQL)
- "Hôm nay có bao nhiêu lượt xe?"
  `select count(*) from plate_event where (event_time at time zone 'Asia/Ho_Chi_Minh')::date = (now() at time zone 'Asia/Ho_Chi_Minh')::date;`
- "Top 5 lỗi vi phạm nhiều nhất":
  `select c.title, count(*) n from plate_violation_event v join violation_type_catalog c on c.code=v.violation_type_code group by c.title order by n desc limit 5;`
- "Tỉ lệ loại xe":
  `select vehicle_type, count(*) n from plate_event group by vehicle_type order by n desc;`
- "Hôm nay có bao nhiêu lượt xe 5 chỗ?":
  `select count(*) from plate_event where total_number_of_seats=5 and (event_time at time zone 'Asia/Ho_Chi_Minh')::date = (now() at time zone 'Asia/Ho_Chi_Minh')::date;`
- "Thống kê lượt xe theo số chỗ ngồi hôm nay":
  `select total_number_of_seats, count(*) n from plate_event where (event_time at time zone 'Asia/Ho_Chi_Minh')::date = (now() at time zone 'Asia/Ho_Chi_Minh')::date group by 1 order by 1;`
- "Có bao nhiêu xe trong blacklist đi qua hôm nay?":
  `select count(*) from plate_event where is_blacklisted and (event_time at time zone 'Asia/Ho_Chi_Minh')::date = (now() at time zone 'Asia/Ho_Chi_Minh')::date;`
