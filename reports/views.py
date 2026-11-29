import base64
import re
from datetime import date

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.http import JsonResponse
from django.utils.dateparse import parse_date
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods

from .models import Report, StatusHistory


def json_body(request):
    try:
        import json
        return json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return {}


def report_data(report, request):
    photo = report.photo.url if report.photo else ""
    return {
        "id": report.id,
        "no": report.ticket_number,
        "user": report.reporter.username,
        "nama": report.name,
        "kat": report.category,
        "lokasi": report.location,
        "tgl": report.damage_date.isoformat(),
        "urg": report.urgency,
        "desk": report.description,
        "foto": request.build_absolute_uri(photo) if photo else "",
        "status": report.status,
        "at": int(report.created_at.timestamp() * 1000),
        "log": [
            {
                "s": item.status,
                "at": int(item.created_at.timestamp() * 1000),
                "by": item.author.username if item.author else "",
                "note": item.note,
            }
            for item in report.history.select_related("author").all()
        ],
    }


@require_http_methods(["GET"])
def me(request):
    if not request.user.is_authenticated:
        return JsonResponse({"authenticated": False})
    return JsonResponse({
        "authenticated": True,
        "name": request.user.username,
        "full": request.user.get_full_name() or request.user.username,
        "role": "admin" if request.user.is_staff else "user",
    })


@csrf_protect
@require_http_methods(["POST"])
def register(request):
    data = json_body(request)
    full_name = str(data.get("full_name", "")).strip()
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))
    if len(full_name) < 3:
        return JsonResponse({"error": "Nama lengkap minimal 3 karakter."}, status=400)
    if not re.fullmatch(r"[A-Za-z0-9_.]{3,20}", username):
        return JsonResponse({"error": "Username 3–20 karakter: huruf, angka, titik, atau garis bawah."}, status=400)
    if len(password) < 6:
        return JsonResponse({"error": "Password minimal 6 karakter."}, status=400)
    if User.objects.filter(username__iexact=username).exists():
        return JsonResponse({"error": "Username sudah dipakai. Pilih username lain."}, status=400)

    names = full_name.split(" ", 1)
    user = User.objects.create_user(
        username=username,
        password=password,
        first_name=names[0],
        last_name=names[1] if len(names) > 1 else "",
    )
    login(request, user)
    return JsonResponse({"ok": True, "name": user.username, "full": full_name, "role": "user"})


@csrf_protect
@require_http_methods(["POST"])
def login_view(request):
    data = json_body(request)
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))
    role = str(data.get("role", "user"))
    user = authenticate(request, username=username, password=password)
    if user is None:
        return JsonResponse({"error": "Username, password, atau peran tidak sesuai."}, status=401)
    if role == "admin" and not user.is_staff:
        return JsonResponse({"error": "Akun ini bukan administrator."}, status=403)
    if role == "user" and user.is_staff:
        return JsonResponse({"error": "Gunakan peran Admin untuk masuk."}, status=403)
    login(request, user)
    return JsonResponse({
        "ok": True,
        "name": user.username,
        "full": user.get_full_name() or user.username,
        "role": "admin" if user.is_staff else "user",
    })


@csrf_protect
@require_http_methods(["POST"])
def logout_view(request):
    logout(request)
    return JsonResponse({"ok": True})


@require_http_methods(["GET", "POST"])
def reports(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Autentikasi diperlukan."}, status=401)

    if request.method == "GET":
        queryset = Report.objects.all() if request.user.is_staff else Report.objects.filter(reporter=request.user)
        return JsonResponse([report_data(report, request) for report in queryset.select_related("reporter").prefetch_related("history")], safe=False)

    data = json_body(request)
    damage_date = parse_date(str(data.get("damage_date", "")))
    if not damage_date or damage_date > date.today():
        return JsonResponse({"error": "Tanggal kerusakan tidak valid."}, status=400)
    required = {
        "name": str(data.get("name", "")).strip(),
        "category": str(data.get("category", "")).strip(),
        "location": str(data.get("location", "")).strip(),
    }
    if not all(required.values()):
        return JsonResponse({"error": "Nama barang, kategori, dan lokasi wajib diisi."}, status=400)

    report = Report.objects.create(
        reporter=request.user,
        name=required["name"],
        category=required["category"],
        location=required["location"],
        damage_date=damage_date,
        urgency=str(data.get("urgency", "Sedang")) if str(data.get("urgency", "Sedang")) in dict(Report.URGENCY_CHOICES) else "Sedang",
        description=str(data.get("description", "")).strip(),
    )

    photo_base64 = str(data.get("photo_base64", ""))
    match = re.match(r"^data:image/(?P<ext>[^;]+);base64,(?P<data>.+)$", photo_base64, re.DOTALL)
    if match:
        ext = match.group("ext").lower().replace("jpeg", "jpg")
        try:
            report.photo.save(f"{report.ticket_number}.{ext}", ContentFile(base64.b64decode(match.group("data"))), save=True)
        except Exception:
            report.delete()
            return JsonResponse({"error": "Foto tidak dapat diproses."}, status=400)

    StatusHistory.objects.create(report=report, status="Menunggu", note="Laporan dibuat", author=request.user)
    return JsonResponse(report_data(report, request), status=201)


@require_http_methods(["GET", "PATCH", "DELETE"])
def report_detail(request, report_id):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Autentikasi diperlukan."}, status=401)
    try:
        report = Report.objects.select_related("reporter").prefetch_related("history").get(id=report_id)
    except Report.DoesNotExist:
        return JsonResponse({"error": "Laporan tidak ditemukan."}, status=404)
    if not request.user.is_staff and report.reporter_id != request.user.id:
        return JsonResponse({"error": "Anda tidak memiliki akses ke laporan ini."}, status=403)

    if request.method == "GET":
        return JsonResponse(report_data(report, request))
    if request.method == "DELETE":
        if not request.user.is_staff and report.status != "Menunggu":
            return JsonResponse({"error": "Laporan yang sudah diproses tidak dapat dihapus."}, status=403)
        report.delete()
        return JsonResponse({"ok": True})

    data = json_body(request)
    status = str(data.get("status", report.status))
    if not request.user.is_staff:
        return JsonResponse({"error": "Hanya admin yang dapat mengubah status."}, status=403)
    if status not in dict(Report.STATUS_CHOICES):
        return JsonResponse({"error": "Status tidak valid."}, status=400)
    note = str(data.get("note", "")).strip()
    report.status = status
    report.save(update_fields=["status", "updated_at"])
    StatusHistory.objects.create(report=report, status=status, note=note, author=request.user)
    return JsonResponse(report_data(report, request))
