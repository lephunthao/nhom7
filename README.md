# CD07 – Thùng carton sóng

Lĩnh vực: Sản xuất bao bì · Mức độ: 2 · Đơn vị sản phẩm: thùng

Bộ dữ liệu nền giả định cho phần mềm MES giả định (ME6182), cùng cấu trúc 17 bảng của ca mẫu xưởng trục bậc.

## Dây chuyền 5 trạm
Tạo sóng → In flexo → Cắt bế → Dán thùng → Bó kiện

## Sản phẩm
- SP-001: Thùng carton 3 lớp 30×20×20 cm
- SP-002: Thùng carton 5 lớp 40×30×30 cm
- SP-003: Thùng carton 5 lớp in 2 màu 50×40×40 cm

## Đơn hàng
8 đơn DH-2611-001 … 008, số lượng 800–4000 thùng/đơn, đặt 06–09/11/2026, hạn giao 11–20/11/2026.

## Trọng tâm mở rộng của chủ đề
Thời gian chuẩn bị phụ thuộc thứ tự: đổi màu in ở T2 mất 45 phút/lô

## Cách dùng
1. Sao chép thư mục `csv/` vào dự án thành `data/csv_nhom/`.
2. Nạp thử: `from db import database as db; db.reset_db(csv_dir="data/csv_nhom")`.
3. Kiểm tra: `validate_master_data()` chỉ còn 2 cảnh báo tồn kho có chủ đích (VT-005, VT-006 tồn 0).
4. Làm theo mục 6.6.5 Chương 6 để chuyển ứng dụng sang bộ dữ liệu này. Kiểm thử pytest vẫn chạy trên `tests/csv_mau`.

## Lưu ý bắt buộc
- Mọi tên doanh nghiệp, người, số liệu đều là giả định để khởi động. Nhóm phải kiểm chứng và thay các giá trị
  có ghi "Giả định – nhóm kiểm chứng" bằng số liệu có nguồn (tài liệu, catalog, khảo sát), ghi nguồn vào cột nguon_tham_khao.
- Giữ nguyên mã trạm T1–T5, mã ca CA1/CA2, mã nguyên nhân dừng D-01…D-06 và cột `vai_tro = công nhân`
  (hàm phân công lọc theo giá trị này) để mã nguồn và bộ mô phỏng chạy đúng.
- Ma trận kỹ năng (ky_nang.csv) dùng chung mẫu của ca mẫu: mỗi trạm có 2 người thành thạo mức 3 (CA1, CA2).
