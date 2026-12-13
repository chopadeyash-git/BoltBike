from io import BytesIO

from PIL import Image, ImageOps
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from bikes.models import Bike
from users.models import User
from .models import Assistance, Booking, Evidence, Notice
from .tracking import Position


def admin(user):
    return user.is_superuser


def notify_admins(message):
    recipients = User.objects.filter(is_superuser=True, is_active=True)
    Notice.objects.bulk_create([Notice(recipient=u, message=message) for u in recipients])


def participant(user, booking):
    return user.pk in (booking.renter_id, booking.bike.owner_id)


@never_cache
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def notices(request):
    rows = Notice.objects.filter(recipient=request.user)
    if request.method == "POST":
        rows.filter(seen=False).update(seen=True)
    return Response({"unread": rows.filter(seen=False).count(), "items": list(
        rows.order_by("-id").values("id", "message", "created_at", "seen")[:50])})


def clean_photo(upload):
    if not upload or upload.size > 5 * 1024 * 1024:
        raise ValidationError({"detail": "Choose a photo up to 5 MB."})
    try:
        with Image.open(upload, formats=("JPEG", "PNG", "WEBP")) as source:
            if source.width * source.height > 20000000:
                raise ValueError()
            photo = ImageOps.exif_transpose(source).convert("RGB")
            photo.thumbnail((2000, 2000))
            out = BytesIO()
            photo.save(out, "JPEG", quality=90)
            return out.getvalue()
    except (OSError, ValueError, Image.DecompressionBombError):
        raise ValidationError({"detail": "Choose a valid JPEG, PNG or WebP up to 20 megapixels."})


@never_cache
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def evidence(request, pk=None):
    user = request.user
    booking = get_object_or_404(Booking, pk=pk) if pk else None
    if booking and not participant(user, booking):
        raise PermissionDenied()
    if request.method == "GET":
        rows = Evidence.objects.filter(booking=booking)
        if not booking:
            rows = rows.filter(user=user)
        return Response(list(rows.order_by("-pk").values(
            "id", "kind", "status", "note", "created_at", "bike_id", "user__email")))
    kind = request.data.get("kind")
    bike = None
    if booking:
        stages = {"before": ("approved", "active"), "after": ("active", "completed")}
        if booking.status not in stages.get(kind, ()):
            raise ValidationError({"detail": "Choose a photo stage available for this rental."})
    elif kind == "vehicle":
        bike_id = request.data.get("bike", "")
        if not str(bike_id).isdigit():
            raise ValidationError({"detail": "Select your bike."})
        bike = get_object_or_404(Bike, owner=user, pk=bike_id)
    elif kind not in ("identity", "licence"):
        raise ValidationError({"detail": "Choose a document type."})
    row = Evidence.objects.create(user=user, booking=booking, bike=bike, kind=kind,
                                  note=str(request.data.get("note", ""))[:500],
                                  image=clean_photo(request.FILES.get("image")))
    if booking:
        other = booking.bike.owner if user == booking.renter else booking.renter
        Notice.objects.create(recipient=other, message=f"Booking #{pk} · New {kind} photo and condition report.")
    else:
        notify_admins(f"KYC document #{row.pk} awaits review.")
    return Response({"id": row.pk}, status=201)


@never_cache
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def document(request, pk):
    row = get_object_or_404(Evidence.objects.select_for_update(), pk=pk)
    if request.method == "GET":
        if row.booking_id:
            if not participant(request.user, row.booking):
                raise PermissionDenied()
        elif request.user != row.user and not admin(request.user):
            raise PermissionDenied()
        return HttpResponse(bytes(row.image), content_type="image/jpeg")
    if row.booking_id or not admin(request.user) or row.user == request.user:
        raise PermissionDenied()
    result = request.data.get("status")
    if row.status != "pending" or result not in ("verified", "rejected"):
        return Response({"detail": "Review unavailable. Refresh the queue."}, status=409)
    row.status = result
    row.reviewer = request.user
    row.save(update_fields=["status", "reviewer"])
    Notice.objects.create(recipient=row.user, message=f"KYC · {row.kind} document #{pk} {result}.")
    return Response({"status": result})


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def account(request):
    bikes = Bike.objects.filter(owner=request.user).values("id", "title")
    queue = []
    if admin(request.user):
        queue = list(Evidence.objects.filter(booking=None, status="pending").exclude(user=request.user)
                     .values("id", "kind", "user__email", "bike_id", "created_at").order_by("pk")[:50])
    return Response({"bikes": list(bikes), "queue": queue})


@never_cache
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def sos(request, pk=None):
    user = request.user
    if not pk:
        if not admin(user) or request.method != "GET":
            raise PermissionDenied()
        rows = Assistance.objects.exclude(status="resolved")
    else:
        booking = get_object_or_404(Booking.objects.select_for_update(), pk=pk)
        if not participant(user, booking) and not admin(user):
            raise PermissionDenied()
        rows = Assistance.objects.filter(booking=booking)
        if request.method == "POST":
            action = request.data.get("action")
            current = rows.exclude(status="resolved").first()
            if action == "request":
                if user != booking.renter or booking.status != "active":
                    raise PermissionDenied()
                if not current:
                    coords = {}
                    if request.data.get("position"):
                        position = Position(data=request.data["position"])
                        position.is_valid(raise_exception=True)
                        coords = {k: position.validated_data[k] for k in ("lat", "lng", "accuracy")}
                    Assistance.objects.create(booking=booking, **coords)
                    message = f"SOS · Booking #{pk} needs assistance. Open the SOS panel."
                    Notice.objects.create(recipient=booking.bike.owner, message=message)
                    notify_admins(message)
            elif current and action in ("acknowledged", "resolved"):
                if user == booking.renter and action == "acknowledged":
                    raise PermissionDenied()
                current.status = action
                if action == "resolved":
                    current.lat = current.lng = current.accuracy = None
                current.save()
                for recipient in (booking.renter, booking.bike.owner):
                    Notice.objects.create(recipient=recipient, message=f"SOS · Booking #{pk} {action}.")
            else:
                return Response({"detail": "This request is closed."}, status=409)
    return Response(list(rows.order_by("-pk").values(
        "id", "booking_id", "status", "created_at", "lat", "lng", "accuracy")[:50]))
