# Hệ thống Điều khiển 4 Thiết bị IoT & Theo dõi Thời tiết TP. HCM (Python & PyQt5)

Bài tập cá nhân môn **Cơ sở và Ứng dụng IoT** — Trường Đại học Sư phạm Kỹ thuật TP. Hồ Chí Minh (HCMUTE).

- **Sinh viên thực hiện:** Phan Thị Thanh Tuyền
- **MSSV:** 24119212

## Tính năng chính
1. **Điều khiển 4 thiết bị (ON/OFF):** Quạt, Máy lạnh, Đèn, Máy lọc không khí — có icon đổi trạng thái trực quan, nút **Bật tất cả / Tắt tất cả**, giao diện cố định không bị xô lệch khi bật/tắt.
2. **Thông tin thời tiết TP. Hồ Chí Minh theo thời gian thực:** Lấy dữ liệu **Nhiệt độ**, **Độ ẩm** và **Tốc độ gió** từ REST API Open-Meteo (tự động chuyển sang chế độ mô phỏng Offline nếu mất mạng).
3. **3 đồ thị song song theo mốc giờ thực tế:** Hiển thị trực tiếp các giờ gần nhất, vạch **`Hiện tại`**, và dự báo các giờ kế tiếp bằng mô hình Ridge Regression (NumPy).

## Cấu trúc thư mục
- `main.py` — Chương trình chính PyQt5 (xử lý sự kiện, luồng nền `QThread`, `QTimer`, vẽ đồ thị Matplotlib).
- `weather_ml.py` — Module lấy dữ liệu thời tiết thời gian thực (Open-Meteo) và dự báo chuỗi thời gian (Ridge Regression).
- `smart_home.ui` — File giao diện thiết kế bằng Qt Designer.
- `ui_smart_home.py` — File Python sinh tự động từ `smart_home.ui` bằng `pyuic5`.
- `logo_hcmute.png` — Logo trường HCMUTE.
- `icons/` — Bộ 8 icon PNG trạng thái BẬT/TẮT của 4 thiết bị.
- `requirements.txt` — Danh sách thư viện Python cần cài đặt.

## Hướng dẫn chạy
```bash
pip install -r requirements.txt
python main.py
```

Nếu chỉnh sửa giao diện trong Qt Designer (`smart_home.ui`), biên dịch lại bằng lệnh:
```bash
pyuic5 -x smart_home.ui -o ui_smart_home.py
```
