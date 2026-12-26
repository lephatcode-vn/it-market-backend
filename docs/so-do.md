# Sơ đồ

Năm ảnh sơ đồ lớp nằm trong thư mục `anh/`, dùng lại cho báo cáo. Hình được vẽ
bằng SVG, viết bằng JavaScript trong một trang HTML, rồi dùng Playwright mở trang
đó bằng Chromium và chụp ra PNG.

File [so-do-lop.mdj](so-do-lop.mdj) là bản cùng nội dung, mở bằng StarUML 8. Sơ đồ
CSDL viết bằng Mermaid, GitHub tự vẽ.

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

## Toàn bộ sơ đồ lớp

![Toàn bộ sơ đồ lớp](anh/so-do-lop-toan-bo.png)

## Các lớp model

Các model không có mũi tên kế thừa đều kế thừa `models.Model` của Django.

![Sơ đồ lớp model](anh/so-do-lop-models.png)

## Các lớp API

![Sơ đồ lớp API](anh/so-do-lop-api.png)

## Thống kê

![Sơ đồ lớp Thống kê](anh/so-do-lop-thong-ke.png)

## Ngoại lệ

![Sơ đồ lớp Ngoại lệ](anh/so-do-lop-ngoai-le.png)
