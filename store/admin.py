from django.contrib import admin
from django.core.exceptions import ValidationError
from .models import Category, Product, ProductImage, Banner, Order, OrderItem, Address, Wishlist

class ImageInline(admin.TabularInline):
    model=ProductImage
    extra=1

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display=('name','category','price','original_price','stock','reserved','available','rating','active')
    list_filter=('category','active','featured','bestseller')
    search_fields=('name','description')
    list_editable=('active',)
    readonly_fields=('reserved','created_at')
    inlines=[ImageInline]
    list_per_page=30

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display=('name','slug','icon')
    prepopulated_fields={'slug':('name',)}
    search_fields=('name',)

@admin.register(Banner)
class BannerAdmin(admin.ModelAdmin):
    list_display=('title','category','active','position')
    list_editable=('active','position')

class ItemInline(admin.TabularInline):
    model=OrderItem
    readonly_fields=('product','name','price','quantity')
    can_delete=False
    extra=0
    def has_add_permission(self,request,obj=None): return False

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display=('id','user','total','method','payment_state','status','created_at')
    list_filter=('status','method','payment_state')
    search_fields=('user__username','full_name')
    inlines=[ItemInline]
    readonly_fields=('user','full_name','phone','address','total','method','payment_state','gateway_order_id','gateway_payment_id','created_at','updated_at')
    def get_readonly_fields(self,request,obj=None):
        return self.readonly_fields+('status',) if obj and obj.status in ['awaiting_payment','cancelled'] else self.readonly_fields
    def formfield_for_choice_field(self,db_field,request,**kwargs):
        if db_field.name=='status': kwargs['choices']=[(k,v) for k,v in Order.STATUS if k in ['placed','packed','shipped','delivered']]
        return super().formfield_for_choice_field(db_field,request,**kwargs)
    def has_add_permission(self,request): return False
    def has_delete_permission(self,request,obj=None): return False

admin.site.site_header='QuickKart | Store Management'
admin.site.site_title='QuickKart Admin'
admin.site.index_title='Manage products, orders and banners'
