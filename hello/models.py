from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from decimal import Decimal


class Client(models.Model):
    first_name = models.CharField("Имя", max_length=100)
    last_name = models.CharField("Фамилия", max_length=100)
    phone = models.CharField("Телефон", max_length=20, blank=True)
    email = models.EmailField("Email", blank=True)
    address = models.TextField("Адрес", blank=True)
    notes = models.TextField("Заметки", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Клиент"
        verbose_name_plural = "Клиенты"
        ordering = ['last_name', 'first_name']

    def __str__(self):
        return f"{self.first_name} {self.last_name}"


class Case(models.Model):
    STATUS_CHOICES = [
        ('new', 'Новое'),
        ('in_progress', 'В процессе'),
        ('awaiting_documents', 'Ожидание документов'),
        ('in_court', 'В суде'),
        ('suspended', 'Приостановлено'),
        ('completed', 'Завершено'),
        ('archived', 'В архиве'),
    ]

    CASE_TYPES = [
        ('civil', 'Гражданское дело'),
        ('criminal', 'Уголовное дело'),
        ('administrative', 'Административное дело'),
        ('arbitration', 'Арбитражное дело'),
        ('family', 'Семейное дело'),
        ('inheritance', 'Наследственное дело'),
        ('corporate', 'Корпоративное право'),
        ('other', 'Другое'),
    ]

    title = models.CharField("Название дела", max_length=200)
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='cases')
    case_number = models.CharField("Номер дела", max_length=100, blank=True)
    case_type = models.CharField("Тип дела", max_length=50, choices=CASE_TYPES, default='civil')
    description = models.TextField("Описание", blank=True)
    responsible = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                    verbose_name="Ответственный")
    status = models.CharField("Статус", max_length=50, choices=STATUS_CHOICES, default='new')
    created_at = models.DateTimeField("Дата создания", auto_now_add=True)
    updated_at = models.DateTimeField("Дата обновления", auto_now=True)
    start_date = models.DateField("Дата начала", null=True, blank=True)
    end_date = models.DateField("Дата окончания", null=True, blank=True)
    court = models.CharField("Суд", max_length=200, blank=True)
    judge = models.CharField("Судья", max_length=200, blank=True)

    class Meta:
        verbose_name = "Дело"
        verbose_name_plural = "Дела"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.case_number} - {self.title}" if self.case_number else self.title


class ContactPerson(models.Model):
    """Контактные лица для клиентов (например, представители компаний)"""
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='contacts')
    first_name = models.CharField("Имя", max_length=100)
    last_name = models.CharField("Фамилия", max_length=100)
    position = models.CharField("Должность", max_length=100, blank=True)
    phone = models.CharField("Телефон", max_length=20, blank=True)
    email = models.EmailField("Email", blank=True)
    is_primary = models.BooleanField("Основной контакт", default=False)

    class Meta:
        verbose_name = "Контактное лицо"
        verbose_name_plural = "Контактные лица"

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.position})"


class Interaction(models.Model):
    """История взаимодействий с клиентами"""
    INTERACTION_TYPES = [
        ('call', 'Звонок'),
        ('meeting', 'Встреча'),
        ('email', 'Email'),
        ('court_session', 'Судебное заседание'),
        ('consultation', 'Консультация'),
        ('other', 'Другое'),
    ]

    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='interactions')
    case = models.ForeignKey(Case, on_delete=models.SET_NULL, null=True, blank=True, related_name='interactions')
    interaction_type = models.CharField("Тип взаимодействия", max_length=50, choices=INTERACTION_TYPES)
    description = models.TextField("Содержание")
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField("Дата и время", auto_now_add=True)
    scheduled_for = models.DateTimeField("Запланировано на", null=True, blank=True)
    duration = models.DurationField("Продолжительность", null=True, blank=True)

    class Meta:
        verbose_name = "Взаимодействие"
        verbose_name_plural = "Взаимодействия"
        ordering = ['-created_at']


class Document(models.Model):
    DOCUMENT_TYPES = [
        ('contract', 'Договор'),
        ('claim', 'Исковое заявление'),
        ('response', 'Ответ на иск'),
        ('motion', 'Ходатайство'),
        ('evidence', 'Доказательство'),
        ('court_decision', 'Судебное решение'),
        ('correspondence', 'Переписка'),
        ('other', 'Другое'),
    ]

    title = models.CharField("Название документа", max_length=200)
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name='documents', null=True, blank=True)
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='documents', null=True, blank=True)
    uploaded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    document_type = models.CharField("Тип документа", max_length=50, choices=DOCUMENT_TYPES, default='other')
    file = models.FileField(upload_to='documents/%Y/%m/%d/')
    description = models.TextField("Описание", blank=True)
    version = models.PositiveIntegerField("Версия", default=1)
    created_at = models.DateTimeField("Дата загрузки", auto_now_add=True)
    updated_at = models.DateTimeField("Дата обновления", auto_now=True)

    class Meta:
        verbose_name = "Документ"
        verbose_name_plural = "Документы"
        ordering = ['-created_at']

    def __str__(self):
        return self.title


class Task(models.Model):
    PRIORITY_CHOICES = [
        ('low', 'Низкий'),
        ('medium', 'Средний'),
        ('high', 'Высокий'),
        ('urgent', 'Срочный'),
    ]

    title = models.CharField("Название задачи", max_length=200)
    description = models.TextField("Описание", blank=True)
    assigned_to = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='assigned_tasks',
                                    verbose_name="Ответственный")
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='created_tasks',
                                   verbose_name="Создатель")
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name='tasks', null=True, blank=True)
    priority = models.CharField("Приоритет", max_length=20, choices=PRIORITY_CHOICES, default='medium')
    scheduled_time = models.DateTimeField("Запланировано на")
    due_date = models.DateField("Срок выполнения", null=True, blank=True)
    completed = models.BooleanField("Выполнено", default=False)
    completed_at = models.DateTimeField("Дата выполнения", null=True, blank=True)
    created_at = models.DateTimeField("Дата создания", auto_now_add=True)
    updated_at = models.DateTimeField("Дата обновления", auto_now=True)

    class Meta:
        verbose_name = "Задача"
        verbose_name_plural = "Задачи"
        ordering = ['priority', 'scheduled_time']

    @property
    def is_overdue(self):
        """Проверяет, просрочена ли задача"""
        if self.due_date and not self.completed:
            from django.utils import timezone
            return self.due_date < timezone.now().date()
        return False

    def __str__(self):
        return self.title



class Appointment(models.Model):
    """Встречи и судебные заседания"""
    APPOINTMENT_TYPES = [
        ('meeting', 'Встреча'),
        ('court_session', 'Судебное заседание'),
        ('consultation', 'Консультация'),
        ('phone_call', 'Телефонный звонок'),
        ('other', 'Другое'),
    ]

    title = models.CharField("Название", max_length=200)
    appointment_type = models.CharField("Тип встречи", max_length=50, choices=APPOINTMENT_TYPES)
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='appointments', null=True, blank=True)
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name='appointments', null=True, blank=True)
    participants = models.ManyToManyField(User, related_name='appointments', verbose_name="Участники")
    location = models.CharField("Место", max_length=200, blank=True)
    start_time = models.DateTimeField("Начало")
    end_time = models.DateTimeField("Окончание")
    description = models.TextField("Описание", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Встреча"
        verbose_name_plural = "Встречи"
        ordering = ['start_time']

    STATUS_CHOICES = [
        ('scheduled', 'Запланировано'),
        ('confirmed', 'Подтверждено'),
        ('in_progress', 'В процессе'),
        ('completed', 'Завершено'),
        ('cancelled', 'Отменено'),
    ]

    # Добавьте это поле в модель
    status = models.CharField(
        "Статус",
        max_length=20,
        choices=STATUS_CHOICES,
        default='scheduled'
    )

    # Добавьте эти свойства
    @property
    def duration(self):
        """Длительность встречи в часах"""
        from datetime import timedelta
        duration = self.end_time - self.start_time
        return duration.total_seconds() / 3600

    @property
    def is_past(self):
        """Проверка, прошла ли встреча"""
        from django.utils import timezone
        return self.end_time < timezone.now()

    @property
    def is_now(self):
        """Проверка, идет ли встреча сейчас"""
        from django.utils import timezone
        now = timezone.now()
        return self.start_time <= now <= self.end_time

    def __str__(self):
        return f"{self.title} - {self.get_appointment_type_display()} ({self.start_time.strftime('%d.%m.%Y %H:%M')})"

class Invoice(models.Model):
    """Счета на оплату"""
    STATUS_CHOICES = [
        ('draft', 'Черновик'),
        ('sent', 'Отправлен'),
        ('paid', 'Оплачен'),
        ('overdue', 'Просрочен'),
        ('cancelled', 'Отменен'),
    ]

    invoice_number = models.CharField("Номер счета", max_length=50, unique=True)
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='invoices')
    case = models.ForeignKey(Case, on_delete=models.SET_NULL, null=True, blank=True, related_name='invoices')
    issued_date = models.DateField("Дата выставления")
    due_date = models.DateField("Срок оплаты")
    status = models.CharField("Статус", max_length=20, choices=STATUS_CHOICES, default='draft')
    total_amount = models.DecimalField("Сумма", max_digits=10, decimal_places=2,
                                       validators=[MinValueValidator(Decimal('0.01'))])
    paid_amount = models.DecimalField("Оплачено", max_digits=10, decimal_places=2, default=0)
    notes = models.TextField("Примечания", blank=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Счет"
        verbose_name_plural = "Счета"
        ordering = ['-issued_date']

    def __str__(self):
        return self.invoice_number

    def get_remaining_amount(self):
        return self.total_amount - self.paid_amount


class Payment(models.Model):
    """Платежи"""
    PAYMENT_METHODS = [
        ('cash', 'Наличные'),
        ('bank_transfer', 'Банковский перевод'),
        ('card', 'Карта'),
        ('online', 'Онлайн'),
    ]

    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='payments')
    amount = models.DecimalField("Сумма", max_digits=10, decimal_places=2,
                                 validators=[MinValueValidator(Decimal('0.01'))])
    payment_date = models.DateField("Дата платежа")
    payment_method = models.CharField("Способ оплаты", max_length=20, choices=PAYMENT_METHODS)
    reference_number = models.CharField("Номер документа", max_length=100, blank=True)
    notes = models.TextField("Примечания", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Платеж"
        verbose_name_plural = "Платежи"


class Expense(models.Model):
    """Расходы по делам"""
    EXPENSE_TYPES = [
        ('court_fee', 'Госпошлина'),
        ('expertise', 'Экспертиза'),
        ('transport', 'Транспорт'),
        ('accommodation', 'Проживание'),
        ('postal', 'Почтовые расходы'),
        ('copy', 'Копирование'),
        ('other', 'Другое'),
    ]

    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name='expenses')
    expense_type = models.CharField("Тип расхода", max_length=50, choices=EXPENSE_TYPES)
    amount = models.DecimalField("Сумма", max_digits=10, decimal_places=2,
                                 validators=[MinValueValidator(Decimal('0.01'))])
    description = models.TextField("Описание")
    expense_date = models.DateField("Дата расхода")
    receipt = models.FileField(upload_to='receipts/%Y/%m/%d/', blank=True, null=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Расход"
        verbose_name_plural = "Расходы"
        ordering = ['-expense_date']


class TimeEntry(models.Model):
    """Учет рабочего времени"""
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name='time_entries')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='time_entries')
    date = models.DateField("Дата")
    hours = models.DecimalField("Часы", max_digits=5, decimal_places=2, validators=[MinValueValidator(Decimal('0.1'))])
    description = models.TextField("Описание работы")
    billable = models.BooleanField("Оплачиваемые часы", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Учет времени"
        verbose_name_plural = "Учет времени"
        ordering = ['-date']