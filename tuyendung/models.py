from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models

from .tien_te import hien_thi_luong


class TinhThanh(models.Model):
    """Tỉnh, thành phố nơi làm việc của tin."""

    ten = models.CharField(max_length=50, unique=True)

    def __str__(self):
        """Hiển thị đối tượng dưới dạng chữ, dùng ở trang admin.

        Input: không có.
        Output: str tên tỉnh.
        """
        return self.ten


class CongTy(models.Model):
    """Công ty đăng tin tuyển dụng."""

    ten = models.CharField(max_length=300, unique=True)

    def __str__(self):
        """Hiển thị đối tượng dưới dạng chữ, dùng ở trang admin.

        Input: không có.
        Output: str tên công ty.
        """
        return self.ten


class KyNang(models.Model):
    """Kỹ năng mà tin yêu cầu hoặc người dùng có."""

    ten = models.CharField(max_length=50, unique=True)

    def __str__(self):
        """Hiển thị đối tượng dưới dạng chữ, dùng ở trang admin.

        Input: không có.
        Output: str tên kỹ năng.
        """
        return self.ten


class NganhNghe(models.Model):
    """Ngành nghề, trỏ về ngành cha để tạo thành cây nhiều cấp."""

    ten = models.CharField(max_length=100, unique=True)
    cha = models.ForeignKey(
        'self',
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='con',
    )

    def __str__(self):
        """Hiển thị đối tượng dưới dạng chữ, dùng ở trang admin.

        Input: không có.
        Output: str tên ngành.
        """
        return self.ten

    def dem_tin(self):
        """Đếm số tin của ngành này và mọi ngành con.

        Input: không có.
        Output: int số tin.
        """
        return self.tins.count() + sum(
            c.dem_tin() for c in self.con.all()
        )

    def lay_ma(self):
        """Lấy mã của ngành này và mọi ngành con.

        Input: không có.
        Output: list các mã ngành (int).
        """
        ma = [self.id]
        for c in self.con.all():
            ma += c.lay_ma()
        return ma

    def duong_dan(self):
        """Đi ngược lên cha để lấy đường dẫn của ngành.

        Input: không có.
        Output: list tên ngành (str) từ gốc xuống ngành này.
        """
        if self.cha is None:
            return [self.ten]
        return self.cha.duong_dan() + [self.ten]

    def to_dict(self):
        """Đổi ngành và các ngành con thành dict để trả JSON.

        Input: không có.
        Output: dict gồm id, ten, so_tin và con.
        """
        return {
            'id': self.id,
            'ten': self.ten,
            'so_tin': self.dem_tin(),
            'con': [c.to_dict() for c in self.con.all()],
        }


class QuanLyNguoiDung(UserManager):
    """Quản lý việc tạo tài khoản, để superuser luôn là quản trị viên."""

    # createsuperuser không hỏi vai_tro, không gán ở đây thì tài khoản
    # vào được /admin/ nhưng gọi API quản trị lại bị 403
    def create_superuser(self, username, *args, **kwargs):
        """Tạo superuser có sẵn vai trò quản trị viên.

        Input: username (str), args và kwargs là các trường còn lại như email,
            password.
        Output: NguoiDung vừa tạo.
        """
        kwargs.setdefault('vai_tro', NguoiDung.QUAN_TRI)
        return super().create_superuser(username, *args, **kwargs)


class NguoiDung(AbstractUser):
    """Tài khoản người dùng, thêm họ tên, vai trò và kỹ năng."""

    THANH_VIEN = 'thanh_vien'
    QUAN_TRI = 'quan_tri'
    VAI_TRO = {THANH_VIEN: 'Thành viên', QUAN_TRI: 'Quản trị viên'}

    ho_ten = models.CharField(max_length=100)
    vai_tro = models.CharField(
        max_length=20, choices=VAI_TRO, default=THANH_VIEN
    )
    ky_nangs = models.ManyToManyField(KyNang, blank=True)

    objects = QuanLyNguoiDung()

    def to_dict(self):
        """Đổi tài khoản thành dict để trả JSON.

        Input: không có.
        Output: dict thông tin tài khoản, không có mật khẩu.
        """
        return {
            'id': self.id,
            'ten_dang_nhap': self.username,
            'ho_ten': self.ho_ten,
            'vai_tro': self.vai_tro,
            'hoat_dong': self.is_active,
            'ky_nang': [k.ten for k in self.ky_nangs.all()],
        }


class TinTuyenDung(models.Model):
    """Tin tuyển dụng, bảng chính của đồ án."""

    # mã trong bộ TiniX, tin thêm qua API thì để trống
    ma_goc = models.IntegerField(unique=True, null=True, blank=True)
    tieu_de = models.CharField(max_length=300)
    cong_ty = models.ForeignKey(CongTy, on_delete=models.PROTECT)
    tinh = models.ForeignKey(TinhThanh, on_delete=models.PROTECT)
    nganh = models.ForeignKey(
        NganhNghe, on_delete=models.PROTECT, related_name='tins'
    )
    ky_nangs = models.ManyToManyField(KyNang, through='TinKyNang')
    luong_min = models.BigIntegerField(null=True, blank=True)
    luong_max = models.BigIntegerField(null=True, blank=True)
    # tính bằng tháng, rỗng nghĩa là tin không nói rõ
    kinh_nghiem = models.IntegerField(null=True, blank=True)
    nam = models.IntegerField()
    mo_ta = models.TextField()
    yeu_cau = models.TextField(blank=True)

    class Meta:
        """Khai báo chỉ mục cho bảng tin."""

        # có chỉ mục theo năm thì SQL Server không phải sắp xếp lại cả
        # bảng để lấy 10 tin mới nhất ở GET /api/tin/
        indexes = [
            models.Index(fields=['-nam', 'id'], name='tin_theo_nam'),
            models.Index(
                fields=['-luong_max', 'id'], name='tin_theo_luong'
            ),
        ]

    # views.kem_ky_nang() điền sẵn khi cần kỹ năng của rất nhiều tin
    tap_ky_nang = None

    def __str__(self):
        """Hiển thị đối tượng dưới dạng chữ, dùng ở trang admin.

        Input: không có.
        Output: str tiêu đề tin.
        """
        return self.tieu_de

    def ten_ky_nang(self):
        """Lấy tên các kỹ năng của tin.

        Input: không có.
        Output: set tên kỹ năng (str).
        """
        if self.tap_ky_nang is not None:
            return self.tap_ky_nang
        return {k.ten for k in self.ky_nangs.all()}

    def to_dict(self):
        """Đổi tin thành dict để trả JSON.

        Input: không có.
        Output: dict thông tin chính, không có mô tả và yêu cầu.
        """
        return {
            'id': self.id,
            'tieu_de': self.tieu_de,
            'cong_ty': self.cong_ty.ten,
            'tinh': self.tinh.ten,
            'nganh': self.nganh.ten,
            'luong_min': self.luong_min,
            'luong_max': self.luong_max,
            'luong_hien_thi': hien_thi_luong(
                self.luong_min, self.luong_max
            ),
            'kinh_nghiem_thang': self.kinh_nghiem,
            'nam': self.nam,
        }


class TinKyNang(models.Model):
    """Bảng nối, cho biết tin nào cần kỹ năng nào."""

    tin = models.ForeignKey(TinTuyenDung, on_delete=models.CASCADE)
    ky_nang = models.ForeignKey(KyNang, on_delete=models.CASCADE)

    class Meta:
        """Không cho một kỹ năng lặp lại trong cùng một tin."""

        unique_together = [('tin', 'ky_nang')]

    def __str__(self):
        """Hiển thị đối tượng dưới dạng chữ, dùng ở trang admin.

        Input: không có.
        Output: str gồm tên tin và tên kỹ năng.
        """
        return f'{self.tin} - {self.ky_nang}'


class TinDaLuu(models.Model):
    """Tin mà người dùng đã lưu lại để xem sau."""

    nguoi_dung = models.ForeignKey(NguoiDung, on_delete=models.CASCADE)
    tin = models.ForeignKey(TinTuyenDung, on_delete=models.CASCADE)
    ngay_luu = models.DateTimeField(auto_now_add=True)

    class Meta:
        """Không cho một người lưu cùng một tin hai lần."""

        unique_together = [('nguoi_dung', 'tin')]

    def __str__(self):
        """Hiển thị đối tượng dưới dạng chữ, dùng ở trang admin.

        Input: không có.
        Output: str gồm tên người dùng và tên tin.
        """
        return f'{self.nguoi_dung} lưu {self.tin}'


class LichSuTimKiem(models.Model):
    """Từ khóa người dùng đã tìm, dùng cho lịch sử và thống kê."""

    nguoi_dung = models.ForeignKey(NguoiDung, on_delete=models.CASCADE)
    tu_khoa = models.CharField(max_length=200)
    thoi_gian = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        """Hiển thị đối tượng dưới dạng chữ, dùng ở trang admin.

        Input: không có.
        Output: str từ khóa.
        """
        return self.tu_khoa
