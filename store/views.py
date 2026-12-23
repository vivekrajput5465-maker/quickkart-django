from datetime import timedelta
from decimal import Decimal
from django.conf import settings
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import login, get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import F, Q, Sum, Count, Case, When, Value, IntegerField
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from .forms import AddressForm, CheckoutForm
from .models import Address, Banner, Category, Order, OrderItem, Product, Wishlist
from . import gateway


def products():
    return Product.objects.filter(active=True).select_related('category').prefetch_related('images')


def home(request):
    p=products()
    return render(request,'store/home.html',{'banners':Banner.objects.filter(active=True).select_related('category'),'featured':p.filter(featured=True)[:8], 'bestsellers':p.filter(bestseller=True)[:8], 'new_arrivals':p[:8], 'offers':p.filter(original_price__gt=F('price')).order_by('price')[:8], 'groceries':p.filter(category__slug__in=['grocery','fruits'])[:8]})


def catalogue(request):
    p=products(); q=request.GET.get('q','').strip(); cat=request.GET.get('category',''); sort=request.GET.get('sort','new'); available=request.GET.get('available','')
    if q: p=p.filter(Q(name__icontains=q)|Q(description__icontains=q)|Q(category__name__icontains=q))
    if cat: p=p.filter(category__slug=cat)
    if available: p=p.filter(stock__gt=F('reserved'))
    if request.GET.get('offers'): p=p.filter(original_price__gt=F('price'))
    ordering={'price_asc':'price','price_desc':'-price','rating':'-rating','new':'-created_at'}.get(sort,'-created_at')
    if q and sort=='new':
        p=p.annotate(match_rank=Case(When(name__iexact=q,then=Value(0)),When(name__icontains=q,then=Value(1)),default=Value(2),output_field=IntegerField())).order_by('match_rank',ordering,'pk')
    else: p=p.order_by(ordering,'pk')
    page=Paginator(p,16).get_page(request.GET.get('page'))
    params=request.GET.copy(); params.pop('page',None)
    return render(request,'store/catalogue.html',{'page_obj':page,'q':q,'category':cat,'sort':sort,'available':available,'params':params.urlencode(),'offers_only':request.GET.get('offers','')})


def detail(request,pk):
    product=get_object_or_404(products(),pk=pk)
    return render(request,'store/detail.html',{'product':product,'related':products().filter(category=product.category).exclude(pk=pk)[:4]})


def register(request):
    if request.user.is_authenticated: return redirect('home')
    form=UserCreationForm(request.POST or None)
    if request.method=='POST' and form.is_valid():
        login(request,form.save());messages.success(request,'Welcome to QuickKart!');return redirect('home')
    return render(request,'store/register.html',{'form':form})


def cart_snapshot(request,direct=False):
    saved=request.session.get('direct' if direct else 'cart',{})
    data=Product.objects.filter(pk__in=saved.keys()).select_related('category').prefetch_related('images')
    rows=[]; total=Decimal('0.00'); valid=True
    for p in data:
        qty=saved[str(p.pk)]; subtotal=p.price*qty; okay=p.active and 0<qty<=p.available
        rows.append({'product':p,'quantity':qty,'subtotal':subtotal,'okay':okay});total+=subtotal;valid=valid and okay
    return rows,total,valid and len(rows)==len(saved)


def cart(request):
    rows,total,valid=cart_snapshot(request)
    return render(request,'store/cart.html',{'rows':rows,'total':total,'valid':valid})


def return_to(request, fallback='cart'):
    target=request.POST.get('next','')
    if target and url_has_allowed_host_and_scheme(target,allowed_hosts={request.get_host()},require_https=request.is_secure()): return redirect(target)
    return redirect(fallback)


@require_POST
def cart_add(request,pk):
    p=get_object_or_404(products(),pk=pk)
    try: qty=int(request.POST.get('quantity',1))
    except ValueError: qty=0
    saved=request.session.get('cart',{}); key=str(pk)
    if qty<1 or (qty if request.POST.get('buy_now') else saved.get(key,0)+qty)>p.available:
        messages.error(request,'Requested quantity is unavailable.');return return_to(request)
    if request.POST.get('buy_now'):
        request.session['direct']={key:qty};return redirect(reverse('checkout')+'?direct=1')
    saved[key]=saved.get(key,0)+qty;request.session['cart']=saved
    messages.success(request,p.name+' added to cart.');return return_to(request)


@require_POST
def cart_update(request,pk):
    saved=request.session.get('cart',{});key=str(pk)
    try: qty=int(request.POST.get('quantity','0'))
    except ValueError: qty=-1
    if qty==0: saved.pop(key,None)
    else:
        p=get_object_or_404(products(),pk=pk)
        if qty<0 or qty>p.available: messages.error(request,'Enter a quantity within available stock.');return redirect('cart')
        saved[key]=qty
    request.session['cart']=saved;return redirect('cart')


@login_required
def wishlist(request):
    items=Wishlist.objects.filter(user=request.user,product__active=True).select_related('product__category').prefetch_related('product__images')
    return render(request,'store/wishlist.html',{'items':items})


@login_required
@require_POST
def wishlist_toggle(request,pk):
    p=get_object_or_404(products(),pk=pk); obj,created=Wishlist.objects.get_or_create(user=request.user,product=p)
    if not created: obj.delete();messages.info(request,'Removed from wishlist.')
    else: messages.success(request,'Saved to wishlist.')
    return return_to(request,'wishlist')


@login_required
def addresses(request):
    return render(request,'store/addresses.html',{'addresses':request.user.addresses.all()})


@login_required
def address_edit(request,pk=None):
    instance=get_object_or_404(Address,pk=pk,user=request.user) if pk else None
    form=AddressForm(request.POST or None,instance=instance)
    if request.method=='POST' and form.is_valid():
        a=form.save(commit=False);a.user=request.user;a.save();messages.success(request,'Address saved.');return return_to(request,'addresses')
    return render(request,'store/address_form.html',{'form':form,'next':request.GET.get('next',''),'editing':bool(pk)})


@login_required
@require_POST
def address_delete(request,pk):
    get_object_or_404(Address,pk=pk,user=request.user).delete();messages.success(request,'Address removed.');return redirect('addresses')


class StockError(Exception): pass


def reserve_or_place(user, address, rows, method):
    with transaction.atomic():
        current=[]; total=Decimal('0.00')
        for row in sorted(rows,key=lambda row:row['product'].pk):
            p=Product.objects.select_for_update().get(pk=row['product'].pk);qty=row['quantity']
            eligible=Product.objects.filter(pk=p.pk,active=True,stock__gte=F('reserved')+qty)
            if method=='online': changed=eligible.update(reserved=F('reserved')+qty)
            else: changed=eligible.update(stock=F('stock')-qty)
            if not changed: raise StockError('Stock changed. Review your cart and try again.')
            current.append((p,qty));total+=p.price*qty
        order=Order.objects.create(user=user,full_name=address.full_name,phone=address.phone,address=address.formatted(),total=total,method=method,payment_state='pending' if method=='online' else 'cod_due',status='awaiting_payment' if method=='online' else 'placed')
        OrderItem.objects.bulk_create([OrderItem(order=order,product=p,name=p.name,price=p.price,quantity=qty) for p,qty in current])
        return order


def release_failed_order(order):
    # Safe only before a gateway checkout ID is exposed to a customer.
    with transaction.atomic():
        order=Order.objects.select_for_update().get(pk=order.pk)
        if order.status!='awaiting_payment' or order.gateway_order_id: return
        for item in order.items.all(): Product.objects.filter(pk=item.product_id,reserved__gte=item.quantity).update(reserved=F('reserved')-item.quantity)
        order.status='cancelled';order.payment_state='failed';order.save(update_fields=['status','payment_state','updated_at'])


@login_required
def checkout(request):
    direct=request.GET.get('direct')=='1';rows,total,valid=cart_snapshot(request,direct)
    if not rows: messages.error(request,'Add a product before checking out.');return redirect('cart')
    if not valid: messages.error(request,'Some items are unavailable. Please review your selection.');return redirect('cart')
    form=CheckoutForm(request.POST or None,user=request.user,online=settings.PAYMENTS_ENABLED)
    if request.method=='POST' and form.is_valid():
        method=form.cleaned_data['method']
        try: order=reserve_or_place(request.user,form.cleaned_data['address'],rows,method)
        except (StockError,Product.DoesNotExist): messages.error(request,'Stock changed. Please try again.');return redirect('cart')
        if method=='online':
            try:
                remote=gateway.create_order(order)
                if not remote.get('id') or remote.get('amount')!=int(order.total*100) or remote.get('currency')!='INR': raise gateway.GatewayError('Gateway returned an invalid order.')
                order.gateway_order_id=remote['id'];order.save(update_fields=['gateway_order_id','updated_at'])
            except gateway.GatewayError:
                release_failed_order(order);messages.error(request,'Unable to start online payment. Choose COD or retry.');return redirect(reverse('checkout')+('?direct=1' if direct else ''))
        request.session['direct' if direct else 'cart']={}
        if method=='online': return redirect('pay_order',pk=order.pk)
        messages.success(request,'Order placed successfully. Pay on delivery.');return redirect('order_detail',pk=order.pk)
    return render(request,'store/checkout.html',{'form':form,'rows':rows,'total':total,'online':settings.PAYMENTS_ENABLED,'direct':direct})


def accept_payment(order,payment):
    if payment.get('status')!='captured' or payment.get('order_id')!=order.gateway_order_id or payment.get('currency')!='INR' or payment.get('amount')!=int(order.total*100): raise gateway.GatewayError('Payment has not been verified as captured for this order.')
    with transaction.atomic():
        order=Order.objects.select_for_update().get(pk=order.pk)
        if order.payment_state=='paid': return order
        if order.status!='awaiting_payment': raise gateway.GatewayError('Order needs manual review.')
        for item in order.items.all():
            changed=Product.objects.filter(pk=item.product_id,stock__gte=item.quantity,reserved__gte=item.quantity).update(stock=F('stock')-item.quantity,reserved=F('reserved')-item.quantity)
            if not changed: raise gateway.GatewayError('Payment captured but inventory needs manual review. Contact the administrator.')
        order.gateway_payment_id=payment['id'];order.payment_state='paid';order.status='placed';order.save(update_fields=['gateway_payment_id','payment_state','status','updated_at']);return order


@login_required
def pay_order(request,pk):
    order=get_object_or_404(Order,pk=pk,user=request.user,method='online')
    if not settings.PAYMENTS_ENABLED or order.status!='awaiting_payment' or not order.gateway_order_id: return redirect('order_detail',pk=pk)
    return render(request,'store/pay.html',{'order':order,'key':settings.RAZORPAY_KEY_ID,'amount':int(order.total*100)})


@login_required
@require_POST
def verify_payment(request,pk):
    order=get_object_or_404(Order,pk=pk,user=request.user,method='online')
    pid=request.POST.get('razorpay_payment_id','');oid=request.POST.get('razorpay_order_id','');sig=request.POST.get('razorpay_signature','')
    if not settings.PAYMENTS_ENABLED or oid!=order.gateway_order_id or not gateway.valid_signature(oid,pid,sig):
        messages.error(request,'Payment signature could not be verified.');return redirect('order_detail',pk=pk)
    try: accept_payment(order,gateway.fetch_payment(pid));messages.success(request,'Captured payment verified. Your order is placed.')
    except gateway.GatewayError as e: messages.error(request,str(e))
    return redirect('order_detail',pk=pk)


@login_required
@require_POST
def reconcile_payment(request,pk):
    order=get_object_or_404(Order,pk=pk,user=request.user,method='online')
    if settings.PAYMENTS_ENABLED and order.gateway_order_id and order.status=='awaiting_payment':
        try:
            payment=next((p for p in gateway.fetch_order_payments(order.gateway_order_id) if p.get('status')=='captured'),None)
            if payment: accept_payment(order,payment);messages.success(request,'Payment verified and order placed.')
            else: messages.info(request,'Captured payment has not been confirmed.')
        except gateway.GatewayError as e: messages.error(request,str(e))
    return redirect('order_detail',pk=pk)


@login_required
def orders(request):
    page=Paginator(request.user.orders.all(),10).get_page(request.GET.get('page'))
    return render(request,'store/orders.html',{'page_obj':page})


@login_required
def order_detail(request,pk):
    order=get_object_or_404(Order.objects.prefetch_related('items'),pk=pk,user=request.user)
    steps=['placed','packed','shipped','delivered'];current=steps.index(order.status) if order.status in steps else -1
    return render(request,'store/order_detail.html',{'order':order,'online':settings.PAYMENTS_ENABLED,'steps':[{'label':dict(Order.STATUS)[s],'done':i<=current} for i,s in enumerate(steps)]})


@staff_member_required
def dashboard(request):
    completed=Order.objects.exclude(status__in=['awaiting_payment','cancelled']); today=timezone.localdate();days=[]
    for i in range(6,-1,-1):
        d=today-timedelta(days=i); total=completed.filter(created_at__date=d).aggregate(s=Sum('total'))['s'] or Decimal('0');days.append({'date':d,'total':total})
    ceiling=max([d['total'] for d in days]+[Decimal('1')])
    for d in days:d['percent']=int(d['total']*100/ceiling)
    return render(request,'store/dashboard.html',{'products_count':Product.objects.count(),'orders_count':Order.objects.count(),'customers_count':get_user_model().objects.filter(is_staff=False).count(),'sales':completed.aggregate(s=Sum('total'))['s'] or 0,'days':days,'recent':Order.objects.select_related('user')[:10],'low_stock':Product.objects.filter(stock__lte=F('reserved')+5).select_related('category')[:10]})
