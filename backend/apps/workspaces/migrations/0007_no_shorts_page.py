from django.db import migrations


def forget(apps, schema_editor):
    """The 3D Shorts page is gone, so nobody has it hidden any more."""
    Workspace = apps.get_model("workspaces", "Workspace")
    for workspace in Workspace.objects.exclude(hidden_pages=[]):
        if "shorts" in workspace.hidden_pages:
            workspace.hidden_pages = [page for page in workspace.hidden_pages if page != "shorts"]
            workspace.save(update_fields=["hidden_pages"])


class Migration(migrations.Migration):
    dependencies = [("workspaces", "0006_hidden_pages")]
    operations = [migrations.RunPython(forget, migrations.RunPython.noop)]
