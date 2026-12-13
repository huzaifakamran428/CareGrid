from .base import *

globals().update(build_settings(DATABASE_KEY, APPLICATIONS, development=True, use_auth=False))
