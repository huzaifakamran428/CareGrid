# Phase 5.5 configuration

Run from repository root with the virtual environment active. The three core settings register the same nine applications using qualified imports and stable service-prefixed labels. Only organization_service/manage.py should generate or apply core migrations. The guard is a workflow safeguard, not a security boundary. Do not run migrations yet. Model packages must explicitly import model classes in their __init__.py files when implemented.

Auth uses Django built-in auth temporarily; decide custom user model before initial auth migrations. Other services do not register local auth tables. Mobile is deliberately untouched pending inspection of its existing migration and user model. Production settings require injected environment variables and are not a complete deployment security configuration. No APIs, middleware for authentication, business models or migrations are provided here.
