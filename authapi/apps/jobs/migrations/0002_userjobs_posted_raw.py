from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('jobs', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='userjobs',
            name='posted_raw',
            field=models.CharField(blank=True, default='', max_length=255),
        ),
    ]
