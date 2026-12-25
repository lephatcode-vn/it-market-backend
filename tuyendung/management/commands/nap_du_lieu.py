import json
import re
import unicodedata

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from tuyendung.models import (
    CongTy,
    KyNang,
    NganhNghe,
    TinhThanh,
    TinKyNang,
    TinTuyenDung,
)

CAY_NGANH = {
    'Công nghệ thông tin': {
        'Phát triển phần mềm': {
            'Lập trình Web': {
                'Backend': {},
                'Frontend': {},
                'Fullstack': {},
            },
            'Lập trình di động': {},
            'Lập trình game': {},
            'Lập trình khác': {},
        },
        'Dữ liệu và AI': {},
        'Kiểm thử phần mềm': {},
        'Hạ tầng và vận hành': {
            'Phần cứng - Mạng': {},
            'DevOps - Cloud': {},
            'An ninh mạng': {},
            'Hỗ trợ IT': {},
        },
        'Phân tích nghiệp vụ - Quản lý dự án': {},
        'Thiết kế - Đồ họa': {},
        'Kinh doanh - Triển khai phần mềm': {},
        'Viễn thông': {},
        'Khác': {},
    }
}

# Xét từ trên xuống, khớp dòng nào lấy dòng đó. Fullstack đứng trước
# Backend, còn luật chung chung như "it" phải để cuối.
NGANH_THEO_TIEU_DE = [
    ('Fullstack', r'full.?stack'),
    ('Backend', r'back.?end|\bjava\b|\.net|\bphp\b|golang|node'),
    # react native là di động, đừng để rơi vào Frontend
    ('Frontend', r'front.?end|react(?!.?native)|angular|vue'),
    ('Lập trình di động', r'mobile|android|ios|flutter|react.?native'),
    ('Lập trình game', r'\bgame|\bunity'),
    (
        'Dữ liệu và AI',
        r'\bdata\b|dữ liệu|\bai\b|machine learning|trí tuệ',
    ),
    ('Kiểm thử phần mềm', r'tester|kiểm thử|\bqa\b|\bqc\b'),
    ('DevOps - Cloud', r'devops|cloud|\bsre\b'),
    ('An ninh mạng', r'security|bảo mật|an ninh|pentest'),
    ('Hỗ trợ IT', r'helpdesk|support|hỗ trợ'),
    (
        'Phân tích nghiệp vụ - Quản lý dự án',
        r'\bba\b|business analyst|project manager|product|scrum'
        r'|nghiệp vụ',
    ),
    (
        'Lập trình khác',
        r'lập trình|developer|engineer|phát triển phần mềm|software'
        r'|programmer',
    ),
    ('Thiết kế - Đồ họa', r'design|thiết kế|\bui\b|\bux\b|đồ họa|video'),
    (
        'Kinh doanh - Triển khai phần mềm',
        r'kinh doanh|sales|triển khai|account|business|\bseo\b|marketing',
    ),
    (
        'Hỗ trợ IT',
        r'\bit\b|công nghệ thông tin|cntt|kỹ thuật|máy tính'
        r'|system admin|quản trị hệ thống|technical',
    ),
]

TINH = {
    'Hồ Chí Minh': (
        r'hồ chí minh|ho chi minh|tp\.?\s?hcm|tphcm|\bhcm\b|sài gòn'
        r'|thủ đức|quận \d|phú nhuận|bình thạnh|tân bình|gò vấp'
    ),
    'Hà Nội': (
        r'hà nội|ha noi|hanoi|cầu giấy|đống đa|thanh xuân|hoàn kiếm'
        r'|từ liêm|hai bà trưng|long biên|hoàng mai|ba đình'
    ),
    'Đà Nẵng': r'đà nẵng|da nang',
    'Bình Dương': r'bình dương|thủ dầu một|dĩ an|thuận an',
    'Đồng Nai': r'đồng nai|biên hòa',
    'Hải Phòng': r'hải phòng',
    'Cần Thơ': r'cần thơ',
    'Bắc Ninh': r'bắc ninh',
}

KY_NANG = {
    'Python': r'\bpython\b',
    'Java': r'\bjava\b(?!\s*script)',
    'JavaScript': r'javascript|\bjs\b',
    'TypeScript': r'typescript',
    'SQL': r'\bsql\b|mysql|postgresql|sql server|oracle',
    'PHP': r'\bphp\b',
    'C#': r'c#',
    '.NET': r'\.net\b|dotnet',
    'C++': r'c\+\+',
    'Go': r'golang',
    'ReactJS': r'\breact',
    'Angular': r'angular',
    'VueJS': r'\bvue',
    'Node.js': r'node\.?js',
    'Spring Boot': r'spring',
    'Django': r'django',
    'Laravel': r'laravel',
    'Flutter': r'flutter',
    'Android': r'android',
    'iOS': r'\bios\b|swift',
    'Docker': r'docker',
    'Kubernetes': r'kubernetes|k8s',
    'AWS': r'\baws\b',
    'Azure': r'azure',
    'Linux': r'linux',
    'Git': r'\bgit\b',
    'HTML/CSS': r'\bhtml|\bcss',
    'MongoDB': r'mongo',
    'Redis': r'redis',
    'Power BI': r'power ?bi',
    'Excel': r'\bexcel\b',
    'Machine Learning': r'machine learning|deep learning',
    'Mạng máy tính': r'mạng máy tính|network|cisco|ccna',
    'Tiếng Anh': r'tiếng anh|english',
    'Tiếng Nhật': r'tiếng nhật|japanese|\bn[1-3]\b',
}

LUONG_THAP_NHAT = 1_000_000
LUONG_CAO_NHAT = 300_000_000

# VNPT hay ghi lương cả năm, chỉ phần quyền lợi mới nói rõ:
# "Thu nhập: từ 450 đến 600 triệu đồng/năm"
LUONG_NAM = re.compile(
    r'(?:thu nhập|lương)[: ]*(?:từ )?(\d+)(?:\s*(?:-|–|đến)\s*\d+)?'
    r'\s*triệu(?: đồng)?\s*/\s*năm'
)


def lay_he_so(x, so):
    """Đoán đơn vị của ô lương: USD, triệu hay đã là đồng.

    Input: x là ô lương đã viết thường, so là các số tách ra từ ô đó.
    Output: số cần nhân để ra đồng, không đoán được thì None.
    """
    if 'usd' in x or '$' in x:
        return settings.TY_GIA_USD
    if 'triệu' in x or re.search(r'\dtr', x):
        return 1_000_000
    if max(so) >= 100_000:
        return 1
    return None


def la_luong_nam(tin):
    """Dò trong bài xem mức lương ghi ở đầu tin có phải cho cả năm không.

    Input: một tin (dict) đọc từ file.
    Output: True nếu là lương năm.
    """
    van_ban = f'{tin["job_description"]} {tin["benefits"]}'.lower()
    # số phải trùng với ô lương, vì có bài ghi lương tháng ở ô lương
    # rồi kể thêm tổng thu nhập năm
    return any(
        re.match(rf'{so}\D', tin['salary'])
        for so in LUONG_NAM.findall(van_ban)
    )


def doc_luong(chu, theo_nam=False):
    """Đổi ô lương mỗi tin ghi một kiểu ra số tiền mỗi tháng.

    Input: chu là ô lương, ví dụ "10 - 15 triệu"; theo_nam=True thì chia 12.
    Output: cặp (thấp nhất, cao nhất) tính bằng đồng. Mức nào tin không nói,
        hoặc con số vô lý, thì là None.
    """
    x = chu.lower().strip()
    if re.search(r'/\s*(giờ|ngày|tuần)', x):
        return None, None
    # chỉ bỏ dấu chấm đứng trước đúng 3 chữ số, để 66.7 triệu
    # không biến thành 667 triệu
    x = re.sub(r'(?<=\d)[.,](?=\d{3}\b)', '', x).replace(',', '.')
    so = [float(v) for v in re.findall(r'\d+(?:\.\d+)?', x)]
    he_so = lay_he_so(x, so) if so else None
    if theo_nam:
        # có tin chỉ ghi "200 - 500", trong bài mới nói là triệu
        he_so = (he_so or 1_000_000) / 12
    if he_so is None:
        return None, None
    tien = [round(v * he_so) for v in so]
    hop_le = [
        v for v in tien if LUONG_THAP_NHAT <= v <= LUONG_CAO_NHAT
    ]
    if not hop_le or len(hop_le) != sum(v > 0 for v in tien):
        return None, None
    if len(hop_le) > 1:
        return min(hop_le), max(hop_le)
    # TiniX có tin ghi "50.000.000 - 0 VND", số 0 nghĩa là
    # không có mức trên
    if x.startswith(('từ', 'trên')) or ' - 0' in x:
        return hop_le[0], None
    if x.startswith(('tới', 'đến', 'dưới', 'lên đến', 'up', '0 - ')):
        return None, hop_le[0]
    return hop_le[0], hop_le[0]


def doc_kinh_nghiem(chu):
    """Đổi ô kinh nghiệm ra số tháng để so sánh được.

    Input: chu là ô kinh nghiệm, ví dụ "2 - 5 năm".
    Output: số tháng, ghi khoảng thì lấy đầu thấp ("2 - 5 năm" ra 24). Không
        thấy số nào thì None.
    """
    x = chu.strip().lower()
    if x == 'không' or x.startswith('dưới'):
        return 0
    so = re.findall(r'\d+', x)
    return int(so[0]) * 12 if so else None


def doc_nganh(tin):
    """Chọn ngành cho tin, chủ yếu dựa vào từ khóa trong tiêu đề.

    Input: một tin (dict) đọc từ file.
    Output: tên một ngành có trong CAY_NGANH, bí quá thì "Khác".
    """
    goc = (tin['job_industry'] or '').lower()
    if 'phần mềm' not in goc:
        if 'viễn thông' in goc:
            return 'Viễn thông'
        if 'phần cứng' in goc or 'mạng' in goc:
            return 'Phần cứng - Mạng'
    tieu_de = tin['job_title'].lower()
    for ten, mau in NGANH_THEO_TIEU_DE:
        if re.search(mau, tieu_de):
            return ten
    return 'Khác'


def doc_tinh(chu):
    """Nhận ra tỉnh từ ô địa điểm, kể cả khi chỉ ghi tên quận.

    Input: chu là ô địa điểm.
    Output: tên tỉnh; nhắc từ hai tỉnh trở lên thì "Nhiều nơi", không nhận ra
        thì "Tỉnh khác".
    """
    khop = [t for t, mau in TINH.items() if re.search(mau, chu.lower())]
    if len(khop) == 1:
        return khop[0]
    return 'Nhiều nơi' if khop else 'Tỉnh khác'


def doc_ky_nang(tin):
    """Dò xem tiêu đề, mô tả và yêu cầu của tin nhắc tới kỹ năng nào.

    Input: một tin (dict) đọc từ file.
    Output: list tên kỹ năng, lấy theo các khóa của KY_NANG.
    """
    van_ban = ' '.join(
        tin[cot] or ''
        for cot in ('job_title', 'job_description', 'requirements')
    ).lower()
    return [k for k, mau in KY_NANG.items() if re.search(mau, van_ban)]


def tao_cay(nhanh, cha=None):
    """Lưu cây ngành vào CSDL, gặp ngành con thì tự gọi lại chính mình.

    Input: nhanh là dict {tên ngành: các ngành con}, cha là ngành ngay phía
        trên, ở gốc thì là None.
    Output: không trả về gì, các ngành được tạo thẳng trong CSDL.
    """
    for ten, con in nhanh.items():
        tao_cay(con, NganhNghe.objects.create(ten=ten, cha=cha))


def doc_file(duong_dan):
    """Đọc file JSONL, mỗi dòng là một tin.

    Input: duong_dan là đường dẫn tới file.
    Output: list các tin (dict), bỏ những tin không có tiêu đề.
    """
    with open(duong_dan, encoding='utf-8') as f:
        # vài tin gõ dấu kiểu tổ hợp, nhìn giống nhau nhưng RegEx
        # không khớp nên phải đưa hết về một kiểu
        ds = [json.loads(unicodedata.normalize('NFC', d)) for d in f]
    return [t for t in ds if (t['job_title'] or '').strip()]


class Command(BaseCommand):
    """Lệnh python manage.py nap_du_lieu, đưa bộ tin TiniX vào CSDL."""

    help = 'Nạp tin tuyển dụng từ file tinix_it.jsonl vào CSDL'

    def add_arguments(self, parser):
        """Khai báo để lệnh nhận thêm đường dẫn file ở phía sau.

        Input: parser do Django đưa vào.
        Output: không trả về gì, parser có thêm tham số file.
        """
        parser.add_argument('file')

    @transaction.atomic
    def handle(self, *args, **options):
        """Phần chạy chính của lệnh, hỏng giữa chừng thì coi như chưa nạp gì.

        Input: options['file'] là đường dẫn file JSONL.
        Output: không trả về gì, nạp xong thì in số lượng ra màn hình. Không
            thấy file hoặc CSDL đã có dữ liệu thì báo CommandError.
        """
        if NganhNghe.objects.exists():
            raise CommandError(
                'CSDL đã có dữ liệu. Muốn nạp lại thì chạy '
                '"python manage.py flush" trước.'
            )
        try:
            ds = doc_file(options['file'])
        except FileNotFoundError:
            raise CommandError(f'Không thấy file {options["file"]}')

        tao_cay(CAY_NGANH)
        self.nganh = {n.ten: n for n in NganhNghe.objects.all()}
        self.tinh = {
            t: TinhThanh.objects.create(ten=t)
            for t in [*TINH, 'Nhiều nơi', 'Tỉnh khác']
        }
        self.ky_nang = {k: KyNang.objects.create(ten=k) for k in KY_NANG}
        self.cong_ty = {}

        # bulk_create gom nhiều dòng vào một câu INSERT, nhanh hơn
        # hẳn so với tạo từng tin
        TinTuyenDung.objects.bulk_create(self.tao_tin(t) for t in ds)
        ma_tin = dict(TinTuyenDung.objects.values_list('ma_goc', 'id'))
        noi = [
            TinKyNang(tin_id=ma_tin[t['id']], ky_nang=self.ky_nang[k])
            for t in ds
            for k in doc_ky_nang(t)
        ]
        TinKyNang.objects.bulk_create(noi)
        self.stdout.write(
            f'Đã nạp {len(ds)} tin, {CongTy.objects.count()} công ty, '
            f'{len(self.ky_nang)} kỹ năng, {len(noi)} lượt nhắc kỹ năng'
        )

    def lay_cong_ty(self, ten):
        """Lấy công ty đã gặp ở tin trước, chưa gặp thì tạo mới.

        Input: ten là tên công ty như trong tin.
        Output: đối tượng CongTy, tên chỉ khác hoa thường thì coi là một.
        """
        # cùng một công ty mà tin viết hoa, tin viết thường
        khoa = ten.lower()
        if khoa not in self.cong_ty:
            self.cong_ty[khoa] = CongTy.objects.get_or_create(ten=ten)[0]
        return self.cong_ty[khoa]

    def tao_tin(self, t):
        """Ráp các hàm doc_... ở trên lại để làm ra một tin hoàn chỉnh.

        Input: t là một tin (dict) đọc từ file.
        Output: TinTuyenDung mới nằm trong bộ nhớ, handle() sẽ lưu cả loạt.
        """
        luong_min, luong_max = doc_luong(
            t['salary'], la_luong_nam(t)
        )
        return TinTuyenDung(
            ma_goc=t['id'],
            tieu_de=t['job_title'].strip(),
            cong_ty=self.lay_cong_ty(
                (t['company_name'] or 'Chưa rõ').strip()
            ),
            tinh=self.tinh[doc_tinh(t['location'] or '')],
            nganh=self.nganh[doc_nganh(t)],
            luong_min=luong_min,
            luong_max=luong_max,
            kinh_nghiem=doc_kinh_nghiem(t['experience_level']),
            nam=t['year'],
            mo_ta=t['job_description'],
            yeu_cau=t['requirements'] or '',
        )
