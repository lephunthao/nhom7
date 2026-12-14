"""Chạy danh sách kịch bản, in DataFrame kết quả và vẽ biểu đồ so sánh tự động."""
import os
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from db import database as db
from services import equipment as E
from services import kpi as K
from services import planning as P
from services import quality as Q
from simulator import station_sim as S

T0 = "2026-11-09 08:00:00"
START_SIM = "2026-11-10 06:00:00"
START_DAY = "2026-11-10"
SEED = 1


def _fmt_vn(val, decimals=1):
    s = f"{val:,.{decimals}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def _parse_vn_num(val):
    if isinstance(val, (int, float)):
        return float(val)
    return float(str(val).strip().replace(".", "").replace(",", "."))


def _get_oee_t2(df_nk):
    t_min = df_nk["thoi_diem_bat_dau"].min()
    t_max = df_nk["thoi_diem_ket_thuc"].max()
    res = E.calc_oee("T2", t_min, t_max)
    if isinstance(res, dict):
        key = next(k for k in res if "oee" in k.lower())
        return float(res[key])
    if isinstance(res, pd.DataFrame) and not res.empty:
        col = next(c for c in res.columns if "oee" in c.lower())
        return float(res[col].iloc[0])
    return float(res)


def run_kb(rule="EDD", breakdown_prob=0.25, t2_defect_rate=0.03, seed=SEED):
    db.reset_db()

    # 1. Tạo lệnh từ toàn bộ đơn hàng
    for d in db.query_df("SELECT ma_dh FROM don_hang ORDER BY ma_dh").ma_dh:
        P.create_work_order(d, T0)

    # 2. Lập lịch theo quy tắc & lưu lịch
    plan, _ = P.schedule_orders(rule, START_DAY)
    P.save_schedule(plan)

    # 3. Phân công & phát lệnh theo thứ tự ưu tiên
    for m in db.query_df("SELECT ma_lsx FROM lenh_san_xuat ORDER BY uu_tien").ma_lsx:
        P.auto_assign(m, "CA1", START_DAY)
        P.release_order(m, T0)

    # 4. Gán tham số kịch bản vào station_sim và chạy mô phỏng
    orig_breakdown = S.BREAKDOWN_PROB
    orig_t2_defect = S.DEFECT_PROB["T2"]
    try:
        S.BREAKDOWN_PROB = breakdown_prob
        S.DEFECT_PROB["T2"] = t2_defect_rate
        S.simulate_released(START_SIM, seed=seed)
    finally:
        S.BREAKDOWN_PROB = orig_breakdown
        S.DEFECT_PROB["T2"] = orig_t2_defect

    # 5. Tổng hợp 8 chỉ số KPI thực tế từ dữ liệu mô phỏng
    summary = K.kpi_summary()
    orders_df = K.order_results()
    df_nk = db.query_df("SELECT * FROM nhat_ky_cong_doan")
    df_dm = db.query_df("SELECT * FROM dung_may")

    last_end = pd.to_datetime(df_nk["thoi_diem_ket_thuc"]).max()
    ket_thuc_cuoi = last_end.strftime("%d/%m %H:%M")

    thanh_pham_dat = summary["thanh_pham_dat"]
    ty_le_loi = f"{_fmt_vn(summary['ty_le_loi'] * 100, 2)}%"

    tre_lsx = orders_df.loc[~orders_df["dung_han"], "ma_lsx"].tolist()
    on_time_pct = summary["ty_le_dung_han"] * 100
    if tre_lsx:
        giao_dung_han = f"{_fmt_vn(on_time_pct, 1)}% ({', '.join(tre_lsx)} trễ)"
    else:
        giao_dung_han = f"{int(round(on_time_pct))}%"

    lead_time_tb = _fmt_vn(summary["lead_time_tb_phut"], 1)

    if df_dm.empty:
        tong_dung_may = 0
    elif "thoi_luong_phut" in df_dm.columns:
        tong_dung_may = int(round(df_dm["thoi_luong_phut"].sum()))
    elif "so_phut" in df_dm.columns:
        tong_dung_may = int(round(df_dm["so_phut"].sum()))
    else:
        col_bd = next(c for c in df_dm.columns if "bat_dau" in c)
        col_kt = next(c for c in df_dm.columns if "ket_thuc" in c)
        tong_dung_may = int(
            round((pd.to_datetime(df_dm[col_kt]) - pd.to_datetime(df_dm[col_bd])).dt.total_seconds().sum() / 60.0)
        )

    oee_t2 = f"{_get_oee_t2(df_nk):.3f}".replace(".", ",")

    alerts = Q.quality_alerts(threshold=0.05)
    if alerts.empty:
        canh_bao = "không"
    else:
        items = []
        for a in alerts.itertuples():
            loi = int(a.loi)
            tong = int(a.dat + a.loi)
            pct = _fmt_vn(a.ty_le_loi * 100, 1)
            items.append(f"{a.ma_tram}: {loi}/{tong} = {pct}%")
        canh_bao = "; ".join(items)

    return {
        "Kết thúc công đoạn cuối": ket_thuc_cuoi,
        "Thành phẩm đạt (trục)": thanh_pham_dat,
        "Tỷ lệ lỗi": ty_le_loi,
        "Giao đúng hạn": giao_dung_han,
        "Lead time TB (phút)": lead_time_tb,
        "Tổng dừng máy (phút)": tong_dung_may,
        "OEE T2": oee_t2,
        "Cảnh báo chất lượng (> 5%)": canh_bao,
    }


def _to_two_line_label(col_name):
    """Tự động tách tên cột dạng 'KB0 (EDD)' thành nhãn 2 dòng 'KB0<br>EDD' cho trục X."""
    if "(" in col_name and col_name.endswith(")"):
        head, tail = col_name.split("(", 1)
        return f"{head.strip()}<br>{tail[:-1].strip()}"
    return col_name


def plot_scenarios(df):
    """Vẽ biểu đồ so sánh trực tiếp từ df kết quả (tự co giãn theo số lượng & tên kịch bản)."""
    col_names = list(df.columns)
    x_labels = [_to_two_line_label(c) for c in col_names]
    # Kịch bản đầu tiên (mốc chuẩn) tô vàng, toàn bộ các kịch bản còn lại tô xanh
    colors = ["#f4b400"] + ["#1f4e96"] * (len(col_names) - 1)

    lt_minutes = [_parse_vn_num(df.loc["Lead time TB (phút)", c]) for c in col_names]
    lt_hours = [round(m / 60.0, 1) for m in lt_minutes]
    lt_text = [f"{v:.1f}".replace(".", ",") for v in lt_hours]

    downtime_mins = [int(round(_parse_vn_num(df.loc["Tổng dừng máy (phút)", c]))) for c in col_names]
    downtime_text = [str(v) for v in downtime_mins]

    fig = make_subplots(
        rows=1,
        cols=2,
        subplot_titles=(
            "Lead time trung bình (giờ)",
            "Tổng thời gian dừng máy (phút)",
        ),
        horizontal_spacing=0.14,
    )

    fig.add_trace(
        go.Bar(
            x=x_labels,
            y=lt_hours,
            text=lt_text,
            textposition="outside",
            textfont=dict(size=13, color="#222222"),
            marker_color=colors,
            cliponaxis=False,
            showlegend=False,
        ),
        row=1,
        col=1,
    )

    fig.add_trace(
        go.Bar(
            x=x_labels,
            y=downtime_mins,
            text=downtime_text,
            textposition="outside",
            textfont=dict(size=13, color="#222222"),
            marker_color=colors,
            cliponaxis=False,
            showlegend=False,
        ),
        row=1,
        col=2,
    )

    fig.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        width=max(920, 180 * len(col_names)),
        height=430,
        margin=dict(l=45, r=25, t=55, b=55),
        font=dict(family="Arial, sans-serif", size=12, color="#222222"),
    )

    for ann in fig.layout.annotations:
        ann.font = dict(size=15, color="#1f3b73")
        ann.xanchor = "left"
        ann.x = 0.0 if "Lead time" in ann.text else 0.57

    fig.update_xaxes(
        showline=True,
        linewidth=1,
        linecolor="#444444",
        ticks="outside",
        ticklen=4,
        tickcolor="#444444",
        showgrid=False,
    )
    fig.update_yaxes(
        showline=True,
        linewidth=1,
        linecolor="#444444",
        ticks="outside",
        ticklen=4,
        tickcolor="#444444",
        showgrid=False,
        rangemode="tozero",
    )
    fig.update_yaxes(range=[0, max(lt_hours) * 1.15 if lt_hours else 10], row=1, col=1)
    fig.update_yaxes(range=[0, max(downtime_mins) * 1.15 if downtime_mins else 100], row=1, col=2)

    fig.show()
    return fig


def run_and_plot(scenarios):
    """Hàm tổng hợp: nhận danh sách kịch bản -> tính bảng -> in bảng -> vẽ biểu đồ."""
    data = {name: run_kb(**params) for name, params in scenarios}
    df = pd.DataFrame(data)
    df.index.name = "Chỉ số"

    print(f"\nKết quả so sánh kịch bản (bắt đầu {START_SIM}, hạt giống {SEED})\n")
    print(df.to_string())
    plot_scenarios(df)
    return df


if __name__ == "__main__":
    # Chỉ cần sửa / thêm / bớt tại danh sách scenarios này -> Bảng và Đồ thị tự chạy theo
    scenarios = [
        ("KB0 (EDD)", dict(rule="EDD", breakdown_prob=0.25, t2_defect_rate=0.03)),
        ("KB1 (FIFO)", dict(rule="FIFO", breakdown_prob=0.25, t2_defect_rate=0.03)),
        ("KB2 (SPT)", dict(rule="SPT", breakdown_prob=0.25, t2_defect_rate=0.03)),
        ("KB3 (hỏng 75%)", dict(rule="EDD", breakdown_prob=0.75, t2_defect_rate=0.03)),
        ("KB4 (lỗi T2 8%)", dict(rule="EDD", breakdown_prob=0.25, t2_defect_rate=0.08)),
    ]
    run_and_plot(scenarios)
    