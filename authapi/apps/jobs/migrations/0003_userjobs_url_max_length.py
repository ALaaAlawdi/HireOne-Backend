from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('jobs', '0002_userjobs_posted_raw'),
    ]

    operations = [
        migrations.AlterField(
            model_name='userjobs',
            name='job_url',
            field=models.CharField(max_length=500),
        ),
        migrations.AlterField(
            model_name='userjobs',
            name='apply_url',
            field=models.CharField(max_length=500),
        ),
        migrations.AlterField(
            model_name='userjobs',
            name='company_url',
            field=models.CharField(max_length=500),
        ),
    ]
