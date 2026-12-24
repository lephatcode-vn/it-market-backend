def doi_ra_trieu(so_dong):
    return f'{so_dong / 1_000_000:g}'.replace('.', ',')


def hien_thi_luong(lo, hi):
    if lo and hi:
        if lo == hi:
            return f'{doi_ra_trieu(lo)} triệu đồng'
        return f'{doi_ra_trieu(lo)} - {doi_ra_trieu(hi)} triệu đồng'
    if lo:
        return f'Từ {doi_ra_trieu(lo)} triệu đồng'
    if hi:
        return f'Tới {doi_ra_trieu(hi)} triệu đồng'
    return 'Thỏa thuận'
