from rest_framework_simplejwt.tokens import SlidingToken

# Claim carrying an HMAC of the user's password hash
# A password change alters the hash, so every token issued before it stops matching
AUTH_HASH_CLAIM = "auth_hash"


class UserSlidingToken(SlidingToken):
    @classmethod
    def for_user(cls, user):
        token = super().for_user(user)
        token[AUTH_HASH_CLAIM] = user.get_session_auth_hash()
        return token
