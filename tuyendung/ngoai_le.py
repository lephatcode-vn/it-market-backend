class LoiNghiepVu(Exception):
    """Lỗi do dữ liệu người dùng gửi lên, là lớp cha của các lỗi khác."""

    ma = 400


class ChuaDangNhap(LoiNghiepVu):
    """Lỗi khi chưa đăng nhập hoặc token không dùng được."""

    ma = 401


class KhongCoQuyen(LoiNghiepVu):
    """Lỗi khi đã đăng nhập nhưng vai trò không được phép."""

    ma = 403


class KhongTimThay(LoiNghiepVu):
    """Lỗi khi không có dữ liệu được yêu cầu."""

    ma = 404
