# BẢNG ĐỊNH TUYẾN — chọn database theo câu hỏi

| database | Lĩnh vực | Hỏi khi nào | Bảng chính |
|---|---|---|---|
| `its` | ANPR / giao thông | biển số xe, lưu lượng, loại xe/hãng, **vi phạm giao thông**, mức phạt, blacklist/whitelist | plate_event, plate_violation_case, violation_type_catalog |
| `smart_face` | nhận diện khuôn mặt / ra vào | lượt nhận diện, **chấm công**, nhân viên, phòng ban, khách/người lạ | smf_face_events, smf_employees, smf_departments |
| `virtual_fence` | hàng rào ảo / vùng cấm | người-xe **ra vào vùng**, **xâm nhập vùng cấm**, đang hiện diện | zone_event, zone_presence, restricted_zones |
| `anomaly` | sự kiện bất thường | đám đông, hành vi bất thường (theo `event_type`), mức độ | anomaly_event |
| `firesmoke` | phát hiện cháy/khói | **cháy**, **khói**, báo động PCCC | fire_smoke_event |
| `footfall` | đếm người ra/vào | lưu lượng người (⚠️ hiện chưa có dữ liệu) | footfall_event |
| `ppe` | đồ bảo hộ lao động | thiếu mũ/áo BHLĐ (⚠️ hiện chưa có dữ liệu) | ppe_event |
| `thermal_db` | nhiệt / thân nhiệt | đo nhiệt (⚠️ hiện chưa có dữ liệu) | thermal_reading |
| `vms_db` | **thiết bị & IoT** | **thiết bị** (camera/loa/NVR/cảm biến), **cảm biến IoT**, **số đo telemetry** (nhiệt độ/độ ẩm/khói…), **ngưỡng cảnh báo**, thiết bị online/offline | device, device_type, device_iot_sensor, sensor_reading, sensor_threshold, camera |

## Từ điển thuật ngữ → database
- "vượt đèn đỏ / không đội mũ / quá tải / quá tốc độ / vi phạm" → **its**
- "người lạ / xâm nhập **vùng cấm** / ra vào vùng / hàng rào" → **virtual_fence** (qua ranh vùng đã định nghĩa)
- "chấm công / nhân viên / đi muộn / ra vào cửa / khuôn mặt" → **smart_face**
- "cháy / khói / báo cháy / PCCC" → **firesmoke**
- "bất thường / đám đông / tụ tập / đánh nhau-ẩu đả / ngập-mực nước / lấn chiếm vỉa hè / xả rác / đột nhập bất thường" → **anomaly** (xem bảng `event_type` trong anomaly.md)
- "đếm người / lượng khách" → **footfall** · "bảo hộ / mũ bảo hộ" → **ppe** · "nhiệt độ người" → **thermal_db**
- "thiết bị / camera-loa-NVR / cảm biến IoT / online-offline / số đo (nhiệt độ, độ ẩm, khói, PM2.5) / telemetry / ngưỡng cảnh báo thiết bị" → **vms_db**

⚠️ KHÔNG bao giờ trả về mật khẩu/khoá/tài khoản đăng nhập của thiết bị dù thuộc DB nào (dữ liệu nhạy cảm).

Không rõ thuộc lĩnh vực nào → hỏi lại người dùng một câu ngắn để làm rõ.
