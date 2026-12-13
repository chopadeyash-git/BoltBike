import html
from django.conf import settings
from django.core.mail import send_mail
from django.utils.html import strip_tags

from utils.logging import get_logger

logger = get_logger("core")


def _wrap_html(heading: str, body_html: str) -> str:
    """Wrap email content in a consistent, clean HTML template."""
    safe_heading = html.escape(heading)
    frontend_url = html.escape(getattr(settings, "FRONTEND_URL", "http://localhost:3000"))
    return f"""<!DOCTYPE html>
<html>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Arial, sans-serif; color: #1f2937; background-color: #f9fafb; margin: 0; padding: 24px;">
  <div style="max-width: 600px; margin: 0 auto; background: #ffffff; border-radius: 12px; border: 1px solid #e5e7eb; overflow: hidden;">
    <div style="background: #e11d48; color: #ffffff; padding: 20px 24px;">
      <h2 style="margin: 0; font-size: 20px;">BoltBike</h2>
    </div>
    <div style="padding: 24px; line-height: 1.6;">
      <h3 style="margin-top: 0; color: #111827;">{safe_heading}</h3>
      {body_html}
      <p style="margin-top: 24px; font-size: 13px; color: #6b7280;">
        Manage your rides at <a href="{frontend_url}" style="color: #e11d48;">{frontend_url}</a>
      </p>
    </div>
  </div>
</body>
</html>"""


def send_platform_email(
    recipient_list,
    subject: str,
    heading: str,
    body_html: str,
    fail_silently: bool = True,
) -> bool:
    """Send an HTML + plaintext email safely using configured Django email backend."""
    recipients = [email.strip() for email in (recipient_list or []) if email and email.strip()]
    if not recipients:
        return False

    full_html = _wrap_html(heading, body_html)
    plain_message = strip_tags(full_html)
    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@ebikerent.com")

    try:
        send_mail(
            subject=subject,
            message=plain_message,
            from_email=from_email,
            recipient_list=recipients,
            html_message=full_html,
            fail_silently=False,
        )
        return True
    except Exception as exc:
        logger.error("Failed to send email", error=str(exc), subject=subject, recipients=recipients)
        if not fail_silently:
            raise
        return False


def send_welcome_email(user) -> None:
    """Send a welcome email when a new user signs up."""
    if not getattr(user, "email", None):
        return
    name = html.escape(user.get_full_name() or user.email)
    body = (
        f"<p>Hello {name},</p>"
        "<p>Welcome to <strong>BoltBike</strong>! Your account is ready. "
        "You can now browse approved e-bikes, manage bookings, or list your own vehicles.</p>"
    )
    send_platform_email(
        [user.email],
        subject="Welcome to BoltBike!",
        heading="Welcome to BoltBike",
        body_html=body,
    )


def send_booking_created_emails(booking) -> None:
    """Notify both renter and bike owner when a new booking request is created."""
    bike_title = html.escape(booking.bike.title)
    start_str = booking.start_time.strftime("%d %b %Y, %I:%M %p %Z")
    end_str = booking.end_time.strftime("%d %b %Y, %I:%M %p %Z")

    if booking.renter.email:
        renter_name = html.escape(booking.renter.get_full_name() or booking.renter.email)
        renter_body = (
            f"<p>Hello {renter_name},</p>"
            f"<p>Your booking request <strong>#{booking.id}</strong> for <strong>{bike_title}</strong> has been submitted.</p>"
            f"<p><strong>Pickup:</strong> {start_str}<br/>"
            f"<strong>Return:</strong> {end_str}<br/>"
            f"<strong>Total:</strong> INR {booking.total_price}</p>"
        )
        send_platform_email(
            [booking.renter.email],
            subject=f"Booking Request Submitted - #{booking.id} ({booking.bike.title})",
            heading="Booking Request Submitted",
            body_html=renter_body,
        )

    owner = booking.bike.owner
    if owner.email and owner.email != booking.renter.email:
        owner_name = html.escape(owner.get_full_name() or owner.email)
        owner_body = (
            f"<p>Hello {owner_name},</p>"
            f"<p>You have received a new booking request <strong>#{booking.id}</strong> for <strong>{bike_title}</strong>.</p>"
            f"<p><strong>Pickup:</strong> {start_str}<br/>"
            f"<strong>Return:</strong> {end_str}<br/>"
            f"<strong>Total:</strong> INR {booking.total_price}</p>"
        )
        send_platform_email(
            [owner.email],
            subject=f"New Booking Request - #{booking.id} ({booking.bike.title})",
            heading="New Booking Request",
            body_html=owner_body,
        )


def send_booking_status_email(booking, actor=None) -> None:
    """Notify renter (and owner on cancellation) when booking status changes."""
    bike_title = html.escape(booking.bike.title)
    status_label = html.escape(str(booking.status).replace("_", " ").title())
    actor_note = ""
    if actor and getattr(actor, "email", None):
        actor_note = f"<p>Updated by: {html.escape(actor.get_full_name() or actor.email)}</p>"

    if booking.renter.email:
        renter_name = html.escape(booking.renter.get_full_name() or booking.renter.email)
        body = (
            f"<p>Hello {renter_name},</p>"
            f"<p>Your booking <strong>#{booking.id}</strong> for <strong>{bike_title}</strong> is now <strong>{status_label}</strong>.</p>"
            f"{actor_note}"
        )
        send_platform_email(
            [booking.renter.email],
            subject=f"Booking #{booking.id} Status: {booking.status.title()}",
            heading=f"Booking {status_label}",
            body_html=body,
        )

    owner = booking.bike.owner
    if booking.status == "cancelled" and owner.email and owner.email != booking.renter.email:
        owner_name = html.escape(owner.get_full_name() or owner.email)
        owner_body = (
            f"<p>Hello {owner_name},</p>"
            f"<p>Booking <strong>#{booking.id}</strong> for <strong>{bike_title}</strong> was marked <strong>{status_label}</strong>.</p>"
            f"{actor_note}"
        )
        send_platform_email(
            [owner.email],
            subject=f"Booking #{booking.id} Cancelled ({booking.bike.title})",
            heading="Booking Cancelled",
            body_html=owner_body,
        )


def send_payment_confirmation_email(payment) -> None:
    """Send booking payment confirmation receipt to the renter's email address."""
    booking = payment.booking
    renter = booking.renter
    if not renter.email:
        return

    renter_name = html.escape(renter.get_full_name() or renter.email)
    bike_title = html.escape(booking.bike.title)
    location = html.escape(booking.bike.location)
    body_html = f"""
    <p>Hello {renter_name},</p>
    <p>Your payment has been verified and confirmed. Here are your booking &amp; receipt details:</p>
    <table style="border-collapse: collapse; margin: 16px 0;">
        <tr><td style="padding: 6px 12px; font-weight: bold;">Booking ID:</td><td style="padding: 6px 12px;">#{booking.id}</td></tr>
        <tr><td style="padding: 6px 12px; font-weight: bold;">Bike:</td><td style="padding: 6px 12px;">{bike_title}</td></tr>
        <tr><td style="padding: 6px 12px; font-weight: bold;">Location:</td><td style="padding: 6px 12px;">{location}</td></tr>
        <tr><td style="padding: 6px 12px; font-weight: bold;">Start Time:</td><td style="padding: 6px 12px;">{booking.start_time.strftime('%d %b %Y, %I:%M %p %Z')}</td></tr>
        <tr><td style="padding: 6px 12px; font-weight: bold;">End Time:</td><td style="padding: 6px 12px;">{booking.end_time.strftime('%d %b %Y, %I:%M %p %Z')}</td></tr>
        <tr><td style="padding: 6px 12px; font-weight: bold;">Amount Paid:</td><td style="padding: 6px 12px;">{html.escape(str(payment.currency))} {payment.amount}</td></tr>
        <tr><td style="padding: 6px 12px; font-weight: bold;">Razorpay Payment ID:</td><td style="padding: 6px 12px;">{html.escape(str(payment.razorpay_payment_id))}</td></tr>
        <tr><td style="padding: 6px 12px; font-weight: bold;">Razorpay Order ID:</td><td style="padding: 6px 12px;">{html.escape(str(payment.razorpay_order_id))}</td></tr>
    </table>
    <p>Thank you for riding with BoltBike!</p>
    """
    send_platform_email(
        [renter.email],
        subject=f"Payment Confirmed - Booking #{booking.id} ({booking.bike.title})",
        heading="Payment Confirmation",
        body_html=body_html,
    )
