from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class CaseInsensitiveModelBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        UserModel = get_user_model()
        if username is None:
            username = kwargs.get(UserModel.USERNAME_FIELD)

        if username is None or password is None:
            return None

        try:
            # 1. Find user by username (ignoring case)
            user = UserModel._default_manager.get(username__iexact=username)
        except UserModel.DoesNotExist:
            UserModel().set_password(password)
            return None

        # 2. Check password (Try exact, then lowercase, then uppercase)
        if user.check_password(password):
            return user

        if user.check_password(password.lower()):
            return user

        if user.check_password(password.upper()):
            return user

        # If none match, fail
        return None
