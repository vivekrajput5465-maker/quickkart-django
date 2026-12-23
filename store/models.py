from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator, RegexValidator, FileExtensionValidator
from django.db import models
from django.db.models import F, Q


def validate_image(upload):
    if upload.size > 5 * 1024 * 1024:
        raise ValidationError('Upload an image under 5 MB.')
    header = upload.read(16); upload.seek(0)
    if not (header.startswith(b'\xff\xd8\xff') or header.startswith(b'\x89PNG\r\n\x1a\n') or (header.startswith(b'RIFF') and header[8:12] == b'WEBP')):
        raise ValidationError('Only genuine JPG, PNG or WebP images are accepted.')


class Category(models.Model):
    name = models.CharField(max_length=90, unique=True)
    slug = models.SlugField(unique=True)
    icon = models.CharField(max_length=10, default='🛒')
    class Meta:
        ordering = ['name']
        verbose_name_plural = 'categories'
    def __str__(self): return self.name


class Product(models.Model):
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='products')
    name = models.CharField(max_length=180)
    description = models.TextField()
    unit = models.CharField(max_length=40, default='1 unit')
    price = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    original_price = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    stock = models.PositiveIntegerField(default=0)
    reserved = models.PositiveIntegerField(default=0, editable=False)
    rating = models.DecimalField(max_digits=2, decimal_places=1, default=0, validators=[MinValueValidator(0),MaxValueValidator(5)])
    featured = models.BooleanField(default=False)
    bestseller = models.BooleanField(default=False)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['category','active']), models.Index(fields=['active','price'])]
        constraints = [models.CheckConstraint(condition=Q(price__gt=0, original_price__gte=F('price')), name='valid_prices'), models.CheckConstraint(condition=Q(stock__gte=F('reserved')), name='valid_reservation')]
    def __str__(self): return self.name
    @property
    def available(self): return max(0,self.stock-self.reserved)
    @property
    def discount(self): return int((self.original_price-self.price)*100/self.original_price) if self.original_price else 0
    @property
    def primary_image(self): return next(iter(self.images.all()), None)


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='images')
    image = models.FileField(upload_to='products/', validators=[FileExtensionValidator(['jpg','jpeg','png','webp']),validate_image])
    alt = models.CharField(max_length=160, blank=True)
    position = models.PositiveSmallIntegerField(default=0)
    class Meta: ordering=['position','pk']
    def __str__(self): return f'{self.product.name} image'


class Banner(models.Model):
    title = models.CharField(max_length=80)
    subtitle = models.CharField(max_length=180)
    category = models.ForeignKey(Category,on_delete=models.SET_NULL,null=True,blank=True)
    image = models.FileField(upload_to='banners/',validators=[FileExtensionValidator(['jpg','jpeg','png','webp']),validate_image],blank=True)
    active = models.BooleanField(default=True)
    position = models.PositiveSmallIntegerField(default=0)
    class Meta: ordering=['position','pk']
    def __str__(self): return self.title


class Address(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='addresses')
    full_name = models.CharField(max_length=100)
    phone = models.CharField(max_length=10,validators=[RegexValidator(r'^[6-9]\d{9}$','Enter a valid 10-digit Indian mobile number.')])
    line1 = models.CharField(max_length=200)
    line2 = models.CharField(max_length=200,blank=True)
    city = models.CharField(max_length=70)
    state = models.CharField(max_length=70)
    pincode = models.CharField(max_length=6,validators=[RegexValidator(r'^\d{6}$','Enter a 6-digit PIN code.')])
    def __str__(self): return f'{self.full_name} - {self.city} {self.pincode}'
    def formatted(self): return ', '.join(x for x in [self.line1,self.line2,self.city,self.state,self.pincode] if x)


class Wishlist(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='wishlist')
    product = models.ForeignKey(Product,on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: constraints=[models.UniqueConstraint(fields=['user','product'],name='unique_wish')]


class Order(models.Model):
    STATUS = [('awaiting_payment','Awaiting payment'),('placed','Placed'),('packed','Packed'),('shipped','Shipped'),('delivered','Delivered'),('cancelled','Cancelled')]
    PAYMENT = [('cod','Cash on Delivery'),('online','Online payment')]
    PAYMENT_STATE = [('cod_due','COD due'),('pending','Pending verification'),('paid','Paid'),('failed','Failed'),('review','Needs review')]
    user = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name='orders')
    full_name = models.CharField(max_length=100)
    phone = models.CharField(max_length=10)
    address = models.TextField()
    total = models.DecimalField(max_digits=14,decimal_places=2)
    method = models.CharField(max_length=10,choices=PAYMENT)
    payment_state = models.CharField(max_length=12,choices=PAYMENT_STATE)
    status = models.CharField(max_length=20,choices=STATUS,default='placed')
    gateway_order_id = models.CharField(max_length=80,blank=True,unique=True,null=True)
    gateway_payment_id = models.CharField(max_length=80,blank=True,unique=True,null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta: ordering=['-created_at']
    def __str__(self): return f'QK-{self.pk}'


class OrderItem(models.Model):
    order = models.ForeignKey(Order,on_delete=models.CASCADE,related_name='items')
    product = models.ForeignKey(Product,on_delete=models.PROTECT)
    name = models.CharField(max_length=180)
    price = models.DecimalField(max_digits=12,decimal_places=2)
    quantity = models.PositiveIntegerField()
    @property
    def subtotal(self): return self.price*self.quantity
