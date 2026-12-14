import streamlit as st
import plotly.express as px
from datetime import date

from ui import require_role, show_error  # noqa: F401
from services import planning as P
from db.database import query_df

st.set_page_config(page_title="Điều độ", layout="wide")
require_role("Kế hoạch viên", "Tổ trưởng ca")
st.title("M2 Lệnh sản xuất và điều độ")

# TODO Buổi 3: xây dựng trang theo thiết kế giao diện (Bước 5, mục 5):
# 1. Bảng đơn hàng trạng thái 'mới' + nút 'Tạo lệnh' gọi P.create_work_order
# 2. Chọn ngày bắt đầu; bảng so sánh quy tắc P.compare_rules
# 3. st.radio chọn FIFO/EDD/SPT; P.schedule_orders; biểu đồ Gantt plotly px.timeline (y = trạm, màu = lệnh)
# 4. Nút 'Lưu lịch' gọi P.save_schedule
# 5. Chọn lệnh Đã lập lịch: bảng P.material_requirements, chọn ca, nút 'Tự phân công' (P.auto_assign), nút 'Phát lệnh' (P.release_order)
# Gọi hàm nghiệp vụ qua show_error(...) để lỗi quy tắc hiện thành thông báo.

st.info("Trang đang xây dựng (Buổi 3).")
st.subheader("1. Đơn hàng chờ lập lệnh")
new = query_df("SELECT * FROM don_hang WHERE trang_thai = 'mới' ORDER BY ngay_giao")
st.dataframe(new, width="stretch", hide_index=True)
if not new.empty and st.button("Tạo lệnh cho tất cả đơn mới"):
    for m in new.ma_dh:
        show_error(P.create_work_order, m)
    st.rerun()

st.subheader("2. Lập lịch")
start = st.date_input("Ngày bắt đầu sản xuất", date(2026, 11, 10))
st.dataframe(P.compare_rules(str(start)), width="stretch", hide_index=True)
rule = st.radio("Quy tắc điều độ", list(P.RULES),
                format_func=lambda r: f"{r}: {P.RULES[r]}", horizontal=True)
plan, summ = P.schedule_orders(rule, str(start))
if plan.empty:
    st.info("Không có lệnh cần lập lịch")
else:
    fig = px.timeline(plan, x_start="bat_dau", x_end="ket_thuc", y="ma_tram", color="ma_lsx",
                      category_orders={"ma_tram": ["T1", "T2", "T3", "T4", "T5"]})
    st.plotly_chart(fig, width="stretch")
    st.dataframe(summ, width="stretch", hide_index=True)
    if st.button("Lưu lịch"):
        if show_error(P.save_schedule, plan) is not None:   # chỉ tải lại khi lưu thành công
            st.rerun()

st.subheader("3. Phân công và phát lệnh")
sched = query_df("SELECT ma_lsx, ma_san_pham, so_luong_ke_hoach, uu_tien, bat_dau_kh FROM lenh_san_xuat"
                 " WHERE trang_thai = ? ORDER BY uu_tien", (P.DA_LAP_LICH,))
st.dataframe(sched, width="stretch", hide_index=True)
if not sched.empty:
    m = st.selectbox("Lệnh", sched.ma_lsx)
    st.dataframe(P.material_requirements(m), width="stretch", hide_index=True)
    ca = st.selectbox("Ca", ["CA1", "CA2"])
    c1, c2 = st.columns(2)
    if c1.button("Tự phân công"):
        show_error(P.auto_assign, m, ca, str(start))
    if c2.button("Phát lệnh"):
        if show_error(P.release_order, m) is not None:   # thành công mới tải lại trang
            st.rerun()
    st.dataframe(query_df("SELECT * FROM phan_cong WHERE ma_lsx = ?", (m,)), hide_index=True)
    