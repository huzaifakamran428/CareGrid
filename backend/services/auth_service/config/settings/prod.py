from .base import *

globals().update(build_settings(DATABASE_KEY, APPLICATIONS, development=False, use_auth=True))

AUTH_USER_MODEL = "auth_accounts.User"
