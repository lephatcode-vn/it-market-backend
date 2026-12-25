from abc import ABC, abstractmethod


class ThongKe(ABC):
    """Khung chung của các kiểu thống kê, lớp con chỉ lo cách chia nhóm."""

    can_ky_nang = False

    def __init__(self, ds_tin):
        """Giữ lại danh sách tin để lát nữa thống kê.

        Input: ds_tin là QuerySet hoặc list các tin.
        Output: không có, chỉ gán vào đối tượng.
        """
        self._ds_tin = ds_tin

    @abstractmethod
    def nhom(self, tin):
        """Trả lời câu hỏi "tin này thuộc nhóm nào", lớp con phải tự viết.

        Input: một tin.
        Output: tên nhóm.
        """

    def chay(self, toi_thieu=10):
        """Chia tin vào các nhóm rồi tính số tin và lương của từng nhóm.

        Input: toi_thieu là số tin ít nhất, nhóm ít hơn thì bỏ vì lương tính
            ra không đáng tin.
        Output: list các dict nhom, so_tin, luong_trung_vi, nhóm đông tin nhất
            đứng đầu.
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
        """Tính từng nhóm xong thì loại nhóm quá ít tin.

        Input: cac_nhom là dict {tên nhóm: list tin}, toi_thieu như ở chay().
        Output: các dict nhom, so_tin, luong_trung_vi, chưa sắp xếp.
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
        """Tìm mức lương đứng giữa, ít bị vài tin lương quá cao kéo lệch.

        Input: ds là các tin trong nhóm, tin thiếu một trong hai mức lương thì
            bỏ qua.
        Output: số tiền (đồng), hoặc None khi không còn tin nào để tính.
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
    """Xem mỗi tỉnh có bao nhiêu tin, lương ra sao."""

    def nhom(self, tin):
        """Tin làm ở tỉnh nào thì vào nhóm đó.

        Input: một tin.
        Output: tên tỉnh.
        """
        return tin.tinh.ten


class ThongKeTheoNganh(ThongKe):
    """So sánh số tin và lương giữa các ngành."""

    def nhom(self, tin):
        """Lấy đúng ngành ghi ở tin, không gộp lên ngành cha.

        Input: một tin.
        Output: tên ngành.
        """
        return tin.nganh.ten


class ThongKeTheoKinhNghiem(ThongKe):
    """Xem lương thay đổi thế nào theo số năm kinh nghiệm."""

    MOC = [
        (0, 'Không cần kinh nghiệm'),
        (12, '1 năm trở xuống'),
        (36, 'Trên 1 đến 3 năm'),
        (60, 'Trên 3 đến 5 năm'),
    ]

    def nhom(self, tin):
        """Dò từ mốc thấp lên, gặp mốc đầu tiên đủ chứa thì dừng.

        Input: một tin, kinh nghiệm tính bằng tháng.
        Output: tên mốc như "Trên 1 đến 3 năm", hoặc "Không nói rõ".
        """
        if tin.kinh_nghiem is None:
            return 'Không nói rõ'
        for moc, ten in self.MOC:
            if tin.kinh_nghiem <= moc:
                return ten
        return 'Trên 5 năm'


class ThongKeTheoNam(ThongKe):
    """Xem số tin và lương qua từng năm đăng."""

    def nhom(self, tin):
        """Tin đăng năm nào thì vào nhóm năm đó.

        Input: một tin.
        Output: năm (int).
        """
        return tin.nam


class ThongKeTheoKyNang(ThongKe):
    """Xem kỹ năng nào được trả lương cao, một tin tính cho nhiều kỹ năng."""

    can_ky_nang = True

    def nhom(self, tin):
        """Khác các lớp trên ở chỗ một tin thuộc nhiều nhóm cùng lúc.

        Input: một tin.
        Output: set tên kỹ năng.
        """
        return tin.ten_ky_nang()

    def chay(self, toi_thieu=10):
        """Viết lại chay() vì mỗi tin phải bỏ vào mọi kỹ năng của nó.

        Input: toi_thieu là số tin ít nhất để giữ một kỹ năng.
        Output: list dict như lớp cha, nhưng xếp theo lương cao trước.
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
