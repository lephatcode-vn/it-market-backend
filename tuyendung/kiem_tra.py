from .ngoai_le import LoiNghiepVu

LUONG_TOI_DA = 1_000_000_000


def doc_chuoi(gia_tri, ten, toi_da=None):
    """Kiểm tra chuỗi người dùng gửi lên.

    Input: gia_tri là giá trị cần kiểm tra, ten (str) là tên trường để báo lỗi,
        toi_da (int) là số ký tự tối đa, None là không giới hạn.
    Output: str đã bỏ khoảng trắng hai đầu; rỗng, sai kiểu hoặc quá dài thì báo
        LoiNghiepVu.
    """
    if not isinstance(gia_tri, str) or not gia_tri.strip():
        raise LoiNghiepVu(f'{ten} phải là chuỗi và không được để trống')
    chuoi = gia_tri.strip()
    if toi_da and len(chuoi) > toi_da:
        raise LoiNghiepVu(f'{ten} dài tối đa {toi_da} ký tự')
    return chuoi


def doc_so(gia_tri, ten, nho, lon):
    """Kiểm tra số nguyên người dùng gửi lên.

    Input: gia_tri (int hoặc str, vì tham số trên URL luôn là chuỗi), ten (str)
        là tên trường, nho và lon (int) là khoảng cho phép.
    Output: int nằm trong khoảng; không đúng thì báo LoiNghiepVu.
    """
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
    """Giống doc_so nhưng cho phép bỏ trống.

    Input: gia_tri (int, str hoặc None), ten (str), nho và lon (int).
    Output: int nằm trong khoảng, hoặc None nếu gia_tri là None.
    """
    return None if gia_tri is None else doc_so(gia_tri, ten, nho, lon)


def doc_danh_sach(gia_tri, ten):
    """Kiểm tra danh sách chuỗi người dùng gửi lên.

    Input: gia_tri là giá trị cần kiểm tra, ten (str) là tên trường.
    Output: list các str; sai kiểu thì báo LoiNghiepVu.
    """
    if not isinstance(gia_tri, list):
        raise LoiNghiepVu(f'{ten} phải là một danh sách')
    return [doc_chuoi(x, f'Mỗi phần tử của {ten}') for x in gia_tri]


def can_co(du_lieu, *cac_truong):
    """Kiểm tra dữ liệu gửi lên có đủ trường bắt buộc.

    Input: du_lieu (dict), cac_truong là tên các trường phải có.
    Output: không trả về; thiếu trường thì báo LoiNghiepVu.
    """
    thieu = [t for t in cac_truong if t not in du_lieu]
    if thieu:
        raise LoiNghiepVu(f'Thiếu trường: {", ".join(thieu)}')
