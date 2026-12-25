#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys


def main():
    """Chạy lệnh quản trị của Django.

    Input: các tham số gõ trên dòng lệnh (sys.argv).
    Output: không trả về, chỉ thực hiện lệnh.
    """
    # cửa sổ lệnh Windows để mặc định thì in tiếng Việt bị lỗi
    sys.stdout.reconfigure(encoding='utf-8')
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'vieclamit.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
