from abc import ABC, abstractmethod


class ThongKe(ABC):
    """Lớp cha của các kiểu thống kê, lớp con quyết định cách chia nhóm."""

    can_ky_nang = False

    def __init__(self, ds_tin):
        """Nhận danh sách tin cần thống kê.

        Input: ds_tin là các TinTuyenDung.
        Output: không có.
        """
        self._ds_tin = ds_tin

    @abstractmethod
    def nhom(self, tin):
        """Cho biết tin thuộc nhóm nào, lớp con phải tự viết.

        Input: tin (TinTuyenDung).
        Output: tên nhóm của tin.
        """

    def chay(self, toi_thieu=10):
        """Gom tin theo nhóm rồi tính số tin và lương từng nhóm.

        Input: toi_thieu (int) là số tin ít nhất để một nhóm được giữ lại.
        Output: list các dict gồm nhom, so_tin, luong_trung_vi; nhóm nhiều tin
            đứng trước.
        """
        cac_nhom = {}
        for t in self._ds_tin:
            cac_nhom.setdefault(self.nhom(t), []).append(t)
        return sorted(
            self._tong_hop(cac_nhom, toi_thieu),
            key=lambda x: x['so_tin'],
            reverse=True,
        )

    def _tong_hop(self, cac_nhom, toi_thieu):
        """Tính kết quả từng nhóm và bỏ nhóm có quá ít tin.

        Input: cac_nhom (dict) có khóa là tên nhóm, giá trị là list tin;
            toi_thieu (int) là số tin ít nhất.
        Output: các dict gồm nhom, so_tin, luong_trung_vi.
        """
        kq = [
            {
                'nhom': ten,
                'so_tin': len(ds),
                'luong_trung_vi': self._trung_vi(ds),
            }
            for ten, ds in cac_nhom.items()
        ]
        return filter(lambda x: x['so_tin'] >= toi_thieu, kq)

    @staticmethod
    def _trung_vi(ds):
        """Tính lương trung vị, chỉ xét tin có đủ hai mức lương.

        Input: ds (list) là các tin trong một nhóm.
        Output: int số tiền (đồng), hoặc None nếu không tin nào đủ hai mức.
        """
        luong = sorted(
            (t.luong_min + t.luong_max) // 2
            for t in ds
            if t.luong_min and t.luong_max
        )
        if not luong:
            return None
        giua = len(luong) // 2
        if len(luong) % 2 == 1:
            return luong[giua]
        return (luong[giua - 1] + luong[giua]) // 2


class ThongKeTheoTinh(ThongKe):
    """Thống kê tin theo tỉnh, thành phố."""

    def nhom(self, tin):
        """Chia nhóm theo tỉnh.

        Input: tin (TinTuyenDung).
        Output: str tên tỉnh.
        """
        return tin.tinh.ten


class ThongKeTheoNganh(ThongKe):
    """Thống kê tin theo ngành nghề."""

    def nhom(self, tin):
        """Chia nhóm theo ngành.

        Input: tin (TinTuyenDung).
        Output: str tên ngành.
        """
        return tin.nganh.ten


class ThongKeTheoKinhNghiem(ThongKe):
    """Thống kê tin theo số năm kinh nghiệm yêu cầu."""

    MOC = [
        (0, 'Không cần kinh nghiệm'),
        (12, '1 năm trở xuống'),
        (36, 'Trên 1 đến 3 năm'),
        (60, 'Trên 3 đến 5 năm'),
    ]

    def nhom(self, tin):
        """Chia nhóm theo các mốc kinh nghiệm trong MOC.

        Input: tin (TinTuyenDung).
        Output: str tên mốc kinh nghiệm.
        """
        if tin.kinh_nghiem is None:
            return 'Không nói rõ'
        for moc, ten in self.MOC:
            if tin.kinh_nghiem <= moc:
                return ten
        return 'Trên 5 năm'


class ThongKeTheoNam(ThongKe):
    """Thống kê tin theo năm đăng."""

    def nhom(self, tin):
        """Chia nhóm theo năm.

        Input: tin (TinTuyenDung).
        Output: int năm đăng tin.
        """
        return tin.nam


class ThongKeTheoKyNang(ThongKe):
    """Thống kê lương theo kỹ năng, một tin có thể thuộc nhiều nhóm."""

    can_ky_nang = True

    def nhom(self, tin):
        """Chia nhóm theo kỹ năng.

        Input: tin (TinTuyenDung).
        Output: set tên các kỹ năng (str) của tin.
        """
        return tin.ten_ky_nang()

    def chay(self, toi_thieu=10):
        """Gom tin theo từng kỹ năng, một tin rơi vào nhiều nhóm.

        Input: toi_thieu (int) là số tin ít nhất để một nhóm được giữ lại.
        Output: list các dict gồm nhom, so_tin, luong_trung_vi; nhóm lương cao
            đứng trước.
        """
        cac_nhom = {}
        for t in self._ds_tin:
            for ten in self.nhom(t):
                cac_nhom.setdefault(ten, []).append(t)
        return sorted(
            self._tong_hop(cac_nhom, toi_thieu),
            key=lambda x: x['luong_trung_vi'] or 0,
            reverse=True,
        )


LOAI_THONG_KE = {
    'tinh': ThongKeTheoTinh,
    'nganh': ThongKeTheoNganh,
    'kinh-nghiem': ThongKeTheoKinhNghiem,
    'nam': ThongKeTheoNam,
    'ky-nang-luong': ThongKeTheoKyNang,
}
