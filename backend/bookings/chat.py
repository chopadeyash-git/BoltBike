from django.db import transaction
from django.db.models import Count, Max, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Booking, ChatMessage

PAGE_SIZE = 50


class SendMessage(serializers.Serializer):
    body = serializers.CharField(max_length=2000)
    client_id = serializers.UUIDField()


class Cursor(serializers.Serializer):
    before = serializers.IntegerField(min_value=1, required=False)
    after = serializers.IntegerField(min_value=0, required=False)


class ReadMessages(serializers.Serializer):
    ids = serializers.ListField(child=serializers.IntegerField(min_value=1), max_length=PAGE_SIZE)


def participants(user):
    return Booking.objects.filter(Q(renter=user) | Q(bike__owner=user))


def as_message(message, user):
    return {"id": message.pk, "body": message.body, "mine": message.sender_id == user.pk,
            "created_at": message.created_at, "read": message.read_at is not None}


@never_cache
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def inbox(request):
    user = request.user
    threads = participants(user).annotate(
        latest=Max("messages__created_at"),
        unread=Count("messages", filter=Q(messages__recipient=user, messages__read_at=None)),
    ).filter(latest__isnull=False).select_related("bike__owner", "renter").order_by("-latest")
    result = []
    for booking in threads:
        other = booking.bike.owner if booking.renter_id == user.pk else booking.renter
        result.append({"id": booking.pk, "name": other.get_full_name(), "bike": booking.bike.title,
                       "unread": booking.unread, "latest": booking.latest})
    return Response(result)


@never_cache
@api_view(["GET", "POST", "PATCH"])
@permission_classes([IsAuthenticated])
def conversation(request, pk):
    user = request.user
    booking = get_object_or_404(participants(user).select_related("bike"), pk=pk)
    other_id = booking.bike.owner_id if booking.renter_id == user.pk else booking.renter_id
    messages = booking.messages.filter(Q(sender=user, recipient_id=other_id) |
                                       Q(recipient=user, sender_id=other_id))
    if request.method == "PATCH":
        read = ReadMessages(data=request.data)
        read.is_valid(raise_exception=True)
        messages.filter(pk__in=read.validated_data["ids"], recipient=user, read_at=None).update(read_at=timezone.now())
        return Response(status=204)

    if request.method == "POST":
        form = SendMessage(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        # Serialize sends per booking so a cursor never skips a later commit with a lower ID.
        with transaction.atomic():
            get_object_or_404(participants(user).select_for_update(of=("self",)), pk=pk)
            item, created = ChatMessage.objects.get_or_create(
                booking=booking, sender=user, client_id=data["client_id"],
                defaults={"recipient_id": other_id, "body": data["body"]},
            )
            if item.body != data["body"] or item.recipient_id != other_id:
                return Response({"detail": "Message identifier already used."}, status=409)
        return Response(as_message(item, user), status=201 if created else 200)

    cursor = Cursor(data=request.query_params)
    cursor.is_valid(raise_exception=True)
    params = cursor.validated_data
    if "after" in params:
        items = list(messages.filter(pk__gt=params["after"]).order_by("pk")[:PAGE_SIZE + 1])
        page = items[:PAGE_SIZE]
    else:
        if "before" in params:
            messages = messages.filter(pk__lt=params["before"])
        items = list(messages.order_by("-pk")[:PAGE_SIZE + 1])
        page = reversed(items[:PAGE_SIZE])
    return Response({"messages": [as_message(m, user) for m in page], "more": len(items) > PAGE_SIZE})
