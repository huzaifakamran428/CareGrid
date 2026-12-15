from rest_framework.permissions import BasePermission


class RolePermission(BasePermission):
    allowed_roles = ()

    def has_permission(self, request, view):
        user = request.user

        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and getattr(user, "role", None) in self.allowed_roles
        )


class IsSystemAdmin(RolePermission):
    allowed_roles = ("system_admin",)


class IsMembershipAdmin(RolePermission):
    allowed_roles = ("membership_admin",)


class IsNGO(RolePermission):
    allowed_roles = ("ngo",)


class IsBeneficiary(RolePermission):
    allowed_roles = ("beneficiary",)


class IsSystemOrMembershipAdmin(RolePermission):
    allowed_roles = (
        "system_admin",
        "membership_admin",
    )