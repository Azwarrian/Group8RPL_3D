# RPL Kelompok Repository 
- Muhammad Guntur Sarwoko (Ketua) 
- Azwar Riansyah
- Yafi Abhiyasa Ichsan
- Anugrah Linson Putra Adittama

## Fast Rep Django Backend

Aplikasi Fast Rep menyimpan akun, laporan, foto, dan riwayat status melalui Django.

```powershell
py -m pip install -r requirements.txt
py manage.py migrate
py manage.py createsuperuser
py manage.py runserver
```

Buka `http://127.0.0.1:8000/`.

Pilih peran **Admin** saat login untuk akun dengan akses `is_staff`. Dashboard Django tersedia di `/admin/`.
