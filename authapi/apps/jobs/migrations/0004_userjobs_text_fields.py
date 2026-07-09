from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('jobs', '0003_userjobs_url_max_length'),
    ]

    operations = [
        migrations.AlterField(model_name='userjobs', name='job_title',    field=models.TextField(blank=True, default='')),
        migrations.AlterField(model_name='userjobs', name='company_name', field=models.TextField(blank=True, default='')),
        migrations.AlterField(model_name='userjobs', name='company_url',  field=models.TextField(blank=True, default='')),
        migrations.AlterField(model_name='userjobs', name='location',     field=models.TextField(blank=True, default='')),
        migrations.AlterField(model_name='userjobs', name='job_url',      field=models.TextField()),
        migrations.AlterField(model_name='userjobs', name='work_type',    field=models.TextField(blank=True, default='')),
        migrations.AlterField(model_name='userjobs', name='posted_at',    field=models.TextField(blank=True, default='')),
        migrations.AlterField(model_name='userjobs', name='posted_raw',   field=models.TextField(blank=True, default='')),
        migrations.AlterField(model_name='userjobs', name='salary',       field=models.TextField(blank=True, default='')),
        migrations.AlterField(model_name='userjobs', name='description',  field=models.TextField(blank=True, default='')),
        migrations.AlterField(model_name='userjobs', name='apply_url',    field=models.TextField(blank=True, default='')),
    ]
