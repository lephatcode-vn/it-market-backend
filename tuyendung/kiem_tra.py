from .ngoai_le import LoiNghiepVu

LUONG_TOI_DA = 1_000_000_000


def doc_chuoi(gia_tri, ten, toi_da=None):
    """Trả về chuỗi đã bỏ khoảng trắng thừa, rỗng hoặc sai kiểu thì báo lỗi."""
    if not isinstance(gia_tri, str) or not gia_tri.strip():
        raise LoiNghiepVu(f'{ten} phải là chuỗi và không được để trống')
    chuoi = gia_tri.strip()
    if toi_da and len(chuoi) > toi_da:
        raise LoiNghiepVu(f'{ten} dài tối đa {toi_da} ký tự')
    return chuoi


def doc_so(gia_tri, ten, nho, lon):
    """Nhận số nguyên hoặc chuỗi số (tham số trên URL luôn là chuỗi)."""
    loi = LoiNghiepVu(f'{ten} phải là số nguyên từ {nho} đến {lon}')
    # True cũng là int trong Python nên phải so đúng kiểu
    if type(gia_tri) not in (int, str):
        raise loi
    try:
        so = int(gia_tri)
    except ValueError:
        raise loi
    if not nho <= so <= lon:
        raise loi
    return so


def doc_so_hoac_rong(gia_tri, ten, nho, lon):
    return None if gia_tri is None else doc_so(gia_tri, ten, nho, lon)


def doc_danh_sach(gia_tri, ten):
    if not isinstance(gia_tri, list):
        raise LoiNghiepVu(f'{ten} phải là một danh sách')
    return [doc_chuoi(x, f'Mỗi phần tử của {ten}') for x in gia_tri]


def can_co(du_lieu, *cac_truong):
    thieu = [t for t in cac_truong if t not in du_lieu]
    if thieu:
        raise LoiNghiepVu(f'Thiếu trường: {", ".join(thieu)}')
