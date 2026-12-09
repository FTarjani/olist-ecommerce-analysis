"""Synthetic test data, not Olist observations."""
from pathlib import Path
import random, csv
from datetime import datetime, timedelta
R=random.Random(44); out=Path(__file__).parent/'demo'/'raw'; out.mkdir(parents=True,exist_ok=True)
def write(name,rows):
    with (out/('olist_'+name+'_dataset.csv' if name!='category_translation' else 'product_category_name_translation.csv')).open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f);w.writerows(rows)
customers=[['customer_id','customer_unique_id','customer_zip_code_prefix','customer_city','customer_state']]; orders=[['order_id','customer_id','order_status','order_purchase_timestamp','order_approved_at','order_delivered_carrier_date','order_delivered_customer_date','order_estimated_delivery_date']]; items=[['order_id','order_item_id','product_id','seller_id','shipping_limit_date','price','freight_value']]; payments=[['order_id','payment_sequential','payment_type','payment_installments','payment_value']]; reviews=[['review_id','order_id','review_score','review_comment_title','review_comment_message','review_creation_date','review_answer_timestamp']]
for j in range(420):
    oid=f'o{j}';cid=f'c{j}';state=R.choice(['SP','RJ','MG','BA']);d=datetime(2017,1,1)+timedelta(days=R.randrange(590)); late=R.random()<.19; canceled=j%29==0; est=d+timedelta(days=12); delivered=est+timedelta(days=R.randint(1,8) if late else -R.randint(0,8));customers.append([cid,f'u{R.randrange(260)}','10000','Demo city',state]);orders.append([oid,cid,'canceled' if canceled else 'delivered',d,d+timedelta(hours=1),'' if canceled else d+timedelta(days=2),'' if canceled else delivered,est]); total=0
    for k in range(1,1+R.randint(1,3)):
        p=R.randint(1500,25000)/100; fr=R.randint(400,2000)/100;total+=p+fr;items.append([oid,k,f'p{R.randrange(24)}',f's{R.randrange(5)}',d+timedelta(days=3),p,fr])
    if j%37: payments.append([oid,1,'credit_card',2,round(total+(5 if j%31==0 else 0),2)])
    score=R.choice([1,2,3,4]) if late else R.choice([3,4,5,5]);reviews.append([f'r{j}',oid,score,'','',delivered,delivered+timedelta(days=1)])
    if j%43==0: reviews.append([f'r{j}b',oid,5,'','',delivered,delivered+timedelta(days=2)])
products=[['product_id','product_category_name','product_weight_g','product_length_cm','product_height_cm','product_width_cm','product_photos_qty']]+[[f'p{i}', ['casa','moda','tech','livros'][i%4] if i!=0 else '',100+i,20,10,12,2] for i in range(24)]
sellers=[['seller_id','seller_zip_code_prefix','seller_city','seller_state']]+[[f's{i}','10000','Demo city','SP'] for i in range(5)]
translation=[['product_category_name','product_category_name_english'],['casa','home'],['moda','fashion'],['tech','technology'],['livros','books']]
geo=[['geolocation_zip_code_prefix','geolocation_lat','geolocation_lng','geolocation_city','geolocation_state'],['10000',-23.5,-46.6,'Demo city','SP']]
for n,r in [('customers',customers),('orders',orders),('order_items',items),('order_payments',payments),('order_reviews',reviews),('products',products),('sellers',sellers),('category_translation',translation),('geolocation',geo)]:write(n,r)
