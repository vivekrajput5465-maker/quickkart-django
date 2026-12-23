from .models import Category

def shop_context(request):
    return {'nav_categories': Category.objects.all(), 'cart_count': sum(request.session.get('cart',{}).values())}
