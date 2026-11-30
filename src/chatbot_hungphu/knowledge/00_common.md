# Quy ước chung (áp dụng cho MỌI database)

Hệ thống KCN Hưng Phú gồm **nhiều database PostgreSQL tách rời**, mỗi database là một
module giám sát camera-AI. Bảng nằm trong schema `public` (trừ khi ghi rõ khác).

## Luật multi-database (RẤT QUAN TRỌNG)
- Mỗi lần gọi `run_sql` phải chọn ĐÚNG **một** `database` (xem BẢNG ĐỊNH TUYẾN).
- **KHÔNG JOIN chéo giữa các database** — một truy vấn chỉ chạy trong một database.
- Câu hỏi trải nhiều lĩnh vực → gọi `run_sql` **nhiều lần** (mỗi database một lần) rồi
  gộp lại khi trả lời bằng lời.

## Cây phân cấp tổ chức (cột lặp ở hầu hết các bảng sự kiện)
`organization_id` (đơn vị/tenant) → `site_id` (điểm) → `iam_area_id` (khu) → `iam_zone_id`
(vùng); kèm `node_id`, `node_path`. Camera: `camera_id` (uuid), `camera_code`, `camera_name`.
- **Đa tenant:** `organization_id` có nhiều giá trị (chính là **103** = KCN Hưng Phú). Nếu người
  dùng không nêu đơn vị cụ thể thì tính trên tất cả; các cột id không có bảng tên đi kèm nên trả
  lời theo id/code là chấp nhận được.

## Thời gian
- Các cột thời điểm (`event_time`, `created_at`, `access_time`…) kiểu **timestamptz (UTC)**.
  Đổi sang giờ VN: `(cột AT TIME ZONE 'Asia/Ho_Chi_Minh')`.
- ⚠️ **MẶC ĐỊNH: KHÔNG lọc thời gian.** Chỉ thêm điều kiện thời gian khi người dùng NÊU RÕ mốc
  (hôm nay/hôm qua/tuần này/tháng/khoảng ngày…). "Tổng cộng / từ trước tới nay / tất cả" = TOÀN BỘ,
  KHÔNG thêm `WHERE` thời gian.
- "Hôm nay" = `(now() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date`; so sánh:
  `(event_time AT TIME ZONE 'Asia/Ho_Chi_Minh')::date = (now() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date`.

## Tránh cột nặng
KHÔNG `select` các cột ảnh/nhị phân lớn: `snapshot_base64`, `image`, `face_feature`,
`video_clip_url`. Cần "có ảnh không" thì kiểm `snapshot_url is not null`.
