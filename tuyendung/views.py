import json
from functools import wraps

from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Q
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt

from .kiem_tra import (
    LUONG_TOI_DA,
    can_co,
    doc_chuoi,
    doc_danh_sach,
    doc_so,
    doc_so_hoac_rong,
)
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
from .ngoai_le import (
    ChuaDangNhap,
    KhongCoQuyen,
    KhongTimThay,
    LoiNghiepVu,
)
from .thong_ke import LOAI_THONG_KE

MOT_NGAY = 86400


# ---------- Phần dùng chung ----------


def yeu_cau(*vai_tro):
    """Decorator chặn người chưa đăng nhập hoặc không đúng vai trò.

    Input: các vai trò được vào, không ghi gì thì ai đăng nhập cũng được.
    Output: decorator, đặt ngay trên get, post, put hay delete.
    """

    def boc(ham):
        """Nhận hàm được gắn decorator và trả về bản có kiểm tra quyền.

        Input: ham là get, post, put hoặc delete của view.
        Output: hàm kiem_tra bên dưới, chạy thay cho ham.
        """

        @wraps(ham)
        def kiem_tra(self, request, *args, **kwargs):
            """Xét quyền trước, qua được mới chạy hàm thật.

            Input: nhận gì thì đưa nguyên cho ham thứ đó.
            Output: kết quả của ham. Chưa đăng nhập thì báo ChuaDangNhap,
                sai vai trò thì báo KhongCoQuyen.
            """
            if not request.nguoi_dung:
                raise ChuaDangNhap('Bạn cần đăng nhập')
            if vai_tro and request.nguoi_dung.vai_tro not in vai_tro:
                raise KhongCoQuyen('Bạn không có quyền thực hiện')
            return ham(self, request, *args, **kwargs)

        return kiem_tra

    return boc


# Postman không gửi kèm CSRF token nên phải tắt kiểm tra này
@method_decorator(csrf_exempt, name='dispatch')
class ApiView(View):
    """Lớp cha của mọi API, lo sẵn việc đọc token, đọc JSON và trả lỗi."""

    def dispatch(self, request, *args, **kwargs):
        """Request nào cũng qua đây trước khi tới get, post, put, delete.

        Input: request, kèm các phần lấy từ URL như ma.
        Output: phản hồi JSON của API, có lỗi thì là {'loi': ...} kèm mã HTTP
            tương ứng.
        """
        try:
            request.nguoi_dung = self._doc_token(request)
            request.du_lieu = self._doc_json(request)
            return super().dispatch(request, *args, **kwargs)
        except LoiNghiepVu as e:
            return self.tra_ve({'loi': str(e)}, e.ma)
        except (json.JSONDecodeError, KeyError, ValueError):
            return self.tra_ve(
                {'loi': 'Dữ liệu gửi lên không hợp lệ'}, 400
            )

    def http_method_not_allowed(self, request, *args, **kwargs):
        """Thay trang lỗi 405 trống của Django bằng câu báo lỗi JSON.

        Input: request dùng phương thức mà API không có.
        Output: phản hồi JSON mã 405.
        """
        return self.tra_ve(
            {'loi': f'Đường dẫn này không hỗ trợ {request.method}'}, 405
        )

    def _doc_token(self, request):
        """Xem token gửi kèm là của ai.

        Input: request, token nằm ở header Authorization.
        Output: người dùng đó, không gửi token thì None. Token sai, quá một
            ngày hoặc tài khoản bị khóa thì báo ChuaDangNhap.
        """
        token = request.headers.get('Authorization', '')
        token = token.removeprefix('Bearer ').strip()
        if not token:
            return None
        try:
            ma = signing.loads(token, max_age=MOT_NGAY)['id']
            return NguoiDung.objects.get(id=ma, is_active=True)
        except (signing.BadSignature, NguoiDung.DoesNotExist):
            raise ChuaDangNhap('Token không hợp lệ hoặc đã hết hạn')

    def _doc_json(self, request):
        """Đọc dữ liệu JSON trong thân request.

        Input: request, thân để trống cũng được.
        Output: dict dữ liệu, trống thì là {}. Gửi list hay số thì báo
            LoiNghiepVu.
        """
        du_lieu = json.loads(request.body or '{}')
        if not isinstance(du_lieu, dict):
            raise LoiNghiepVu('Dữ liệu gửi lên phải là một đối tượng JSON')
        return du_lieu

    def tra_ve(self, dl, ma=200):
        """Trả JSON, giữ tiếng Việt có dấu cho dễ đọc.

        Input: dl là dict hoặc list cần trả, ma là mã HTTP (mặc định 200).
        Output: JsonResponse.
        """
        return JsonResponse(
            dl,
            status=ma,
            safe=False,
            json_dumps_params={'ensure_ascii': False},
        )

    def lay(self, model, ma):
        """Lấy một dòng theo mã, không có thì báo 404 luôn cho gọn.

        Input: model là bảng cần tìm, ma là mã trên URL hoặc trong JSON.
        Output: đối tượng tìm được, không thấy thì báo KhongTimThay.
        """
        try:
            return model.objects.get(id=ma)
        except model.DoesNotExist:
            raise KhongTimThay(f'Không tìm thấy mã {ma}')


def tim_ky_nang(ds_ten):
    """Đổi tên kỹ năng người dùng gõ thành KyNang trong CSDL.

    Input: list tên, gõ hoa hay thường đều được.
    Output: list KyNang theo đúng thứ tự đó. Có tên không nhận ra thì báo
        LoiNghiepVu.
    """
    tat_ca = {k.ten.lower(): k for k in KyNang.objects.all()}
    la = [t for t in ds_ten if t.lower() not in tat_ca]
    if la:
        raise LoiNghiepVu(f'Không có kỹ năng: {", ".join(la)}')
    return [tat_ca[t.lower()] for t in ds_ten]


def lay_tin():
    """Câu truy vấn gốc để lấy tin, các API danh sách lọc tiếp từ đây.

    Input: không cần.
    Output: QuerySet tin, đã kèm sẵn công ty, tỉnh, ngành.
    """
    # mô tả và yêu cầu rất dài, chỉ API chi tiết mới cần
    return TinTuyenDung.objects.select_related(
        'cong_ty', 'tinh', 'nganh'
    ).defer('mo_ta', 'yeu_cau')


def co_ky_nang(ds_ten):
    """Điều kiện "tin cần ít nhất một trong các kỹ năng này".

    Input: ds_ten là các tên kỹ năng.
    Output: đối tượng Q để bỏ vào filter().
    """
    # lọc thẳng qua ky_nangs thì một tin bị lặp nhiều dòng, phải thêm
    # distinct() và SQL Server chạy rất chậm
    noi = TinKyNang.objects.filter(ky_nang__ten__in=ds_ten)
    return Q(id__in=noi.values('tin'))


def kem_ky_nang(ds_tin):
    """Gắn sẵn kỹ năng vào từng tin, khỏi phải hỏi CSDL mỗi tin một lần.

    Input: ds_tin là QuerySet hoặc list tin.
    Output: list chính các tin đó, tap_ky_nang đã có dữ liệu.
    """
    # prefetch_related gửi kèm mã của từng tin, vài nghìn tin thì
    # SQL Server chạy mất hơn 20 giây
    bang = {}
    cap = TinKyNang.objects.values_list('tin_id', 'ky_nang__ten')
    for ma, ten in cap:
        bang.setdefault(ma, set()).add(ten)
    ds_tin = list(ds_tin)
    for t in ds_tin:
        t.tap_ky_nang = bang.get(t.id, set())
    return ds_tin


def dem_ky_nang(ds_tin, bo_qua):
    """Đếm xem mỗi kỹ năng xuất hiện trong bao nhiêu tin.

    Input: ds_tin là các tin, bo_qua là set kỹ năng không cần đếm.
    Output: list cặp (tên kỹ năng, số tin), nhiều nhất đứng đầu.
    """
    dem = {}
    for t in ds_tin:
        for ten in t.ten_ky_nang() - bo_qua:
            dem[ten] = dem.get(ten, 0) + 1
    return sorted(dem.items(), key=lambda x: (-x[1], x[0]))


# ---------- Tài khoản ----------


class DangKy(ApiView):
    """Đăng ký tài khoản thành viên."""

    def post(self, request):
        """Kiểm tra thông tin rồi tạo tài khoản.

        Input: JSON có ten_dang_nhap, mat_khau, ho_ten.
        Output: thông tin tài khoản mới, mã 201. Trùng tên hoặc mật khẩu dễ
            đoán thì báo lỗi 400.
        """
        d = request.du_lieu
        can_co(d, 'ten_dang_nhap', 'mat_khau', 'ho_ten')
        ten = doc_chuoi(d['ten_dang_nhap'], 'ten_dang_nhap', 150)
        ho_ten = doc_chuoi(d['ho_ten'], 'ho_ten', 100)
        mat_khau = d['mat_khau']
        if not isinstance(mat_khau, str) or len(mat_khau) < 8:
            raise LoiNghiepVu('Mật khẩu phải có ít nhất 8 ký tự')
        try:
            # create_user không tự chạy AUTH_PASSWORD_VALIDATORS
            validate_password(mat_khau, NguoiDung(username=ten))
        except ValidationError as e:
            raise LoiNghiepVu(' '.join(e.messages))
        if NguoiDung.objects.filter(username=ten).exists():
            raise LoiNghiepVu('Tên đăng nhập đã tồn tại')
        u = NguoiDung.objects.create_user(
            ten, password=mat_khau, ho_ten=ho_ten
        )
        return self.tra_ve(u.to_dict(), 201)


class DangNhap(ApiView):
    """Đăng nhập, đúng mật khẩu thì được cấp token."""

    def post(self, request):
        """So mật khẩu và phát token dùng trong một ngày.

        Input: JSON có ten_dang_nhap, mat_khau.
        Output: token và vai_tro, sai thông tin thì báo lỗi 401.
        """
        d = request.du_lieu
        can_co(d, 'ten_dang_nhap', 'mat_khau')
        doc_chuoi(d['mat_khau'], 'mat_khau')
        u = authenticate(
            username=doc_chuoi(d['ten_dang_nhap'], 'ten_dang_nhap'),
            password=d['mat_khau'],
        )
        if not u:
            raise ChuaDangNhap('Sai tên đăng nhập hoặc mật khẩu')
        return self.tra_ve(
            {'token': signing.dumps({'id': u.id}), 'vai_tro': u.vai_tro}
        )


class HoSo(ApiView):
    """Hồ sơ của chính người đang đăng nhập."""

    @yeu_cau()
    def get(self, request):
        """Xem hồ sơ của mình.

        Input: chỉ cần token.
        Output: họ tên, vai trò, kỹ năng...
        """
        return self.tra_ve(request.nguoi_dung.to_dict())

    @yeu_cau()
    def put(self, request):
        """Sửa họ tên hoặc kỹ năng, gửi trường nào thì sửa trường đó.

        Input: JSON có thể có ho_ten và ky_nang (list tên kỹ năng).
        Output: hồ sơ sau khi sửa.
        """
        u, d = request.nguoi_dung, request.du_lieu
        if 'ho_ten' in d:
            u.ho_ten = doc_chuoi(d['ho_ten'], 'ho_ten', 100)
        if 'ky_nang' in d:
            u.ky_nangs.set(
                tim_ky_nang(doc_danh_sach(d['ky_nang'], 'ky_nang'))
            )
        u.save()
        return self.tra_ve(u.to_dict())


class DanhSachNguoiDung(ApiView):
    """Cho quản trị viên xem mọi tài khoản."""

    @yeu_cau(NguoiDung.QUAN_TRI)
    def get(self, request):
        """Liệt kê tài khoản, ai đăng ký trước đứng trước.

        Input: chỉ cần token của quản trị viên.
        Output: list tài khoản, kể cả tài khoản đang bị khóa.
        """
        ds = NguoiDung.objects.order_by('id')
        return self.tra_ve(
            [u.to_dict() for u in ds.prefetch_related('ky_nangs')]
        )


class ChiTietNguoiDung(ApiView):
    """Cho quản trị viên đổi vai trò, khóa hoặc mở tài khoản."""

    @yeu_cau(NguoiDung.QUAN_TRI)
    def put(self, request, ma):
        """Đổi vai trò hoặc trạng thái, thiếu trường nào thì giữ như cũ.

        Input: ma của tài khoản trên URL, JSON có thể có vai_tro và hoat_dong
            (false là khóa).
        Output: thông tin tài khoản sau khi đổi.
        """
        u, d = self.lay(NguoiDung, ma), request.du_lieu
        vai_tro = d.get('vai_tro', u.vai_tro)
        hoat_dong = d.get('hoat_dong', u.is_active)
        if vai_tro not in list(NguoiDung.VAI_TRO):
            raise LoiNghiepVu(
                f'vai_tro phải là một trong: {", ".join(NguoiDung.VAI_TRO)}'
            )
        if not isinstance(hoat_dong, bool):
            raise LoiNghiepVu('hoat_dong phải là true hoặc false')
        u.vai_tro, u.is_active = vai_tro, hoat_dong
        u.save()
        return self.tra_ve(u.to_dict())


# ---------- Tin tuyển dụng và ngành nghề ----------


def lay_tinh(ten):
    """Tìm tỉnh cho tin đang thêm hoặc sửa.

    Input: tên tỉnh người dùng gửi.
    Output: đối tượng TinhThanh. Gõ tỉnh không có thì câu báo lỗi kể luôn các
        tỉnh chọn được.
    """
    tinh = TinhThanh.objects.filter(ten=doc_chuoi(ten, 'tinh')).first()
    if not tinh:
        co = ', '.join(t.ten for t in TinhThanh.objects.all())
        raise LoiNghiepVu(f'Không có tỉnh {ten}. Các tỉnh hiện có: {co}')
    return tinh


def lay_nganh(ma):
    """Tìm ngành cho tin đang thêm hoặc sửa.

    Input: mã ngành, phải là số nguyên.
    Output: đối tượng NganhNghe, mã không có thật thì báo LoiNghiepVu.
    """
    if type(ma) is int:
        nganh = NganhNghe.objects.filter(id=ma).first()
        if nganh:
            return nganh
    raise LoiNghiepVu('nganh phải là mã ngành có trong /api/nganh/')


def lay_cong_ty(ten):
    """Tìm công ty theo tên, công ty mới thì thêm vào CSDL luôn.

    Input: tên công ty người dùng gửi.
    Output: đối tượng CongTy.
    """
    ten = doc_chuoi(ten, 'cong_ty', 300)
    return CongTy.objects.get_or_create(ten=ten)[0]


# mỗi trường của tin đi kèm cách kiểm tra và đổi giá trị gửi lên
DOC_TRUONG = {
    'tieu_de': lambda v: doc_chuoi(v, 'tieu_de', 300),
    'mo_ta': lambda v: doc_chuoi(v, 'mo_ta'),
    'yeu_cau': lambda v: doc_chuoi(v, 'yeu_cau') if v else '',
    'nam': lambda v: doc_so(v, 'nam', 2000, 2100),
    'kinh_nghiem': lambda v: doc_so_hoac_rong(v, 'kinh_nghiem', 0, 600),
    'luong_min': lambda v: doc_so_hoac_rong(
        v, 'luong_min', 1, LUONG_TOI_DA
    ),
    'luong_max': lambda v: doc_so_hoac_rong(
        v, 'luong_max', 1, LUONG_TOI_DA
    ),
    'tinh': lay_tinh,
    'nganh': lay_nganh,
    'cong_ty': lay_cong_ty,
}


# lỗi giữa chừng thì bỏ hết, không để lại công ty hay tin làm dở
@transaction.atomic
def ghi_tin(tin, d):
    """Đưa dữ liệu gửi lên vào tin rồi lưu, thêm và sửa đều dùng hàm này.

    Input: tin là tin cần ghi (mới hoặc có sẵn), d là dict dữ liệu, thiếu
        trường nào thì trường đó giữ nguyên.
    Output: không trả về gì, tin đã được lưu. Có trường sai thì báo LoiNghiepVu
        và không lưu gì cả.
    """
    for truong, doc in DOC_TRUONG.items():
        if truong in d:
            setattr(tin, truong, doc(d[truong]))
    if tin.luong_min and tin.luong_max and tin.luong_min > tin.luong_max:
        raise LoiNghiepVu('luong_min không được lớn hơn luong_max')
    tin.save()
    if 'ky_nang' in d:
        tin.ky_nangs.set(
            tim_ky_nang(doc_danh_sach(d['ky_nang'], 'ky_nang'))
        )


class DanhSachTin(ApiView):
    """Tìm, lọc, sắp xếp tin; quản trị viên thì thêm được tin mới."""

    # tin ghi "Từ 20 triệu" không có luong_max thì xếp theo luong_min
    SAP_XEP = {
        'moi': '-nam',
        'luong': Coalesce('luong_max', 'luong_min').desc(),
    }
    MOI_TRANG = 10

    def get(self, request):
        """Trả về từng trang 10 tin.

        Input: tham số trên URL gồm sap_xep (moi hoặc luong), trang, và các
            tham số lọc xem ở hàm loc.
        Output: tong là số tin khớp, trang, ket_qua là các tin của trang đó.
        """
        g = request.GET
        sap_xep = g.get('sap_xep', 'moi')
        if sap_xep not in self.SAP_XEP:
            raise LoiNghiepVu('sap_xep phải là moi hoặc luong')
        trang = doc_so(g.get('trang', 1), 'trang', 1, 1_000_000)
        q = self.loc(request).order_by(self.SAP_XEP[sap_xep], 'id')
        dau = (trang - 1) * self.MOI_TRANG
        return self.tra_ve(
            {
                'tong': q.count(),
                'trang': trang,
                'ket_qua': [
                    t.to_dict() for t in q[dau : dau + self.MOI_TRANG]
                ],
            }
        )

    def loc(self, request):
        """Lọc tin, tiện thể ghi từ khóa vào lịch sử nếu đã đăng nhập.

        Input: tham số trên URL gồm nganh, tinh, luong_tu, tu_khoa, bỏ trống
            cái nào thì không lọc theo cái đó.
        Output: QuerySet tin còn lại, chưa sắp xếp.
        """
        g = request.GET
        q = lay_tin()
        if g.get('nganh'):
            ma = doc_so(g['nganh'], 'nganh', 1, 2**31)
            q = q.filter(nganh_id__in=self.lay(NganhNghe, ma).lay_ma())
        if g.get('tinh'):
            q = q.filter(tinh__ten=g['tinh'])
        if g.get('luong_tu'):
            luong_tu = doc_so(g['luong_tu'], 'luong_tu', 0, LUONG_TOI_DA)
            # cũng như lúc sắp xếp, thiếu luong_max thì xét luong_min
            q = q.filter(
                Q(luong_max__gte=luong_tu)
                | Q(luong_max=None, luong_min__gte=luong_tu)
            )
        if g.get('tu_khoa', '').strip():
            tu_khoa = doc_chuoi(g['tu_khoa'], 'tu_khoa', 200)
            q = q.filter(
                Q(tieu_de__icontains=tu_khoa) | co_ky_nang([tu_khoa])
            )
            if request.nguoi_dung:
                LichSuTimKiem.objects.create(
                    nguoi_dung=request.nguoi_dung, tu_khoa=tu_khoa
                )
        return q

    @yeu_cau(NguoiDung.QUAN_TRI)
    def post(self, request):
        """Thêm một tin, chỉ quản trị viên làm được.

        Input: JSON bắt buộc có tieu_de, mo_ta, nam, cong_ty, tinh, nganh; còn
            lương, kinh nghiệm, yêu cầu, kỹ năng thì tùy.
        Output: chi tiết tin vừa thêm, mã 201.
        """
        d = request.du_lieu
        can_co(d, 'tieu_de', 'mo_ta', 'nam', 'cong_ty', 'tinh', 'nganh')
        tin = TinTuyenDung()
        ghi_tin(tin, d)
        return self.tra_ve(chi_tiet(tin), 201)


def chi_tiet(tin):
    """Bản đầy đủ của tin, thêm những phần to_dict() đã bỏ bớt.

    Input: một tin.
    Output: dict có thêm ky_nang, mo_ta, yeu_cau.
    """
    return tin.to_dict() | {
        'ky_nang': sorted(tin.ten_ky_nang()),
        'mo_ta': tin.mo_ta,
        'yeu_cau': tin.yeu_cau,
    }


class ChiTietTin(ApiView):
    """Xem một tin; quản trị viên thì sửa, xóa được."""

    def get(self, request, ma):
        """Xem đầy đủ một tin.

        Input: ma của tin trên URL.
        Output: chi tiết tin, không có thì lỗi 404.
        """
        return self.tra_ve(chi_tiet(self.lay(TinTuyenDung, ma)))

    @yeu_cau(NguoiDung.QUAN_TRI)
    def put(self, request, ma):
        """Sửa tin, chỉ quản trị viên làm được.

        Input: ma của tin trên URL, JSON chỉ cần có trường muốn sửa.
        Output: chi tiết tin sau khi sửa.
        """
        tin = self.lay(TinTuyenDung, ma)
        ghi_tin(tin, request.du_lieu)
        return self.tra_ve(chi_tiet(tin))

    @yeu_cau(NguoiDung.QUAN_TRI)
    def delete(self, request, ma):
        """Xóa hẳn tin, chỉ quản trị viên làm được.

        Input: ma của tin trên URL.
        Output: câu thông báo đã xóa.
        """
        self.lay(TinTuyenDung, ma).delete()
        return self.tra_ve({'thong_bao': 'Đã xóa tin'})


class TinTuongTu(ApiView):
    """Tìm những tin cần bộ kỹ năng gần giống một tin."""

    def get(self, request, ma):
        """Chọn 3 tin giống nhất với tin đang xem.

        Input: ma của tin đang xem trên URL.
        Output: tin_goc, ky_nang của tin gốc và tuong_tu là 3 tin kèm do_giong.
            Tin gốc chưa có kỹ năng nào thì báo lỗi 400.
        """
        goc = self.lay(TinTuyenDung, ma)
        a = goc.ten_ky_nang()
        if not a:
            raise LoiNghiepVu('Tin này chưa có kỹ năng để so sánh')

        def do_giong(t):
            """Lấy số kỹ năng chung chia cho tổng số kỹ năng của hai tin.

            Input: t là tin đem so với tin gốc.
            Output: số từ 0 đến 1, càng gần 1 càng giống.
            """
            b = t.ten_ky_nang()
            return len(a & b) / len(a | b)

        ung_vien = kem_ky_nang(
            lay_tin().filter(co_ky_nang(a)).exclude(id=goc.id)
        )
        top = sorted(ung_vien, key=do_giong, reverse=True)[:3]
        return self.tra_ve(
            {
                'tin_goc': goc.tieu_de,
                'ky_nang': sorted(a),
                'tuong_tu': [
                    t.to_dict() | {'do_giong': round(do_giong(t), 2)}
                    for t in top
                ],
            }
        )


class CayNganh(ApiView):
    """Xem cây ngành nghề, cũng là chỗ tra mã ngành."""

    def get(self, request):
        """Trả nguyên cây, bắt đầu từ ngành gốc.

        Input: không cần tham số nào.
        Output: dict lồng nhau, mỗi ngành có id, tên và số tin.
        """
        goc = NganhNghe.objects.filter(cha=None).first()
        if not goc:
            raise KhongTimThay('Chưa nạp dữ liệu ngành nghề')
        return self.tra_ve(goc.to_dict())


# ---------- Dành cho thành viên ----------


class TinDaLuuView(ApiView):
    """Danh sách tin đã lưu của thành viên."""

    @yeu_cau()
    def get(self, request):
        """Xem lại các tin mình đã lưu.

        Input: chỉ cần token.
        Output: list tin, vừa lưu đứng đầu.
        """
        ds = (
            lay_tin()
            .filter(tindaluu__nguoi_dung=request.nguoi_dung)
            .order_by('-tindaluu__ngay_luu')
        )
        return self.tra_ve([t.to_dict() for t in ds])

    @yeu_cau()
    def post(self, request):
        """Lưu một tin, bấm lưu hai lần cũng không sao.

        Input: JSON có tin là mã của tin.
        Output: câu thông báo, mã 201 nếu vừa lưu, 200 nếu đã lưu từ trước.
        """
        can_co(request.du_lieu, 'tin')
        ma = doc_so(request.du_lieu['tin'], 'tin', 1, 2**31)
        _, moi = TinDaLuu.objects.get_or_create(
            nguoi_dung=request.nguoi_dung, tin=self.lay(TinTuyenDung, ma)
        )
        if moi:
            return self.tra_ve({'thong_bao': 'Đã lưu tin'}, 201)
        return self.tra_ve({'thong_bao': 'Tin đã có trong danh sách'})


class LichSu(ApiView):
    """Những từ khóa thành viên đã tìm."""

    @yeu_cau()
    def get(self, request):
        """Xem 20 lần tìm gần đây nhất của mình.

        Input: chỉ cần token.
        Output: list có tu_khoa và thoi_gian, mới nhất đứng đầu.
        """
        ds = LichSuTimKiem.objects.filter(nguoi_dung=request.nguoi_dung)
        return self.tra_ve(
            [
                {'tu_khoa': x.tu_khoa, 'thoi_gian': x.thoi_gian}
                for x in ds.order_by('-thoi_gian')[:20]
            ]
        )


class GoiYTin(ApiView):
    """Gợi ý tin dựa trên kỹ năng trong hồ sơ."""

    @yeu_cau()
    def get(self, request):
        """Chọn 5 tin khớp nhiều kỹ năng nhất, bằng nhau thì ưu tiên lương cao.

        Input: chỉ cần token, kỹ năng lấy từ hồ sơ.
        Output: list tin kèm khop, "3/4" là khớp 3 trong 4 kỹ năng mình có. Hồ
            sơ chưa có kỹ năng thì báo lỗi 400.
        """
        cua_toi = {k.ten for k in request.nguoi_dung.ky_nangs.all()}
        if not cua_toi:
            raise LoiNghiepVu('Hãy khai báo kỹ năng trong hồ sơ trước')
        so_khop = lambda t: len(cua_toi & t.ten_ky_nang())
        ung_vien = kem_ky_nang(
            lay_tin().filter(co_ky_nang(cua_toi))
        )
        # tin chỉ ghi "Từ 20 triệu" thì xét theo luong_min
        luong = lambda t: t.luong_max or t.luong_min or 0
        top = sorted(ung_vien, key=lambda t: (-so_khop(t), -luong(t)))[:5]
        return self.tra_ve(
            [
                t.to_dict() | {'khop': f'{so_khop(t)}/{len(cua_toi)}'}
                for t in top
            ]
        )


class KyNangConThieu(ApiView):
    """Muốn theo một ngành thì nên học thêm kỹ năng gì."""

    @yeu_cau()
    def get(self, request, ma):
        """Tìm 5 kỹ năng ngành đó cần nhiều nhất mà mình chưa có.

        Input: ma của ngành trên URL, kỹ năng của mình lấy từ hồ sơ.
        Output: nganh ghi cả đường dẫn từ gốc, da_co và nen_hoc_them.
        """
        nganh = self.lay(NganhNghe, ma)
        cua_toi = {k.ten for k in request.nguoi_dung.ky_nangs.all()}
        ds = kem_ky_nang(
            TinTuyenDung.objects.filter(
                nganh_id__in=nganh.lay_ma()
            ).only('id')
        )
        return self.tra_ve(
            {
                'nganh': ' > '.join(nganh.duong_dan()),
                'da_co': sorted(cua_toi),
                'nen_hoc_them': [
                    {'ten': ten, 'so_tin_can': so_tin}
                    for ten, so_tin in dem_ky_nang(ds, cua_toi)[:5]
                ],
            }
        )


# ---------- Thống kê ----------


class ThongKeKyNang(ApiView):
    """Bảng xếp hạng kỹ năng được tuyển nhiều."""

    def get(self, request):
        """Đếm tin theo kỹ năng rồi lấy những kỹ năng đứng đầu.

        Input: top trên URL là số kỹ năng muốn xem, từ 1 đến 100, mặc định 5.
        Output: list có ten và so_tin.
        """
        top = doc_so(request.GET.get('top', 5), 'top', 1, 100)
        ds = KyNang.objects.annotate(so_tin=Count('tinkynang'))
        return self.tra_ve(
            list(ds.order_by('-so_tin', 'ten').values('ten', 'so_tin')[:top])
        )


class KyNangDiKem(ApiView):
    """Nhà tuyển dụng cần kỹ năng này thì thường cần thêm gì."""

    def get(self, request, ten):
        """Tìm 5 kỹ năng hay xuất hiện chung với kỹ năng đang xem.

        Input: ten kỹ năng trên URL, không phân biệt hoa thường.
        Output: ky_nang, so_tin và di_kem, trong đó "60%" nghĩa là 60% số tin
            này có nhắc tới kỹ năng đi kèm.
        """
        goc = KyNang.objects.filter(ten__iexact=ten).first()
        if not goc:
            raise KhongTimThay(f'Không có kỹ năng {ten}')
        ds = kem_ky_nang(
            TinTuyenDung.objects.filter(ky_nangs=goc).only('id')
        )
        return self.tra_ve(
            {
                'ky_nang': goc.ten,
                'so_tin': len(ds),
                'di_kem': [
                    {'ten': k, 'ty_le': f'{so_tin * 100 // len(ds)}%'}
                    for k, so_tin in dem_ky_nang(ds, {goc.ten})[:5]
                ],
            }
        )


class TuKhoaPhoBien(ApiView):
    """Cho quản trị viên biết mọi người hay tìm gì."""

    @yeu_cau(NguoiDung.QUAN_TRI)
    def get(self, request):
        """Lấy 10 từ khóa được tìm nhiều nhất.

        Input: chỉ cần token của quản trị viên.
        Output: list có tu_khoa và so_lan.
        """
        ds = LichSuTimKiem.objects.values('tu_khoa').annotate(
            so_lan=Count('id')
        )
        return self.tra_ve(list(ds.order_by('-so_lan', 'tu_khoa')[:10]))


class ThongKeView(ApiView):
    """Một API dùng chung cho các kiểu thống kê trong thong_ke.py."""

    def get(self, request, loai):
        """Chọn lớp thống kê theo tên trên URL rồi chạy.

        Input: loai trên URL, là một khóa của LOAI_THONG_KE như tinh, nam.
        Output: list có nhom, so_tin, luong_trung_vi; gõ sai loai thì lỗi 404.
        """
        if loai not in LOAI_THONG_KE:
            raise KhongTimThay(f'Không có kiểu thống kê {loai}')
        lop = LOAI_THONG_KE[loai]
        # chỉ có 10 tỉnh và 21 ngành, lấy riêng nhẹ hơn join cả 8.000 tin
        ds = TinTuyenDung.objects.defer('mo_ta', 'yeu_cau')
        ds = ds.prefetch_related('tinh', 'nganh')
        if lop.can_ky_nang:
            ds = kem_ky_nang(ds)
        return self.tra_ve(lop(ds).chay())


# ---------- Danh sách API ----------


class DanhSachApi(ApiView):
    """Trang đầu của API, kể ra các đường dẫn đang có."""

    PHUONG_THUC = ('get', 'post', 'put', 'delete')

    def get(self, request):
        """Đọc thẳng từ urls.py nên thêm API mới là tự có ở đây.

        Input: không cần tham số nào.
        Output: list có duong_dan và phuong_thuc.
        """
        # import ở đây vì urls.py cũng import views.py
        from .urls import urlpatterns

        return self.tra_ve(
            [
                {
                    'duong_dan': f'/api/{p.pattern}',
                    'phuong_thuc': [
                        m.upper()
                        for m in self.PHUONG_THUC
                        if hasattr(p.callback.view_class, m)
                    ],
                }
                for p in urlpatterns
            ]
        )
