from .base import *

globals().update(build_settings(DATABASE_KEY, APPLICATIONS, development=False, use_auth=False))
