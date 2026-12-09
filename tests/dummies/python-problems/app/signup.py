"""Signup handler. See tests/dummies/README.md for the PLANTED marker format."""
import smtplib


def register(request):
    # PLANTED:GAP the welcome email is sent inline on the request; a slow SMTP server blocks the user (it should be a queued job)
    with smtplib.SMTP("smtp.example.com") as server:
        server.sendmail("noreply@example.com", [request.email], "Welcome")
