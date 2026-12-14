import os
from streamlit.testing.v1 import AppTest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def test_page_dieu_do_chan_phat_lenh_som(db):
    at = AppTest.from_file(os.path.join(ROOT, "pages", "2_Dieu_do.py"), default_timeout=60)
    at.session_state["vai_tro"] = "Kế hoạch viên"
    at.run()
    at.button[0].click().run()                                    # tạo lệnh cho 8 đơn
    [b for b in at.button if b.label == "Lưu lịch"][0].click().run()
    [b for b in at.button if b.label == "Phát lệnh"][0].click().run()
    assert "Còn 5 trạm chưa phân công công nhân" in [e.value for e in at.error]

def test_vai_tro_sai_bi_chan(db):
    at = AppTest.from_file(os.path.join(ROOT, "pages", "1_Du_lieu_nen.py"), default_timeout=60)
    at.session_state["vai_tro"] = "Công nhân vận hành"
    at.run()
    assert at.warning and "Quản trị hệ thống" in at.warning[0].value

def test_page_chat_luong_thieu_ma_loi(db):
    from db.database import query_df
    from services import execution as E, planning as P

    # 1. Tạo dữ liệu: 1 lệnh đã chạy xong công đoạn T1 để hiện form QC
    row_dh = query_df("SELECT ma_dh, so_luong FROM don_hang WHERE trang_thai = 'mới' ORDER BY ma_dh LIMIT 1").iloc[0]
    lsx = P.create_work_order(row_dh["ma_dh"])
    plan, _ = P.schedule_orders("EDD", "2026-11-10")
    P.save_schedule(plan)
    P.auto_assign(lsx, "CA1", "2026-11-10")
    P.release_order(lsx)

    log_id = E.start_operation(lsx, "T1", "2026-11-10 06:00:00")
    E.finish_operation(log_id, int(row_dh["so_luong"]), 0, "2026-11-10 06:30:00")

    # 2. Mở trang Chất lượng với vai trò Nhân viên QC
    at = AppTest.from_file(os.path.join(ROOT, "pages", "4_Chat_luong.py"), default_timeout=60)
    at.session_state["vai_tro"] = "Nhân viên QC"
    at.run()

    # 3. Đặt Số mẫu đạt = 18, Số mẫu lỗi = 2 (tổng = 20), giữ mã lỗi '(Không có lỗi)' và bấm Lưu
    at.number_input[1].set_value(18).run()
    at.number_input[2].set_value(2).run()
    [b for b in at.button if b.label == "Lưu kết quả kiểm tra"][0].click().run()

    assert at.error and any("mã lỗi" in e.value.lower() for e in at.error)