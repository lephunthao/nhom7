
"""M7 Báo cáo KPI và xuất báo cáo về ERP."""

from db.database import fetch_one, query_df
from services import planning as P
from services.common import minutes_between, to_dt


def order_results():
    """Thống kê kết quả các lệnh sản xuất đã hoàn thành."""

    df = query_df("""
        SELECT
            l.ma_lsx,
            l.ma_dh,
            d.ma_kh,
            l.ma_san_pham,
            l.so_luong_ke_hoach,
            l.so_luong_dat,
            l.so_luong_loi,
            d.ngay_giao,

            (
                SELECT MIN(n.thoi_diem_bat_dau)
                FROM nhat_ky_cong_doan n
                WHERE n.ma_lsx = l.ma_lsx
            ) AS bat_dau,

            (
                SELECT MAX(n.thoi_diem_ket_thuc)
                FROM nhat_ky_cong_doan n
                WHERE n.ma_lsx = l.ma_lsx
            ) AS ket_thuc

        FROM lenh_san_xuat l
        JOIN don_hang d ON d.ma_dh = l.ma_dh

        WHERE l.trang_thai IN (?, ?)
    """, (P.HOAN_THANH, P.DA_DONG))

    if df.empty:
        return df

    # Tính thời gian hoàn thành
    df["lead_time_phut"] = [
        minutes_between(a, b) if a and b else 0
        for a, b in zip(df["bat_dau"], df["ket_thuc"])
    ]

    # Kiểm tra giao đúng hạn
    def check_due(end, due):
        if not end or not due:
            return False
        return to_dt(end) <= to_dt(due).replace(
            hour=22, minute=0, second=0
        )

    df["dung_han"] = [
        check_due(k, g)
        for k, g in zip(df["ket_thuc"], df["ngay_giao"])
    ]

    return df


def kpi_summary():
    """Các chỉ số tổng hợp cho dashboard."""

    # 1. Số lượng lệnh theo trạng thái
    status_df = query_df("""
        SELECT trang_thai, COUNT(*) AS n
        FROM lenh_san_xuat
        GROUP BY trang_thai
    """)

    by_status = dict(
        zip(status_df["trang_thai"], status_df["n"])
    )

    # 2. Tổng thành phẩm đạt tại trạm cuối
    prod = fetch_one("""
        SELECT
            COALESCE(SUM(n.so_luong_dat), 0) AS dat
        FROM nhat_ky_cong_doan n
        WHERE n.ma_tram = (
            SELECT ma_tram
            FROM tram
            ORDER BY thu_tu_tren_day_chuyen DESC
            LIMIT 1
        )
        AND n.thoi_diem_ket_thuc IS NOT NULL
    """)

    # 3. Tỷ lệ lỗi
    all_loi = fetch_one("""
        SELECT
            COALESCE(SUM(so_luong_loi), 0) AS loi,
            COALESCE(SUM(so_luong_dat + so_luong_loi), 0) AS tong
        FROM nhat_ky_cong_doan
        WHERE thoi_diem_ket_thuc IS NOT NULL
    """)

    # 4. Kết quả các lệnh đã hoàn thành
    res = order_results()

    # 5. Trả kết quả KPI
    return {
        "lenh_theo_trang_thai": by_status,

        "thanh_pham_dat": int(prod["dat"]),

        "ty_le_loi": (
            round(all_loi["loi"] / all_loi["tong"], 4)
            if all_loi["tong"] > 0 else 0.0
        ),

        "ty_le_dung_han": (
            round(float(res["dung_han"].mean()), 4)
            if not res.empty else None
        ),

        "lead_time_tb_phut": (
            round(float(res["lead_time_phut"].mean()), 1)
            if not res.empty else None
        ),
    }


def export_erp_report(path):
    """Xuất báo cáo sản xuất sang ERP giả lập."""

    df = order_results()

    use = query_df("""
        SELECT
            g.ma_lsx,
            l.ma_vat_tu,
            SUM(g.so_luong) AS tieu_hao
        FROM giao_dich_kho g
        JOIN lo_vat_tu l ON l.ma_lo = g.ma_lo
        WHERE g.loai = 'xuất'
        GROUP BY g.ma_lsx, l.ma_vat_tu
    """)

    if not df.empty and not use.empty:

        pivot = use.pivot(
            index="ma_lsx",
            columns="ma_vat_tu",
            values="tieu_hao"
        ).reset_index()

        df = df.merge(
            pivot,
            on="ma_lsx",
            how="left"
        )

    df.to_csv(
        path,
        index=False,
        encoding="utf-8-sig"
    )

    return df
