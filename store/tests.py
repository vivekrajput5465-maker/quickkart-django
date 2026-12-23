from decimal import Decimal
from unittest.mock import patch
import hashlib, hmac
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from .models import Address, Category, Product, Order, Wishlist

class ShopTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        U=get_user_model()
        cls.user=U.objects.create_user('shopper',password='Local-test-password-123')
        cls.other=U.objects.create_user('other',password='Local-test-password-123')
        cls.staff=U.objects.create_superuser('staff',password='Local-test-password-123')
        c=Category.objects.create(name='Grocery',slug='grocery')
        cls.p=Product.objects.create(category=c,name='Demo Rice',description='Sample rice',price=100,original_price=120,stock=5,featured=True)
        cls.a=Address.objects.create(user=cls.user,full_name='Test Shopper',phone='9876543210',line1='Example Street',city='Lucknow',state='UP',pincode='226001')
    def add(self,qty=2,**kw):
        return self.client.post(reverse('cart_add',args=[self.p.pk]),{'quantity':qty,**kw})
    def checkout(self,method='cod'):
        return self.client.post(reverse('checkout'),{'address':self.a.pk,'method':method})
    def test_catalogue(self):
        self.assertContains(self.client.get(reverse('home')),'Demo Rice')
        self.assertContains(self.client.get(reverse('catalogue'),{'q':'Rice','category':'grocery'}),'Demo Rice')
        self.assertNotContains(self.client.get(reverse('catalogue'),{'q':'abcdef'}),'Demo Rice')
        self.assertContains(self.client.get(reverse('detail',args=[self.p.pk])),'Sample rice')
    def test_registration(self):
        r=self.client.post(reverse('register'),{'username':'newcustomer','password1':'A-long-test-password-789','password2':'A-long-test-password-789'})
        self.assertRedirects(r,reverse('home'))
        self.client.post(reverse('logout'))
        self.assertTrue(self.client.login(username='newcustomer',password='A-long-test-password-789'))
    def test_guest_restrictions(self):
        for route in ['addresses','orders','wishlist','checkout']:
            self.assertEqual(self.client.get(reverse(route)).status_code,302)
    def test_wishlist(self):
        self.client.force_login(self.user)
        route=reverse('wishlist_toggle',args=[self.p.pk])
        self.client.post(route)
        self.assertTrue(Wishlist.objects.filter(user=self.user,product=self.p).exists())
        self.assertContains(self.client.get(reverse('wishlist')),'Demo Rice')
        self.client.post(route)
        self.assertFalse(Wishlist.objects.exists())
    def test_address_ownership(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse('address_edit',args=[self.a.pk])).status_code,404)
        self.assertEqual(self.client.post(reverse('address_delete',args=[self.a.pk])).status_code,404)
        r=self.client.post(reverse('address_add'),{'full_name':'Other','phone':'9876543211','line1':'Example','city':'Lucknow','state':'UP','pincode':'226001'})
        self.assertRedirects(r,reverse('addresses'))
        self.assertEqual(self.other.addresses.count(),1)
    def test_cart_stock_and_removal(self):
        self.add(2);self.add(4)
        self.assertEqual(self.client.session['cart'],{str(self.p.pk):2})
        self.assertContains(self.client.get(reverse('cart')),'200.00')
        self.client.post(reverse('cart_update',args=[self.p.pk]),{'quantity':0})
        self.assertEqual(self.client.session['cart'],{})
    def test_buy_now(self):
        self.add(5)
        self.assertEqual(self.add(1,buy_now='1').url,reverse('checkout')+'?direct=1')
        self.assertEqual(self.client.session['cart'],{str(self.p.pk):5})
        self.assertEqual(self.client.session['direct'],{str(self.p.pk):1})
    def test_cod_order(self):
        self.client.force_login(self.user);self.add()
        r=self.checkout();o=Order.objects.get()
        self.assertRedirects(r,reverse('order_detail',args=[o.pk]))
        self.assertEqual((o.total,o.status,o.payment_state),(Decimal('200'),'placed','cod_due'))
        self.assertEqual(o.items.get().quantity,2)
        self.p.refresh_from_db();self.assertEqual(self.p.stock,3)
        self.assertEqual(self.client.session['cart'],{})
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse('order_detail',args=[o.pk])).status_code,404)
    def test_changed_stock(self):
        self.client.force_login(self.user);self.add(5)
        Product.objects.filter(pk=self.p.pk).update(stock=1)
        self.assertRedirects(self.checkout(),reverse('cart'))
        self.assertFalse(Order.objects.exists())
    @override_settings(PAYMENTS_ENABLED=False)
    def test_disabled_online(self):
        self.client.force_login(self.user);self.add()
        self.assertEqual(self.checkout('online').status_code,200)
        self.assertFalse(Order.objects.exists())
    def test_staff_access(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse('dashboard')).status_code,302)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(reverse('dashboard')).status_code,200)
        self.assertEqual(self.client.get('/admin/store/product/').status_code,200)
    @override_settings(PAYMENTS_ENABLED=True,RAZORPAY_KEY_ID='rzp_test_example',RAZORPAY_KEY_SECRET='mock-secret')
    @patch('store.gateway.create_order',return_value={'id':'order_mock123','amount':20000,'currency':'INR'})
    def test_online_signature_capture_and_idempotence(self,mock_order):
        self.client.force_login(self.user);self.add()
        r=self.checkout('online');o=Order.objects.get()
        self.assertRedirects(r,reverse('pay_order',args=[o.pk]))
        self.assertEqual(o.status,'awaiting_payment')
        self.p.refresh_from_db();self.assertEqual((self.p.stock,self.p.reserved),(5,2))
        url=reverse('verify_payment',args=[o.pk])
        data={'razorpay_order_id':'order_mock123','razorpay_payment_id':'pay_mock123','razorpay_signature':'forged'}
        capture={'id':'pay_mock123','order_id':'order_mock123','amount':20000,'currency':'INR','status':'captured'}
        with patch('store.gateway.fetch_payment',return_value=capture) as verify:
            self.client.post(url,data);verify.assert_not_called()
            o.refresh_from_db();self.assertEqual(o.payment_state,'pending')
            data['razorpay_signature']=hmac.new(b'mock-secret',b'order_mock123|pay_mock123',hashlib.sha256).hexdigest()
            self.client.post(url,data);self.client.post(url,data)
        o.refresh_from_db();self.p.refresh_from_db()
        self.assertEqual((o.payment_state,o.status),('paid','placed'))
        self.assertEqual((self.p.stock,self.p.reserved),(3,0))
    @override_settings(PAYMENTS_ENABLED=True,RAZORPAY_KEY_ID='rzp_test_example',RAZORPAY_KEY_SECRET='mock-secret')
    @patch('store.gateway.create_order',return_value={'id':'order_mock456','amount':20000,'currency':'INR'})
    def test_wrong_payment_amount(self,mock_order):
        self.client.force_login(self.user);self.add();self.checkout('online');o=Order.objects.get()
        capture={'id':'pay_mock456','order_id':'order_mock456','amount':100,'currency':'INR','status':'captured'}
        with patch('store.gateway.fetch_order_payments',return_value=[capture]):
            self.client.post(reverse('reconcile_payment',args=[o.pk]))
        o.refresh_from_db();self.p.refresh_from_db()
        self.assertEqual(o.status,'awaiting_payment');self.assertEqual((self.p.stock,self.p.reserved),(5,2))
