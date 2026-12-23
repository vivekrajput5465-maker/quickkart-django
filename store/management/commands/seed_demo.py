import json
from pathlib import Path
from django.core.management.base import BaseCommand
from django.conf import settings
from store.models import Banner,Category,Product,ProductImage

CATEGORIES=[('grocery','Grocery & Kitchen','🛍️'),('fruits','Fruits & Vegetables','🍎'),('electronics','Electronics','🎧'),('mobiles','Mobiles','📱'),('fashion','Fashion','👕'),('home','Home & Kitchen','🍳'),('beauty','Beauty & Personal Care','🧴'),('sports','Toys & Sports','🏏'),('pets','Pet Supplies','🐾'),('medicines','Medicines & Wellness','🩹')]
# ID from the public demo image catalogue, display name, category, unit, INR sale/original price, stock, rating, featured, bestseller
DATA=[
 (38,'Rice','grocery','1 kg','89','119',80,4.6,True,True),(20,'Cooking Oil','grocery','1 L','139','175',40,4.5,True,True),(34,'Instant Coffee','grocery','100 g','249','299',25,4.5,False,True),
 (16,'Fresh Apple','fruits','500 g','99','129',45,4.7,True,True),(21,'Fresh Cucumber','fruits','500 g','29','39',55,4.3,False,False),(35,'Fresh Potatoes','fruits','1 kg','39','49',60,4.6,False,True),(40,'Fresh Strawberry','fruits','250 g','129','169',25,4.5,True,False),
 (100,'Wireless Earbuds','electronics','1 pair','2499','3299',18,4.4,True,True),(78,'14-inch Pro Laptop','electronics','1 unit','89990','99990',5,4.6,False,False),(102,'Wireless Charging Pad','electronics','1 unit','1499','1999',15,4.3,False,False),
 (128,'Realme C35 Smartphone','mobiles','1 unit','10999','12999',12,4.4,True,True),(133,'Samsung Galaxy S10 (Demo)','mobiles','1 unit','18999','21999',7,4.5,False,False),
 (83,'Blue & Black Check Shirt','fashion','1 unit','699','999',26,4.3,True,False),(84,'Graphic T-shirt','fashion','1 unit','449','599',40,4.4,True,True),
 (65,'Lunch Box','home','1 unit','399','499',25,4.5,False,False),(71,'Cooking Pot with Glass Lid','home','1 unit','899','1299',18,4.5,True,False),(48,'Bamboo Spatula','home','1 unit','129','179',45,4.2,False,True),
 (4,'Red Lipstick','beauty','1 unit','299','399',20,4.3,True,False),(118,'Hand Soap','beauty','1 bottle','199','249',30,4.6,True,True),(119,'Body Wash','beauty','1 bottle','349','449',22,4.4,False,False),
 (143,'Cricket Bat','sports','1 unit','899','1199',12,4.5,True,True),(147,'Football','sports','1 unit','599','799',24,4.5,False,True),
 (18,'Cat Food','pets','1 pack','349','449',20,4.3,False,False),(22,'Dog Food','pets','1 pack','399','499',25,4.4,True,False),
 (41,'Tissue Paper Box','medicines','1 box','79','99',50,4.2,False,False),
]

class Command(BaseCommand):
    help='Populate sample catalogue and banners without resetting existing stock or orders.'
    def handle(self,*args,**kwargs):
        cats={slug:Category.objects.get_or_create(slug=slug,defaults={'name':name,'icon':icon})[0] for slug,name,icon in CATEGORIES}
        path=Path(__file__).with_name('catalogue_images.json')
        image_data=json.loads(path.read_text(encoding='utf-8-sig')) if path.exists() else []
        for id,name,cat,unit,price,mrp,stock,rating,feat,best in DATA:
            p,new=Product.objects.get_or_create(name=name,category=cats[cat],defaults={'unit':unit,'price':price,'original_price':mrp,'stock':stock,'rating':rating,'featured':feat,'bestseller':best,'description':f'{name} — {unit}. Sample catalogue listing for the QuickKart educational store. Catalogue details are for demonstration only.'})
            for i, img in enumerate(x for x in image_data if x['id']==id and x['ok']):
                if (settings.MEDIA_ROOT/img['file']).is_file(): ProductImage.objects.get_or_create(product=p,image=img['file'],defaults={'alt':name,'position':i})
        Banner.objects.get_or_create(title='Fresh picks for every day',defaults={'subtitle':'Stock up on grocery essentials and fresh produce.','category':cats['grocery'],'position':0,'image':'catalogue/38-1.webp'})
        Banner.objects.get_or_create(title='Upgrade your everyday tech',defaults={'subtitle':'Explore mobiles, accessories and electronics.','category':cats['electronics'],'position':1,'image':'catalogue/100-1.webp'})
        Banner.objects.get_or_create(title='Make home feel more like home',defaults={'subtitle':'Practical kitchen essentials for every routine.','category':cats['home'],'position':2,'image':'catalogue/71-1.webp'})
        self.stdout.write(self.style.SUCCESS(f'{Product.objects.count()} demo products, {ProductImage.objects.count()} image records, {Category.objects.count()} categories.'))

