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

## Các lớp API

```mermaid
classDiagram
    View <|-- ApiView
    class ApiView {
        +dispatch(request)
        +tra_ve(dl, ma)
        +lay(model, ma)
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
    ThongKeView ..> ThongKe : chọn lớp qua LOAI_THONG_KE
```

## Thống kê

```mermaid
classDiagram
    class ThongKe {
        <<abstract>>
        +can_ky_nang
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
    class ThongKeTheoKyNang {
        +nhom(tin)
        +chay(toi_thieu)
    }
```

## Ngoại lệ

```mermaid
classDiagram
    Exception <|-- LoiNghiepVu
    class LoiNghiepVu {
        ma = 400
    }
    LoiNghiepVu <|-- ChuaDangNhap
    LoiNghiepVu <|-- KhongCoQuyen
    LoiNghiepVu <|-- KhongTimThay
    class ChuaDangNhap {
        ma = 401
    }
    class KhongCoQuyen {
        ma = 403
    }
    class KhongTimThay {
        ma = 404
    }
```
