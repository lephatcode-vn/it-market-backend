from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import (
    CongTy,
    KyNang,
    LichSuTimKiem,
    NganhNghe,
    NguoiDung,
    TinDaLuu,
    TinhThanh,
    TinKyNang,
    TinTuyenDung,
)

for model in (
    TinhThanh,
    CongTy,
    KyNang,
    NganhNghe,
    TinTuyenDung,
    TinKyNang,
    TinDaLuu,
    LichSuTimKiem,
):
    khoa_ngoai = [f.name for f in model._meta.fields if f.many_to_one]
    # nhập khóa ngoại bằng mã, chứ hiện ô chọn 8.000 tin thì trang rất chậm
    admin.site.register(
        model,
        raw_id_fields=khoa_ngoai,
        list_select_related=khoa_ngoai,
    )


# tài khoản cần UserAdmin để mật khẩu nhập trong trang admin được băm
@admin.register(NguoiDung)
class NguoiDungAdmin(UserAdmin):
    """Cấu hình trang admin cho tài khoản, thêm họ tên, vai trò và kỹ năng."""

    list_display = ('username', 'ho_ten', 'vai_tro', 'is_active')
    fieldsets = UserAdmin.fieldsets + (
        ('Hồ sơ', {'fields': ('ho_ten', 'vai_tro', 'ky_nangs')}),
    )
