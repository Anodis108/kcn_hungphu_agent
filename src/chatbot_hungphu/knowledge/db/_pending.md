# database `footfall`, `ppe`, `thermal_db` — CHƯA CÓ DỮ LIỆU

Ba database này đã có schema nhưng **bảng sự kiện đang trống (0 dòng)**. Nếu người dùng hỏi
về các lĩnh vực này, trả lời thẳng là **hiện chưa ghi nhận dữ liệu**, đừng bịa số.

- `footfall` → `footfall_event` (đếm người ra/vào — trống).
- `ppe` → `ppe_event`, `ppe_event_item` (đồ bảo hộ lao động — trống; chỉ có `ppe_item_master` vài dòng danh mục).
- `thermal_db` → `thermal_reading`, `thermal_raw_reading`, `thermal_alert` (đo nhiệt — trống).

Khi có dữ liệu, bổ sung mô tả cột + ví dụ như các file db khác.
