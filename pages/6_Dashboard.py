import os

import plotly.express as px
import streamlit as st

from db.database import BASE_DIR
from services import equipment as E, kpi as K, quality as Q
from ui import require_role, show_error


st.set_page_config(
    page_title="M7 Dashboard KPI",
    page_icon="📊",
    layout="wide"
)

require_role("Quản đốc")

# =========================
# TIÊU ĐỀ
# =========================

st.title("M7 – DASHBOARD KPI")
st.caption("Tổng quan hoạt động sản xuất xưởng may áo sơ mi")

st.divider()


# =========================
# 1. CÁC THẺ KPI
# =========================

st.subheader("1. Tổng quan hiệu quả sản xuất")

k = K.kpi_summary()

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Thành phẩm đạt",
    f"{k['thanh_pham_dat']:,}",
    help="Tổng số sản phẩm đạt chất lượng"
)

c2.metric(
    "Tỷ lệ lỗi",
    f"{k['ty_le_loi']:.1%}",
    help="Tỷ lệ sản phẩm lỗi"
)

c3.metric(
    "Giao đúng hạn",
    "-" if k["ty_le_dung_han"] is None
    else f"{k['ty_le_dung_han']:.0%}",
    help="Tỷ lệ đơn hàng giao đúng hạn"
)

c4.metric(
    "Lead time TB",
    "-" if k["lead_time_tb_phut"] is None
    else f"{k['lead_time_tb_phut'] / 60:.1f} giờ",
    help="Thời gian trung bình hoàn thành một lệnh"
)

st.divider()


# =========================
# 2. BIỂU ĐỒ SỐ LỆNH THEO TRẠNG THÁI
# =========================

st.subheader("2. Tình hình lệnh sản xuất")

lenh = k["lenh_theo_trang_thai"]

if lenh is not None and lenh:
    st.bar_chart(
        lenh,
        x_label="Trạng thái",
        y_label="Số lượng lệnh"
    )
else:
    st.info("Chưa có dữ liệu lệnh sản xuất.")


st.divider()


# =========================
# 3. BIỂU ĐỒ OEE THEO TRẠM
# =========================

st.subheader("3. Hiệu suất thiết bị theo trạm")

tu, den = E.production_window()

if tu:
    oee = E.oee_all(tu, den)

    if oee is not None and not oee.empty:
        fig_oee = px.bar(
            oee,
            x="ma_tram",
            y="OEE",
            title="Chỉ số OEE tại các trạm sản xuất",
            range_y=[0, 1],
            text_auto=".1%"
        )

        fig_oee.update_layout(
            xaxis_title="Trạm sản xuất",
            yaxis_title="OEE",
            yaxis_tickformat=".0%",
            height=400
        )

        st.plotly_chart(
            fig_oee,
            width="stretch"
        )

        st.dataframe(
            oee,
            width="stretch",
            hide_index=True
        )
    else:
        st.info("Chưa có dữ liệu OEE.")
else:
    st.info("Chưa có khoảng thời gian sản xuất để tính OEE.")


st.divider()


# =========================
# 4. TỶ LỆ LỖI THEO TRẠM
# =========================

st.subheader("4. Chất lượng sản phẩm")

defect = Q.defect_rate_by_station()

if defect is not None and not defect.empty:
    st.dataframe(
        defect,
        width="stretch",
        hide_index=True
    )
else:
    st.info("Chưa có dữ liệu kiểm tra chất lượng.")


st.divider()


# =========================
# 5. KẾT QUẢ TỪNG LỆNH SẢN XUẤT
# =========================

st.subheader("5. Kết quả thực hiện lệnh sản xuất")

res = K.order_results()

if res is not None and not res.empty:
    st.dataframe(
        res,
        width="stretch",
        hide_index=True
    )
else:
    st.info("Chưa có lệnh sản xuất hoàn thành để thống kê.")


st.divider()


# =========================
# 6. XUẤT BÁO CÁO ERP
# =========================

st.subheader("6. Xuất báo cáo ERP")

st.write(
    "Xuất dữ liệu tổng hợp kết quả sản xuất "
    "để phục vụ theo dõi và quản lý trên hệ thống ERP."
)

if st.button(
    "📥 Xuất báo cáo về ERP (CSV)",
    type="primary"
):
    path = os.path.join(
        BASE_DIR,
        "data",
        "bao_cao_erp.csv"
    )

    os.makedirs(os.path.dirname(path), exist_ok=True)

    show_error(K.export_erp_report, path)

    if os.path.exists(path):
        st.success("Đã xuất báo cáo ERP thành công!")

        with open(path, "rb") as f:
            st.download_button(
                label="Tải báo cáo CSV",
                data=f,
                file_name="bao_cao_erp.csv",
                mime="text/csv"
            )
                mime="text/csv"
            )