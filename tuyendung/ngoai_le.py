class LoiNghiepVu(Exception):
    """Lỗi do người dùng gửi sai, các lỗi bên dưới đều kế thừa từ đây."""

    ma = 400


class ChuaDangNhap(LoiNghiepVu):
    """Chưa đăng nhập, hoặc token sai hay hết hạn."""

    ma = 401


class KhongCoQuyen(LoiNghiepVu):
    """Đăng nhập rồi nhưng vai trò không được làm việc này."""

    ma = 403


class KhongTimThay(LoiNghiepVu):
    """Thứ người dùng hỏi không có trong CSDL."""

    ma = 404
