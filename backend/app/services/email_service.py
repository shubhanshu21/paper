import os
from flask import current_app, render_template

class EmailService:
    def __init__(self):
        self.environment = os.getenv('FLASK_ENV', 'development')

    def _send_email(self, recipient, subject, template_name, **kwargs):
        html_body = render_template(f'emails/{template_name}.html', **kwargs)
        text_body = render_template(f'emails/{template_name}.txt', **kwargs)

        if self.environment == 'development':
            print(f"--- DEVELOPMENT EMAIL ---")
            print(f"To: {recipient}")
            print(f"Subject: {subject}")
            print(f"HTML Body:\n{html_body}")
            print(f"Text Body:\n{text_body}")
            print(f"-------------------------")
        else:
            # In a production environment, integrate with an email service like SendGrid or AWS SES
            # Example (pseudo-code for SendGrid):
            # from sendgrid import SendGridAPIClient
            # from sendgrid.helpers.mail import Mail
            #
            # message = Mail(
            #     from_email='noreply@yourdomain.com',
            #     to_emails=recipient,
            #     subject=subject,
            #     html_content=html_body)
            # try:
            #     sendgrid_client = SendGridAPIClient(os.environ.get('SENDGRID_API_KEY'))
            #     response = sendgrid_client.send(message)
            #     print(f"Email sent to {recipient} via SendGrid. Status Code: {response.status_code}")
            # except Exception as e:
            #     print(f"Error sending email to {recipient} via SendGrid: {e}")
            print(f"--- PRODUCTION EMAIL (Placeholder) ---")
            print(f"To: {recipient}")
            print(f"Subject: {subject}")
            print(f"HTML Body (truncated): {html_body[:100]}...")
            print(f"--------------------------------------")

    def send_welcome_email(self, user):
        subject = "Welcome to Broker!"
        self._send_email(user.email, subject, "welcome_email", user=user)

    def send_order_confirmation(self, user, order):
        subject = f"Order Confirmation: {order.id}"
        self._send_email(user.email, subject, "order_confirmation", user=user, order=order)

    def send_daily_summary(self, user, portfolio_summary):
        subject = "Your Daily Portfolio Summary"
        self._send_email(user.email, subject, "daily_summary", user=user, portfolio_summary=portfolio_summary)

    def send_limit_order_executed(self, user, order):
        subject = f"Limit Order Executed: {order.id}"
        self._send_email(user.email, subject, "limit_order_executed", user=user, order=order)

    def send_price_alert(self, user, stock, alert):
        subject = f"Price Alert: {stock.symbol}"
        self._send_email(user.email, subject, "price_alert", user=user, stock=stock, alert=alert)