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
    """Tạo decorator bắt đăng nhập và kiểm tra vai trò.

    Input: vai_tro là các vai trò được phép, bỏ trống thì chỉ cần đăng nhập.
    Output: decorator để gắn lên các hàm get, post, put, delete.
    """

    def boc(ham):
        """Bọc thêm bước kiểm tra quyền quanh một hàm.

        Input: ham là hàm xử lý request của view.
        Output: hàm mới có kiểm tra quyền trước khi chạy ham.
        """

        @wraps(ham)
        def kiem_tra(self, request, *args, **kwargs):
            """Kiểm tra quyền rồi mới chạy hàm gốc.

            Input: request, args và kwargs được chuyển nguyên cho hàm gốc.
            Output: kết quả của hàm gốc; không đủ quyền thì báo ChuaDangNhap
                hoặc KhongCoQuyen.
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
    """Lớp cha của mọi API, lo đọc token, đọc JSON và trả lỗi."""

    def dispatch(self, request, *args, **kwargs):
        """Đọc token, JSON rồi gọi hàm xử lý và bắt lỗi chung.

        Input: request, args và kwargs lấy từ URL.
        Output: JsonResponse là kết quả của API hoặc thông báo lỗi.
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
        """Trả lỗi khi API không hỗ trợ phương thức được gọi.

        Input: request, args và kwargs lấy từ URL.
        Output: JsonResponse báo lỗi, mã 405.
        """
        return self.tra_ve(
            {'loi': f'Đường dẫn này không hỗ trợ {request.method}'}, 405
        )

    def _doc_token(self, request):
        """Tìm người dùng từ token trong header Authorization.

        Input: request có thể kèm header Authorization.
        Output: NguoiDung, hoặc None nếu không gửi token; token sai hoặc hết
            hạn thì báo ChuaDangNhap.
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
        """Đọc phần thân JSON của request.

        Input: request có thân là một đối tượng JSON hoặc để trống.
        Output: dict dữ liệu gửi lên; không phải đối tượng thì báo LoiNghiepVu.
        """
        du_lieu = json.loads(request.body or '{}')
        if not isinstance(du_lieu, dict):
            raise LoiNghiepVu('Dữ liệu gửi lên phải là một đối tượng JSON')
        return du_lieu

    def tra_ve(self, dl, ma=200):
        """Tạo phản hồi JSON, giữ nguyên tiếng Việt có dấu.

        Input: dl (dict hoặc list) là dữ liệu trả về, ma (int) là mã HTTP.
        Output: JsonResponse.
        """
        return JsonResponse(
            dl,
            status=ma,
            safe=False,
            json_dumps_params={'ensure_ascii': False},
        )

    def lay(self, model, ma):
        """Lấy một đối tượng theo mã.

        Input: model là lớp model, ma (int) là mã cần tìm.
        Output: đối tượng tìm được; không có thì báo KhongTimThay.
        """
        try:
            return model.objects.get(id=ma)
        except model.DoesNotExist:
            raise KhongTimThay(f'Không tìm thấy mã {ma}')


def tim_ky_nang(ds_ten):
    """Tìm kỹ năng theo tên, không phân biệt hoa thường.

    Input: ds_ten (list) là các tên kỹ năng.
    Output: list các KyNang; có tên lạ thì báo LoiNghiepVu.
    """
    tat_ca = {k.ten.lower(): k for k in KyNang.objects.all()}
    la = [t for t in ds_ten if t.lower() not in tat_ca]
    if la:
        raise LoiNghiepVu(f'Không có kỹ năng: {", ".join(la)}')
    return [tat_ca[t.lower()] for t in ds_ten]


def lay_tin():
    """Tạo truy vấn tin kèm sẵn công ty, tỉnh và ngành.

    Input: không có.
    Output: QuerySet các TinTuyenDung.
    """
    # mô tả và yêu cầu rất dài, chỉ API chi tiết mới cần
    return TinTuyenDung.objects.select_related(
        'cong_ty', 'tinh', 'nganh'
    ).defer('mo_ta', 'yeu_cau')


def co_ky_nang(ds_ten):
    """Tạo điều kiện lọc tin có ít nhất một kỹ năng trong danh sách.

    Input: ds_ten (list hoặc set) là các tên kỹ năng.
    Output: Q để đưa vào filter().
    """
    # lọc thẳng qua ky_nangs thì một tin bị lặp nhiều dòng, phải thêm
    # distinct() và SQL Server chạy rất chậm
    noi = TinKyNang.objects.filter(ky_nang__ten__in=ds_ten)
    return Q(id__in=noi.values('tin'))


def kem_ky_nang(ds_tin):
    """Lấy sẵn kỹ năng cho cả danh sách tin bằng một câu truy vấn.

    Input: ds_tin là QuerySet hoặc list các TinTuyenDung.
    Output: list các tin, đã điền tap_ky_nang.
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
    """Đếm số tin nhắc tới từng kỹ năng.

    Input: ds_tin (list) là các tin, bo_qua (set) là tên kỹ năng không đếm.
    Output: list các tuple (tên kỹ năng, số tin), nhiều tin đứng trước.
    """
    dem = {}
    for t in ds_tin:
        for ten in t.ten_ky_nang() - bo_qua:
            dem[ten] = dem.get(ten, 0) + 1
    return sorted(dem.items(), key=lambda x: (-x[1], x[0]))


# ---------- Tài khoản ----------


class DangKy(ApiView):
    """API đăng ký tài khoản thành viên."""

    def post(self, request):
        """Tạo tài khoản mới.

        Input: request có JSON gồm ten_dang_nhap, mat_khau, ho_ten.
        Output: JsonResponse thông tin tài khoản, mã 201.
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
    """API đăng nhập để lấy token."""

    def post(self, request):
        """Kiểm tra tài khoản và cấp token.

        Input: request có JSON gồm ten_dang_nhap, mat_khau.
        Output: JsonResponse gồm token và vai_tro.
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
    """API xem và sửa hồ sơ của người đang đăng nhập."""

    @yeu_cau()
    def get(self, request):
        """Xem hồ sơ của mình.

        Input: request không cần tham số.
        Output: JsonResponse thông tin tài khoản.
        """
        return self.tra_ve(request.nguoi_dung.to_dict())

    @yeu_cau()
    def put(self, request):
        """Sửa họ tên, kỹ năng của mình.

        Input: request có JSON gồm ho_ten, ky_nang, gửi trường nào sửa trường
            đó.
        Output: JsonResponse thông tin tài khoản sau khi sửa.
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
    """API để quản trị viên xem mọi tài khoản."""

    @yeu_cau(NguoiDung.QUAN_TRI)
    def get(self, request):
        """Xem danh sách tài khoản.

        Input: request không cần tham số.
        Output: JsonResponse danh sách tài khoản.
        """
        ds = NguoiDung.objects.order_by('id')
        return self.tra_ve(
            [u.to_dict() for u in ds.prefetch_related('ky_nangs')]
        )


class ChiTietNguoiDung(ApiView):
    """API để quản trị viên đổi vai trò, khóa hoặc mở tài khoản."""

    @yeu_cau(NguoiDung.QUAN_TRI)
    def put(self, request, ma):
        """Sửa vai trò và trạng thái của một tài khoản.

        Input: request có JSON gồm vai_tro, hoat_dong (không bắt buộc); ma
            (int) là mã tài khoản.
        Output: JsonResponse thông tin tài khoản sau khi sửa.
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
    """Tìm tỉnh theo tên.

    Input: ten (str) là tên tỉnh.
    Output: TinhThanh; không có thì báo LoiNghiepVu kèm các tỉnh hiện có.
    """
    tinh = TinhThanh.objects.filter(ten=doc_chuoi(ten, 'tinh')).first()
    if not tinh:
        co = ', '.join(t.ten for t in TinhThanh.objects.all())
        raise LoiNghiepVu(f'Không có tỉnh {ten}. Các tỉnh hiện có: {co}')
    return tinh


def lay_nganh(ma):
    """Tìm ngành theo mã.

    Input: ma (int) là mã ngành.
    Output: NganhNghe; không có thì báo LoiNghiepVu.
    """
    if type(ma) is int:
        nganh = NganhNghe.objects.filter(id=ma).first()
        if nganh:
            return nganh
    raise LoiNghiepVu('nganh phải là mã ngành có trong /api/nganh/')


def lay_cong_ty(ten):
    """Lấy công ty theo tên, chưa có thì tạo mới.

    Input: ten (str) là tên công ty.
    Output: CongTy tương ứng.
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
    """Gán các trường có gửi lên vào tin rồi lưu, dùng cho cả thêm và sửa.

    Input: tin (TinTuyenDung), d (dict) là dữ liệu gửi lên.
    Output: không trả về, tin được lưu vào CSDL; dữ liệu sai thì báo
        LoiNghiepVu.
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
    """API tìm kiếm, lọc, sắp xếp tin và thêm tin mới."""

    # tin ghi "Từ 20 triệu" không có luong_max thì xếp theo luong_min
    SAP_XEP = {
        'moi': '-nam',
        'luong': Coalesce('luong_max', 'luong_min').desc(),
    }
    MOI_TRANG = 10

    def get(self, request):
        """Xem một trang tin theo bộ lọc.

        Input: request có các tham số URL sap_xep, trang và các tham số lọc của
            hàm loc.
        Output: JsonResponse gồm tong, trang, ket_qua.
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
        """Lọc tin và ghi lại từ khóa nếu đã đăng nhập.

        Input: request có các tham số URL nganh, tinh, luong_tu, tu_khoa, đều
            không bắt buộc.
        Output: QuerySet các tin khớp bộ lọc.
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
        """Thêm tin mới, chỉ dành cho quản trị viên.

        Input: request có JSON là các trường của tin.
        Output: JsonResponse chi tiết tin vừa thêm, mã 201.
        """
        d = request.du_lieu
        can_co(d, 'tieu_de', 'mo_ta', 'nam', 'cong_ty', 'tinh', 'nganh')
        tin = TinTuyenDung()
        ghi_tin(tin, d)
        return self.tra_ve(chi_tiet(tin), 201)


def chi_tiet(tin):
    """Đổi tin thành dict đầy đủ, có cả kỹ năng, mô tả, yêu cầu.

    Input: tin (TinTuyenDung).
    Output: dict chi tiết của tin.
    """
    return tin.to_dict() | {
        'ky_nang': sorted(tin.ten_ky_nang()),
        'mo_ta': tin.mo_ta,
        'yeu_cau': tin.yeu_cau,
    }


class ChiTietTin(ApiView):
    """API xem, sửa, xóa một tin."""

    def get(self, request, ma):
        """Xem chi tiết một tin.

        Input: request, ma (int) là mã tin.
        Output: JsonResponse chi tiết tin.
        """
        return self.tra_ve(chi_tiet(self.lay(TinTuyenDung, ma)))

    @yeu_cau(NguoiDung.QUAN_TRI)
    def put(self, request, ma):
        """Sửa tin, chỉ dành cho quản trị viên.

        Input: request có JSON là các trường cần sửa; ma (int) là mã tin.
        Output: JsonResponse chi tiết tin sau khi sửa.
        """
        tin = self.lay(TinTuyenDung, ma)
        ghi_tin(tin, request.du_lieu)
        return self.tra_ve(chi_tiet(tin))

    @yeu_cau(NguoiDung.QUAN_TRI)
    def delete(self, request, ma):
        """Xóa tin, chỉ dành cho quản trị viên.

        Input: request, ma (int) là mã tin.
        Output: JsonResponse thông báo đã xóa.
        """
        self.lay(TinTuyenDung, ma).delete()
        return self.tra_ve({'thong_bao': 'Đã xóa tin'})


class TinTuongTu(ApiView):
    """API tìm các tin có kỹ năng giống một tin cho trước."""

    def get(self, request, ma):
        """Tìm 3 tin giống nhất.

        Input: request, ma (int) là mã tin gốc.
        Output: JsonResponse gồm tin_goc, ky_nang, tuong_tu.
        """
        goc = self.lay(TinTuyenDung, ma)
        a = goc.ten_ky_nang()
        if not a:
            raise LoiNghiepVu('Tin này chưa có kỹ năng để so sánh')

        def do_giong(t):
            """Tính độ giống giữa một tin và tin gốc.

            Input: t (TinTuyenDung) là tin cần so.
            Output: float từ 0 đến 1, bằng số kỹ năng chung chia cho tổng số kỹ
                năng của hai tin.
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
    """API xem cây ngành nghề."""

    def get(self, request):
        """Xem cây ngành từ gốc.

        Input: request không cần tham số.
        Output: JsonResponse cây ngành kèm số tin từng ngành.
        """
        goc = NganhNghe.objects.filter(cha=None).first()
        if not goc:
            raise KhongTimThay('Chưa nạp dữ liệu ngành nghề')
        return self.tra_ve(goc.to_dict())


# ---------- Dành cho thành viên ----------


class TinDaLuuView(ApiView):
    """API xem và lưu tin của thành viên."""

    @yeu_cau()
    def get(self, request):
        """Xem các tin đã lưu.

        Input: request không cần tham số.
        Output: JsonResponse danh sách tin, mới lưu đứng trước.
        """
        ds = (
            lay_tin()
            .filter(tindaluu__nguoi_dung=request.nguoi_dung)
            .order_by('-tindaluu__ngay_luu')
        )
        return self.tra_ve([t.to_dict() for t in ds])

    @yeu_cau()
    def post(self, request):
        """Lưu một tin.

        Input: request có JSON gồm tin là mã tin.
        Output: JsonResponse thông báo, mã 201 nếu vừa lưu, 200 nếu đã có.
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
    """API xem lịch sử tìm kiếm của thành viên."""

    @yeu_cau()
    def get(self, request):
        """Xem 20 lần tìm gần nhất.

        Input: request không cần tham số.
        Output: JsonResponse danh sách gồm tu_khoa, thoi_gian.
        """
        ds = LichSuTimKiem.objects.filter(nguoi_dung=request.nguoi_dung)
        return self.tra_ve(
            [
                {'tu_khoa': x.tu_khoa, 'thoi_gian': x.thoi_gian}
                for x in ds.order_by('-thoi_gian')[:20]
            ]
        )


class GoiYTin(ApiView):
    """API gợi ý tin hợp với kỹ năng của thành viên."""

    @yeu_cau()
    def get(self, request):
        """Tìm 5 tin khớp nhiều kỹ năng nhất.

        Input: request không cần tham số.
        Output: JsonResponse danh sách tin kèm khop, ví dụ "3/4".
        """
        cua_toi = {k.ten for k in request.nguoi_dung.ky_nangs.all()}
        if not cua_toi:
            raise LoiNghiepVu('Hãy khai báo kỹ năng trong hồ sơ trước')
        so_khop = lambda t: len(cua_toi & t.ten_ky_nang())
        ung_vien = kem_ky_nang(
            lay_tin().filter(co_ky_nang(cua_toi))
        )
        top = sorted(
            ung_vien, key=lambda t: (-so_khop(t), -(t.luong_max or 0))
        )[:5]
        return self.tra_ve(
            [
                t.to_dict() | {'khop': f'{so_khop(t)}/{len(cua_toi)}'}
                for t in top
            ]
        )


class KyNangConThieu(ApiView):
    """API cho thành viên biết nên học thêm kỹ năng gì để theo một ngành."""

    @yeu_cau()
    def get(self, request, ma):
        """Tìm 5 kỹ năng ngành cần nhiều nhất mà mình chưa có.

        Input: request, ma (int) là mã ngành.
        Output: JsonResponse gồm nganh, da_co, nen_hoc_them.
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
    """API xếp hạng kỹ năng được nhiều tin yêu cầu."""

    def get(self, request):
        """Xem các kỹ năng được cần nhiều nhất.

        Input: request có tham số URL top (1 đến 100, mặc định 5).
        Output: JsonResponse danh sách gồm ten, so_tin.
        """
        top = doc_so(request.GET.get('top', 5), 'top', 1, 100)
        ds = KyNang.objects.annotate(so_tin=Count('tinkynang'))
        return self.tra_ve(
            list(ds.order_by('-so_tin', 'ten').values('ten', 'so_tin')[:top])
        )


class KyNangDiKem(ApiView):
    """API tìm các kỹ năng hay đi cùng một kỹ năng."""

    def get(self, request, ten):
        """Tìm 5 kỹ năng hay đi kèm nhất.

        Input: request, ten (str) là tên kỹ năng.
        Output: JsonResponse gồm ky_nang, so_tin, di_kem.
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
    """API để quản trị viên xem từ khóa được tìm nhiều."""

    @yeu_cau(NguoiDung.QUAN_TRI)
    def get(self, request):
        """Xem 10 từ khóa được tìm nhiều nhất.

        Input: request không cần tham số.
        Output: JsonResponse danh sách gồm tu_khoa, so_lan.
        """
        ds = LichSuTimKiem.objects.values('tu_khoa').annotate(
            so_lan=Count('id')
        )
        return self.tra_ve(list(ds.order_by('-so_lan', 'tu_khoa')[:10]))


class ThongKeView(ApiView):
    """API thống kê tin theo tỉnh, ngành, kinh nghiệm, năm hoặc kỹ năng."""

    def get(self, request, loai):
        """Chạy một kiểu thống kê.

        Input: request, loai (str) là một khóa trong LOAI_THONG_KE.
        Output: JsonResponse danh sách gồm nhom, so_tin, luong_trung_vi.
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
    """API liệt kê mọi đường dẫn của hệ thống."""

    PHUONG_THUC = ('get', 'post', 'put', 'delete')

    def get(self, request):
        """Xem danh sách API.

        Input: request không cần tham số.
        Output: JsonResponse danh sách gồm duong_dan, phuong_thuc.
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
