from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models

from .tien_te import hien_thi_luong


class TinhThanh(models.Model):
    """Tỉnh, thành phố nơi làm việc."""

    ten = models.CharField(max_length=50, unique=True)

    def __str__(self):
        """Để trang admin hiện tên tỉnh thay vì "TinhThanh object (1)".

        Input: tỉnh đang xét.
        Output: tên tỉnh (str).
        """
        return self.ten


class CongTy(models.Model):
    """Công ty đăng tin."""

    ten = models.CharField(max_length=300, unique=True)

    def __str__(self):
        """Trang admin gọi hàm này để biết hiện công ty bằng chữ gì.

        Input: công ty đang xét.
        Output: tên công ty (str).
        """
        return self.ten


class KyNang(models.Model):
    """Kỹ năng như Python, SQL, dùng chung cho tin và hồ sơ người dùng."""

    ten = models.CharField(max_length=50, unique=True)

    def __str__(self):
        """Hiện kỹ năng bằng tên của nó.

        Input: kỹ năng đang xét.
        Output: tên kỹ năng (str).
        """
        return self.ten


class NganhNghe(models.Model):
    """Một ngành trong cây ngành nghề, cha rỗng thì là gốc cây."""

    ten = models.CharField(max_length=100, unique=True)
    cha = models.ForeignKey(
        'self',
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='con',
    )

    def __str__(self):
        """Hiện ngành bằng tên, không kèm ngành cha.

        Input: ngành đang xét.
        Output: tên ngành (str).
        """
        return self.ten

    def dem_tin(self):
        """Đếm tin của ngành, cộng luôn tin nằm ở các ngành con cháu.

        Input: ngành đang xét.
        Output: tổng số tin (int).
        """
        return self.tins.count() + sum(
            c.dem_tin() for c in self.con.all()
        )

    def lay_ma(self):
        """Gom mã của ngành và con cháu, để lọc ngành cha ra cả tin ngành con.

        Input: ngành đang xét.
        Output: list mã ngành (int), mã của chính nó đứng đầu.
        """
        ma = [self.id]
        for c in self.con.all():
            ma += c.lay_ma()
        return ma

    def duong_dan(self):
        """Lần ngược từ ngành này lên tới gốc.

        Input: ngành đang xét.
        Output: list tên ngành, gốc đứng đầu, ngành này đứng cuối.
        """
        if self.cha is None:
            return [self.ten]
        return self.cha.duong_dan() + [self.ten]

    def to_dict(self):
        """Đổi cả nhánh cây thành dict lồng nhau để trả JSON.

        Input: ngành đang xét.
        Output: dict có id, ten, so_tin và con (list các dict cùng kiểu).
        """
        return {
            'id': self.id,
            'ten': self.ten,
            'so_tin': self.dem_tin(),
            'con': [c.to_dict() for c in self.con.all()],
        }


class QuanLyNguoiDung(UserManager):
    """Lo việc tạo tài khoản, để superuser cũng gọi được API quản trị."""

    # createsuperuser không hỏi vai_tro, không gán ở đây thì tài khoản
    # vào được /admin/ nhưng gọi API quản trị lại bị 403
    def create_superuser(self, username, *args, **kwargs):
        """Tạo superuser như Django vẫn làm, gán thêm vai trò quản trị.

        Input: username (str), còn email, password... nằm trong args và
            kwargs.
        Output: tài khoản NguoiDung vừa tạo.
        """
        kwargs.setdefault('vai_tro', NguoiDung.QUAN_TRI)
        return super().create_superuser(username, *args, **kwargs)


class NguoiDung(AbstractUser):
    """Tài khoản đăng nhập, có thêm họ tên, vai trò và kỹ năng."""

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
        """Lấy phần thông tin tài khoản được phép trả ra ngoài.

        Input: tài khoản đang xét.
        Output: dict có tên, vai trò, trạng thái, kỹ năng; không có mật khẩu.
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
    """Tin tuyển dụng, bảng chính mà các API đều xoay quanh."""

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
        """Đánh chỉ mục cho hai kiểu sắp xếp hay dùng."""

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
        """Hiện tin bằng tiêu đề.

        Input: tin đang xét.
        Output: tiêu đề (str).
        """
        return self.tieu_de

    def ten_ky_nang(self):
        """Lấy tên kỹ năng tin yêu cầu, có sẵn thì khỏi hỏi lại CSDL.

        Input: tin đang xét.
        Output: set tên kỹ năng, dùng set để tính phần chung cho tiện.
        """
        if self.tap_ky_nang is not None:
            return self.tap_ky_nang
        return {k.ten for k in self.ky_nangs.all()}

    def to_dict(self):
        """Rút gọn tin để hiện trong danh sách.

        Input: tin đang xét.
        Output: dict thông tin chính; mô tả và yêu cầu quá dài nên để riêng
            cho API chi tiết.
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
    """Bảng nối giữa tin và kỹ năng."""

    tin = models.ForeignKey(TinTuyenDung, on_delete=models.CASCADE)
    ky_nang = models.ForeignKey(KyNang, on_delete=models.CASCADE)

    class Meta:
        """Mỗi kỹ năng chỉ được ghi một lần trong một tin."""

        unique_together = [('tin', 'ky_nang')]

    def __str__(self):
        """Ghép tin và kỹ năng lại cho dễ nhìn ở trang admin.

        Input: dòng nối đang xét.
        Output: chuỗi dạng "tiêu đề tin - kỹ năng".
        """
        return f'{self.tin} - {self.ky_nang}'


class TinDaLuu(models.Model):
    """Tin mà thành viên bấm lưu để xem lại."""

    nguoi_dung = models.ForeignKey(NguoiDung, on_delete=models.CASCADE)
    tin = models.ForeignKey(TinTuyenDung, on_delete=models.CASCADE)
    ngay_luu = models.DateTimeField(auto_now_add=True)

    class Meta:
        """Một người không lưu trùng một tin."""

        unique_together = [('nguoi_dung', 'tin')]

    def __str__(self):
        """Cho biết ai lưu tin nào.

        Input: lượt lưu đang xét.
        Output: chuỗi dạng "tên đăng nhập lưu tiêu đề tin".
        """
        return f'{self.nguoi_dung} lưu {self.tin}'


class LichSuTimKiem(models.Model):
    """Mỗi dòng là một lần thành viên tìm theo từ khóa."""

    nguoi_dung = models.ForeignKey(NguoiDung, on_delete=models.CASCADE)
    tu_khoa = models.CharField(max_length=200)
    thoi_gian = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        """Hiện lần tìm bằng từ khóa đã gõ.

        Input: lần tìm đang xét.
        Output: từ khóa (str).
        """
        return self.tu_khoa
