from django.db import models
from django.contrib.auth.models import User
from hello.models import Client, Case, Document, Invoice


class ClientProfile(models.Model):
    """Профиль клиента для личного кабинета"""
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    client = models.ForeignKey(Client, on_delete=models.CASCADE)
    phone_verified = models.BooleanField(default=False)
    email_verified = models.BooleanField(default=False)
    notifications_enabled = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username} - {self.client}"


class ConsultationRequest(models.Model):
    """Заявка на консультацию"""
    STATUS_CHOICES = [
        ('new', 'Новая'),
        ('processed', 'Обработана'),
        ('contacted', 'Связались'),
        ('rejected', 'Отклонена'),
    ]

    full_name = models.CharField("ФИО", max_length=200)
    phone = models.CharField("Телефон", max_length=20)
    email = models.EmailField("Email")
    case_type = models.CharField("Тип дела", max_length=100)
    description = models.TextField("Описание ситуации")
    preferred_time = models.CharField("Удобное время", max_length=100, blank=True)
    status = models.CharField("Статус", max_length=20, choices=STATUS_CHOICES, default='new')
    assigned_to = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    notes = models.TextField("Заметки", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.full_name} - {self.case_type}"


class ClientMessage(models.Model):
    """Сообщения между клиентом и юристом"""
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name='client_messages')
    sender = models.ForeignKey(User, on_delete=models.CASCADE)
    message = models.TextField("Сообщение")
    file = models.FileField(upload_to='client_messages/%Y/%m/%d/', blank=True, null=True)
    is_read = models.BooleanField("Прочитано", default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Сообщение от {self.sender.username}"


class CaseUpdate(models.Model):
    """Обновления по делу для клиента"""
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name='updates')
    title = models.CharField("Заголовок", max_length=200)
    description = models.TextField("Описание")
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    important = models.BooleanField("Важное", default=False)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title