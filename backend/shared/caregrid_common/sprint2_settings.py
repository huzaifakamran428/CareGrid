import os
class Router:
    def db_for_read(self, model, **hints):
        return self.alias(model)
    db_for_write = db_for_read
    def alias(self, model):
        if model._meta.app_label in ('auth_accounts','auth','contenttypes'):
            return 'identity'
        if model._meta.app_label == 'admin_audit_logs':
            return 'audit'
        return 'default'
    def allow_migrate(self, db, app_label, **hints):
        target = 'identity' if app_label in ('auth_accounts','auth','contenttypes') else 'audit' if app_label == 'admin_audit_logs' else 'default'
        return db == target

def configure(g):
    g['INSTALLED_APPS'] = list(dict.fromkeys(g['INSTALLED_APPS'] + ['django.contrib.auth','rest_framework','drf_spectacular','services.auth_service.apps.accounts.apps.CareGridAppConfig','services.admin_service.apps.audit_logs.apps.CareGridAppConfig']))
    g['AUTH_USER_MODEL'] = 'auth_accounts.User'
    g['REST_FRAMEWORK'] = {'DEFAULT_AUTHENTICATION_CLASSES':['caregrid_common.sprint2_auth.SignedAuthentication'],'DEFAULT_PERMISSION_CLASSES':['rest_framework.permissions.IsAuthenticated'],'DEFAULT_SCHEMA_CLASS':'drf_spectacular.openapi.AutoSchema'}
    g['DATABASES']['identity'] = dict(g['DATABASES']['default'], NAME=os.environ['DB_AUTH_NAME'])
    g['DATABASES']['audit'] = dict(g['DATABASES']['default'], NAME=os.environ['DB_ADMIN_NAME'])
    g['DATABASE_ROUTERS'] = ['caregrid_common.sprint2_settings.Router']
    g['PASSWORD_HASHERS'] = ['django.contrib.auth.hashers.PBKDF2PasswordHasher']
    g['AUTH_PASSWORD_VALIDATORS'] = [{'NAME':'django.contrib.auth.password_validation.MinimumLengthValidator','OPTIONS':{'min_length':12}}]
    g['SPECTACULAR_SETTINGS'] = {'TITLE':'CareGrid Sprint 2 API','VERSION':'1.0','SERVE_PERMISSIONS':['rest_framework.permissions.AllowAny'],'SERVE_AUTHENTICATION':[]}
