# Generated manually for alert management

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('detection', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='detectionresult',
            name='status',
            field=models.CharField(
                choices=[
                    ('unprocessed', '待处理'),
                    ('confirmed', '已确认'),
                    ('false_alarm', '误报'),
                ],
                default='unprocessed',
                max_length=20,
                verbose_name='告警状态'
            ),
        ),
        migrations.AddField(
            model_name='detectionresult',
            name='notes',
            field=models.TextField(blank=True, null=True, verbose_name='备注'),
        ),
        migrations.AddIndex(
            model_name='detectionresult',
            index=models.Index(fields=['status'], name='detection_d_status_idx'),
        ),
    ]
