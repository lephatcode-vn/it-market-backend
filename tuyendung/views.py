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
    """Bắt đăng nhập, có truyền vai trò thì kiểm tra thêm vai trò."""

    def boc(ham):
        @wraps(ham)
        def kiem_tra(self, request, *args, **kwargs):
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
    def dispatch(self, request, *args, **kwargs):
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
        return self.tra_ve(
            {'loi': f'Đường dẫn này không hỗ trợ {request.method}'}, 405
        )

    def _doc_token(self, request):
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
        du_lieu = json.loads(request.body or '{}')
        if not isinstance(du_lieu, dict):
            raise LoiNghiepVu('Dữ liệu gửi lên phải là một đối tượng JSON')
        return du_lieu

    def tra_ve(self, dl, ma=200):
        return JsonResponse(
            dl,
            status=ma,
            safe=False,
            json_dumps_params={'ensure_ascii': False},
        )

    def lay(self, model, ma):
        try:
            return model.objects.get(id=ma)
        except model.DoesNotExist:
            raise KhongTimThay(f'Không tìm thấy mã {ma}')


def tim_ky_nang(ds_ten):
    """Đổi danh sách tên thành các KyNang, không phân biệt hoa thường."""
    tat_ca = {k.ten.lower(): k for k in KyNang.objects.all()}
    la = [t for t in ds_ten if t.lower() not in tat_ca]
    if la:
        raise LoiNghiepVu(f'Không có kỹ năng: {", ".join(la)}')
    return [tat_ca[t.lower()] for t in ds_ten]


def lay_tin():
    # mô tả và yêu cầu rất dài, chỉ API chi tiết mới cần
    return TinTuyenDung.objects.select_related(
        'cong_ty', 'tinh', 'nganh'
    ).defer('mo_ta', 'yeu_cau')


def co_ky_nang(ds_ten):
    """Điều kiện lọc: tin có ít nhất một kỹ năng trong danh sách."""
    # lọc thẳng qua ky_nangs thì một tin bị lặp nhiều dòng, phải thêm
    # distinct() và SQL Server chạy rất chậm
    noi = TinKyNang.objects.filter(ky_nang__ten__in=ds_ten)
    return Q(id__in=noi.values('tin'))


def kem_ky_nang(ds_tin):
    """Lấy sẵn kỹ năng cho cả danh sách tin bằng một câu truy vấn."""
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
    """Đếm số tin nhắc tới từng kỹ năng, trừ các kỹ năng trong bo_qua."""
    dem = {}
    for t in ds_tin:
        for ten in t.ten_ky_nang() - bo_qua:
            dem[ten] = dem.get(ten, 0) + 1
    return sorted(dem.items(), key=lambda x: (-x[1], x[0]))


# ---------- Tài khoản ----------


class DangKy(ApiView):
    def post(self, request):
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
    def post(self, request):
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
    @yeu_cau()
    def get(self, request):
        return self.tra_ve(request.nguoi_dung.to_dict())

    @yeu_cau()
    def put(self, request):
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
    @yeu_cau(NguoiDung.QUAN_TRI)
    def get(self, request):
        ds = NguoiDung.objects.order_by('id')
        return self.tra_ve(
            [u.to_dict() for u in ds.prefetch_related('ky_nangs')]
        )


class ChiTietNguoiDung(ApiView):
    @yeu_cau(NguoiDung.QUAN_TRI)
    def put(self, request, ma):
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
    tinh = TinhThanh.objects.filter(ten=doc_chuoi(ten, 'tinh')).first()
    if not tinh:
        co = ', '.join(t.ten for t in TinhThanh.objects.all())
        raise LoiNghiepVu(f'Không có tỉnh {ten}. Các tỉnh hiện có: {co}')
    return tinh


def lay_nganh(ma):
    if type(ma) is int:
        nganh = NganhNghe.objects.filter(id=ma).first()
        if nganh:
            return nganh
    raise LoiNghiepVu('nganh phải là mã ngành có trong /api/nganh/')


def lay_cong_ty(ten):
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
    """Gán các trường có gửi lên vào tin rồi lưu, dùng cho cả thêm và sửa."""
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
    # tin ghi "Từ 20 triệu" không có luong_max thì xếp theo luong_min
    SAP_XEP = {
        'moi': '-nam',
        'luong': Coalesce('luong_max', 'luong_min').desc(),
    }
    MOI_TRANG = 10

    def get(self, request):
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
        d = request.du_lieu
        can_co(d, 'tieu_de', 'mo_ta', 'nam', 'cong_ty', 'tinh', 'nganh')
        tin = TinTuyenDung()
        ghi_tin(tin, d)
        return self.tra_ve(chi_tiet(tin), 201)


def chi_tiet(tin):
    return tin.to_dict() | {
        'ky_nang': sorted(tin.ten_ky_nang()),
        'mo_ta': tin.mo_ta,
        'yeu_cau': tin.yeu_cau,
    }


class ChiTietTin(ApiView):
    def get(self, request, ma):
        return self.tra_ve(chi_tiet(self.lay(TinTuyenDung, ma)))

    @yeu_cau(NguoiDung.QUAN_TRI)
    def put(self, request, ma):
        tin = self.lay(TinTuyenDung, ma)
        ghi_tin(tin, request.du_lieu)
        return self.tra_ve(chi_tiet(tin))

    @yeu_cau(NguoiDung.QUAN_TRI)
    def delete(self, request, ma):
        self.lay(TinTuyenDung, ma).delete()
        return self.tra_ve({'thong_bao': 'Đã xóa tin'})


class TinTuongTu(ApiView):
    def get(self, request, ma):
        goc = self.lay(TinTuyenDung, ma)
        a = goc.ten_ky_nang()
        if not a:
            raise LoiNghiepVu('Tin này chưa có kỹ năng để so sánh')

        def do_giong(t):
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
    def get(self, request):
        goc = NganhNghe.objects.filter(cha=None).first()
        if not goc:
            raise KhongTimThay('Chưa nạp dữ liệu ngành nghề')
        return self.tra_ve(goc.to_dict())


# ---------- Dành cho thành viên ----------


class TinDaLuuView(ApiView):
    @yeu_cau()
    def get(self, request):
        ds = (
            lay_tin()
            .filter(tindaluu__nguoi_dung=request.nguoi_dung)
            .order_by('-tindaluu__ngay_luu')
        )
        return self.tra_ve([t.to_dict() for t in ds])

    @yeu_cau()
    def post(self, request):
        can_co(request.du_lieu, 'tin')
        ma = doc_so(request.du_lieu['tin'], 'tin', 1, 2**31)
        _, moi = TinDaLuu.objects.get_or_create(
            nguoi_dung=request.nguoi_dung, tin=self.lay(TinTuyenDung, ma)
        )
        if moi:
            return self.tra_ve({'thong_bao': 'Đã lưu tin'}, 201)
        return self.tra_ve({'thong_bao': 'Tin đã có trong danh sách'})


class LichSu(ApiView):
    @yeu_cau()
    def get(self, request):
        ds = LichSuTimKiem.objects.filter(nguoi_dung=request.nguoi_dung)
        return self.tra_ve(
            [
                {'tu_khoa': x.tu_khoa, 'thoi_gian': x.thoi_gian}
                for x in ds.order_by('-thoi_gian')[:20]
            ]
        )


class GoiYTin(ApiView):
    @yeu_cau()
    def get(self, request):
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
    @yeu_cau()
    def get(self, request, ma):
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
    def get(self, request):
        top = doc_so(request.GET.get('top', 5), 'top', 1, 100)
        ds = KyNang.objects.annotate(so_tin=Count('tinkynang'))
        return self.tra_ve(
            list(ds.order_by('-so_tin', 'ten').values('ten', 'so_tin')[:top])
        )


class KyNangDiKem(ApiView):
    def get(self, request, ten):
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
    @yeu_cau(NguoiDung.QUAN_TRI)
    def get(self, request):
        ds = LichSuTimKiem.objects.values('tu_khoa').annotate(
            so_lan=Count('id')
        )
        return self.tra_ve(list(ds.order_by('-so_lan', 'tu_khoa')[:10]))


class ThongKeView(ApiView):
    def get(self, request, loai):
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
    PHUONG_THUC = ('get', 'post', 'put', 'delete')

    def get(self, request):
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
