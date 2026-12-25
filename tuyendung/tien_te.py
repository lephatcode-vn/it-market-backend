def doi_ra_trieu(so_dong):
    """Đổi tiền từ đồng ra triệu cho gọn.

    Input: so_dong là số tiền tính bằng đồng, ví dụ 12500000.
    Output: chuỗi số triệu theo cách viết Việt Nam, ví dụ "12,5".
    """
    return f'{so_dong / 1_000_000:g}'.replace('.', ',')


def hien_thi_luong(lo, hi):
    """Viết khoảng lương thành câu chữ như trên các trang tuyển dụng.

    Input: lo và hi là lương thấp nhất, cao nhất (đồng), không rõ thì là None.
    Output: chuỗi như "10 - 15 triệu đồng" hay "Từ 20 triệu đồng", không có
        mức nào thì là "Thỏa thuận".
    """
    if lo and hi:
        if lo == hi:
            return f'{doi_ra_trieu(lo)} triệu đồng'
        return f'{doi_ra_trieu(lo)} - {doi_ra_trieu(hi)} triệu đồng'
    if lo:
        return f'Từ {doi_ra_trieu(lo)} triệu đồng'
    if hi:
        return f'Tới {doi_ra_trieu(hi)} triệu đồng'
    return 'Thỏa thuận'
