from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    initial = True
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.CreateModel(
                    name='Plans',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('name', models.TextField(default='Basic', max_length=100)),
                        ('description', models.TextField()),
                        ('price', models.DecimalField(decimal_places=2, max_digits=8)),
                        ('duration', models.CharField(choices=[('1D', '1 Day'), ('1M', '1 Month')], max_length=20)),
                        ('created_at', models.DateTimeField(auto_now_add=True)),
                        ('updated_at', models.DateTimeField(auto_now=True)),
                    ],
                    options={'db_table': 'authapp_plans'},
                ),
                migrations.CreateModel(
                    name='UserPlans',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('start_date', models.DateTimeField(auto_now_add=True)),
                        ('end_date', models.DateTimeField()),
                        ('is_active', models.BooleanField(default=True)),
                        ('is_cancelled', models.BooleanField(default=False)),
                        ('created_at', models.DateTimeField(auto_now_add=True)),
                        ('updated_at', models.DateTimeField(auto_now=True)),
                        ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
                        ('plan', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='subscriptions.plans')),
                    ],
                    options={'db_table': 'authapp_userplans'},
                ),
            ],
            database_operations=[],
        ),
    ]
