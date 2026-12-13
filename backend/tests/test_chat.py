from uuid import uuid4

from rest_framework.test import APIClient

from bookings.models import ChatMessage


def as_client(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def test_private_chat(booking, owner, user, admin_user):
    path = f"/api/v1/bookings/{booking.id}/messages/"
    inbox = "/api/v1/bookings/inbox/"
    host, renter, outsider = map(as_client, (owner, user, admin_user))
    payload = {"body": "Where is pickup?", "client_id": str(uuid4())}
    assert APIClient().get(path).status_code in (401, 403)
    assert outsider.post(path, payload).status_code == 404
    assert renter.post(path, dict(payload, body="   ")).status_code == 400
    first = renter.post(path, payload)
    assert first.status_code == 201
    assert renter.post(path, payload).json()["id"] == first.json()["id"]
    assert renter.post(path, dict(payload, body="Other")).status_code == 409
    assert host.get(path).json()["messages"][0]["mine"] is False
    assert outsider.get(path).status_code == 404
    assert outsider.get(inbox).json() == []
    assert renter.get(inbox).json()[0]["unread"] == 0
    read = {"ids": [first.json()["id"]]}
    assert outsider.patch(path, read, format="json").status_code == 404
    renter.patch(path, read, format="json")
    assert host.get(inbox).json()[0]["unread"] == 1
    assert host.patch(path, read, format="json").status_code == 204
    assert host.get(inbox).json()[0]["unread"] == 0
    host.post(path, dict(payload, body="Main gate"))
    assert renter.get(inbox).json()[0]["unread"] == 1
    assert renter.get(path, {"after": first.json()["id"]}).json()["messages"][0]["body"] == "Main gate"


def test_history_pages(booking, owner, user):
    path = f"/api/v1/bookings/{booking.id}/messages/"
    ChatMessage.objects.bulk_create([
        ChatMessage(booking=booking, sender=user, recipient=owner, client_id=uuid4(), body=str(i))
        for i in range(52)
    ])
    client = as_client(owner)
    latest = client.get(path).json()
    assert latest["more"] and len(latest["messages"]) == 50
    older = client.get(path, {"before": latest["messages"][0]["id"]}).json()
    assert [row["body"] for row in older["messages"]] == ["0", "1"]
