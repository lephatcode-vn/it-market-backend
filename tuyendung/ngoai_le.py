class LoiNghiepVu(Exception):
    ma = 400


class ChuaDangNhap(LoiNghiepVu):
    ma = 401


class KhongCoQuyen(LoiNghiepVu):
    ma = 403


class KhongTimThay(LoiNghiepVu):
    ma = 404
