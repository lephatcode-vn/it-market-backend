from .ngoai_le import LoiNghiepVu

LUONG_TOI_DA = 1_000_000_000


def doc_chuoi(gia_tri, ten, toi_da=None):
    """Kiểm tra một ô chữ và cắt khoảng trắng thừa hai đầu.

    Input: gia_tri lấy từ request, ten là tên trường để ghi vào câu báo lỗi,
        toi_da là số ký tự tối đa (không truyền thì không giới hạn).
    Output: chuỗi đã cắt gọn. Để trống, quá dài hoặc không phải chuỗi thì báo
        LoiNghiepVu.
    """
    if not isinstance(gia_tri, str) or not gia_tri.strip():
        raise LoiNghiepVu(f'{ten} phải là chuỗi và không được để trống')
    chuoi = gia_tri.strip()
    if toi_da and len(chuoi) > toi_da:
        raise LoiNghiepVu(f'{ten} dài tối đa {toi_da} ký tự')
    return chuoi


def doc_so(gia_tri, ten, nho, lon):
    """Đọc một số nguyên và xem có nằm trong khoảng cho phép không.

    Input: gia_tri là int hoặc str (tham số trên URL lúc nào cũng là chuỗi),
        ten là tên trường, nho và lon là hai đầu của khoảng.
    Output: số đã đổi sang int, không hợp lệ thì báo LoiNghiepVu.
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
    """Như doc_so, nhưng dùng cho trường được phép để trống như lương.

    Input: giống doc_so, riêng gia_tri có thể là None.
    Output: int, hoặc None nếu gia_tri là None.
    """
    return None if gia_tri is None else doc_so(gia_tri, ten, nho, lon)


def doc_danh_sach(gia_tri, ten):
    """Kiểm tra một danh sách chuỗi, ví dụ các kỹ năng trong hồ sơ.

    Input: gia_tri lấy từ request, ten là tên trường.
    Output: list chuỗi đã cắt gọn. Không phải list, hoặc có phần tử hỏng, thì
        báo LoiNghiepVu.
    """
    if not isinstance(gia_tri, list):
        raise LoiNghiepVu(f'{ten} phải là một danh sách')
    return [doc_chuoi(x, f'Mỗi phần tử của {ten}') for x in gia_tri]


def can_co(du_lieu, *cac_truong):
    """Bảo đảm người dùng gửi đủ các trường bắt buộc.

    Input: du_lieu là dict đọc từ JSON, theo sau là tên từng trường cần có.
    Output: không trả về gì, thiếu thì báo LoiNghiepVu kèm tên trường thiếu.
    """
    thieu = [t for t in cac_truong if t not in du_lieu]
    if thieu:
        raise LoiNghiepVu(f'Thiếu trường: {", ".join(thieu)}')
