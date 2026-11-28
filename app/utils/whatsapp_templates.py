"""WhatsApp message template definitions — single source of truth.

These are pushed to Meta with ``python scripts/whatsapp_templates.py create``
and referenced by name when sending (``send_whatsapp_template``). Keep the
``params`` order identical to the ``body_params`` list callers pass.

Meta rules worth knowing before editing:
  * A body may not start or end with a variable, and variables may not sit
    side by side — put words around each {{n}}.
  * Too many variables relative to text gets a template rejected.
  * Once approved, a template's text can only be edited a limited number of
    times; for bigger changes create a new name (e.g. ``booking_confirmed_v2``).
  * ``example`` values are shown to Meta's reviewer — use realistic dummy data.
"""

from dataclasses import dataclass, field
from typing import List

BRAND = "Flora MedCare"


@dataclass(frozen=True)
class WhatsAppTemplate:
    name: str
    body: str
    params: List[str]  # what each {{n}} means, in order — documentation for callers
    example: List[str]  # sample values for Meta review, same length as params
    category: str = "UTILITY"  # UTILITY | MARKETING | AUTHENTICATION
    footer: str = BRAND
    in_use: bool = False  # True once code actually sends it
    description: str = field(default="", compare=False)


TEMPLATES: List[WhatsAppTemplate] = [
    WhatsAppTemplate(
        name="welcome_registration",
        description="Sent to every new user right after registration.",
        body=(
            "Hi {{1}}, your " + BRAND + " account has been created successfully. "
            "Please verify your email address to start booking consultations, "
            "hospitals and stays. Reply to this message if you need any help."
        ),
        params=["full_name"],
        example=["Aarav Sharma"],
        in_use=True,
    ),
    WhatsAppTemplate(
        name="booking_confirmed",
        description="Customer — booking paid and confirmed.",
        body=(
            "Hi {{1}}, your booking {{2}} at {{3}} is confirmed for {{4}}. "
            "Amount paid: {{5}}. You can view the details anytime in your "
            + BRAND + " account."
        ),
        params=["full_name", "booking_reference", "property_name", "dates", "amount"],
        example=["Aarav Sharma", "BK-20261128-001", "Sea View Apartments", "12 Dec - 15 Dec 2026", "USD 450.00"],
    ),
    WhatsAppTemplate(
        name="manager_new_booking",
        description="Property manager — a paid booking has landed.",
        body=(
            "A new booking has been received. Reference {{1}} for guest {{2}} "
            "for {{3}}. Please check the manager portal for full details."
        ),
        params=["booking_reference", "guest_name", "dates"],
        example=["BK-20261128-001", "Aarav Sharma", "12 Dec - 15 Dec 2026"],
    ),
    WhatsAppTemplate(
        name="appointment_confirmed",
        description="Patient — consultation booked, with video link.",
        body=(
            "Hi {{1}}, your consultation with {{2}} is confirmed for {{3}}. "
            "Reference: {{4}}. Join the video call here: {{5}} "
            "Please join a few minutes early."
        ),
        params=["patient_name", "doctor_name", "date_time", "reference", "meet_link"],
        example=["Aarav Sharma", "Dr. Meera Iyer", "December 12, 2026 at 10:30 AM IST", "CON-20261128-001", "https://meet.floramedcare.com/abc123"],
    ),
    WhatsAppTemplate(
        name="appointment_new_doctor",
        description="Doctor — new consultation booked, with video link.",
        body=(
            "Hello {{1}}, a new consultation has been booked by {{2}} for {{3}}. "
            "Reference: {{4}}. Join the video call here: {{5}} Thank you."
        ),
        params=["doctor_name", "patient_name", "date_time", "reference", "meet_link"],
        example=["Dr. Meera Iyer", "Aarav Sharma", "December 12, 2026 at 10:30 AM IST", "CON-20261128-001", "https://meet.floramedcare.com/abc123"],
    ),
    WhatsAppTemplate(
        name="appointment_rescheduled",
        description="Patient or doctor — consultation moved.",
        body=(
            "Hi {{1}}, your consultation {{2}} has been rescheduled to {{3}}. "
            "Please check your " + BRAND + " account for the updated details."
        ),
        params=["name", "reference", "new_date_time"],
        example=["Aarav Sharma", "CON-20261128-001", "December 14, 2026 at 11:00 AM IST"],
    ),
    WhatsAppTemplate(
        name="appointment_cancelled",
        description="Patient or doctor — consultation cancelled.",
        body=(
            "Hi {{1}}, your consultation {{2}} scheduled for {{3}} has been cancelled. "
            "Please check your " + BRAND + " account for details or to book a new slot."
        ),
        params=["name", "reference", "date_time"],
        example=["Aarav Sharma", "CON-20261128-001", "December 12, 2026 at 10:30 AM IST"],
    ),
    WhatsAppTemplate(
        name="booking_cancelled",
        description="Manager / admin — a booking was cancelled.",
        body=(
            "Booking {{1}} for guest {{2}} for {{3}} has been cancelled. "
            "Please check the portal for refund and availability details."
        ),
        params=["booking_reference", "guest_name", "dates"],
        example=["BK-20261128-001", "Aarav Sharma", "12 Dec - 15 Dec 2026"],
    ),
    WhatsAppTemplate(
        name="refund_processed",
        description="Customer — refund issued.",
        body=(
            "Hi {{1}}, your refund of {{2}} for booking {{3}} has been processed. "
            "It may take 5-7 business days to reflect in your account."
        ),
        params=["full_name", "amount", "booking_reference"],
        example=["Aarav Sharma", "USD 405.00", "BK-20261128-001"],
    ),
    WhatsAppTemplate(
        name="refund_rejected",
        description="Customer — refund request declined.",
        body=(
            "Hi {{1}}, we could not approve the refund for booking {{2}}. "
            "Reason: {{3}}. Please contact our support team if you have any questions."
        ),
        params=["full_name", "booking_reference", "reason"],
        example=["Aarav Sharma", "BK-20261128-001", "Cancelled within the non-refundable window"],
    ),
    WhatsAppTemplate(
        name="treatment_proposal_new",
        description="Patient — new treatment proposal received.",
        body=(
            "Hi {{1}}, you have received a new treatment proposal from {{2}}. "
            "Please review it in your " + BRAND + " account and respond at your convenience."
        ),
        params=["patient_name", "provider_name"],
        example=["Aarav Sharma", "Apollo Hospitals"],
    ),
]

TEMPLATES_BY_NAME = {t.name: t for t in TEMPLATES}
