from django.conf import settings
from django.db import models


# Create your models here.
class Dealer(models.Model):
    dname = models.CharField(max_length=30)
    address = models.CharField(max_length=100)
    phn_no = models.CharField(unique=True)
    email = models.CharField(max_length=50, unique=True)

    def __str__(self):
        return self.email


class Employee(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='employee_profile'
    )
    e_id = models.IntegerField(unique=True)
    fname = models.CharField(max_length=30)
    lname = models.CharField(max_length=30)
    address = models.CharField(max_length=100)
    email = models.CharField(max_length=50, unique=True)
    sal = models.CharField(max_length=20)
    phn_no = models.CharField(max_length=15, unique=True)

    def __str__(self):
        return self.email


class Customer(models.Model):
    fname = models.CharField(max_length=30, blank=True)
    lname = models.CharField(max_length=30, blank=True)
    address = models.CharField(max_length=100, blank=True)
    phn_no = models.CharField(max_length=15, unique=True)
    email = models.CharField(max_length=50, unique=True, blank=True, null=True)

    def __str__(self):
        name = f"{self.fname} {self.lname}".strip()
        return name or self.phn_no


class Medicine(models.Model):
    UNIT_CHOICES = (
        ('tablet', 'Tablet'),
        ('capsule', 'Capsule'),
        ('bottle', 'Bottle'),
        ('strip', 'Strip'),
        ('box', 'Box'),
        ('syrup', 'Syrup'),
        ('injection', 'Injection'),
        ('other', 'Other'),
    )

    m_id = models.CharField(max_length=30, unique=True)
    mname = models.CharField(max_length=30)
    dname = models.CharField(max_length=30)
    desc = models.CharField(max_length=100)
    price = models.CharField(max_length=30)
    stock = models.IntegerField()
    unit = models.CharField(max_length=20, choices=UNIT_CHOICES, default='tablet')
    batch_no = models.CharField(max_length=50, blank=True)
    expiry_date = models.DateField(null=True, blank=True)
    prescription_required = models.BooleanField(default=False)

    def __str__(self):
        return self.mname


class StockIn(models.Model):
    """A restock event received from a dealer — increases Medicine.stock and
    keeps a history of what was received, from whom, and at what batch/expiry."""
    dname = models.CharField(max_length=30)
    mname = models.CharField(max_length=30)
    qty = models.IntegerField()
    unit_cost = models.BigIntegerField(default=0)
    batch_no = models.CharField(max_length=50, blank=True)
    expiry_date = models.DateField(null=True, blank=True)
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='stock_ins'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.qty} x {self.mname} from {self.dname}"


class Purchase(models.Model):
    pname = models.CharField(max_length=30)
    fname = models.CharField(max_length=30, blank=True)
    lname = models.CharField(max_length=30, blank=True)
    phn_no = models.CharField(max_length=15)
    price = models.BigIntegerField()
    qty = models.BigIntegerField()
    discount = models.BigIntegerField(default=0)
    tax = models.BigIntegerField(default=0)
    total = models.BigIntegerField()
    prescription_ref = models.CharField(max_length=50, blank=True)
    is_returned = models.BooleanField(default=False)
    return_reason = models.CharField(max_length=200, blank=True)
    returned_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.pname


class AuditLog(models.Model):
    ACTION_CHOICES = (
        ('create', 'Create'),
        ('update', 'Update'),
        ('delete', 'Delete'),
        ('deactivate', 'Deactivate'),
        ('reactivate', 'Reactivate'),
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='audit_logs'
    )
    action = models.CharField(max_length=15, choices=ACTION_CHOICES)
    model_name = models.CharField(max_length=30)
    object_id = models.CharField(max_length=30)
    description = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.user} {self.action} {self.model_name}#{self.object_id}"

    @classmethod
    def log(cls, user, action, model_name, object_id, description):
        cls.objects.create(
            user=user if (user and user.is_authenticated) else None,
            action=action,
            model_name=model_name,
            object_id=str(object_id),
            description=description,
        )
