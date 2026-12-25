def doi_ra_trieu(so_dong):
    """Đổi số tiền từ đồng ra triệu đồng.

    Input: so_dong (int) là số tiền tính bằng đồng.
    Output: str số triệu, dùng dấu phẩy thập phân, ví dụ "12,5".
    """
    return f'{so_dong / 1_000_000:g}'.replace('.', ',')


def hien_thi_luong(lo, hi):
    """Viết mức lương thành chữ cho dễ đọc.

    Input: lo và hi (int hoặc None) là lương thấp nhất và cao nhất, tính bằng
        đồng.
    Output: str như "10 - 15 triệu đồng", thiếu cả hai mức thì là "Thỏa thuận".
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
