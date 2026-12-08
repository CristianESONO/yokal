from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name='SurveyResponse',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('code', models.CharField(max_length=11, unique=True)),
                ('offer', models.CharField(default='-50%', max_length=10)),
                ('product_choice', models.CharField(max_length=200)),
                ('contact', models.JSONField()),
                ('answers', models.JSONField()),
                ('source', models.CharField(blank=True, max_length=255)),
                ('submitted_at', models.DateTimeField(auto_now_add=True)),
                ('status', models.CharField(choices=[('à utiliser', 'À utiliser'), ('utilisé', 'Utilisé')], default='à utiliser', max_length=20)),
            ],
            options={
                'verbose_name': 'Réponse à l’enquête',
                'verbose_name_plural': 'Réponses à l’enquête',
                'ordering': ['-submitted_at'],
            },
        ),
    ]
