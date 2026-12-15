from django.contrib.auth import authenticate


def authenticate_user(username, password):
    user = authenticate(
        username=username,
        password=password
    )

    if user is None or not user.is_active:
        return None

    return user