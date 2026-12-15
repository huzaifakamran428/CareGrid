from .base import *

globals().update(build_settings(DATABASE_KEY, APPLICATIONS, development=False, use_auth=False))

from caregrid_common.sprint2_settings import configure
configure(globals())
