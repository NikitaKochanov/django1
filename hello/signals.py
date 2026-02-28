from django.db.models.signals import post_save
from django.dispatch import receiver
from django.core.mail import send_mail
from django.conf import settings
from .models import Task, Appointment, Invoice

@receiver(post_save, sender=Task)
def notify_task_assigned(sender, instance, created, **kwargs):
    """Отправка уведомления о новой задаче"""
    if created and instance.assigned_to and instance.assigned_to.email:
        subject = f'Новая задача: {instance.title}'
        message = f'Вам назначена новая задача:\n\n{instance.description}\n\nСрок: {instance.due_date}'
        send_mail(
            subject,
            message,
            settings.DEFAULT_FROM_EMAIL,
            [instance.assigned_to.email],
            fail_silently=True,
        )

@receiver(post_save, sender=Appointment)
def notify_appointment(sender, instance, created, **kwargs):
    """Отправка уведомления о встрече"""
    if created:
        for participant in instance.participants.all():
            if participant.email:
                subject = f'Новая встреча: {instance.title}'
                message = f'Вы приглашены на встречу:\n\n{instance.description}\n\nВремя: {instance.start_time}'
                send_mail(
                    subject,
                    message,
                    settings.DEFAULT_FROM_EMAIL,
                    [participant.email],
                    fail_silently=True,
                )

@receiver(post_save, sender=Invoice)
def update_invoice_status(sender, instance, **kwargs):
    """Обновление статуса счета при полной оплате"""
    if instance.paid_amount >= instance.total_amount and instance.status != 'paid':
        instance.status = 'paid'
        instance.save(update_fields=['status'])