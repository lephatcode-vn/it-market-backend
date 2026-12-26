# ViecLamIT – REST API tra cứu tin tuyển dụng ngành IT

Đồ án Nhóm 1, môn Kỹ thuật lập trình Python. Viết bằng Django, dữ liệu lưu
trên SQL Server, trả về JSON, không có giao diện.

## Cần có trên máy

- Python 3.12 trở lên
- SQL Server (bản Express là đủ) và SSMS
- ODBC Driver 18 for SQL Server
- File dữ liệu `tinix_it.jsonl` (không có trong repo vì nặng)
- Postman, nếu muốn chạy bộ kiểm thử

## Cài đặt

Chạy trong PowerShell, tại thư mục gốc của repo.

1. Tạo môi trường ảo và cài thư viện:

   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. Trong SSMS, tạo database rỗng tên `ViecLamIT`:

   ```sql
   CREATE DATABASE ViecLamIT;
   ALTER DATABASE ViecLamIT SET AUTO_CLOSE OFF;
   ```

   Dòng thứ hai cần cho bản Express: mặc định nó đóng database mỗi khi không
   còn ai kết nối, nên request sau phải đọc lại từ ổ đĩa, rất chậm.

3. Chép file cấu hình rồi điền giá trị của máy mình:

   ```powershell
   Copy-Item .env.example .env
   python -c "import secrets; print(secrets.token_urlsafe(50))"
   ```

   Dòng in ra là giá trị cho `SECRET_KEY`. `DB_HOST` là tên máy chủ thấy trong
   SSMS. Đăng nhập bằng tài khoản Windows thì để trống `DB_USER` và
   `DB_PASSWORD`. `DJANGO_SUPERUSER_PASSWORD` là mật khẩu quản trị tự đặt.

4. Tạo bảng, nạp dữ liệu (khoảng 1 phút) và tạo tài khoản quản trị:

   ```powershell
   python manage.py migrate
   python manage.py nap_du_lieu duong_dan\tinix_it.jsonl
   python manage.py createsuperuser --noinput
   ```

5. Chạy server:

   ```powershell
   python manage.py runserver
   ```

   Mở <http://127.0.0.1:8000/api/> để xem danh sách API, hoặc
   <http://127.0.0.1:8000/admin/> để vào trang quản trị.

Muốn nạp lại từ đầu thì chạy `python manage.py flush` (xóa sạch dữ liệu, kể cả
tài khoản) rồi làm lại bước 4 từ lệnh `nap_du_lieu`.

## Tạo tài khoản

CSDL mới cài chưa có tài khoản nào. Các request dưới đây gửi bằng Postman, phần
body chọn raw, kiểu JSON. Tên và mật khẩu chỉ là ví dụ, bạn tự đặt cái khác.

### Quản trị viên đầu tiên

Điền `DJANGO_SUPERUSER_USERNAME` và `DJANGO_SUPERUSER_PASSWORD` trong `.env` rồi
chạy lệnh ở bước 4 phần cài đặt:

```powershell
python manage.py createsuperuser --noinput
```

Tài khoản này gọi được các API quản trị và vào được trang `/admin/`.

### Thành viên

1. Đăng ký ở `POST /api/dang-ky/`:

   ```json
   {
     "ten_dang_nhap": "sinhvien01",
     "mat_khau": "HocPython@2026",
     "ho_ten": "Nguyễn Văn A"
   }
   ```

2. Đăng nhập ở `POST /api/dang-nhap/` bằng `ten_dang_nhap` và `mat_khau` vừa
   tạo. Chép `token` trong kết quả, các bước sau gửi kèm header
   `Authorization: Bearer <token>`.

3. Khai báo kỹ năng ở `PUT /api/ho-so/`. Chưa có kỹ năng thì
   `GET /api/goi-y/` sẽ báo lỗi:

   ```json
   {
     "ky_nang": ["Python", "SQL", "Django"]
   }
   ```

   Tên kỹ năng phải có trong hệ thống, xem ở
   `GET /api/thong-ke/ky-nang/?top=100`.

### Thêm quản trị viên khác

Đăng ký tài khoản như thành viên, sau đó đăng nhập bằng quản trị viên đã có:

1. Gọi `GET /api/nguoi-dung/` để xem `id` của tài khoản cần nâng quyền.
2. Gọi `PUT /api/nguoi-dung/<id>/` với body:

   ```json
   {
     "vai_tro": "quan_tri"
   }
   ```

Tài khoản nâng quyền theo cách này gọi được API quản trị nhưng không vào được
trang `/admin/`. Muốn hạ quyền thì gửi `"vai_tro": "thanh_vien"`, muốn khóa thì
gửi `"hoat_dong": false`.

## Dùng API

Đăng nhập ở `POST /api/dang-nhap/` để lấy token, sau đó gửi kèm header
`Authorization: Bearer <token>`. Token dùng được trong 1 ngày.

| Phương thức | Đường dẫn | Ai dùng |
|---|---|---|
| GET | `/api/` | Mọi người |
| POST | `/api/dang-ky/`, `/api/dang-nhap/` | Khách |
| GET, PUT | `/api/ho-so/` | Thành viên |
| GET | `/api/nguoi-dung/` | Quản trị viên |
| PUT | `/api/nguoi-dung/<ma>/` | Quản trị viên |
| GET, POST | `/api/tin/` | Xem: mọi người. Thêm: quản trị viên |
| GET, PUT, DELETE | `/api/tin/<ma>/` | Xem: mọi người. Sửa, xóa: quản trị viên |
| GET | `/api/tin/<ma>/tuong-tu/` | Mọi người |
| GET, POST | `/api/tin-da-luu/` | Thành viên |
| GET | `/api/lich-su/`, `/api/goi-y/` | Thành viên |
| GET | `/api/nganh/` | Mọi người |
| GET | `/api/nganh/<ma>/ky-nang-con-thieu/` | Thành viên |
| GET | `/api/ky-nang/<ten>/di-kem/` | Mọi người |
| GET | `/api/thong-ke/ky-nang/?top=5` | Mọi người |
| GET | `/api/thong-ke/tu-khoa/` | Quản trị viên |
| GET | `/api/thong-ke/<loai>/` | Mọi người |

`GET /api/tin/` nhận các tham số `tu_khoa`, `nganh` (mã ngành), `tinh`,
`luong_tu`, `sap_xep` (`moi` hoặc `luong`), `trang`.

`luong_tu` lấy các tin có mức lương cao nhất từ số đó trở lên. Tin chỉ ghi
lương tối thiểu ("Từ 20 triệu") thì so bằng mức tối thiểu. `sap_xep=luong`
cũng xếp theo cách này, lương cao đứng trước, tin không ghi lương nằm cuối.

Lương luôn tính theo tháng. Lúc nạp dữ liệu, tin nào trong bài ghi rõ là lương
năm thì được chia cho 12. Kinh nghiệm "Dưới 1 năm" được lưu là 0 tháng.

Mật khẩu đăng ký phải có ít nhất 8 ký tự, không quá phổ biến, không toàn số và
không gần giống tên đăng nhập.

`<loai>` là `tinh`, `nganh`, `kinh-nghiem`, `nam` hoặc `ky-nang-luong`.

Kỹ năng có dấu `#` thì trên URL phải viết là `%23`, ví dụ
`/api/ky-nang/C%23/di-kem/`.

## Kiểm thử bằng Postman

1. Import hai file trong thư mục `postman/`.
2. Chọn environment `vieclamit-local`, điền `mat_khau_quan_tri` vào cột
   Current value (mật khẩu trong `.env`). Đừng xuất file environment có mật
   khẩu thật lên Git.
3. Bấm Run cả collection. Chạy lại bao nhiêu lần cũng được, mỗi lần sẽ tạo một
   tài khoản thử mới.

Sơ đồ lớp và sơ đồ CSDL nằm trong [docs/so-do.md](docs/so-do.md).
