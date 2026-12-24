from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models

from .tien_te import hien_thi_luong


class TinhThanh(models.Model):
    ten = models.CharField(max_length=50, unique=True)

    def __str__(self):
        return self.ten


class CongTy(models.Model):
    ten = models.CharField(max_length=300, unique=True)

    def __str__(self):
        return self.ten


class KyNang(models.Model):
    ten = models.CharField(max_length=50, unique=True)

    def __str__(self):
        return self.ten


class NganhNghe(models.Model):
    ten = models.CharField(max_length=100, unique=True)
    cha = models.ForeignKey(
        'self',
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='con',
    )

    def __str__(self):
        return self.ten

    def dem_tin(self):
        """Đếm số tin của ngành này và mọi ngành con."""
        return self.tins.count() + sum(
            c.dem_tin() for c in self.con.all()
        )

    def lay_ma(self):
        """Lấy mã của ngành này và mọi ngành con."""
        ma = [self.id]
        for c in self.con.all():
            ma += c.lay_ma()
        return ma

    def duong_dan(self):
        """Đi ngược lên cha, ra danh sách tên từ gốc xuống."""
        if self.cha is None:
            return [self.ten]
        return self.cha.duong_dan() + [self.ten]

    def to_dict(self):
        return {
            'id': self.id,
            'ten': self.ten,
            'so_tin': self.dem_tin(),
            'con': [c.to_dict() for c in self.con.all()],
        }


class QuanLyNguoiDung(UserManager):
    # createsuperuser không hỏi vai_tro, không gán ở đây thì tài khoản
    # vào được /admin/ nhưng gọi API quản trị lại bị 403
    def create_superuser(self, username, *args, **kwargs):
        kwargs.setdefault('vai_tro', NguoiDung.QUAN_TRI)
        return super().create_superuser(username, *args, **kwargs)


class NguoiDung(AbstractUser):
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
        return {
            'id': self.id,
            'ten_dang_nhap': self.username,
            'ho_ten': self.ho_ten,
            'vai_tro': self.vai_tro,
            'hoat_dong': self.is_active,
            'ky_nang': [k.ten for k in self.ky_nangs.all()],
        }


class TinTuyenDung(models.Model):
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
        # hai cách sắp xếp của GET /api/tin/, có chỉ mục thì SQL Server
        # không phải sắp xếp lại cả bảng để lấy 10 tin
        indexes = [
            models.Index(fields=['-nam', 'id'], name='tin_theo_nam'),
            models.Index(
                fields=['-luong_max', 'id'], name='tin_theo_luong'
            ),
        ]

    # views.kem_ky_nang() điền sẵn khi cần kỹ năng của rất nhiều tin
    tap_ky_nang = None

    def __str__(self):
        return self.tieu_de

    def ten_ky_nang(self):
        if self.tap_ky_nang is not None:
            return self.tap_ky_nang
        return {k.ten for k in self.ky_nangs.all()}

    def to_dict(self):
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
    tin = models.ForeignKey(TinTuyenDung, on_delete=models.CASCADE)
    ky_nang = models.ForeignKey(KyNang, on_delete=models.CASCADE)

    class Meta:
        unique_together = [('tin', 'ky_nang')]

    def __str__(self):
        return f'{self.tin} - {self.ky_nang}'


class TinDaLuu(models.Model):
    nguoi_dung = models.ForeignKey(NguoiDung, on_delete=models.CASCADE)
    tin = models.ForeignKey(TinTuyenDung, on_delete=models.CASCADE)
    ngay_luu = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [('nguoi_dung', 'tin')]

    def __str__(self):
        return f'{self.nguoi_dung} lưu {self.tin}'


class LichSuTimKiem(models.Model):
    nguoi_dung = models.ForeignKey(NguoiDung, on_delete=models.CASCADE)
    tu_khoa = models.CharField(max_length=200)
    thoi_gian = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.tu_khoa
