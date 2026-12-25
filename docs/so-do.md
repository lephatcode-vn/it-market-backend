# Sơ đồ

GitHub tự vẽ các sơ đồ dưới đây. Muốn lấy ảnh cho báo cáo thì dán từng khối vào
<https://mermaid.live>.

## CSDL

```mermaid
erDiagram
    CongTy ||--o{ TinTuyenDung : dang
    TinhThanh ||--o{ TinTuyenDung : o
    NganhNghe ||--o{ TinTuyenDung : thuoc
    NganhNghe |o--o{ NganhNghe : cha
    TinTuyenDung ||--o{ TinKyNang : can
    KyNang ||--o{ TinKyNang : duoc_nhac
    NguoiDung }o--o{ KyNang : co
    NguoiDung ||--o{ TinDaLuu : luu
    TinTuyenDung ||--o{ TinDaLuu : duoc_luu
    NguoiDung ||--o{ LichSuTimKiem : tim

    TinTuyenDung {
        bigint id PK
        int ma_goc UK "rỗng nếu thêm qua API"
        nvarchar tieu_de
        bigint cong_ty_id FK
        bigint tinh_id FK
        bigint nganh_id FK
        bigint luong_min "VNĐ"
        bigint luong_max "VNĐ"
        int kinh_nghiem "tháng"
        int nam
        nvarchar mo_ta
        nvarchar yeu_cau
    }
    CongTy {
        bigint id PK
        nvarchar ten UK
    }
    TinhThanh {
        bigint id PK
        nvarchar ten UK
    }
    KyNang {
        bigint id PK
        nvarchar ten UK
    }
    NganhNghe {
        bigint id PK
        nvarchar ten UK
        bigint cha_id FK
    }
    NguoiDung {
        bigint id PK
        nvarchar username UK
        nvarchar password "đã băm"
        nvarchar ho_ten
        nvarchar vai_tro
        bit is_active
    }
    TinKyNang {
        bigint tin_id FK
        bigint ky_nang_id FK
    }
    TinDaLuu {
        bigint nguoi_dung_id FK
        bigint tin_id FK
        datetimeoffset ngay_luu
    }
    LichSuTimKiem {
        bigint nguoi_dung_id FK
        nvarchar tu_khoa
        datetimeoffset thoi_gian
    }
```

## Các lớp model

Các model không có mũi tên kế thừa đều kế thừa `models.Model` của Django.

```mermaid
classDiagram
    direction LR
    AbstractUser <|-- NguoiDung
    UserManager <|-- QuanLyNguoiDung
    NguoiDung ..> QuanLyNguoiDung : objects
    CongTy "1" -- "*" TinTuyenDung
    TinhThanh "1" -- "*" TinTuyenDung
    NganhNghe "1" -- "*" TinTuyenDung
    NganhNghe "0..1" -- "*" NganhNghe
    TinTuyenDung "1" -- "*" TinKyNang
    KyNang "1" -- "*" TinKyNang
    NguoiDung "*" -- "*" KyNang
    NguoiDung "1" -- "*" TinDaLuu
    TinTuyenDung "1" -- "*" TinDaLuu
    NguoiDung "1" -- "*" LichSuTimKiem

    class TinTuyenDung {
        +ma_goc
        +tieu_de
        +cong_ty
        +tinh
        +nganh
        +ky_nangs
        +luong_min
        +luong_max
        +kinh_nghiem
        +nam
        +mo_ta
        +yeu_cau
        +tap_ky_nang
        +\_\_str\_\_()
        +ten_ky_nang()
        +to_dict()
    }
    class CongTy {
        +ten
        +\_\_str\_\_()
    }
    class TinhThanh {
        +ten
        +\_\_str\_\_()
    }
    class KyNang {
        +ten
        +\_\_str\_\_()
    }
    class NganhNghe {
        +ten
        +cha
        +\_\_str\_\_()
        +dem_tin()
        +lay_ma()
        +duong_dan()
        +to_dict()
    }
    class NguoiDung {
        +THANH_VIEN$
        +QUAN_TRI$
        +VAI_TRO$
        +objects$
        +ho_ten
        +vai_tro
        +ky_nangs
        +to_dict()
    }
    class QuanLyNguoiDung {
        +create_superuser(username)
    }
    class TinKyNang {
        +tin
        +ky_nang
        +\_\_str\_\_()
    }
    class TinDaLuu {
        +nguoi_dung
        +tin
        +ngay_luu
        +\_\_str\_\_()
    }
    class LichSuTimKiem {
        +nguoi_dung
        +tu_khoa
        +thoi_gian
        +\_\_str\_\_()
    }
```

## Các lớp API

```mermaid
classDiagram
    direction RL
    View <|-- ApiView
    class ApiView {
        +dispatch(request)
        +tra_ve(dl, ma)
        +lay(model, ma)
        +http_method_not_allowed(request)
        -_doc_token(request)
        -_doc_json(request)
    }
    ApiView <|-- DangKy
    ApiView <|-- DangNhap
    ApiView <|-- HoSo
    ApiView <|-- DanhSachNguoiDung
    ApiView <|-- ChiTietNguoiDung
    ApiView <|-- DanhSachTin
    ApiView <|-- ChiTietTin
    ApiView <|-- TinTuongTu
    ApiView <|-- CayNganh
    ApiView <|-- TinDaLuuView
    ApiView <|-- LichSu
    ApiView <|-- GoiYTin
    ApiView <|-- KyNangConThieu
    ApiView <|-- KyNangDiKem
    ApiView <|-- ThongKeKyNang
    ApiView <|-- TuKhoaPhoBien
    ApiView <|-- ThongKeView
    ApiView <|-- DanhSachApi
    class DangKy {
        +post(request)
    }
    class DangNhap {
        +post(request)
    }
    class HoSo {
        +get(request)
        +put(request)
    }
    class DanhSachNguoiDung {
        +get(request)
    }
    class ChiTietNguoiDung {
        +put(request, ma)
    }
    class DanhSachTin {
        +SAP_XEP$
        +MOI_TRANG$
        +get(request)
        +post(request)
        +loc(request)
    }
    class ChiTietTin {
        +get(request, ma)
        +put(request, ma)
        +delete(request, ma)
    }
    class TinTuongTu {
        +get(request, ma)
    }
    class CayNganh {
        +get(request)
    }
    class TinDaLuuView {
        +get(request)
        +post(request)
    }
    class LichSu {
        +get(request)
    }
    class GoiYTin {
        +get(request)
    }
    class KyNangConThieu {
        +get(request, ma)
    }
    class KyNangDiKem {
        +get(request, ten)
    }
    class ThongKeKyNang {
        +get(request)
    }
    class TuKhoaPhoBien {
        +get(request)
    }
    class ThongKeView {
        +get(request, loai)
    }
    class DanhSachApi {
        +PHUONG_THUC$
        +get(request)
    }
    LoiNghiepVu <.. ApiView : bắt lỗi
    ThongKeView ..> ThongKe : chọn lớp qua LOAI_THONG_KE
```

## Thống kê

```mermaid
classDiagram
    class ThongKe {
        <<abstract>>
        +can_ky_nang$
        -_ds_tin
        +\_\_init\_\_(ds_tin)
        +nhom(tin)*
        +chay(toi_thieu)
        -_tong_hop(cac_nhom, toi_thieu)
        -_trung_vi(ds)$
    }
    ThongKe <|-- ThongKeTheoTinh
    ThongKe <|-- ThongKeTheoNganh
    ThongKe <|-- ThongKeTheoKinhNghiem
    ThongKe <|-- ThongKeTheoNam
    ThongKe <|-- ThongKeTheoKyNang
    class ThongKeTheoTinh {
        +nhom(tin)
    }
    class ThongKeTheoNganh {
        +nhom(tin)
    }
    class ThongKeTheoKinhNghiem {
        +MOC$
        +nhom(tin)
    }
    class ThongKeTheoNam {
        +nhom(tin)
    }
    class ThongKeTheoKyNang {
        +can_ky_nang$
        +nhom(tin)
        +chay(toi_thieu)
    }
```

## Ngoại lệ

```mermaid
classDiagram
    Exception <|-- LoiNghiepVu
    class LoiNghiepVu {
        +ma = 400$
    }
    LoiNghiepVu <|-- ChuaDangNhap
    LoiNghiepVu <|-- KhongCoQuyen
    LoiNghiepVu <|-- KhongTimThay
    class ChuaDangNhap {
        +ma = 401$
    }
    class KhongCoQuyen {
        +ma = 403$
    }
    class KhongTimThay {
        +ma = 404$
    }
```
