from django.urls import path

from . import views as v

urlpatterns = [
    path('', v.DanhSachApi.as_view()),
    path('dang-ky/', v.DangKy.as_view()),
    path('dang-nhap/', v.DangNhap.as_view()),
    path('ho-so/', v.HoSo.as_view()),
    path('nguoi-dung/', v.DanhSachNguoiDung.as_view()),
    path('nguoi-dung/<int:ma>/', v.ChiTietNguoiDung.as_view()),
    path('tin/', v.DanhSachTin.as_view()),
    path('tin/<int:ma>/', v.ChiTietTin.as_view()),
    path('tin/<int:ma>/tuong-tu/', v.TinTuongTu.as_view()),
    path('tin-da-luu/', v.TinDaLuuView.as_view()),
    path('lich-su/', v.LichSu.as_view()),
    path('goi-y/', v.GoiYTin.as_view()),
    path('nganh/', v.CayNganh.as_view()),
    path(
        'nganh/<int:ma>/ky-nang-con-thieu/', v.KyNangConThieu.as_view()
    ),
    # dùng path thay vì str vì có kỹ năng tên "HTML/CSS"
    path('ky-nang/<path:ten>/di-kem/', v.KyNangDiKem.as_view()),
    # hai dòng này phải đứng trước thong-ke/<str:loai>/, không thì
    # "ky-nang" bị hiểu là một loại thống kê
    path('thong-ke/ky-nang/', v.ThongKeKyNang.as_view()),
    path('thong-ke/tu-khoa/', v.TuKhoaPhoBien.as_view()),
    path('thong-ke/<str:loai>/', v.ThongKeView.as_view()),
]
