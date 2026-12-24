from django.contrib.admin.apps import AdminConfig


class EveryTableAdminConfig(AdminConfig):
    def ready(self):
        # Finds the admin.py of each app first. The tables they leave out follow.
        super().ready()
        from .admin import register_all

        register_all()
