# database `vms_db` — Thiết bị & IoT (VMS)
Dùng khi hỏi: **thiết bị** (camera, loa, NVR, cảm biến…), **cảm biến IoT**, **số đo telemetry**
(nhiệt độ, độ ẩm, khói, PM2.5…), **ngưỡng cảnh báo**, trạng thái online/offline của thiết bị.

⚠️ CHỈ dùng các bảng liệt kê dưới đây. TUYỆT ĐỐI KHÔNG truy vấn hay trả về mật khẩu/khoá/thông tin
đăng nhập của thiết bị (vd cột password, onvif_password, username, stream_url của camera) — nếu người
dùng hỏi các thông tin đó → từ chối lịch sự, nói đây là dữ liệu nhạy cảm không cung cấp.

⚠️ **XOÁ MỀM (soft delete):** `device` và `camera` KHÔNG xoá dòng khi gỡ thiết bị mà ghi thời điểm vào
`deleted_at` (khác NULL = **đã xoá**, không còn trong hệ thống). Khi đếm/liệt kê/thống kê thiết bị **hiện có**
→ LUÔN thêm `deleted_at IS NULL` (bảng `device` có ~1/5 số dòng đã xoá, gồm cả camera thử nghiệm tên `test`).
Bảng không có `deleted_at` (device_iot_sensor, sensor_threshold) → JOIN `device` và lọc `d.deleted_at IS NULL`.
Số đo lịch sử (`sensor_reading`) thì giữ nguyên, không cần lọc.

📌 **Đếm camera / thiết bị: dùng bảng `device` làm danh mục chuẩn** (camera = `device_type IN ('CAMERA_IP','CAMERA_AI')`).
Bảng `camera` chỉ để tra thuộc tính chi tiết (IP, PTZ…) — KHÔNG dùng để đếm tổng số camera (hai bảng không khớp nhau).

## device  (1 dòng = 1 thiết bị)
`id` (uuid), `code`, `name`, `device_type` (FK→device_type.code), `status` (ONLINE/OFFLINE…),
`site_id`, `area_id`, `zone_id` (phân cấp khu vực, số nguyên), `latitude`, `longitude`,
`created_at`, `updated_at`, `deleted_at` (khác NULL = thiết bị ĐÃ XOÁ → loại bỏ khi đếm). (Bỏ qua `meta`, `node_path`, `deleted_by`.)

## device_type  (danh mục loại thiết bị — bảng tra cứu)
`code` (khoá) → `name` (tên tiếng Việt). Giá trị: `CAMERA_IP`=Camera IP, `CAMERA_AI`=Camera AI,
`NVR`=NVR, `ACCESS_CONTROL`=Kiểm soát ra vào, `BARRIER`=Barrier, `IP_SPEAKER`/`SPEAKER_IP`=Loa IP,
`DRONE`=Drone, `IOT_SENSOR`=Cảm biến IoT. → JOIN để hiện tên loại thay vì code.

## device_iot_sensor  (thiết bị IoT đo metric gì)
`device_id` (FK→device.id), `metric` (vd temperature, humidity, smoke, pm25…), `unit` (đơn vị).

## sensor_reading  (SỐ ĐO telemetry — 1 dòng = 1 lần đọc)
`id`, `device_id`, `metric`, `value` (số đo), `unit`, `ts` (timestamptz, thời điểm đo),
`site_id`, `area_id`, `zone_id`, `camera_id`, `threshold_min`, `threshold_max`,
`is_breach` (bool — có vượt ngưỡng không). Dùng cho "nhiệt độ/độ ẩm hiện tại", "cảnh báo vượt ngưỡng".

## sensor_threshold  (ngưỡng cảnh báo theo metric)
`id`, `device_id`, `zone_id`, `site_id`, `metric`, `min_value`, `max_value`, `severity`,
`unit`, `is_active`.

## camera  (chỉ các cột an toàn)
`id`, `code`, `name`, `status`, `ip_address`, `latitude`, `longitude`, `site_id`, `area_id`,
`zone_id`, `is_ptz`, `deleted_at` (khác NULL = đã xoá). (KHÔNG dùng/không trả cột đăng nhập: `password`, `onvif_password`, `username`.)

## Ví dụ (NL → SQL)
- "Có bao nhiêu thiết bị? / thống kê thiết bị theo loại":
  `select t.name, count(*) n from device d join device_type t on t.code=d.device_type where d.deleted_at is null group by t.name order by n desc;`
- "Thiết bị nào đang offline?":
  `select code, name, device_type, status from device where deleted_at is null and status <> 'ONLINE';`
- "Có bao nhiêu camera đang online?":
  `select count(*) from device where device_type in ('CAMERA_IP','CAMERA_AI') and deleted_at is null and status='ONLINE';`
- "Có bao nhiêu camera?":
  `select count(*) from device where device_type in ('CAMERA_IP','CAMERA_AI') and deleted_at is null;`
- "Các cảm biến IoT đang đo những chỉ số gì?":
  `select d.name, s.metric, s.unit from device_iot_sensor s join device d on d.id=s.device_id where d.deleted_at is null;`
- "Có bao nhiêu loại cảm biến?":
  `select count(distinct s.metric) from device_iot_sensor s join device d on d.id=s.device_id where d.deleted_at is null;`
- "Nhiệt độ mới nhất theo từng thiết bị?":
  `select device_id, metric, value, unit, ts from sensor_reading where metric='temperature' order by ts desc limit 20;`
- "Có số đo nào vượt ngưỡng hôm nay không?":
  `select device_id, metric, value, unit, ts from sensor_reading where is_breach and (ts at time zone 'Asia/Ho_Chi_Minh')::date = (now() at time zone 'Asia/Ho_Chi_Minh')::date order by ts desc;`
- "Ngưỡng cảnh báo của nhiệt độ là bao nhiêu?":
  `select metric, min_value, max_value, unit, severity from sensor_threshold where metric='temperature' and is_active;`
