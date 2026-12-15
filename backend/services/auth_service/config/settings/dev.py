from .base import *

globals().update(build_settings(DATABASE_KEY, APPLICATIONS, development=True, use_auth=True))

AUTH_USER_MODEL = "auth_accounts.User"
