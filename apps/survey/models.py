from django.db import models


class SurveyResponse(models.Model):
    STATUS_TO_USE = 'à utiliser'
    STATUS_USED = 'utilisé'
    STATUS_CHOICES = [
        (STATUS_TO_USE, 'À utiliser'),
        (STATUS_USED, 'Utilisé'),
    ]

    code = models.CharField(max_length=11, unique=True)
    offer = models.CharField(max_length=10, default='-50%')
    product_choice = models.CharField(max_length=200)
    contact = models.JSONField()
    answers = models.JSONField()
    source = models.CharField(max_length=255, blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_TO_USE,
    )

    class Meta:
        ordering = ['-submitted_at']
        verbose_name = 'Réponse à l’enquête'
        verbose_name_plural = 'Réponses à l’enquête'

    def __str__(self):
        return f'{self.code} — {self.contact.get("prenom", "")} {self.contact.get("nom", "")}'.strip()
