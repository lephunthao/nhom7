import plotly.express as px
import streamlit as st

from db.database import query_df
from services import equipment as E
from services.common import now_str
from ui import require_role, show_error

st.set_page_config(page_title="Thiết bị, OEE", layout="wide")
require_role("Tổ trưởng ca")
st.title("M6 Thiết bị, dừng máy và OEE")

# 1. Ghi sự cố dừng máy thủ công
with st.expander("Ghi dừng máy"):
    with st.form("form_dung_may"):
        tb_df = query_df("SELECT ma_tb, ten_tb, ma_tram FROM thiet_bi ORDER BY ma_tb")
        nn_df = query_df("SELECT ma_nguyen_nhan, ten FROM nguyen_nhan_dung ORDER BY ma_nguyen_nhan")
        lsx_df = query_df("SELECT ma_lsx FROM lenh_san_xuat ORDER BY ma_lsx DESC")

        c1, c2 = st.columns(2)
        ma_tb = c1.selectbox(
            "Thiết bị",
            tb_df["ma_tb"],
            format_func=lambda x: f"{x} ({tb_df.loc[tb_df.ma_tb == x, 'ma_tram'].iloc[0]})",
        )
        ma_nn = c2.selectbox(
            "Nguyên nhân dừng",
            nn_df["ma_nguyen_nhan"],
            format_func=lambda x: f"{x} - {nn_df.loc[nn_df.ma_nguyen_nhan == x, 'ten'].iloc[0]}",
        )

        c3, c4 = st.columns(2)
        bat_dau = c3.text_input("Thời điểm bắt đầu (YYYY-MM-DD HH:MM:SS)", value=now_str())
        ket_thuc = c4.text_input("Thời điểm kết thúc (YYYY-MM-DD HH:MM:SS)", value=now_str())

        ds_lsx = [""] + lsx_df["ma_lsx"].tolist()
        ma_lsx = st.selectbox("Lệnh sản xuất liên quan (tùy chọn)", ds_lsx)
        ghi_chu = st.text_input("Ghi chú")

        if st.form_submit_button("Lưu sự cố"):
            res = show_error(
                E.record_downtime,
                ma_tb,
                bat_dau,
                ket_thuc,
                ma_nn,
                ma_lsx if ma_lsx else None,
                ghi_chu if ghi_chu else None,
            )
            if res is not None:
                st.success("Đã ghi nhận dừng máy")
                st.rerun()

# 2. Tính và vẽ biểu đồ OEE 5 trạm
tu_def, den_def = E.production_window()
c_tu, c_den = st.columns(2)
tu = c_tu.text_input("Từ", value=tu_def or "2026-11-10 06:00:00")
den = c_den.text_input("Đến", value=den_def or "2026-11-12 22:14:33")

if tu and den:
    oee_df = E.oee_all(tu, den)
    if not oee_df.empty:
        melted = oee_df.melt(
            id_vars=["ma_tram"],
            value_vars=["A", "P", "Q", "OEE"],
            var_name="variable",
            value_name="value",
        )
        fig = px.bar(
            melted,
            x="ma_tram",
            y="value",
            color="variable",
            barmode="group",
            range_y=[0, 1.05],
        )
        st.plotly_chart(fig, width="stretch")
        st.dataframe(oee_df, width="stretch", hide_index=True)

# 3. Bảng tổng hợp thời gian dừng theo nguyên nhân
st.subheader("Thời gian dừng theo nguyên nhân")
st.dataframe(E.downtime_summary(), width="stretch", hide_index=True)