from django import forms
from .models import Address

class AddressForm(forms.ModelForm):
    class Meta:
        model=Address
        fields=['full_name','phone','line1','line2','city','state','pincode']
        labels={'line1':'House, building and street','line2':'Area or landmark (optional)','pincode':'PIN code'}

class CheckoutForm(forms.Form):
    address=forms.ModelChoiceField(queryset=Address.objects.none(),empty_label='Select delivery address',label='Delivery address')
    method=forms.ChoiceField(choices=[('cod','Cash on Delivery')],widget=forms.RadioSelect)
    def __init__(self,*args,user,online=False,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields['address'].queryset=Address.objects.filter(user=user)
        if online: self.fields['method'].choices=[('cod','Cash on Delivery'),('online','Online payment (Razorpay)')]
