import aioboto3

from app.core.config import settings


async def send_verification_email(email: str, verification_link: str):
    """Send an email verification link to the user's email address."""
    print("Внутри фоновой задачи перед сессией")
    session = aioboto3.Session()
    print("Сообщение на почту отправляется с таким токеном:", verification_link)
    async with session.client(
        "ses",
        endpoint_url=settings.AWS_ENDPOINT_URL,
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        region_name=settings.AWS_REGION,
    ) as client:
        subject = "Confirm your email"
        body = f"Follow the link: {verification_link}"

        await client.send_email(
            Source=settings.EMAIL_FROM,
            Destination={"ToAddresses": [email]},
            Message={
                "Subject": {"Data": subject},
                "Body": {"Text": {"Data": body}},
            },
        )


async def send_password_reset_email(email: str, reset_link: str):
    """Send a password reset link to the user's email address."""
    print("Внутри фоновой задачи перед сессией")
    session = aioboto3.Session()
    print("Сообщение на почту отправляется с таким токеном:", reset_link)
    async with session.client(
        "ses",
        endpoint_url=settings.AWS_ENDPOINT_URL,
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        region_name=settings.AWS_REGION,
    ) as client:
        subject = "Password Reset Request"
        body = f"Use this link to reset your password: {reset_link}"

        await client.send_email(
            Source=settings.EMAIL_FROM,
            Destination={"ToAddresses": [email]},
            Message={
                "Subject": {"Data": subject},
                "Body": {"Text": {"Data": body}},
            },
        )
