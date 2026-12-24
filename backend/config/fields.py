from django.db import models

from . import encryption


class EncryptedTextField(models.TextField):
    """A secret string. Can't be filtered or ordered on: the database only holds ciphertext."""

    def from_db_value(self, value, expression, connection):
        return encryption.decrypt(value) if value else (value or "")

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        if not value or encryption.is_encrypted(value):
            return value or ""
        return encryption.encrypt(value)
