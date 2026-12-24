from abc import ABC, abstractmethod


class ThongKe(ABC):
    can_ky_nang = False

    def __init__(self, ds_tin):
        self._ds_tin = ds_tin

    @abstractmethod
    def nhom(self, tin): ...

    def chay(self, toi_thieu=10):
        """Gom tin theo nhóm, nhóm nhiều tin đứng trước."""
        cac_nhom = {}
        for t in self._ds_tin:
            cac_nhom.setdefault(self.nhom(t), []).append(t)
        return sorted(
            self._tong_hop(cac_nhom, toi_thieu),
            key=lambda x: x['so_tin'],
            reverse=True,
        )

    def _tong_hop(self, cac_nhom, toi_thieu):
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
        """Chỉ tính trên tin có đủ hai mức lương."""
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
    def nhom(self, tin):
        return tin.tinh.ten


class ThongKeTheoNganh(ThongKe):
    def nhom(self, tin):
        return tin.nganh.ten


class ThongKeTheoKinhNghiem(ThongKe):
    MOC = [
        (0, 'Không cần kinh nghiệm'),
        (12, '1 năm trở xuống'),
        (36, 'Trên 1 đến 3 năm'),
        (60, 'Trên 3 đến 5 năm'),
    ]

    def nhom(self, tin):
        if tin.kinh_nghiem is None:
            return 'Không nói rõ'
        for moc, ten in self.MOC:
            if tin.kinh_nghiem <= moc:
                return ten
        return 'Trên 5 năm'


class ThongKeTheoNam(ThongKe):
    def nhom(self, tin):
        return tin.nam


class ThongKeTheoKyNang(ThongKe):
    can_ky_nang = True

    def nhom(self, tin):
        return tin.ten_ky_nang()

    def chay(self, toi_thieu=10):
        """Một tin rơi vào nhiều nhóm, nhóm lương cao đứng trước."""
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
