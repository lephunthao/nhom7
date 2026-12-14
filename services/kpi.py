"""M7 Báo cáo KPI và xuất báo cáo về ERP."""
from db.database import fetch_one, query_df
from services import planning as P
from services.common import minutes_between, to_dt


def order_results():
    """Mỗi lệnh đã xong: thời điểm bắt đầu T1, kết thúc T5, lead time, đúng hạn hay không."""
    # TODO Buổi 5: viết hàm order_results theo danh mục hàm (Bước 5, mục 4).
    df = query_df("""SELECT l.ma_lsx, l.ma_dh, d.ma_kh, l.ma_san_pham, l.so_luong_ke_hoach, l.so_luong_dat,
                     l.so_luong_loi, d.ngay_giao,
                     (SELECT MIN(thoi_diem_bat_dau) FROM nhat_ky_cong_doan n WHERE n.ma_lsx = l.ma_lsx) AS bat_dau,
                     (SELECT MAX(thoi_diem_ket_thuc) FROM nhat_ky_cong_doan n WHERE n.ma_lsx = l.ma_lsx) AS ket_thuc
                     FROM lenh_san_xuat l JOIN don_hang d ON d.ma_dh = l.ma_dh
                     WHERE l.trang_thai IN (?, ?)""", (P.HOAN_THANH, P.DA_DONG))
    if df.empty:
        return df
    df["lead_time_phut"] = [round(minutes_between(a, b), 1) for a, b in zip(df.bat_dau, df.ket_thuc)]
    df["dung_han"] = [to_dt(k) <= to_dt(g).replace(hour=22) for k, g in zip(df.ket_thuc, df.ngay_giao)]
    return df

def kpi_summary():
    """Các chỉ số tổng hợp cho dashboard."""
    # TODO Buổi 5: viết hàm kpi_summary theo danh mục hàm (Bước 5, mục 4).
    by_status = dict(query_df("SELECT trang_thai, COUNT(*) n FROM lenh_san_xuat GROUP BY trang_thai").values)
    prod = fetch_one("SELECT COALESCE(SUM(so_luong_dat),0) dat, COALESCE(SUM(so_luong_loi),0) loi"
                     " FROM nhat_ky_cong_doan WHERE ma_tram = (SELECT ma_tram FROM tram"
                     " ORDER BY thu_tu_tren_day_chuyen DESC LIMIT 1)")      # đầu ra trạm cuối
    all_loi = fetch_one("SELECT COALESCE(SUM(so_luong_loi),0) loi,"
                        " COALESCE(SUM(so_luong_dat+so_luong_loi),0) tong"
                        " FROM nhat_ky_cong_doan WHERE thoi_diem_ket_thuc IS NOT NULL")
    res = order_results()
    return {
        "lenh_theo_trang_thai": by_status,
        "thanh_pham_dat": int(prod["dat"]),
        "ty_le_loi": round(all_loi["loi"] / all_loi["tong"], 4) if all_loi["tong"] else 0.0,
        "ty_le_dung_han": round(float(res.dung_han.mean()), 4) if not res.empty else None,
        "lead_time_tb_phut": round(float(res.lead_time_phut.mean()), 1) if not res.empty else None,
    }



def export_erp_report(path):
    """Xuất báo cáo sản lượng, tiêu hao về ERP giả lập (CSV UTF-8)."""
    # TODO Buổi 5: viết hàm export_erp_report theo danh mục hàm (Bước 5, mục 4).
    df = order_results()
    use = query_df("""SELECT g.ma_lsx, l.ma_vat_tu, SUM(g.so_luong) AS tieu_hao FROM giao_dich_kho g
                      JOIN lo_vat_tu l ON l.ma_lo = g.ma_lo WHERE g.loai = 'xuất'
                      GROUP BY g.ma_lsx, l.ma_vat_tu""")
    if not df.empty:
        df = df.merge(use.pivot(index="ma_lsx", columns="ma_vat_tu", values="tieu_hao").reset_index(),
                      how="left")                     # mỗi vật tư thành một cột
    df.to_csv(path, index=False, encoding="utf-8")
    return df

